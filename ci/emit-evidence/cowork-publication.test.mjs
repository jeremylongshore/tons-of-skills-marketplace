/* global structuredClone */
import assert from 'node:assert/strict';
import { Buffer } from 'node:buffer';
import { createHash } from 'node:crypto';
import { writeFileSync, readFileSync, readdirSync } from 'node:fs';
import { URL } from 'node:url';
import { join } from 'node:path';
import test from 'node:test';
import { buildCoworkDownloads } from '../../scripts/build-cowork-zips.mjs';
import { buildCoworkReceipt } from '../../scripts/build-cowork-receipt.mjs';
import {
  completedDeployment,
  collectCoworkPublication,
} from '../../scripts/collect-cowork-publication.mjs';
import {
  verifySbomFiles,
  embedSboms,
  verifyRetainedManifest,
} from '../../scripts/retain-publication-sboms.mjs';
import {
  buildRows,
  publicationOutcomes,
  requiredCheckOutcomes,
  writeEmit,
} from './emit-evidence.ts';
import { assemble } from './assemble-manifest.ts';

const sha = (data) => `sha256:${createHash('sha256').update(data).digest('hex')}`;
import { head, receipt, args, git, fixture } from './cowork-publication-fixture.mjs';
test('positive deployment receipts survive later unrelated workflow/cleanup failure', () => {
  const r = receipt();
  r.run.conclusion = 'failure';
  r.pages[0].jobs[0].conclusion = 'failure';
  assert.equal(completedDeployment(r.run, r.pages, args()), true);
});
test('cache-bypass queries use a generated nonce while deployment IDs stay in publication facts', async (t) => {
  const f = await fixture(t);
  const urls = [];
  const fetchImpl = async (url, options) => {
    urls.push(new URL(url));
    return f.fetchImpl(url, options);
  };
  const report = await collectCoworkPublication({ ...f.options, fetchImpl });
  assert.equal(urls.length, 13);
  const nonces = new Set();
  for (const url of urls) {
    assert.equal(url.origin, 'https://tonsofskills.com');
    assert.deepEqual([...url.searchParams.keys()], ['publication_nonce']);
    const nonce = url.searchParams.get('publication_nonce');
    assert.match(nonce, /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/);
    nonces.add(nonce);
  }
  assert.equal(nonces.size, urls.length);
  for (const fact of report.publications) {
    assert.equal(fact.deployment_run_id, f.options.runId);
    assert.equal(fact.deployment_run_attempt, String(f.options.run.run_attempt));
  }
});
for (const [name, mutate] of [
  [
    'wrong revision',
    (r) => {
      r.run.head_sha = 'b'.repeat(40);
    },
  ],
  [
    'fork',
    (r) => {
      r.run.head_repository.full_name = 'fork/repo';
    },
  ],
  [
    'wrong workflow',
    (r) => {
      r.run.path = '.github/workflows/other.yml';
    },
  ],
  [
    'PR event',
    (r) => {
      r.run.event = 'pull_request';
    },
  ],
  [
    'non-main branch',
    (r) => {
      r.run.head_branch = 'feature';
    },
  ],
  [
    'incomplete workflow',
    (r) => {
      r.run.status = 'in_progress';
    },
  ],
  [
    'missing page',
    (r) => {
      r.pages[0].total_count = 2;
    },
  ],
  [
    'duplicate jobs',
    (r) => {
      r.pages[0].jobs.push(r.pages[0].jobs[0]);
      r.pages[0].total_count = 2;
    },
  ],
  [
    'stale attempt',
    (r) => {
      r.pages[0].jobs[0].run_attempt = 1;
    },
  ],
  [
    'wrong job run',
    (r) => {
      r.pages[0].jobs[0].run_id = 90;
    },
  ],
  [
    'unknown job layout',
    (r) => {
      r.pages[0].jobs[0].name = 'different';
    },
  ],
  [
    'ambiguous smoke receipt',
    (r) => {
      r.pages[0].jobs[0].steps.push(r.pages[0].jobs[0].steps[1]);
    },
  ],
  [
    'unknown step result',
    (r) => {
      r.pages[0].jobs[0].steps[0].conclusion = null;
    },
  ],
])
  test(`deployment receipts reject ${name}`, () => {
    const r = receipt();
    mutate(r);
    assert.throws(() => completedDeployment(r.run, r.pages, args()));
  });
for (const result of ['failure', 'cancelled', 'skipped'])
  test(`no publication inferred from ${result} deploy step`, () => {
    const r = receipt();
    r.pages[0].jobs[0].steps[0].conclusion = result;
    assert.equal(completedDeployment(r.run, r.pages, args()), false);
  });

test('build label marks tracked changes and included untracked ignored files; clean publication refuses both', async (t) => {
  const f = await fixture(t);
  f.write('plugins/testing/alpha/README.md', 'changed\n');
  assert.equal(buildCoworkReceipt({ root: f.root }).source_dirty, true);
  assert.throws(() => buildCoworkReceipt({ root: f.root, requireClean: true }));
  // Commit only the owned fixture change; no reset or real-repo history mutation.
  git(f.root, ['add', 'plugins/testing/alpha/README.md']);
  git(f.root, ['commit', '-qm', 'fixture update']);
  f.write('plugins/testing/alpha/private.local', 'PRIVATE_CANARY');
  await buildCoworkDownloads({ root: f.root });
  assert.equal(buildCoworkReceipt({ root: f.root }).source_dirty, true);
  assert.throws(() => buildCoworkReceipt({ root: f.root, requireClean: true }));
});
test('actual collector confirms all unit bytes, then real emitter/assembler binds grouped archive statements', async (t) => {
  const f = await fixture(t),
    report = await collectCoworkPublication(f.options);
  assert.equal(report.publications.length, 5);
  assert.equal(f.calls(), 13); // receipt + manifest + five ZIP/bill pairs + final receipt
  const checks = {
    check_runs: ['ci-required', 'gitleaks', 'skill-conform'].map((name) => ({
      name,
      status: 'completed',
      conclusion: 'success',
    })),
  };
  const outcomes = [...publicationOutcomes(report), ...requiredCheckOutcomes(checks)];
  const ctx = {
    nowIso: '2026-12-01T00:00:00Z',
    nowMs: 1796083200000,
    commitSha: f.sourceSha,
    sourceSha: f.sourceSha,
    policyHash: `sha256:${'f'.repeat(64)}`,
    runnerVersion: '0.1.0',
    rand16: () => new Uint8Array(16),
  };
  const rows = buildRows(outcomes, ctx, 64);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].evidencePayload.length, 8);
  const out = join(f.root, 'evidence');
  writeEmit(rows, 'refs/heads/main', out);
  assert.equal(
    JSON.parse(readFileSync(join(out, 'manifest-skeleton.json'))).rows[0].gateResults.length,
    8,
  );
  // These are expressly unsigned assembly fixtures, not a cryptographic pass.
  writeFileSync(join(out, 'bundle-0.sigstore.json'), '{}');
  const retained = embedSboms(
    assemble(out),
    report,
    verifySbomFiles(report, f.options.sbomDir),
    f.sourceSha,
  );
  assert.equal(retained.publication_sboms.length, 5);
  assert.equal(verifyRetainedManifest(retained, f.sourceSha), true);
  for (const mutate of [
    (m) => {
      m.rows[0].evidencePayload[0].predicate.metadata.artifact_digest = `sha256:${'b'.repeat(64)}`;
    },
    (m) => {
      m.publication_sboms[0].content += ' ';
    },
    (m) => {
      m.rows[0].gateResults.pop();
    },
    (m) => {
      m.rows[0].bundle.row_count--;
    },
    (m) => {
      m.rows[0].bundle.subject_set = [];
    },
    (m) => {
      m.rows[0].bundle.predicate_uri_set = [];
    },
  ]) {
    const changed = structuredClone(retained);
    mutate(changed);
    assert.throws(() => verifyRetainedManifest(changed, f.sourceSha));
  }
});
test('430 publication facts plus three protected checks fit seven canonical signed bundles without omission', () => {
  const fact = {
    channel: 'cowork-download',
    name: 'plugins/alpha.zip',
    version: '1.2.3',
    artifact_digest: `sha256:${'a'.repeat(64)}`,
    sbom_digest: `sha256:${'b'.repeat(64)}`,
    sbom_format: 'CycloneDX',
    deployment_run_id: '91',
    deployment_run_attempt: '2',
    build_receipt_digest: `sha256:${'c'.repeat(64)}`,
    manifest_digest: `sha256:${'d'.repeat(64)}`,
  };
  const report = {
    schema_version: 'publication-report/v1',
    publications: Array.from({ length: 430 }, (_, i) => ({
      ...fact,
      name: `plugins/fixture-${i}.zip`,
    })),
  };
  const checks = {
    check_runs: ['ci-required', 'gitleaks', 'skill-conform'].map((name) => ({
      name,
      status: 'completed',
      conclusion: 'success',
    })),
  };
  const outcomes = [...publicationOutcomes(report), ...requiredCheckOutcomes(checks)];
  const ctx = {
    nowIso: '2026-12-01T00:00:00Z',
    nowMs: 1796083200000,
    commitSha: head,
    sourceSha: head,
    policyHash: `sha256:${'f'.repeat(64)}`,
    runnerVersion: '0.1.0',
    rand16: () => new Uint8Array(16),
  };
  const rows = buildRows(outcomes, ctx, 64);
  assert.equal(rows.length, 7);
  assert.equal(rows.flatMap((r) => r.evidencePayload).length, 433);
  assert.equal(
    new Set(rows.flatMap((r) => r.evidencePayload.map((p) => p.predicate.gate_name))).size,
    433,
  );
  for (const size of [0, -1, 65, 1.5, '64']) assert.throws(() => buildRows(outcomes, ctx, size));
});
for (const [key, value] of [
  ['deployment_run_id', 91],
  ['deployment_run_attempt', '0'],
  ['build_receipt_digest', 'invalid'],
  ['manifest_digest', null],
  ['version', 'latest'],
  ['artifact_digest', undefined],
  ['package_name', 'alias'],
  ['name', '../escape.zip'],
])
  test(`publication facts refuse invalid ${key}`, () => {
    const publication = {
      channel: 'cowork-download',
      name: 'plugins/alpha.zip',
      version: '1.2.3',
      artifact_digest: `sha256:${'a'.repeat(64)}`,
      sbom_digest: `sha256:${'b'.repeat(64)}`,
      sbom_format: 'CycloneDX',
      deployment_run_id: '91',
      deployment_run_attempt: '2',
      build_receipt_digest: `sha256:${'c'.repeat(64)}`,
      manifest_digest: `sha256:${'d'.repeat(64)}`,
      [key]: value,
    };
    assert.throws(() =>
      publicationOutcomes({ schema_version: 'publication-report/v1', publications: [publication] }),
    );
  });

for (const variant of [
  'wrong-source',
  'dirty-source',
  'wrong-manifest-hash',
  'wrong-count',
  'changed-zip',
  'changed-bill',
  'missing-bill',
  'oversized-body',
  'changed-final-receipt',
  'wrong-membership',
  'wrong-origin',
  'coherent-wrong-member-hash',
  'coherent-wrong-member-size',
]) {
  test(`no report survives ${variant}`, async (t) => {
    const f = await fixture(t),
      key = f.manifest.plugins[0].path;
    const updateReceipt = (fn) => {
      const r = JSON.parse(f.web.get('/cowork-build.json'));
      fn(r);
      f.web.set('/cowork-build.json', Buffer.from(JSON.stringify(r)));
    };
    if (variant === 'wrong-source')
      updateReceipt((r) => {
        r.source_sha = head;
      });
    if (variant === 'dirty-source')
      updateReceipt((r) => {
        r.source_dirty = true;
      });
    if (variant === 'wrong-manifest-hash')
      updateReceipt((r) => {
        r.manifest_digest = `sha256:${'f'.repeat(64)}`;
      });
    if (variant === 'wrong-count')
      updateReceipt((r) => {
        r.archive_count++;
      });
    if (variant === 'changed-zip') f.web.set(key, Buffer.from('tampered'));
    if (variant === 'changed-bill') f.web.set(`${key}.cdx.json`, Buffer.from('{}'));
    if (variant === 'missing-bill') f.web.delete(`${key}.cdx.json`);
    if (variant === 'oversized-body') f.web.set(key, Buffer.alloc(f.manifest.plugins[0].size + 1));
    if (variant === 'wrong-membership') {
      const m = JSON.parse(f.web.get('/downloads/manifest.json'));
      m.plugins[0].category = 'unknown';
      const bytes = Buffer.from(JSON.stringify(m));
      f.web.set('/downloads/manifest.json', bytes);
      updateReceipt((r) => {
        r.manifest_digest = sha(bytes);
      });
    }
    if (variant === 'coherent-wrong-member-hash' || variant === 'coherent-wrong-member-size') {
      const bill = JSON.parse(f.web.get(`${key}.cdx.json`));
      if (variant === 'coherent-wrong-member-hash')
        bill.components[0].hashes[0].content = 'f'.repeat(64);
      else
        bill.components[0].properties[0].value = String(
          Number(bill.components[0].properties[0].value) + 1,
        );
      const billBytes = Buffer.from(JSON.stringify(bill));
      f.web.set(`${key}.cdx.json`, billBytes);
      const m = JSON.parse(f.web.get('/downloads/manifest.json'));
      m.plugins[0].sbom.checksum = sha(billBytes).slice(7);
      m.plugins[0].sbom.size = billBytes.length;
      const manifestBytes = Buffer.from(JSON.stringify(m));
      f.web.set('/downloads/manifest.json', manifestBytes);
      updateReceipt((r) => {
        r.manifest_digest = sha(manifestBytes);
      });
    }
    let receiptCalls = 0;
    const fetchImpl = async (url, options) => {
      if (
        new URL(url).pathname === '/cowork-build.json' &&
        ++receiptCalls === 2 &&
        variant === 'changed-final-receipt'
      )
        updateReceipt((r) => {
          r.source_sha = head;
        });
      const response = await f.fetchImpl(url, options);
      if (variant === 'wrong-origin')
        Object.defineProperty(response, 'url', { value: 'https://other.invalid/' });
      return response;
    };
    await assert.rejects(collectCoworkPublication({ ...f.options, fetchImpl }));
    assert.equal(readdirSync(f.root).includes('report.json'), false);
    assert.equal(readdirSync(f.root).includes('retained-bills'), false);
  });
}
test('a failed deployment step does not fetch or invent publications, and stale outputs are refused', async (t) => {
  const f = await fixture(t);
  f.options.pages[0].jobs[0].steps[0].conclusion = 'failure';
  assert.equal(await collectCoworkPublication(f.options), null);
  assert.equal(f.calls(), 0);
  f.write('report.json', 'existing output');
  await assert.rejects(collectCoworkPublication(f.options));
  assert.equal(readFileSync(join(f.root, 'report.json'), 'utf8'), 'existing output');
});
