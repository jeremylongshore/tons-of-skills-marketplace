// The site serves its own fonts. These tests pin the three files to the hashes recorded in
// public/fonts/README.md and fail if any source file asks another host for a font.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { CSP_DIRECTIVES } from './security-policy.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const fontsDir = join(root, 'public', 'fonts');
const tokens = readFileSync(join(root, 'src', 'styles', 'tokens.css'), 'utf8');
const readme = readFileSync(join(fontsDir, 'README.md'), 'utf8');

// Plain substrings: any mention of a font host in page code is a failure, wherever it appears.
const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com', 'use.typekit.net', 'fonts.bunny.net'];
const namesFontHost = (text) => FONT_HOSTS.some((host) => text.includes(host));

function* sourceFiles(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) {
      // Published posts and generated data are content, not page code.
      if (path.endsWith(join('src', 'content')) || path.endsWith(join('src', 'data'))) continue;
      yield* sourceFiles(path);
    } else if (/\.(?:astro|css|ts|js|mjs)$/.test(entry.name)) {
      yield path;
    }
  }
}

test('every font file matches the hash recorded beside it', () => {
  const files = readdirSync(fontsDir).filter((name) => name.endsWith('.woff2')).sort();
  assert.deepEqual(files, [
    'ibm-plex-sans-latin-wght-italic.woff2',
    'ibm-plex-sans-latin-wght-normal.woff2',
    'jetbrains-mono-latin-wght-normal.woff2',
  ]);
  for (const name of files) {
    const hash = createHash('sha256').update(readFileSync(join(fontsDir, name))).digest('hex');
    assert.ok(readme.includes(`\`${name}\``) && readme.includes(hash), `${name}: ${hash} is not the recorded hash`);
  }
});

test('each family ships its licence text', () => {
  for (const name of ['OFL-IBM-Plex-Sans.txt', 'OFL-JetBrains-Mono.txt']) {
    assert.match(readFileSync(join(fontsDir, name), 'utf8'), /SIL Open Font License, Version 1\.1/);
  }
});

test('every @font-face source is a file this site serves', () => {
  const urls = [...tokens.matchAll(/url\('([^']+)'\)/g)].map((match) => match[1]);
  assert.equal(urls.length, 3);
  for (const url of urls) {
    assert.match(url, /^\/fonts\/[a-z0-9-]+\.woff2$/);
    assert.ok(existsSync(join(root, 'public', url)), `${url} is not in public/`);
  }
});

test('the type tokens resolve to the two families and nothing else', () => {
  assert.match(tokens, /--font-sans:\s+'IBM Plex Sans', 'IBM Plex Sans Fallback',/);
  assert.match(tokens, /--font-mono:\s+'JetBrains Mono', 'JetBrains Mono Fallback',/);
  assert.match(tokens, /--font-display: var\(--font-sans\);/);
  assert.match(tokens, /--font-body:\s+var\(--font-sans\);/);
});

test('no page code asks another host for a font, and the policy allows none', () => {
  const offenders = [...sourceFiles(join(root, 'src'))].filter((path) => namesFontHost(readFileSync(path, 'utf8')));
  assert.deepEqual(offenders, []);
  assert.deepEqual(CSP_DIRECTIVES['font-src'], ["'self'", 'data:']);
  assert.deepEqual(CSP_DIRECTIVES['style-src'], ["'self'", "'unsafe-inline'"]);
});

test('page code names no font family; it uses the tokens', () => {
  const offenders = [];
  for (const path of sourceFiles(join(root, 'src'))) {
    if (path.endsWith(join('styles', 'tokens.css'))) continue;
    for (const match of readFileSync(path, 'utf8').matchAll(/font-family:\s*([^;}\n]+)/g)) {
      if (!/^(?:var\(--font-(?:sans|body|display|mono)\)|inherit)\s*$/.test(match[1].trim())) {
        offenders.push(`${path.slice(root.length)}: ${match[1].trim()}`);
      }
    }
  }
  assert.deepEqual(offenders, []);
});
