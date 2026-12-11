import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { checkDist, pageProblems, scriptProblems } from './check-dev-tools-absent.mjs';

test('a plain site script has no problems', () => {
  assert.deepEqual(scriptProblems('scripts/nav.js', 'document.querySelector(".nav").hidden = true;'), []);
});

test('a script that carries Scootch, React or the notes route is reported by name', () => {
  assert.deepEqual(scriptProblems('_astro/a.js', 'import Scootch from "scootch"'), ['_astro/a.js: contains Scootch']);
  assert.deepEqual(scriptProblems('_astro/b.js', 'Symbol.for("react.transitional.element")'), ['_astro/b.js: contains React']);
  assert.deepEqual(scriptProblems('_astro/c.js', 'node.__reactFiber$abc'), ['_astro/c.js: contains React DOM']);
  assert.deepEqual(scriptProblems('_astro/d.js', 'fetch("/api/notes?page=1")'), ['_astro/d.js: contains Scootch notes route']);
});

test('page text may mention React; a script tag that loads it may not', () => {
  assert.deepEqual(pageProblems('skills/x/index.html', '<p>Install react-dom and scootch.</p><script src="/scripts/nav.js"></script>'), []);
  assert.deepEqual(pageProblems('index.html', '<script type="module" src="/_astro/scootch.abc.js"></script>'), [
    'index.html: loads /_astro/scootch.abc.js',
  ]);
  assert.deepEqual(pageProblems('index.html', '<div id="scootch-dev-root"></div>'), [
    'index.html: contains the Scootch mount point',
  ]);
});

test('checkDist reads every script and page under the directory', () => {
  const dir = mkdtempSync(join(tmpdir(), 'dev-tools-'));
  try {
    mkdirSync(join(dir, '_astro'));
    mkdirSync(join(dir, 'a'));
    writeFileSync(join(dir, 'index.html'), '<script src="/_astro/ok.js"></script>');
    writeFileSync(join(dir, 'a', 'index.html'), '<p>react-dom</p>');
    writeFileSync(join(dir, '_astro', 'ok.js'), 'export const a = 1;');
    assert.deepEqual(checkDist(dir), { problems: [], scripts: 1, pages: 2 });
    writeFileSync(join(dir, '_astro', 'bad.js'), 'createRoot(el).render(h(Scootch))');
    assert.deepEqual(checkDist(dir).problems, ['_astro/bad.js: contains Scootch']);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
