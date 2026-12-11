import assert from 'node:assert/strict';
import process from 'node:process';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { URL } from 'node:url';
import { spawnSync } from 'node:child_process';
import { buildCoworkDownloads } from '../../scripts/build-cowork-zips.mjs';
import { buildCoworkReceipt } from '../../scripts/build-cowork-receipt.mjs';
const repo = 'jeremylongshore/tons-of-skills-marketplace';
export const head = 'a'.repeat(40);
export function receipt(sourceSha = head) {
  return {
    run: {
      id: 91,
      run_attempt: 2,
      status: 'completed',
      conclusion: 'success',
      event: 'push',
      path: '.github/workflows/deploy-vps.yml',
      head_sha: sourceSha,
      head_branch: 'main',
      repository: { full_name: repo },
      head_repository: { full_name: repo },
    },
    pages: [
      {
        total_count: 1,
        jobs: [
          {
            id: 92,
            run_id: 91,
            run_attempt: 2,
            head_sha: sourceSha,
            name: 'deploy / vps-deploy',
            status: 'completed',
            conclusion: 'success',
            steps: [
              {
                name: 'Trigger VPS deploy (command-restricted SSH over tailnet)',
                status: 'completed',
                conclusion: 'success',
              },
              {
                name: 'Smoke test (post-deploy health check — hard-fails; no in-workflow auto-rollback yet)',
                status: 'completed',
                conclusion: 'success',
              },
            ],
          },
        ],
      },
    ],
  };
}
export function args(sourceSha = head) {
  return { runId: '91', sourceSha };
}

export function git(root, argv) {
  const env = Object.fromEntries(
    Object.entries(process.env).filter(([k]) => !k.startsWith('GIT_')),
  );
  env.GIT_CONFIG_GLOBAL = '/dev/null';
  env.GIT_CONFIG_NOSYSTEM = '1';
  const r = spawnSync(
    'git',
    ['-c', 'core.hooksPath=/dev/null', '-c', 'commit.gpgsign=false', '-C', root, ...argv],
    { env, encoding: 'utf8' },
  );
  assert.equal(r.status, 0, r.stderr);
  return r.stdout.trim();
}
export async function fixture(t, { pluginCount = 2 } = {}) {
  const root = mkdtempSync(join(tmpdir(), 'cowork-publication-test-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const write = (file, data) => {
    mkdirSync(dirname(join(root, file)), { recursive: true });
    writeFileSync(join(root, file), data);
  };
  write('.gitignore', 'marketplace/public/\nmarketplace/src/data/\n*.local\n');
  assert.ok(Number.isInteger(pluginCount) && pluginCount >= 2 && pluginCount <= 997);
  const plugins = [
    { name: 'alpha', source: './plugins/testing/alpha' },
    { name: 'beta', source: './plugins/security/beta' },
    ...Array.from({ length: pluginCount - 2 }, (_, i) => {
      const name = `synthetic-${String(i).padStart(4, '0')}`;
      return { name, source: `./plugins/${i % 2 ? 'testing' : 'security'}/${name}` };
    }),
  ];
  write(
    '.claude-plugin/marketplace.extended.json',
    JSON.stringify({
      metadata: { version: '1.2.3' },
      plugins,
    }),
  );
  for (const plugin of plugins) write(`${plugin.source}/README.md`, `fixture ${plugin.name}\n`);
  git(root, ['init', '-q', '--template=']);
  git(root, ['config', 'user.name', 'Synthetic fixture']);
  git(root, ['config', 'user.email', 'fixture@example.invalid']);
  git(root, ['add', '.']);
  git(root, ['commit', '-qm', 'fixture baseline']);
  const sourceSha = git(root, ['rev-parse', 'HEAD']);
  await buildCoworkDownloads({ root });
  const build = buildCoworkReceipt({ root, requireClean: true });
  assert.equal(build.source_sha, sourceSha);
  assert.equal(build.source_dirty, false);
  const web = new Map();
  const downloads = join(root, 'marketplace/public/downloads');
  web.set('/cowork-build.json', readFileSync(join(root, 'marketplace/public/cowork-build.json')));
  web.set('/downloads/manifest.json', readFileSync(join(downloads, 'manifest.json')));
  const manifest = JSON.parse(web.get('/downloads/manifest.json'));
  for (const u of [...manifest.plugins, ...manifest.bundles, manifest.megaZip]) {
    web.set(u.path, readFileSync(join(downloads, u.path.slice('/downloads/'.length))));
    web.set(u.sbom.path, readFileSync(join(downloads, u.sbom.path.slice('/downloads/'.length))));
  }
  let calls = 0;
  const fetchImpl = async (url) => {
    calls++;
    const path = new URL(url).pathname,
      bytes = web.get(path);
    const response = new globalThis.Response(bytes ?? 'not found', { status: bytes ? 200 : 404 });
    Object.defineProperty(response, 'url', { value: url, configurable: true });
    return response;
  };
  return {
    root,
    write,
    sourceSha,
    web,
    manifest,
    build,
    fetchImpl,
    calls: () => calls,
    options: {
      ...receipt(sourceSha),
      ...args(sourceSha),
      sbomDir: join(root, 'retained-bills'),
      reportPath: join(root, 'report.json'),
      fetchImpl,
    },
  };
}
