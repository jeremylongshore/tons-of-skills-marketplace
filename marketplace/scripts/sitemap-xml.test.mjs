import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

import { buildSitemap, classifyPages, escapeXml, readPageHead, sitemapLocations } from '../src/lib/sitemap-xml.mjs';
import { SITE_URL, collectPages, sitemapFor } from './build-sitemap.mjs';

const SITE = 'https://tonsofskills.com';
const page = (route, head) => ({ route, html: `<!doctype html><html><head>${head}</head><body></body></html>` });
const canonical = (url) => `<link rel="canonical" href="${url}">`;

test('escapeXml encodes all XML-significant characters', () => {
  assert.equal(escapeXml(`<tag a="x" b='y'>&`), '&lt;tag a=&quot;x&quot; b=&apos;y&apos;&gt;&amp;');
  assert.equal(escapeXml('tab\tline\nreturn\r'), 'tab\tline\nreturn\r');
  assert.throws(() => escapeXml('\u0001'), /forbidden code point U\+1/);
  assert.throws(() => escapeXml('￾'), /forbidden code point U\+fffe/);
  assert.throws(() => escapeXml('\uD800'), /forbidden code point U\+d800/);
});

test('buildSitemap cannot inject a route into XML markup', () => {
  const xml = buildSitemap({ siteUrl: SITE, routes: ['/', '/plugins/bad<loc>&"x/', '/skills/a b/'] });
  assert.doesNotMatch(xml, /<loc>[^<]*<loc>/);
  assert.match(xml, /plugins\/bad%3Cloc%3E%26%22x\//);
  assert.match(xml, /skills\/a%20b\//);
  assert.deepEqual(sitemapLocations(xml)[0], `${SITE}/`);
});

test('buildSitemap refuses a route without a trailing slash, and a duplicate', () => {
  assert.throws(() => buildSitemap({ siteUrl: SITE, routes: ['/explore'] }), /start and end with/);
  assert.throws(() => buildSitemap({ siteUrl: SITE, routes: ['explore/'] }), /start and end with/);
  assert.throws(() => buildSitemap({ siteUrl: SITE, routes: ['/a/', '/a/'] }), /listed twice/);
});

test('readPageHead reads canonical, og:url, noindex and refresh in any attribute order', () => {
  const head = readPageHead(
    `<head><link href='https://x.test/a/?b=1&amp;c=2' rel="canonical"><meta content="https://x.test/o/" property="og:url">` +
      `<meta name="robots" content="noindex, follow"><meta http-equiv="refresh" content="0;url=/x/"></head><body><link rel="canonical" href="https://ignored.test/">`,
  );
  assert.deepEqual(head, { canonical: 'https://x.test/a/?b=1&c=2', ogUrl: 'https://x.test/o/', noindex: true, redirect: true });
  assert.deepEqual(readPageHead('<head></head>'), { canonical: null, ogUrl: null, noindex: false, redirect: false });
  // An escaped entity stays escaped once: `&amp;lt;` is the text `&lt;`, not `<`.
  assert.equal(readPageHead('<head><link rel="canonical" href="https://x.test/a?q=&amp;lt;b&amp;amp;c"></head>').canonical, 'https://x.test/a?q=&lt;b&amp;c');
  assert.deepEqual(sitemapLocations('<loc>https://x.test/a?q=&amp;lt;</loc>'), ['https://x.test/a?q=&lt;']);
});

test('a page is listed only when it is built and declares itself canonical', () => {
  const result = classifyPages({
    siteUrl: SITE,
    pages: [
      page('/', canonical(`${SITE}/`) + `<meta property="og:url" content="${SITE}/">`),
      page('/explore/', canonical(`${SITE}/explore/`)),
      page('/blog/syndicated/', canonical('https://startaitools.com/posts/syndicated/')),
      page('/pro/', '<meta http-equiv="refresh" content="0;url=/">'),
      page('/hidden/', canonical(`${SITE}/hidden/`) + '<meta name="robots" content="noindex">'),
    ],
  });
  assert.deepEqual(result.listed, ['/', '/explore/']);
  assert.deepEqual(result.defects, []);
  assert.deepEqual(
    result.excluded.map(({ route, reason }) => `${route} ${reason}`),
    ['/blog/syndicated/ canonical elsewhere (startaitools.com)', '/pro/ redirect', '/hidden/ noindex'],
  );
});

test('a page that cannot be classified is a defect, not a silent omission', () => {
  const { listed, defects } = classifyPages({
    siteUrl: SITE,
    pages: [
      page('/research/a/', ''),
      page('/sponsor/', canonical(`${SITE}/sponsor`)),
      page('/tools/', canonical(`${SITE}/tools/`) + `<meta property="og:url" content="${SITE}/tools">`),
      page('/empty/', '<link rel="canonical" href="">'),
    ],
  });
  assert.deepEqual(listed, []);
  assert.equal(defects.length, 4);
  assert.match(defects[0], /^\/research\/a\/: no canonical link$/);
  assert.match(defects[1], /points at another URL on this site/);
  assert.match(defects[2], /og:url .* differs from canonical/);
  assert.match(defects[3], /no canonical link/);
});

test('the sitemap built from a dist directory has exactly the canonical pages in it', () => {
  const dist = mkdtempSync(join(tmpdir(), 'sitemap-dist-'));
  try {
    const write = (folder, head) => {
      mkdirSync(join(dist, folder), { recursive: true });
      writeFileSync(join(dist, folder, 'index.html'), `<html><head>${head}</head></html>`);
    };
    write('', canonical(`${SITE_URL}/`));
    write('playbooks/01-a', canonical(`${SITE_URL}/playbooks/01-a/`));
    write('learn/acme', canonical(`${SITE_URL}/learn/acme/`));
    write('spotlight', '<meta http-equiv="refresh" content="0;url=/community/">');
    writeFileSync(join(dist, '404.html'), '<html><head></head></html>');
    assert.deepEqual(collectPages(dist).map((entry) => entry.route).sort(), ['/', '/learn/acme/', '/playbooks/01-a/', '/spotlight/']);
    const { listed, xml, defects } = sitemapFor(dist);
    assert.deepEqual(defects, []);
    assert.deepEqual(listed, ['/', '/learn/acme/', '/playbooks/01-a/']);
    assert.deepEqual(sitemapLocations(xml), listed.map((route) => `${SITE_URL}${route}`));
  } finally {
    rmSync(dist, { recursive: true, force: true });
  }
});
