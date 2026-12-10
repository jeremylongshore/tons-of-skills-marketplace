#!/usr/bin/env node
/** Describe the actual checked-out build and bind its exact downloads manifest. */
import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';
import { safeReadFile, safeWriteFileAtomic, normalizeRelative } from './safe-fs.mjs';
import { validateCoworkSboms } from './validate-cowork-sboms.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(import.meta.url);
const { publishedPlugins } = require('./publication-policy.cjs');
const fail = () => {
  throw new Error('INVALID_COWORK_BUILD_RECEIPT');
};
const sha256 = (bytes) => `sha256:${createHash('sha256').update(bytes).digest('hex')}`;

function git(root, args) {
  // Git hooks can export another index/worktree. Never label that unrelated tree.
  const env = Object.fromEntries(
    Object.entries(process.env).filter(([key]) => !key.startsWith('GIT_')),
  );
  const r = spawnSync('git', ['--no-optional-locks', '-C', root, ...args], {
    env,
    encoding: 'utf8',
    maxBuffer: 16 * 1024 * 1024,
  });
  if (r.error || r.status !== 0) fail();
  return r.stdout;
}

export function buildCoworkReceipt({ root = ROOT, requireClean = false } = {}) {
  const coverage = validateCoworkSboms({ root });
  const sourceSha = git(root, ['rev-parse', '--verify', 'HEAD']).trim();
  if (!/^[a-f0-9]{40}$/.test(sourceSha)) fail();
  const tracked = new Set(
    git(root, ['ls-files', '-z', '--', 'plugins/']).split('\0').filter(Boolean),
  );
  let sourceDirty = Boolean(
    git(root, [
      'status',
      '--porcelain=v1',
      '--untracked-files=no',
      '--ignore-submodules=none',
    ]).trim(),
  );
  const catalog = JSON.parse(
    safeReadFile(root, '.claude-plugin/marketplace.extended.json', { maxBytes: 8 * 1024 * 1024 })
      .content,
  );
  const sources = new Map();
  for (const p of publishedPlugins(catalog.plugins, 'extended catalog')) {
    if (sources.has(p.name)) fail();
    const source = normalizeRelative(p.source);
    if (!source.startsWith('plugins/')) fail();
    sources.set(p.name, source);
  }
  const downloads = join(root, 'marketplace/public/downloads');
  const manifestBytes = safeReadFile(downloads, 'manifest.json', {
    maxBytes: 4 * 1024 * 1024,
  }).content;
  const manifest = JSON.parse(manifestBytes);
  const mega = JSON.parse(
    safeReadFile(downloads, 'claude-code-plugins-all.zip.cdx.json', { maxBytes: 64 * 1024 * 1024 })
      .content,
  );
  for (const file of mega.components) {
    const [name, ...parts] = file.name.split('/');
    if (!sources.has(name) || !parts.length) fail();
    if (!tracked.has(`${sources.get(name)}/${parts.join('/')}`)) sourceDirty = true;
  }
  if (requireClean && sourceDirty) throw new Error('COWORK_PUBLICATION_REQUIRES_CLEAN_SOURCE');
  const receipt = {
    schema_version: 'cowork-build/v1',
    source_sha: sourceSha,
    source_dirty: sourceDirty,
    manifest_digest: sha256(manifestBytes),
    catalog_version: manifest.version,
    archive_count: coverage.archives,
  };
  // This is a build label, not a signature or remote attestation. The post-deploy
  // collector independently checks the served receipt, manifest and every unit.
  safeWriteFileAtomic(
    join(root, 'marketplace/public'),
    'cowork-build.json',
    `${JSON.stringify(receipt)}\n`,
  );
  return receipt;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    const receipt = buildCoworkReceipt({ requireClean: process.env.CI === 'true' });
    console.log(`Cowork build receipt written; clean source: ${!receipt.source_dirty}`);
  } catch {
    console.error('Cowork build receipt failed; no publication claim was produced');
    process.exitCode = 1;
  }
}
