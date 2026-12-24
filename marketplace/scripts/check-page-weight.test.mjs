import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { randomBytes } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { brotliCompressSync, brotliDecompressSync, gunzipSync, gzipSync } from 'node:zlib';

import {
  DATA_BUDGETS,
  HOMEPAGE,
  PAGE_BUDGETS,
  checkHomepage,
  eagerMedia,
  firstLoadAssets,
  inlineScripts,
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
  for (const entry of [...PAGE_BUDGETS, ...DATA_BUDGETS, HOMEPAGE.html, HOMEPAGE.ownScript, ...HOMEPAGE.media]) {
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

test('media fetched on load: posters, eager images, preloads and CSS images; not deferred media or icons', () => {
  const html = `
    <link rel="icon" href="/favicon.svg">
    <link rel="preload" href="/fonts/x.woff2" as="font">
    <link rel="preload" href="/hero.avif" as="image">
    <video controls preload="none" poster="/media/poster.jpg"><source src="/media/film.mp4" type="video/mp4"></video>
    <VIDEO autoplay src="/media/loop.webm"></VIDEO >
    <audio preload="metadata"><source src="/media/a.mp3"></audio>
    <img src="/eager.png" srcset="/eager-2x.png 2x">
    <img loading="lazy" src="/lazy.png">
    <img src="data:image/gif;base64,R0lGOD">
    <iframe src="/embed/"></iframe>
    <iframe loading="lazy" src="/later/"></iframe>
    <picture><source srcset="/pic.webp"><img loading="lazy" src="/pic.jpg"></picture>
    <div style="background-image: url('/bg.webp')"></div>`;
  assert.deepEqual(eagerMedia(html).sort(), [
    '/bg.webp',
    '/eager-2x.png',
    '/eager.png',
    '/embed/',
    '/hero.avif',
    '/media/a.mp3',
    '/media/loop.webm',
    '/media/poster.jpg',
    '/pic.webp',
  ]);
});

test('inline scripts that run are counted; JSON data blocks and script files are not', () => {
  const html = `
    <script type="application/ld+json">{"@type":"WebSite"}</script>
    <script type="module">run()</script>
    <script>go()</script>
    <script src="/a.js"></script>
    <script type="module"> </script>
    <SCRIPT>shout()</SCRIPT >
    <script>spaced()</script	>`;
  assert.deepEqual(inlineScripts(html), ['run()', 'go()', 'shout()', 'spaced()']);
});

test('the homepage fails on unlisted media, a stale list entry, an oversized file and heavy own JavaScript', () => {
  const dir = mkdtempSync(join(tmpdir(), 'page-weight-home-'));
  try {
    mkdirSync(join(dir, 'media'));
    mkdirSync(join(dir, 'js'));
    writeFileSync(join(dir, 'media', 'poster.jpg'), Buffer.alloc(2000, 1));
    writeFileSync(join(dir, 'js', 'shared.js'), 'shared()');
    // Random bytes do not compress, so this script file is over a 1 KB budget once gzipped.
    writeFileSync(join(dir, 'js', 'home.js'), randomBytes(3000));
    const rules = {
      route: '/',
      html: { budget: 40 * 1024 },
      ownScript: { budget: 1024 },
      media: [
        { path: '/media/poster.jpg', budget: 1000, why: 'test' },
        { path: '/media/gone.jpg', budget: 1000, why: 'test' },
      ],
    };
    writeFileSync(
      join(dir, 'index.html'),
      '<script src="/js/shared.js"></script><script src="/js/home.js"></script>' +
        '<video preload="none" poster="/media/poster.jpg"></video><img src="/media/new.png">',
    );
    const { problems } = checkHomepage(dir, new Set(['/js/shared.js']), rules);
    assert.equal(problems.length, 4, problems.join('\n'));
    assert.match(problems.join('\n'), /JavaScript only the homepage loads is .* over its 1\.0 KB budget/);
    assert.match(problems.join('\n'), /fetches \/media\/new\.png before the visitor does anything/);
    assert.match(problems.join('\n'), /\/media\/poster\.jpg: 2\.0 KB is over its 1\.0 KB budget/);
    assert.match(problems.join('\n'), /\/media\/gone\.jpg is on the media list but the page no longer fetches it/);

    // Shared scripts are not the homepage's own; within budget, nothing fails.
    writeFileSync(join(dir, 'index.html'), '<script src="/js/shared.js"></script><video preload="none" poster="/media/poster.jpg"></video>');
    const ok = checkHomepage(dir, new Set(['/js/shared.js']), { ...rules, media: [{ path: '/media/poster.jpg', budget: 4000, why: 'test' }] });
    assert.deepEqual(ok.problems, []);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test('the homepage limits are the ones the plan set, and CI runs every budget here', () => {
  assert.equal(HOMEPAGE.route, '/');
  assert.equal(HOMEPAGE.html.budget, 40 * 1024);
  assert.equal(HOMEPAGE.ownScript.budget, 3 * 1024);
  for (const entry of HOMEPAGE.media) assert.ok(entry.why, `${entry.path}: say why it may load before a click`);
  // scripts/check-performance.mjs is the "Performance budget check" step of the required
  // marketplace-validation job; it must keep calling this file's checks.
  const perf = readFileSync(new URL('../../scripts/check-performance.mjs', import.meta.url), 'utf8');
  assert.match(perf, /import \{ checkBuiltSite \} from '\.\.\/marketplace\/scripts\/check-page-weight\.mjs'/);
  assert.match(perf, /checkBuiltSite\(/);
});
