import assert from 'node:assert/strict';
import process from 'node:process';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import {
  copyFileSync,
  cpSync,
  mkdirSync,
  readFileSync,
  writeFileSync,
  chmodSync,
  readdirSync,
  symlinkSync,
} from 'node:fs';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { fixture } from './cowork-publication-fixture.mjs';
import { verifyRetainedManifest } from '../../scripts/retain-publication-sboms.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
import yaml from '../../scripts/vendor/js-yaml-4.1.1/js-yaml.mjs';
const workflow = yaml.load(readFileSync(join(ROOT, '.github/workflows/emit-evidence.yml'), 'utf8'));
const collector = workflow.jobs['collect-cowork'],
  signer = workflow.jobs['emit-cowork'];
const step = (job, name) => {
  const s = job.steps.find((s) => s.name === name);
  assert.ok(s, name);
  return s;
};
const expression = (code) =>
  new Function(
    'github',
    'needs',
    'inputs',
    'format',
    `return (${code.replace(/^\$\{\{\s*|\s*\}\}$/g, '')});`,
  );
const context = () => ({
  event_name: 'workflow_run',
  ref: 'refs/heads/main',
  sha: 'a'.repeat(40),
  repository: 'jeremylongshore/tons-of-skills-marketplace',
  event: {
    workflow_run: {
      id: 91,
      run_attempt: 2,
      status: 'completed',
      event: 'push',
      conclusion: 'success',
      name: 'Deploy tonsofskills.com to VPS',
      path: '.github/workflows/deploy-vps.yml',
      head_branch: 'main',
      head_sha: 'a'.repeat(40),
      head_repository: { full_name: 'jeremylongshore/tons-of-skills-marketplace' },
    },
  },
});

test('actual workflow guards bind completed main deployments and separate them from normal/trial emissions', () => {
  const gate = expression(collector.if),
    normal = expression(workflow.jobs.emit.if);
  const group = expression(workflow.concurrency.group),
    cancel = expression(String(workflow.concurrency['cancel-in-progress']));
  const format = (pattern, ...args) => pattern.replace(/\{(\d+)\}/g, (_, n) => args[Number(n)]);
  for (const conclusion of ['success', 'failure', 'cancelled']) {
    const c = context();
    c.event.workflow_run.conclusion = conclusion;
    assert.equal(Boolean(gate(c)), true);
    assert.equal(Boolean(normal(c, {}, {})), false);
    assert.equal(group(c, {}, {}, format), 'cowork-publication-91-2');
    assert.equal(cancel(c), false);
  }
  for (const change of [
    (c) => {
      c.event_name = 'workflow_dispatch';
    },
    (c) => {
      c.ref = 'refs/heads/feature';
    },
    (c) => {
      c.event.workflow_run.path = '.github/workflows/other.yml';
    },
    (c) => {
      c.event.workflow_run.name = 'Validate Plugins';
    },
    (c) => {
      c.event.workflow_run.status = 'in_progress';
    },
    (c) => {
      c.event.workflow_run.event = 'pull_request';
    },
    (c) => {
      c.event.workflow_run.head_branch = 'feature';
    },

    (c) => {
      c.event.workflow_run.head_repository.full_name = 'fork/repo';
    },
  ]) {
    const c = context();
    change(c);
    assert.equal(Boolean(gate(c)), false);
  }
  const oldMain = context();
  oldMain.event.workflow_run.head_sha = 'b'.repeat(40);
  assert.equal(Boolean(gate(oldMain)), true); // Current controls only read older authenticated payloads.
  assert.equal(
    expression(signer.if)(
      {},
      { 'collect-cowork': { outputs: { publication_report_sha256: '', sbom_artifact_id: '1' } } },
    ),
    false,
  );
});

test('workflow transports immutable bytes with existing identity, pinned actions and isolated permissions', () => {
  assert.deepEqual(collector.permissions, { contents: 'read', actions: 'read' });
  assert.deepEqual(signer.permissions, {
    actions: 'read',
    checks: 'read',
    contents: 'write',
    'id-token': 'write',
  });
  for (const job of [collector, signer])
    for (const s of job.steps) if (s.uses) assert.match(s.uses, /@[a-f0-9]{40}$/);
  const upload = step(collector, 'Hand off confirmed served bill bytes');
  assert.equal(upload.with.overwrite, false);
  assert.equal(upload.with['if-no-files-found'], 'error');
  assert.match(upload.with.name, /^publication-sboms-/);
  assert.equal(upload.with.path, '/tmp/cowork-publication/');
  for (const job of [collector, signer])
    for (const s of job.steps)
      assert.equal(Object.hasOwn(s.env ?? {}, 'PUBLICATION_REPORT'), false);
  const download = signer.steps.find((s) => s.uses?.startsWith('actions/download-artifact@'));
  assert.equal(
    download.with['artifact-ids'],
    '${{ needs.collect-cowork.outputs.sbom_artifact_id }}',
  );
  assert.equal(download.with['digest-mismatch'], 'error');
  assert.equal(
    signer.steps.find((s) => s.uses?.startsWith('sigstore/cosign-installer@')).with[
      'cosign-release'
    ],
    'v2.5.2',
  );
  assert.ok(
    signer.steps.indexOf(
      step(signer, 'Verify all confirmed bill bytes before requesting signing credentials'),
    ) < signer.steps.findIndex((s) => s.uses?.startsWith('sigstore/cosign-installer@')),
  );
  assert.match(
    step(signer, 'Build every publication statement with bounded grouping').run,
    /--batch-size 64/,
  );
});

async function shellFixture(t, options) {
  const f = await fixture(t, options),
    bins = join(f.root, 'bin'),
    scratch = join(f.root, 'scratch');
  mkdirSync(bins);
  mkdirSync(scratch);
  mkdirSync(join(scratch, 'runner'));
  for (const [path, bytes] of f.web) f.write(`web${path}`, bytes);
  for (const path of [
    'scripts/collect-cowork-publication.mjs',
    'scripts/verify-cowork-zip-inventories.py',
    'scripts/validate-cowork-sboms.mjs',
    'scripts/cowork-archive-sbom.mjs',
    'scripts/safe-fs.mjs',
    'scripts/retain-publication-sboms.mjs',
    'scripts/publication-sbom-contract.mjs',
    'ci/emit-evidence/emit-evidence.ts',
    'ci/emit-evidence/assemble-manifest.ts',
    'ci/emit-evidence/merge-check-pages.mjs',
    'scripts/validate-catalog-invariants.py',
    'scripts/validate-unicode-hygiene.py',
    'scripts/evaluate-certification.mjs',
    '.github/workflows/validate-plugins.yml',
    '.github/workflows/secret-scan.yml',
    '.github/workflows/skill-conform.yml',
  ]) {
    mkdirSync(dirname(join(f.root, path)), { recursive: true });
    copyFileSync(join(ROOT, path), join(f.root, path));
  }
  symlinkSync(join(ROOT, 'node_modules'), join(f.root, 'node_modules'), 'dir');
  f.write('run.json', JSON.stringify(f.options.run));
  f.write('jobs.json', JSON.stringify(f.options.pages));
  const checks = {
    total_count: 3,
    check_runs: ['ci-required', 'gitleaks', 'skill-conform'].map((name, index) => ({
      name,
      status: 'completed',
      conclusion: 'success',
      check_suite: { id: index + 1 },
    })),
  };
  // A weekly scan on the same commit; only the push result counts.
  checks.check_runs.push({
    name: 'gitleaks',
    status: 'completed',
    conclusion: 'failure',
    check_suite: { id: 4 },
  });
  checks.total_count = checks.check_runs.length;
  f.write('checks.json', JSON.stringify([checks]));
  f.write(
    'push-runs.json',
    JSON.stringify([
      {
        total_count: 3,
        workflow_runs: [1, 2, 3].map((id) => ({
          event: 'push',
          head_branch: 'main',
          check_suite_id: id,
        })),
      },
    ]),
  );
  f.write(
    'artifact.json',
    JSON.stringify({
      id: 93,
      expired: false,
      name: 'publication-sboms-900-1',
      workflow_run: { id: 900, head_sha: f.sourceSha },
    }),
  );
  const preloader = join(f.root, 'fixture-http.mjs');
  f.write(
    'fixture-http.mjs',
    `
import fs from 'node:fs';import path from 'node:path';
globalThis.fetch=async(url,options)=>{
 const u=new URL(url);if(u.origin!=='https://tonsofskills.com'||options.redirect!=='error')throw Error('Unexpected request');
 const bytes=fs.readFileSync(path.join(process.env.FIXTURE_ROOT,'web',u.pathname.slice(1)));
 const r=new Response(bytes);Object.defineProperty(r,'url',{value:url});return r;
};`,
  );
  const scripts = {
    gh: `import fs from 'node:fs';import path from 'node:path';
const a=process.argv.slice(2),root=process.env.FIXTURE_ROOT;
fs.appendFileSync(path.join(root,'gh-calls.jsonl'),JSON.stringify(a)+'\\n');
if(a[0]==='api'){
 const endpoint=a.at(-1);let file;
 if(endpoint.endsWith('/actions/runs/91/attempts/2')) file='run.json';
 else if(endpoint.includes('/actions/runs/91/attempts/2/jobs?per_page=100')){if(!a.includes('--paginate')||!a.includes('--slurp'))throw Error('Missing pagination');file='jobs.json';}
 else if(endpoint.endsWith('/actions/artifacts/93'))file='artifact.json';
 else if(endpoint.includes('/commits/'+process.env.SOURCE_SHA+'/check-runs?per_page=100'))file='checks.json';
 else if(endpoint.includes('/actions/runs?head_sha='+process.env.SOURCE_SHA+'&event=push&branch=main'))file='push-runs.json';
 else throw Error('Unexpected API');process.stdout.write(fs.readFileSync(path.join(root,file)));
}else if(a[0]==='release'&&a[1]==='view')process.exit(0);
else if(a[0]==='release'&&a[1]==='upload'){
 const [file,label]=a[3].split('#');const name=path.basename(file);
 if(name==='report-manifest.json'||a.includes('--clobber'))throw Error('Rolling asset collision');
 const asset=path.join(root,'assets',name);fs.mkdirSync(path.dirname(asset),{recursive:true});
 fs.copyFileSync(file,asset,fs.constants.COPYFILE_EXCL);
 fs.writeFileSync(path.join(root,'uploaded-asset.json'),JSON.stringify({name,label}));
 fs.copyFileSync(file,path.join(root,'retained.json'));
}else throw Error('Unexpected release action');`,
    cosign: `import fs from 'node:fs';import path from 'node:path';
const a=process.argv.slice(2),root=process.env.FIXTURE_ROOT;
fs.appendFileSync(path.join(root,'cosign-calls.jsonl'),JSON.stringify(a)+'\\n');
if(!a.includes('--new-bundle-format'))throw Error('Wrong bundle format');
const signature=a[a.indexOf('--bundle')+1];
if(a[0]==='sign-blob')fs.writeFileSync(signature,'{}');
else if(a[0]==='verify-blob'){
 if(a[a.indexOf('--certificate-identity')+1]!=='https://github.com/'+process.env.GITHUB_WORKFLOW_REF)throw Error('Wrong identity');
 if(a[a.indexOf('--certificate-oidc-issuer')+1]!=='https://token.actions.githubusercontent.com')throw Error('Wrong issuer');
 if(!fs.existsSync(signature))throw Error('Missing fixture signature');
}else throw Error('Unexpected cosign action');`,
    sleep: 'process.exit(0);',
  };
  for (const [name, code] of Object.entries(scripts)) {
    const file = join(bins, name);
    writeFileSync(file, `#!/usr/bin/env node\n${code}`);
    chmodSync(file, 0o755);
  }
  const env = {
    ...process.env,
    PATH: `${bins}:${process.env.PATH}`,
    FIXTURE_ROOT: f.root,
    GITHUB_REPOSITORY: 'jeremylongshore/tons-of-skills-marketplace',
    GITHUB_RUN_ID: '900',
    GITHUB_RUN_ATTEMPT: '1',
    GITHUB_SHA: f.sourceSha,
    SOURCE_SHA: f.sourceSha,
    DEPLOY_RUN_ID: '91',
    DEPLOY_ATTEMPT: '2',
    GITHUB_REF: 'refs/heads/main',
    GITHUB_WORKFLOW_REF:
      'jeremylongshore/tons-of-skills-marketplace/.github/workflows/emit-evidence.yml@refs/heads/main',
    GITHUB_OUTPUT: join(f.root, 'outputs'),
    RUNNER_TEMP: join(scratch, 'runner'),
    SBOM_ARTIFACT_ID: '93',
    WORKFLOW_HEAD: f.sourceSha,
    GH_TOKEN: 'fixture',
    NODE_OPTIONS: `--import=${pathToFileURL(preloader).href}`,
  };
  f.write('outputs', '');
  const run = (job, name) =>
    spawnSync(
      'bash',
      ['-euo', 'pipefail', '-c', step(job, name).run.replaceAll('/tmp/', `${scratch}/`)],
      { cwd: f.root, env, encoding: 'utf8', timeout: options?.pluginCount > 2 ? 120000 : 30000 },
    );
  return { ...f, run, env, scratch };
}

for (const pluginCount of [2, 427]) {
  test(`actual workflow shell transports and retains all ${pluginCount + 3} fixture publications`, async (t) => {
    const f = await shellFixture(t, { pluginCount });
    const publicationCount = pluginCount + 3;
    // Controls may advance while an earlier main deployment finishes.
    f.env.GITHUB_SHA = 'b'.repeat(40);
    f.env.WORKFLOW_HEAD = f.env.GITHUB_SHA;
    const artifact = JSON.parse(readFileSync(join(f.root, 'artifact.json')));
    artifact.workflow_run.head_sha = f.env.WORKFLOW_HEAD;
    f.write('artifact.json', JSON.stringify(artifact));
    const run = (job, name) => {
      const r = f.run(job, name);
      assert.equal(r.status, 0, `${name}\n${r.stderr}\n${r.stdout}`);
      return r;
    };
    run(collector, 'Read authenticated completed deployment receipts');
    run(collector, 'Confirm actual served source, ZIP and bill bytes');
    const reportBytes = readFileSync(join(f.scratch, 'cowork-publication/report.json'));
    const report = JSON.parse(reportBytes);
    assert.equal(report.publications.length, publicationCount);
    const outputs = readFileSync(join(f.root, 'outputs'), 'utf8');
    assert.match(outputs, /^publication_report_sha256=[a-f0-9]{64}\n$/);
    f.env.PUBLICATION_REPORT_SHA256 = outputs.trim().split('=')[1];
    if (publicationCount === 430) {
      assert.ok(reportBytes.length > 131072);
      if (process.platform === 'linux') {
        const legacy = spawnSync('bash', ['-c', 'true'], {
          env: { ...f.env, PUBLICATION_REPORT: reportBytes.toString() },
        });
        assert.equal(legacy.error?.code, 'E2BIG');
      }
    }
    cpSync(join(f.scratch, 'cowork-publication'), join(f.env.RUNNER_TEMP, 'cowork-publication'), {
      recursive: true,
    });
    run(signer, 'Bind bill artifact to this exact workflow run');
    run(signer, 'Verify all confirmed bill bytes before requesting signing credentials');
    run(signer, 'Await exact-source protected contexts');
    run(signer, 'Build every publication statement with bounded grouping');
    run(signer, 'Sign and verify every grouped payload');
    run(signer, 'Assemble and bind retained archive bills');
    run(signer, 'Retain the immutable publication evidence');
    const manifest = JSON.parse(readFileSync(join(f.root, 'retained.json')));
    const bundleCount = Math.ceil((publicationCount + 3) / 64);
    assert.equal(manifest.rows.length, bundleCount);
    assert.equal(
      manifest.rows.reduce((n, row) => n + row.evidencePayload.length, 0),
      publicationCount + 3,
    );
    assert.equal(manifest.publication_sboms.length, publicationCount);
    assert.equal(verifyRetainedManifest(manifest, f.sourceSha), true);
    const calls = readFileSync(join(f.root, 'cosign-calls.jsonl'), 'utf8')
      .trim()
      .split('\n')
      .map(JSON.parse);
    assert.deepEqual(
      calls.map((c) => c[0]),
      Array.from({ length: bundleCount }, () => ['sign-blob', 'verify-blob']).flat(),
    );
    const upload = readFileSync(join(f.root, 'gh-calls.jsonl'), 'utf8')
      .trim()
      .split('\n')
      .map(JSON.parse)
      .find((c) => c[1] === 'upload');
    assert.ok(
      upload.some((v) => v.includes(`cowork-publication-manifest-${f.sourceSha}-900-1.json`)),
    );
    assert.deepEqual(JSON.parse(readFileSync(join(f.root, 'uploaded-asset.json'))), {
      name: `cowork-publication-manifest-${f.sourceSha}-900-1.json`,
    });
    // External services were fixtures; '{}' is not cryptographic acceptance.
  });
}

test('actual verification shell refuses semantically unchanged report bytes with a wrong digest before signing', async (t) => {
  const f = await shellFixture(t);
  const receipts = f.run(collector, 'Read authenticated completed deployment receipts');
  assert.equal(receipts.status, 0, receipts.stderr);
  const collected = f.run(collector, 'Confirm actual served source, ZIP and bill bytes');
  assert.equal(collected.status, 0, collected.stderr);
  f.env.PUBLICATION_REPORT_SHA256 = readFileSync(join(f.root, 'outputs'), 'utf8')
    .trim()
    .split('=')[1];
  const destination = join(f.env.RUNNER_TEMP, 'cowork-publication');
  cpSync(join(f.scratch, 'cowork-publication'), destination, { recursive: true });
  const report = join(destination, 'report.json');
  writeFileSync(report, `${readFileSync(report, 'utf8')}\n`);
  const checked = f.run(
    signer,
    'Verify all confirmed bill bytes before requesting signing credentials',
  );
  assert.equal(checked.status, 1, checked.stdout + checked.stderr);
  assert.equal(readdirSync(f.root).includes('cosign-calls.jsonl'), false);
});

test('both actual retention steps upload unique asset basenames and preserve earlier attempts', async (t) => {
  const f = await shellFixture(t);
  const native = yaml.load(
    readFileSync(join(ROOT, '.github/workflows/emit-publication-evidence.yml'), 'utf8'),
  ).jobs.emit;
  for (const [job, stepName, directory, prefix] of [
    [
      signer,
      'Retain the immutable publication evidence',
      'cowork-evidence',
      'cowork-publication-manifest',
    ],
    [native, 'Retain immutable publication manifest', 'evidence', 'publication-manifest'],
  ]) {
    f.write(`build/${directory}/report-manifest.json`, '{"fixture":true}\n');
    for (const attempt of ['1', '2']) {
      f.env.GITHUB_RUN_ATTEMPT = attempt;
      const result = f.run(job, stepName);
      assert.equal(result.status, 0, result.stderr);
      assert.deepEqual(JSON.parse(readFileSync(join(f.root, 'uploaded-asset.json'))), {
        name: `${prefix}-${f.sourceSha}-900-${attempt}.json`,
      });
      const duplicate = f.run(job, stepName);
      assert.notEqual(duplicate.status, 0, 'same-attempt upload must not overwrite');
    }
  }
  assert.equal(readdirSync(join(f.root, 'assets')).length, 4);
});

test('actual collection shell produces no outputs for an unconfirmed deployment', async (t) => {
  const f = await shellFixture(t);
  f.options.run.conclusion = 'failure';
  f.options.pages[0].jobs[0].steps[0].conclusion = 'failure';
  f.write('run.json', JSON.stringify(f.options.run));
  f.write('jobs.json', JSON.stringify(f.options.pages));
  for (const name of [
    'Read authenticated completed deployment receipts',
    'Confirm actual served source, ZIP and bill bytes',
  ]) {
    const result = f.run(collector, name);
    assert.equal(result.status, 0, result.stderr);
  }
  assert.equal(readFileSync(join(f.root, 'outputs'), 'utf8'), '');
  assert.equal(readdirSync(f.scratch).includes('cowork-publication'), false);
  assert.equal(readdirSync(f.root).includes('cosign-calls.jsonl'), false);
});

test('actual protected-context waiter exhausts its bound without signing a missing context', async (t) => {
  const f = await shellFixture(t);
  f.write(
    'checks.json',
    JSON.stringify([
      {
        total_count: 2,
        check_runs: ['ci-required', 'gitleaks'].map((name) => ({
          name,
          status: 'completed',
          conclusion: 'success',
        })),
      },
    ]),
  );
  const result = f.run(signer, 'Await exact-source protected contexts');
  assert.equal(result.status, 1, result.stdout + result.stderr);
  const calls = readFileSync(join(f.root, 'gh-calls.jsonl'), 'utf8')
    .trim()
    .split('\n')
    .map(JSON.parse);
  // Each attempt asks for the push runs and then for the check results.
  assert.equal(calls.filter((call) => call.at(-1).includes('/check-runs?')).length, 30);
  assert.equal(calls.length, 60);
  assert.equal(readdirSync(f.root).includes('cosign-calls.jsonl'), false);
});
