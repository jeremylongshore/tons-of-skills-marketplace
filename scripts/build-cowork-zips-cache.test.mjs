import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  mkdtempSync,
  mkdirSync,
  writeFileSync,
  readFileSync,
  readdirSync,
  existsSync,
  rmSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { archiveCacheKey, zipCacheStats, zipMultipleDirs } from './build-cowork-zips.mjs';

// The compressed-archive cache may only ever return the bytes a fresh compression
// would have produced. These tests pin that: same entries → same key and the
// cached copy is byte-identical; any change to a path, mode or byte → new key
// and a fresh archive; no cacheDir → no cache at all.

function fixture() {
  const root = mkdtempSync(join(tmpdir(), 'cowork-zip-cache-'));
  const plugin = join(root, 'plugins', 'demo');
  mkdirSync(join(plugin, 'skills'), { recursive: true });
  writeFileSync(join(plugin, 'README.md'), '# demo\n');
  writeFileSync(join(plugin, 'skills', 'SKILL.md'), 'body\n');
  return { root, plugin };
}

const opts = (root, cacheDir) => ({
  readRoot: root,
  name: 'plugins/demo.zip',
  version: '1.0.0',
  cacheDir,
});

test('a repeat with unchanged entries reuses the cached archive byte for byte', async () => {
  const { root, plugin } = fixture();
  const cacheDir = join(root, '.cache', 'cowork-zips');
  try {
    const out1 = join(root, 'out1', 'demo.zip');
    const out2 = join(root, 'out2', 'demo.zip');
    const before = { ...zipCacheStats };
    await zipMultipleDirs([{ sourceDir: plugin, archiveName: 'demo' }], out1, opts(root, cacheDir));
    assert.equal(zipCacheStats.misses, before.misses + 1);
    await zipMultipleDirs([{ sourceDir: plugin, archiveName: 'demo' }], out2, opts(root, cacheDir));
    assert.equal(zipCacheStats.hits, before.hits + 1);
    assert.deepEqual(readFileSync(out2), readFileSync(out1));
    assert.deepEqual(
      readFileSync(`${out2}.cdx.json`, 'utf8'),
      readFileSync(`${out1}.cdx.json`, 'utf8'),
    );
    assert.equal(readdirSync(cacheDir).length, 1);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('changing one byte produces a new archive, not the cached one', async () => {
  const { root, plugin } = fixture();
  const cacheDir = join(root, '.cache', 'cowork-zips');
  try {
    const out1 = join(root, 'out1', 'demo.zip');
    const out2 = join(root, 'out2', 'demo.zip');
    const fresh = join(root, 'fresh', 'demo.zip');
    await zipMultipleDirs([{ sourceDir: plugin, archiveName: 'demo' }], out1, opts(root, cacheDir));
    writeFileSync(join(plugin, 'skills', 'SKILL.md'), 'bodY\n');
    await zipMultipleDirs([{ sourceDir: plugin, archiveName: 'demo' }], out2, opts(root, cacheDir));
    await zipMultipleDirs([{ sourceDir: plugin, archiveName: 'demo' }], fresh, opts(root, null));
    assert.notDeepEqual(readFileSync(out2), readFileSync(out1));
    assert.deepEqual(readFileSync(out2), readFileSync(fresh));
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('without a cacheDir nothing is cached', async () => {
  const { root, plugin } = fixture();
  try {
    await zipMultipleDirs(
      [{ sourceDir: plugin, archiveName: 'demo' }],
      join(root, 'o', 'demo.zip'),
      opts(root, null),
    );
    assert.equal(existsSync(join(root, '.cache')), false);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('the cache key covers entry path, mode and content', () => {
  const base = [{ name: 'demo/a', mode: 0o100644, content: Buffer.from('x') }];
  const k = archiveCacheKey(base);
  assert.equal(archiveCacheKey([{ ...base[0] }]), k);
  assert.notEqual(archiveCacheKey([{ ...base[0], name: 'demo/b' }]), k);
  assert.notEqual(archiveCacheKey([{ ...base[0], mode: 0o100755 }]), k);
  assert.notEqual(archiveCacheKey([{ ...base[0], content: Buffer.from('y') }]), k);
});
