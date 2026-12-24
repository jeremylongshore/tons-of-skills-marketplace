#!/usr/bin/env node
// First-load weight of the pages people land on, measured from the built site.
//
// For each page: the gzipped HTML, plus every same-site stylesheet and script the HTML
// references, plus preloaded fonts (already compressed, counted as they are). Data a page
// fetches after load (the search index) is listed separately with its own budget.
//
// The homepage has tighter rules of its own (HOMEPAGE below): a cap on its HTML, a cap on the
// JavaScript only it loads, and no images, video, audio or frames fetched before the visitor
// does anything, except the files on its media list.
//
// A budget moves only with a recorded measurement: change the number and the `measured`
// note beside it in the same commit.
//
// CI runs this through scripts/check-performance.mjs (the "Performance budget check" step of
// the required marketplace-validation job); `npm run validate:dist` runs it locally.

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

/**
 * The homepage, beyond its first-load budget above.
 *
 * - html: the page's own HTML, gzipped.
 * - ownScript: JavaScript that no other budgeted page loads (inline scripts plus same-site
 *   script files only the homepage references), gzipped. Shared site scripts are already in the
 *   first-load budget.
 * - media: everything the HTML makes the browser fetch on load that is an image, video, audio or
 *   frame. Each must be on this list, with its own cap in bytes as served (these formats are
 *   already compressed). A video with preload="none" and an image with loading="lazy" wait for
 *   the visitor, so they are not counted; a video's poster is fetched on load, so it is. Site
 *   icons (rel="icon") are browser chrome and are not counted.
 */
export const HOMEPAGE = Object.freeze({
  route: '/',
  html: { budget: 40 * KB, measured: '12.2 KB on 2026-12-22' },
  ownScript: { budget: 3 * KB, measured: '0.9 KB on 2026-12-22' },
  media: Object.freeze([
    {
      path: '/media/one-skill-any-agent-poster.jpg',
      budget: 80 * KB,
      measured: '70.8 KB on 2026-12-22',
      why: 'poster frame of the homepage film; a browser fetches a video poster on load',
    },
  ]),
});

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

const attr = (tag, name) =>
  new RegExp(`\\b${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+))`, 'i').exec(tag)?.slice(1).find((v) => v !== undefined);
const srcsetUrls = (value) =>
  (value ?? '')
    .split(',')
    .map((part) => part.trim().split(/\s+/)[0])
    .filter(Boolean);
const MEDIA_URL = /\.(?:avif|bmp|gif|ico|jpe?g|png|svg|webp|mp4|webm|ogv|mov|m4v|mp3|m4a|ogg|oga|wav|flac|aac)(?:[?#]|$)/i;

/**
 * Media the HTML makes a browser fetch before the visitor does anything: [url]. Fails closed:
 * an unrecognised way of loading media is counted, never ignored.
 */
export function eagerMedia(html) {
  const urls = new Set();
  const add = (url) => url && !url.startsWith('data:') && urls.add(url.split('#')[0]);
  for (const [tag] of html.matchAll(/<(?:img|iframe)\b[^>]*>/gi)) {
    if ((attr(tag, 'loading') ?? '').toLowerCase() === 'lazy') continue;
    add(attr(tag, 'src'));
    srcsetUrls(attr(tag, 'srcset')).forEach(add);
  }
  for (const [tag] of html.matchAll(/<source\b[^>]*>/gi)) srcsetUrls(attr(tag, 'srcset')).forEach(add);
  for (const [block, open] of html.matchAll(/(<(?:video|audio)\b[^>]*>)[\s\S]*?<\/(?:video|audio)\b[^>]*>/gi)) {
    add(attr(open, 'poster'));
    if ((attr(open, 'preload') ?? '').toLowerCase() === 'none') continue;
    add(attr(open, 'src'));
    for (const [source] of block.matchAll(/<source\b[^>]*>/gi)) add(attr(source, 'src'));
  }
  for (const [tag] of html.matchAll(/<link\b[^>]*>/gi)) {
    const rel = (attr(tag, 'rel') ?? '').toLowerCase().split(/\s+/);
    const as = (attr(tag, 'as') ?? '').toLowerCase();
    if ((rel.includes('preload') || rel.includes('prefetch')) && ['image', 'video', 'audio'].includes(as)) {
      add(attr(tag, 'href'));
      srcsetUrls(attr(tag, 'imagesrcset')).forEach(add);
    }
  }
  for (const [, url] of html.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/gi)) {
    if (MEDIA_URL.test(url)) add(url);
  }
  return [...urls];
}

/** Inline script bodies that run as JavaScript (not JSON data blocks). */
export function inlineScripts(html) {
  const bodies = [];
  for (const [, open, body] of html.matchAll(/(<script\b[^>]*>)([\s\S]*?)<\/script\b[^>]*>/gi)) {
    if (attr(open, 'src')) continue;
    const type = (attr(open, 'type') ?? '').toLowerCase();
    if (type && !['module', 'text/javascript', 'application/javascript'].includes(type)) continue;
    if (body.trim()) bodies.push(body);
  }
  return bodies;
}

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

/**
 * Check the homepage rules (HOMEPAGE) against a built site. `otherScripts` is the set of
 * same-site script paths other budgeted pages load. Returns { lines, problems }.
 */
export function checkHomepage(distDir, otherScripts, rules = HOMEPAGE, { report = false } = {}) {
  const lines = [];
  const problems = [];
  const { route } = rules;
  const htmlText = readFileSync(join(distDir, route, 'index.html'), 'utf8');
  const { html, parts } = weighPage(distDir, route);

  lines.push(`homepage: html ${kb(html)} of ${kb(rules.html.budget)}`);
  if (!report && html > rules.html.budget) problems.push(`${route}: HTML ${kb(html)} is over its ${kb(rules.html.budget)} budget`);

  const own = parts.filter((part) => part.kind === 'script' && !otherScripts.has(part.path));
  const inline = inlineScripts(htmlText);
  const ownBytes = own.reduce((sum, part) => sum + part.bytes, 0) + (inline.length ? gz(Buffer.from(inline.join('\n'))) : 0);
  const ownList = [...own.map((part) => part.path), ...(inline.length ? [`${inline.length} inline`] : [])].join(', ') || 'none';
  lines.push(`homepage: own JavaScript ${kb(ownBytes)} of ${kb(rules.ownScript.budget)} (${ownList})`);
  if (!report && ownBytes > rules.ownScript.budget) {
    problems.push(`${route}: JavaScript only the homepage loads is ${kb(ownBytes)}, over its ${kb(rules.ownScript.budget)} budget`);
  }

  const allowed = new Map(rules.media.map((entry) => [entry.path, entry]));
  const found = eagerMedia(htmlText);
  for (const url of found) {
    const entry = allowed.get(url.split('?')[0]);
    if (!entry) {
      problems.push(
        `${route}: fetches ${url} before the visitor does anything; make it wait (loading="lazy", preload="none") or add it to HOMEPAGE.media with a measured budget`,
      );
      continue;
    }
    const file = join(distDir, entry.path);
    if (!existsSync(file)) {
      problems.push(`${route}: ${entry.path} is on the media list but not in the built site`);
      continue;
    }
    const bytes = readFileSync(file).length;
    lines.push(`homepage: media ${entry.path} ${kb(bytes)} of ${kb(entry.budget)} (${entry.why})`);
    if (!report && bytes > entry.budget) problems.push(`${entry.path}: ${kb(bytes)} is over its ${kb(entry.budget)} budget`);
  }
  for (const entry of rules.media) {
    if (!found.some((url) => url.split('?')[0] === entry.path)) {
      problems.push(`${route}: ${entry.path} is on the media list but the page no longer fetches it on load; remove the entry`);
    }
  }
  lines.push(`homepage: ${found.length} media file(s) fetched on load, ${rules.media.length} allowed`);
  return { lines, problems };
}

/** Every budget in this file, against a built site. Returns { lines, problems }. */
export function checkBuiltSite(distDir, { report = false } = {}) {
  const lines = [];
  const problems = [];
  const otherScripts = new Set();
  for (const { route, budget } of PAGE_BUDGETS) {
    const { total, html, parts, missing } = weighPage(distDir, route);
    for (const path of missing) problems.push(`${route}: references ${path}, which is not in the built site`);
    if (route !== HOMEPAGE.route) parts.filter((p) => p.kind === 'script').forEach((p) => otherScripts.add(p.path));
    const byKind = (kind) => parts.filter((part) => part.kind === kind).reduce((sum, part) => sum + part.bytes, 0);
    lines.push(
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
    lines.push(`page-weight: ${file.padEnd(40)} ${kb(bytes).padStart(9)} of ${kb(budget)}  (fetched after load)`);
    if (!report && bytes > budget) problems.push(`${file}: ${kb(bytes)} is over its ${kb(budget)} budget`);
  }
  const home = checkHomepage(distDir, otherScripts, HOMEPAGE, { report });
  lines.push(...home.lines);
  problems.push(...home.problems);
  return { lines, problems };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const distDir = fileURLToPath(new URL('../dist/', import.meta.url));
  const report = process.argv.includes('--report');
  const { lines, problems } = checkBuiltSite(distDir, { report });
  for (const line of lines) console.log(line);
  if (problems.length > 0) {
    console.error(`page-weight: ${problems.length} problem(s):`);
    for (const problem of problems) console.error(`  ${problem}`);
    process.exit(1);
  }
  if (!report) console.log('page-weight: OK');
}
