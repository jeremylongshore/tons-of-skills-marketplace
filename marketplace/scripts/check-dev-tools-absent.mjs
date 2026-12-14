#!/usr/bin/env node
// The built site ships no development tooling and no React.
//
// Scootch (a design-review panel) and the React it needs are devDependencies loaded only by
// `astro dev`. This check reads every script the built site can serve and every script tag in
// its pages, and fails if any of that tooling is present.
//
// It reads scripts, not page text: a skill or blog post may legitimately mention React.

import { readdirSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

export const SCRIPT_MARKERS = Object.freeze([
  { name: 'Scootch', pattern: /scootch/i },
  { name: 'React DOM', pattern: /react-dom|__reactFiber\$|__reactContainer\$|_reactRootContainer/ },
  { name: 'React', pattern: /react\.(?:transitional\.)?element|__SECRET_INTERNALS_DO_NOT_USE|__CLIENT_INTERNALS_DO_NOT_USE/ },
  { name: 'Scootch notes route', pattern: /\/api\/notes\b/ },
]);

const SCRIPT_TAG = /<script\b([^>]*)>/gi;
const SRC_ATTR = /\bsrc\s*=\s*["']([^"']+)["']/i;

/** Problems in one served script file. */
export function scriptProblems(path, source) {
  return SCRIPT_MARKERS.filter(({ pattern }) => pattern.test(source)).map(
    ({ name }) => `${path}: contains ${name}`,
  );
}

/** Problems in one page: a script tag whose source names the tooling. */
export function pageProblems(path, html) {
  const problems = [];
  for (const match of html.matchAll(SCRIPT_TAG)) {
    const src = SRC_ATTR.exec(match[1])?.[1];
    if (src && /scootch|react/i.test(src)) problems.push(`${path}: loads ${src}`);
  }
  if (html.includes('scootch-dev-root')) problems.push(`${path}: contains the Scootch mount point`);
  return problems;
}

function* walk(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) yield* walk(path);
    else yield path;
  }
}

/** Every problem under a built site directory, with the number of files read. */
export function checkDist(distDir) {
  const problems = [];
  let scripts = 0;
  let pages = 0;
  for (const path of walk(distDir)) {
    const name = relative(distDir, path);
    if (/\.(?:m?js)$/.test(path)) {
      scripts += 1;
      problems.push(...scriptProblems(name, readFileSync(path, 'utf8')));
    } else if (path.endsWith('.html')) {
      pages += 1;
      problems.push(...pageProblems(name, readFileSync(path, 'utf8')));
    }
  }
  return { problems, scripts, pages };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const distDir = fileURLToPath(new URL('../dist/', import.meta.url));
  const { problems, scripts, pages } = checkDist(distDir);
  if (scripts === 0 || pages === 0) {
    console.error(`dev-tools: nothing to check (${scripts} scripts, ${pages} pages). Build the site first.`);
    process.exit(2);
  }
  if (problems.length > 0) {
    console.error(`dev-tools: ${problems.length} problem(s) in the built site:`);
    for (const problem of problems.slice(0, 40)) console.error(`  ${problem}`);
    process.exit(1);
  }
  console.log(`dev-tools: OK. No Scootch or React in ${scripts} scripts and ${pages} pages.`);
}
