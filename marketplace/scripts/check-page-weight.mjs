#!/usr/bin/env node
// First-load weight of the pages people land on, measured from the built site.
//
// For each page: the gzipped HTML, plus every same-site stylesheet and script the HTML
// references, plus preloaded fonts (already compressed, counted as they are). Data a page
// fetches after load (the search index) is listed separately with its own budget.
//
// A budget moves only with a recorded measurement: change the number and the `measured`
// note beside it in the same commit.

import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brotliDecompressSync, gunzipSync, gzipSync } from 'node:zlib';

const KB = 1024;

/** Budgets in gzipped bytes. `measured` is the value on the date given. */
export const PAGE_BUDGETS = Object.freeze([
  { route: '/', budget: 150 * KB, measured: '101.3 KB on 2026-12-11' },
  { route: '/explore/', budget: 150 * KB, measured: '110.8 KB on 2026-12-11' },
  { route: '/skills/', budget: 150 * KB, measured: '109.4 KB on 2026-12-11' },
  { route: '/plugins/', budget: 150 * KB, measured: '122.0 KB on 2026-12-11' },
  { route: '/plugins/git-commit-smart/', budget: 150 * KB, measured: '108.0 KB on 2026-12-11' },
  { route: '/skills/cursor-advanced-composer/', budget: 150 * KB, measured: '107.1 KB on 2026-12-11' },
  { route: '/docs/getting-started/installation/', budget: 150 * KB, measured: '104.0 KB on 2026-12-11' },
]);

// The search index is fetched on first interaction with search, not on page load. The build
// writes two compressed copies beside it, and the budgets are on those files as they are: they
// are the bytes a visitor downloads when the web server is set to send pre-compressed files.
// The design target is 250 KB over brotli, which every current browser accepts; gzip is the
// fallback for anything that does not.
export const DATA_BUDGETS = Object.freeze([
  {
    file: 'data/explore-index.json.br',
    source: 'data/explore-index.json',
    decode: brotliDecompressSync,
    budget: 250 * KB,
    measured: '217.7 KB on 2026-12-12',
  },
  {
    file: 'data/explore-index.json.gz',
    source: 'data/explore-index.json',
    decode: gunzipSync,
    budget: 330 * KB,
    measured: '301.2 KB on 2026-12-12',
  },
]);

/**
 * Weigh one pre-compressed file and confirm it decodes to its source, byte for byte. A copy
 * that did not match would give some visitors an older catalog than others.
 */
export function weighPrecompressed(distDir, { file, source, decode }) {
  const path = join(distDir, file);
  const sourcePath = join(distDir, source);
  if (!existsSync(path)) return { problem: `${file}: not in the built site` };
  if (!existsSync(sourcePath)) return { problem: `${source}: not in the built site` };
  const compressed = readFileSync(path);
  let decoded;
  try {
    decoded = decode(compressed);
  } catch (error) {
    return { problem: `${file}: cannot be decompressed (${error.message})` };
  }
  if (!decoded.equals(readFileSync(sourcePath))) {
    return { problem: `${file}: does not decompress to ${source}` };
  }
  return { bytes: compressed.length };
}

const ASSET = /<(?:script|link)\b[^>]*>/gi;

/** Same-site assets a page loads up front: [{ path, kind }]. */
export function firstLoadAssets(html) {
  const assets = new Map();
  for (const [tag] of html.matchAll(ASSET)) {
    const isScript = /^<script/i.test(tag);
    const url = (isScript ? /\bsrc\s*=\s*["']([^"']+)["']/i : /\bhref\s*=\s*["']([^"']+)["']/i).exec(tag)?.[1];
    if (!url || !url.startsWith('/') || url.startsWith('//')) continue;
    const rel = /\brel\s*=\s*["']([^"']+)["']/i.exec(tag)?.[1]?.toLowerCase() ?? '';
    let kind = null;
    if (isScript) kind = 'script';
    else if (rel.split(/\s+/).includes('stylesheet')) kind = 'style';
    else if (rel === 'preload' && /\bas\s*=\s*["']font["']/i.test(tag)) kind = 'font';
    else if (rel === 'modulepreload') kind = 'script';
    if (kind) assets.set(url.split(/[?#]/)[0], kind);
  }
  return [...assets].map(([path, kind]) => ({ path, kind }));
}

const gz = (buffer) => gzipSync(buffer, { level: 9 }).length;

/** Weigh one page. Returns { total, html, parts: [{ path, kind, bytes }], missing: [path] }. */
export function weighPage(distDir, route) {
  const htmlPath = join(distDir, route, route.endsWith('/') ? 'index.html' : '');
  const htmlBuffer = readFileSync(htmlPath);
  const parts = [];
  const missing = [];
  for (const { path, kind } of firstLoadAssets(htmlBuffer.toString('utf8'))) {
    const file = join(distDir, path);
    if (!existsSync(file)) {
      missing.push(path);
      continue;
    }
    const buffer = readFileSync(file);
    parts.push({ path, kind, bytes: kind === 'font' ? buffer.length : gz(buffer) });
  }
  const html = gz(htmlBuffer);
  return { total: html + parts.reduce((sum, part) => sum + part.bytes, 0), html, parts, missing };
}

const kb = (bytes) => `${(bytes / KB).toFixed(1)} KB`;

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const distDir = fileURLToPath(new URL('../dist/', import.meta.url));
  const report = process.argv.includes('--report');
  const problems = [];
  for (const { route, budget } of PAGE_BUDGETS) {
    const { total, html, parts, missing } = weighPage(distDir, route);
    for (const path of missing) problems.push(`${route}: references ${path}, which is not in the built site`);
    const byKind = (kind) => parts.filter((part) => part.kind === kind).reduce((sum, part) => sum + part.bytes, 0);
    console.log(
      `page-weight: ${route.padEnd(40)} ${kb(total).padStart(9)} of ${kb(budget)}  (html ${kb(html)}, css ${kb(byKind('style'))}, js ${kb(byKind('script'))}, fonts ${kb(byKind('font'))})`,
    );
    if (!report && total > budget) problems.push(`${route}: ${kb(total)} is over its ${kb(budget)} budget`);
  }
  for (const entry of DATA_BUDGETS) {
    const { file, budget } = entry;
    const { bytes, problem } = weighPrecompressed(distDir, entry);
    if (problem) {
      problems.push(problem);
      continue;
    }
    console.log(`page-weight: ${file.padEnd(40)} ${kb(bytes).padStart(9)} of ${kb(budget)}  (fetched after load)`);
    if (!report && bytes > budget) problems.push(`${file}: ${kb(bytes)} is over its ${kb(budget)} budget`);
  }
  if (problems.length > 0) {
    console.error(`page-weight: ${problems.length} problem(s):`);
    for (const problem of problems) console.error(`  ${problem}`);
    process.exit(1);
  }
  if (!report) console.log('page-weight: OK');
}
