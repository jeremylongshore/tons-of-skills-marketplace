#!/usr/bin/env node
// Writes dist/sitemap.xml from the pages Astro just built. Runs as the last
// build step. With --check it writes nothing and verifies an existing
// dist/sitemap.xml against the pages beside it.
//
// A page is listed when it was built and declares itself canonical. Redirect
// stubs, noindex pages and pages whose canonical home is another site are left
// out and counted. A page with no canonical, a canonical pointing elsewhere on
// this site, or an og:url that disagrees, fails the build.
import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

import { buildSitemap, classifyPages, sitemapLocations } from '../src/lib/sitemap-xml.mjs';

export const SITE_URL = 'https://tonsofskills.com';

// The site cannot shrink below this without someone noticing. Not a count of
// anything published: a floor that catches an empty or truncated build.
const MINIMUM_ROUTES = 2800;

export function collectPages(distDir) {
  const pages = [];
  const walk = (dir) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const path = join(dir, entry.name);
      if (entry.isDirectory()) walk(path);
      else if (entry.name === 'index.html') {
        const folder = relative(distDir, dir).split(sep).join('/');
        pages.push({ route: folder ? `/${folder}/` : '/', html: readFileSync(path, 'utf8') });
      }
    }
  };
  walk(distDir);
  return pages;
}

export function sitemapFor(distDir) {
  const { listed, excluded, defects } = classifyPages({ siteUrl: SITE_URL, pages: collectPages(distDir) });
  return { listed, excluded, defects, xml: buildSitemap({ siteUrl: SITE_URL, routes: listed }) };
}

function main() {
  const check = process.argv.includes('--check');
  const distDir = join(dirname(fileURLToPath(import.meta.url)), '..', 'dist');
  if (!existsSync(distDir)) {
    console.error('sitemap: dist/ not found; build the site first');
    process.exit(2);
  }
  const { listed, excluded, defects, xml } = sitemapFor(distDir);
  if (defects.length > 0) {
    console.error(`sitemap: ${defects.length} built page(s) cannot be classified:`);
    for (const defect of defects.slice(0, 40)) console.error(`  ${defect}`);
    process.exit(1);
  }
  if (listed.length < MINIMUM_ROUTES) {
    console.error(`sitemap: only ${listed.length} canonical pages were built (floor ${MINIMUM_ROUTES})`);
    process.exit(1);
  }
  const target = join(distDir, 'sitemap.xml');
  if (check) {
    if (!existsSync(target)) {
      console.error('sitemap: dist/sitemap.xml is missing');
      process.exit(1);
    }
    const published = new Set(sitemapLocations(readFileSync(target, 'utf8')));
    const expected = new Set(sitemapLocations(xml));
    const missing = [...expected].filter((location) => !published.has(location));
    const extra = [...published].filter((location) => !expected.has(location));
    if (missing.length > 0 || extra.length > 0) {
      console.error(`sitemap: dist/sitemap.xml does not match the built pages`);
      for (const location of missing.slice(0, 20)) console.error(`  built but not listed: ${location}`);
      for (const location of extra.slice(0, 20)) console.error(`  listed but not built: ${location}`);
      process.exit(1);
    }
  } else {
    writeFileSync(target, xml);
  }
  const reasons = new Map();
  for (const { reason } of excluded) {
    const key = reason.startsWith('canonical elsewhere') ? reason : reason;
    reasons.set(key, (reasons.get(key) ?? 0) + 1);
  }
  const summary = [...reasons.entries()].map(([reason, count]) => `${count} ${reason}`).join(', ');
  console.log(`sitemap: ${check ? 'OK' : 'wrote'} ${listed.length} URLs; left out ${excluded.length} (${summary || 'none'})`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) main();
