import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { brotliCompressSync, brotliDecompressSync, gunzipSync, gzipSync } from 'node:zlib';

import {
  DATA_BUDGETS,
  PAGE_BUDGETS,
  firstLoadAssets,
  weighPage,
  weighPrecompressed,
} from './check-page-weight.mjs';

test('first-load assets are same-site scripts, stylesheets and preloaded fonts', () => {
  const html = `
    <link rel="stylesheet" href="/_astro/a.css">
    <link rel="preload" href="/fonts/x.woff2" as="font" type="font/woff2" crossorigin>
    <link rel="icon" href="/favicon.svg">
    <link rel="canonical" href="https://example.test/">
    <script src="/scripts/nav.js?v=2"></script>
    <script defer src="https://analytics.example/script.js"></script>
    <script type="application/ld+json">{}</script>
    <script src="/scripts/nav.js"></script>`;
  assert.deepEqual(firstLoadAssets(html), [
    { path: '/_astro/a.css', kind: 'style' },
    { path: '/fonts/x.woff2', kind: 'font' },
    { path: '/scripts/nav.js', kind: 'script' },
  ]);
});

test('a page weighs its gzipped HTML plus its assets, and reports a missing asset', () => {
  const dir = mkdtempSync(join(tmpdir(), 'page-weight-'));
  try {
    mkdirSync(join(dir, 'p'));
    mkdirSync(join(dir, 'fonts'));
    writeFileSync(join(dir, 'p', 'index.html'), '<link rel="preload" href="/fonts/x.woff2" as="font"><script src="/gone.js"></script>');
    writeFileSync(join(dir, 'fonts', 'x.woff2'), Buffer.alloc(1000, 7));
    const { total, html, parts, missing } = weighPage(dir, '/p/');
    assert.deepEqual(parts, [{ path: '/fonts/x.woff2', kind: 'font', bytes: 1000 }]);
    assert.deepEqual(missing, ['/gone.js']);
    assert.equal(total, html + 1000);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('every budget records the measurement it was set from', () => {
  for (const entry of [...PAGE_BUDGETS, ...DATA_BUDGETS]) {
    assert.match(entry.measured, /^\d+(\.\d)? KB on \d{4}-\d{2}-\d{2}$/);
    assert.ok(entry.budget > Number.parseFloat(entry.measured) * 1024, `${entry.route ?? entry.file}: budget is below its measurement`);
  }
});

test('a pre-compressed file is weighed as it is and must decode to its source', () => {
  const dir = mkdtempSync(join(tmpdir(), 'page-weight-'));
  try {
    const source = Buffer.from(JSON.stringify({ items: ['a', 'b', 'c'] }));
    writeFileSync(join(dir, 'x.json'), source);
    const brotli = brotliCompressSync(source);
    writeFileSync(join(dir, 'x.json.br'), brotli);
    assert.deepEqual(
      weighPrecompressed(dir, { file: 'x.json.br', source: 'x.json', decode: brotliDecompressSync }),
      { bytes: brotli.length },
    );
    // A copy of an older catalog.
    writeFileSync(join(dir, 'x.json.gz'), gzipSync(Buffer.from('{"items":["a"]}')));
    assert.match(
      weighPrecompressed(dir, { file: 'x.json.gz', source: 'x.json', decode: gunzipSync }).problem,
      /does not decompress to x\.json/,
    );
    // Not compressed at all.
    writeFileSync(join(dir, 'x.json.gz'), source);
    assert.match(
      weighPrecompressed(dir, { file: 'x.json.gz', source: 'x.json', decode: gunzipSync }).problem,
      /cannot be decompressed/,
    );
    assert.match(
      weighPrecompressed(dir, { file: 'y.json.br', source: 'x.json', decode: brotliDecompressSync }).problem,
      /y\.json\.br: not in the built site/,
    );
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('the search index is budgeted in both compressed forms, against the same source', () => {
  assert.deepEqual(
    DATA_BUDGETS.map(({ file, source }) => [file, source]),
    [
      ['data/explore-index.json.br', 'data/explore-index.json'],
      ['data/explore-index.json.gz', 'data/explore-index.json'],
    ],
  );
  assert.equal(DATA_BUDGETS[0].budget, 250 * 1024);
});
