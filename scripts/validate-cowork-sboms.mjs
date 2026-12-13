#!/usr/bin/env node
/** Check generated archive/bill bindings; this does not assert deployment or signatures. */
import { createHash } from 'node:crypto';
import { TextDecoder } from 'node:util';
import { readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { safeReadFile } from './safe-fs.mjs';
import { validateArchiveBom } from './cowork-archive-sbom.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const hash = (content) => createHash('sha256').update(content).digest('hex');
const fail = () => {
  throw new Error('INVALID_COWORK_SBOM_BINDING');
};
const slug = (s) => typeof s === 'string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s);
export function validateCoworkSboms({ root = ROOT } = {}) {
  const downloads = join(root, 'marketplace/public/downloads');
  const manifest = JSON.parse(
    safeReadFile(downloads, 'manifest.json', { maxBytes: 4 * 1024 * 1024 }).content,
  );
  if (
    !Array.isArray(manifest.plugins) ||
    !manifest.plugins.length ||
    !Array.isArray(manifest.bundles) ||
    !manifest.bundles.length ||
    !manifest.megaZip
  )
    fail();
  const pluginNames = new Set(),
    categories = new Map();
  for (const p of manifest.plugins) {
    if (!slug(p.name) || !slug(p.category) || pluginNames.has(p.name)) fail();
    pluginNames.add(p.name);
    if (!categories.has(p.category)) categories.set(p.category, []);
    categories.get(p.category).push(p.name);
  }
  const expected = new Map();
  const check = (entry, name, members) => {
    if (
      expected.has(name) ||
      entry.path !== `/downloads/${name}` ||
      entry.fileName !== name.split('/').at(-1) ||
      !entry.sbom ||
      entry.sbom.format !== 'CycloneDX' ||
      entry.sbom.specVersion !== '1.6' ||
      entry.sbom.path !== `${entry.path}.cdx.json`
    )
      fail();
    expected.set(name, true);
    const zip = safeReadFile(downloads, name, { maxBytes: 1024 * 1024 * 1024 }).content;
    const content = safeReadFile(downloads, `${name}.cdx.json`, {
      maxBytes: 64 * 1024 * 1024,
    }).content;
    if (
      hash(zip) !== entry.checksum ||
      zip.length !== entry.size ||
      hash(content) !== entry.sbom.checksum ||
      content.length !== entry.sbom.size
    )
      fail();
    const text = new TextDecoder('utf-8', { fatal: true }).decode(content);
    const bom = validateArchiveBom(JSON.parse(text), {
      name,
      version: manifest.version,
      checksum: entry.checksum,
    });
    if (bom.components.length !== entry.sbom.files) fail();
    const actual = new Set(bom.components.map((c) => c.name.split('/')[0]));
    if (actual.size !== members.length || members.some((p) => !actual.has(p))) fail();
  };
  for (const p of manifest.plugins) check(p, `plugins/${p.name}.zip`, [p.name]);
  for (const b of manifest.bundles) {
    if (
      !slug(b.category) ||
      !categories.has(b.category) ||
      b.pluginCount !== categories.get(b.category).length
    )
      fail();
    check(b, `bundles/${b.category}.zip`, categories.get(b.category));
  }
  if (
    manifest.bundles.length !== categories.size ||
    manifest.megaZip.pluginCount !== pluginNames.size
  )
    fail();
  check(manifest.megaZip, 'claude-code-plugins-all.zip', [...pluginNames]);
  for (const prefix of ['plugins', 'bundles', '']) {
    const actual = readdirSync(join(downloads, prefix))
      .filter((f) => f.endsWith('.cdx.json'))
      .sort();
    const wanted = [...expected.keys()]
      .filter((n) => (n.includes('/') ? n.split('/')[0] : '') === prefix)
      .map((n) => `${n.split('/').at(-1)}.cdx.json`)
      .sort();
    if (JSON.stringify(actual) !== JSON.stringify(wanted)) fail();
  }
  return { archives: expected.size, plugins: pluginNames.size, bundles: categories.size };
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    const result = validateCoworkSboms();
    console.log(
      `Cowork archive/bill bindings verified: ${result.archives} archives; not deployment or signature verification`,
    );
  } catch {
    console.error('Cowork archive/bill binding verification failed');
    process.exitCode = 1;
  }
}
