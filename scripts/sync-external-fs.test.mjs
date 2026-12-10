/**
 * Hostile-repository corpus for the external-sync filesystem paths.
 * Drives the real exported sync functions against fake upstream checkouts and
 * mirror trees that contain planted links, special files and traversal
 * manifests, and proves nothing outside the intended target is read or written.
 *
 *   node --test scripts/sync-external-fs.test.mjs
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';

import {
  assertNoReservedMirrorFiles,
  ensureCatalogEntry,
  findTargetOverlaps,
  mirrorFiles,
  enforceMirrorPackagePrivacy,
  mirrorTargetRel,
  needsProvenanceRefresh,
  pruneOrphans,
  readUpstreamFiles,
  readUpstreamLicense,
  validateSourceSpec,
} from './sync-external.mjs';
import { loadLock, saveLock } from './sync-lockfile.mjs';

const IS_WINDOWS = process.platform === 'win32';
const quiet = () => {};

function sandbox() {
  const base = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'sync-fs-')));
  const dirs = {
    base,
    checkout: path.join(base, 'checkout'),
    repo: path.join(base, 'repo'),
    outside: path.join(base, 'outside'),
  };
  for (const d of [dirs.checkout, dirs.repo, dirs.outside]) fs.mkdirSync(d);
  fs.writeFileSync(path.join(dirs.outside, 'runner-secret'), 'RUNNER_TOKEN=abc');
  dirs.cleanup = () => fs.rmSync(base, { recursive: true, force: true });
  return dirs;
}

function put(root, rel, content = 'x') {
  const p = path.join(root, ...rel.split('/'));
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, content);
  return p;
}

function linkDir(target, at) {
  fs.symlinkSync(target, at, IS_WINDOWS ? 'junction' : 'dir');
}

function linkFileOrSkip(t, target, at) {
  try {
    fs.symlinkSync(target, at, 'file');
    return true;
  } catch (error) {
    if (error.code === 'EPERM' || error.code === 'EACCES') {
      t.skip(`file symlinks need privilege here (${error.code})`);
      return false;
    }
    throw error;
  }
}

function outsideUntouched(s) {
  assert.deepEqual(fs.readdirSync(s.outside), ['runner-secret']);
  assert.equal(fs.readFileSync(path.join(s.outside, 'runner-secret'), 'utf8'), 'RUNNER_TOKEN=abc');
}

// ------------------------------------------------------------ target_path

test('target_path must be exactly plugins/<category>/<name>', () => {
  assert.equal(mirrorTargetRel('./plugins/community/x/'), 'plugins/community/x');
  for (const bad of [
    'plugins/mcp',
    'plugins/community/x/nested',
    '.github/workflows',
    'plugins',
    '../plugins/x',
    '/plugins/x',
    'plugins/../scripts',
    'scripts/x',
  ]) {
    assert.throws(() => mirrorTargetRel(bad), `accepted ${bad}`);
  }
});

// ------------------------------------------------------------ source spec

test('source spec: every field that reaches git or disk is validated before cloning', () => {
  const ok = {
    repo: 'owner/repo.name',
    branch: 'release/1.x',
    source_path: './skills/code/',
    license_path: 'LICENSE',
    target_path: 'plugins/community/x',
  };
  assert.deepEqual(validateSourceSpec(ok), {
    repo: 'owner/repo.name',
    branch: 'release/1.x',
    sourceRel: 'skills/code',
    licenseRel: 'LICENSE',
    targetRel: 'plugins/community/x',
  });
  assert.equal(validateSourceSpec({ ...ok, source_path: '.' }).sourceRel, '');
  assert.equal(validateSourceSpec({ ...ok, branch: undefined }, 'main').branch, 'main');
  const bad = [
    { repo: '../../tmp/x' },
    { repo: 'owner/repo/extra' },
    { repo: 'owner/..' },
    { branch: '--upload-pack=touch /tmp/pwned' },
    { branch: 'a..b' },
    { source_path: '.git' },
    { source_path: 'sub/.GIT/hooks' },
    { source_path: '--stdin' },
    { source_path: '../outside' },
    { license_path: '.git/config' },
    { license_path: 'docs/LICENSE' },
    { target_path: '.github/workflows' },
  ];
  for (const patch of bad) {
    assert.throws(
      () => validateSourceSpec({ ...ok, ...patch }),
      `accepted ${JSON.stringify(patch)}`,
    );
  }
});

test('a .git source path is refused by the reader too', () => {
  const s = sandbox();
  try {
    put(s.checkout, '.git/config', 'url = https://x-access-token:ghs_secret@github.com/o/r.git');
    assert.throws(() => readUpstreamFiles(s.checkout, '.git'), /\.git/);
    assert.throws(() => readUpstreamFiles(s.checkout, 'a/.Git'), /\.git/);
    assert.deepEqual(readUpstreamFiles(s.checkout, '.').files, []);
  } finally {
    s.cleanup();
  }
});

test('an upstream .source.json is refused so upstream cannot steer the prune', () => {
  for (const name of ['.source.json', '.SOURCE.json']) {
    assert.throws(
      () => assertNoReservedMirrorFiles([{ path: 'a.md' }, { path: name }]),
      /reserved/,
    );
  }
  assert.doesNotThrow(() => assertNoReservedMirrorFiles([{ path: 'docs/.source.json' }]));
});

test('overlapping mirror targets are detected across all sources', () => {
  const overlaps = findTargetOverlaps([
    { name: 'a', target_path: 'plugins/c/a' },
    { name: 'b', target_path: './plugins/c/a/' },
    { name: 'c', target_path: 'plugins/c/c' },
    { name: 'bad', target_path: '../x' },
  ]);
  assert.deepEqual([...overlaps].sort(), ['a', 'b']);
});

// ------------------------------------------------------------ upstream reads

test('upstream LICENSE that is a symlink to a runner file is refused, never read', (t) => {
  const s = sandbox();
  try {
    if (!linkFileOrSkip(t, path.join(s.outside, 'runner-secret'), path.join(s.checkout, 'LICENSE')))
      return;
    assert.throws(() => readUpstreamLicense(s.checkout, 'LICENSE'), /not a regular file/);
  } finally {
    s.cleanup();
  }
});

test('upstream license path must be a root LICENSE/COPYING file that exists', () => {
  const s = sandbox();
  try {
    assert.throws(() => readUpstreamLicense(s.checkout, 'LICENSE'), /unavailable/);
    fs.mkdirSync(path.join(s.checkout, 'LICENSE'));
    assert.throws(() => readUpstreamLicense(s.checkout, 'LICENSE'), /not a regular file/);
    assert.throws(() => readUpstreamLicense(s.checkout, 'docs/LICENSE'), /root LICENSE/);
    assert.throws(() => readUpstreamLicense(s.checkout, '../LICENSE'));
    assert.throws(() => readUpstreamLicense(s.checkout, 'README.md'), /root LICENSE/);
    put(s.checkout, 'COPYING', 'GPL text');
    const lic = readUpstreamLicense(s.checkout, 'COPYING');
    assert.equal(lic.path, 'COPYING');
    assert.equal(lic.content.toString(), 'GPL text');
  } finally {
    s.cleanup();
  }
});

test('upstream source_path whose parent is a link is refused, not walked', () => {
  const s = sandbox();
  try {
    put(s.outside, 'skills/x/SKILL.md', 'stolen');
    linkDir(s.outside, path.join(s.checkout, 'plugins'));
    assert.throws(() => readUpstreamFiles(s.checkout, 'plugins/skills'));
    assert.throws(() => readUpstreamFiles(s.checkout, 'plugins'));
  } finally {
    s.cleanup();
  }
});

test('upstream links inside the source tree are skipped and reported, never followed', () => {
  const s = sandbox();
  try {
    put(s.checkout, 'plugin/SKILL.md', 'real');
    put(s.checkout, 'plugin/.git/config', 'git');
    linkDir(s.outside, path.join(s.checkout, 'plugin', 'escape'));
    const { files, skipped } = readUpstreamFiles(s.checkout, './plugin/');
    assert.deepEqual(
      files.map((f) => f.path),
      ['SKILL.md'],
    );
    assert.deepEqual(
      skipped.map((x) => x.path),
      ['escape'],
    );
    assert.ok(!files.some((f) => f.content.toString().includes('RUNNER_TOKEN')));
    assert.deepEqual(
      readUpstreamFiles(s.checkout, '.').files.map((f) => f.path),
      ['plugin/SKILL.md'],
    );
  } finally {
    s.cleanup();
  }
});

// ------------------------------------------------------------ mirror writes

test('a mirrored root package.json is always written private, and only that file is touched', () => {
  const s = sandbox();
  try {
    const upstreamManifest = JSON.stringify(
      { name: 'upstream-pkg', version: '1.2.3', scripts: { start: 'node x.js' } },
      null,
      2,
    );
    const files = [
      { path: 'package.json', content: Buffer.from(upstreamManifest), mode: 0o100644 },
      { path: 'nested/package.json', content: Buffer.from('{"name":"inner"}'), mode: 0o100644 },
      { path: 'SKILL.md', content: Buffer.from('skill'), mode: 0o100644 },
    ];
    mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet });
    const written = JSON.parse(
      fs.readFileSync(path.join(s.repo, 'plugins/c/x/package.json'), 'utf8'),
    );
    assert.equal(written.private, true);
    assert.deepEqual(Object.keys(written), ['name', 'private', 'version', 'scripts']);
    assert.deepEqual(written.scripts, { start: 'node x.js' });
    // Nested manifests and other files are mirrored byte-for-byte.
    assert.equal(
      fs.readFileSync(path.join(s.repo, 'plugins/c/x/nested/package.json'), 'utf8'),
      '{"name":"inner"}',
    );
    // A re-run is a no-op: the enforced form is stable, not perpetually "modified".
    assert.deepEqual(
      mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet }),
      [],
    );
  } finally {
    s.cleanup();
  }
});

test('mirror package privacy keeps an already-private manifest byte-identical and refuses invalid JSON', () => {
  const already = Buffer.from('{\n  "name": "p",\n  "private": true\n}\n');
  assert.equal(enforceMirrorPackagePrivacy({ path: 'package.json', content: already }), already);
  assert.throws(
    () => enforceMirrorPackagePrivacy({ path: 'package.json', content: Buffer.from('{oops') }),
    /not valid JSON/,
  );
  assert.throws(
    () => enforceMirrorPackagePrivacy({ path: 'package.json', content: Buffer.from('[1]') }),
    /not a JSON object/,
  );
  const other = Buffer.from('{oops');
  assert.equal(enforceMirrorPackagePrivacy({ path: 'README.md', content: other }), other);
});

test('mirror writes land atomically with canonical modes, and a re-run is a no-op', () => {
  const s = sandbox();
  try {
    const files = [
      { path: 'SKILL.md', content: Buffer.from('skill'), mode: 0o100644 },
      { path: 'scripts/run.sh', content: Buffer.from('#!/bin/sh\n'), mode: 0o100755 },
    ];
    const first = mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet });
    assert.deepEqual(
      first.map((c) => c.action),
      ['new', 'new'],
    );
    assert.equal(fs.readFileSync(path.join(s.repo, 'plugins/c/x/SKILL.md'), 'utf8'), 'skill');
    if (!IS_WINDOWS) {
      assert.equal(
        fs.statSync(path.join(s.repo, 'plugins/c/x/scripts/run.sh')).mode & 0o777,
        0o755,
      );
      assert.equal(fs.statSync(path.join(s.repo, 'plugins/c/x/SKILL.md')).mode & 0o777, 0o644);
    }
    assert.deepEqual(
      mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet }),
      [],
    );
    files[0].content = Buffer.from('changed');
    assert.deepEqual(
      mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet }).map(
        (c) => c.action,
      ),
      ['modified'],
    );
  } finally {
    s.cleanup();
  }
});

test('dry run reports changes but writes nothing', () => {
  const s = sandbox();
  try {
    const files = [{ path: 'SKILL.md', content: Buffer.from('skill'), mode: 0o100644 }];
    const changes = mirrorFiles({
      root: s.repo,
      targetRel: 'plugins/c/x',
      files,
      dryRun: true,
      report: quiet,
    });
    assert.deepEqual(changes, [{ path: 'SKILL.md', action: 'new' }]);
    assert.equal(fs.existsSync(path.join(s.repo, 'plugins')), false);
  } finally {
    s.cleanup();
  }
});

test('a planted directory link in the mirror tree refuses the write', () => {
  const s = sandbox();
  try {
    fs.mkdirSync(path.join(s.repo, 'plugins', 'c', 'x'), { recursive: true });
    linkDir(s.outside, path.join(s.repo, 'plugins', 'c', 'x', 'skills'));
    const files = [{ path: 'skills/evil.sh', content: Buffer.from('pwned'), mode: 0o100755 }];
    assert.throws(() =>
      mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet }),
    );
    outsideUntouched(s);
  } finally {
    s.cleanup();
  }
});

test('a planted link on the target_path itself refuses the write', () => {
  const s = sandbox();
  try {
    fs.mkdirSync(path.join(s.repo, 'plugins'));
    linkDir(s.outside, path.join(s.repo, 'plugins', 'c'));
    const files = [{ path: 'SKILL.md', content: Buffer.from('x'), mode: 0o100644 }];
    assert.throws(() =>
      mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet }),
    );
    outsideUntouched(s);
  } finally {
    s.cleanup();
  }
});

test('a planted file link where a mirror file belongs is refused', (t) => {
  const s = sandbox();
  try {
    fs.mkdirSync(path.join(s.repo, 'plugins', 'c', 'x'), { recursive: true });
    if (
      !linkFileOrSkip(
        t,
        path.join(s.outside, 'runner-secret'),
        path.join(s.repo, 'plugins/c/x/SKILL.md'),
      )
    )
      return;
    const files = [{ path: 'SKILL.md', content: Buffer.from('overwrite'), mode: 0o100644 }];
    assert.throws(() =>
      mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet }),
    );
    outsideUntouched(s);
  } finally {
    s.cleanup();
  }
});

test('an upstream file name that fails path rules is refused before any write', () => {
  const s = sandbox();
  try {
    const files = [{ path: '../../escape.sh', content: Buffer.from('x'), mode: 0o100755 }];
    assert.throws(() =>
      mirrorFiles({ root: s.repo, targetRel: 'plugins/c/x', files, report: quiet }),
    );
    assert.equal(fs.existsSync(path.join(s.base, 'escape.sh')), false);
  } finally {
    s.cleanup();
  }
});

// ------------------------------------------------------------ orphan prune

test('excluding an already absent file still refreshes provenance without payload writes', () => {
  const s = sandbox();
  try {
    const targetRel = 'plugins/c/x';
    put(s.repo, `${targetRel}/keep.md`, 'keep');
    const prior = { license: 'MIT', files_synced: 2, files: ['gone.md', 'keep.md'] };
    const ownedFiles = ['keep.md'];
    const result = pruneOrphans({
      root: s.repo,
      targetRel,
      priorFiles: prior.files,
      ownedFiles,
      report: quiet,
    });
    assert.deepEqual(result, { changes: [], refused: [] });
    assert.equal(needsProvenanceRefresh(prior, { license: 'MIT' }, ownedFiles), true);
    const updated = { license: 'MIT', files_synced: 1, files: ownedFiles };
    assert.equal(needsProvenanceRefresh(updated, { license: 'MIT' }, ownedFiles), false);
    assert.equal(needsProvenanceRefresh(updated, { license: 'Apache-2.0' }, ownedFiles), true);
    assert.equal(needsProvenanceRefresh(updated, { license: 'MIT' }, ['replacement.md']), true);
  } finally {
    s.cleanup();
  }
});

test('prune removes only owned regular files and refuses traversal and links', (t) => {
  const s = sandbox();
  try {
    put(s.repo, 'plugins/c/x/old.md', 'old');
    put(s.repo, 'plugins/c/x/keep.md', 'keep');
    put(s.repo, 'scripts/important.py', 'do not delete');
    let fileLink = false;
    try {
      fs.symlinkSync(
        path.join(s.outside, 'runner-secret'),
        path.join(s.repo, 'plugins/c/x/link.md'),
        'file',
      );
      fileLink = true;
    } catch {
      t.diagnostic('file symlink unavailable; link case not exercised');
    }
    const { changes, refused } = pruneOrphans({
      root: s.repo,
      targetRel: 'plugins/c/x',
      priorFiles: ['old.md', 'keep.md', '../../../scripts/important.py', 'link.md', 42, 'gone.md'],
      ownedFiles: ['keep.md'],
      report: quiet,
    });
    assert.deepEqual(changes, [{ path: 'old.md', action: 'deleted' }]);
    const refusedPaths = refused.map((r) => r.path);
    assert.ok(refusedPaths.includes('../../../scripts/important.py'));
    if (fileLink) assert.ok(refusedPaths.includes('link.md'));
    assert.equal(
      fs.readFileSync(path.join(s.repo, 'scripts/important.py'), 'utf8'),
      'do not delete',
    );
    assert.equal(fs.existsSync(path.join(s.repo, 'plugins/c/x/keep.md')), true);
    outsideUntouched(s);
    assert.deepEqual(
      pruneOrphans({ root: s.repo, targetRel: 'plugins/c/x', priorFiles: null, ownedFiles: [] }),
      {
        changes: [],
        refused: [],
      },
    );
  } finally {
    s.cleanup();
  }
});

// ------------------------------------------------------------ catalog + lock

test('a symlinked catalog is refused, not written through', (t) => {
  const s = sandbox();
  try {
    const realCatalog = put(s.outside, 'catalog.json', JSON.stringify({ plugins: [] }));
    const catalogFile = path.join(s.repo, 'marketplace.extended.json');
    if (!linkFileOrSkip(t, realCatalog, catalogFile)) return;
    const source = { name: 'x', target_path: 'plugins/community/x', repo: 'o/x', license: 'MIT' };
    assert.throws(() => ensureCatalogEntry(source, { root: s.repo, catalogFile, dryRun: false }));
    assert.equal(fs.readFileSync(realCatalog, 'utf8'), JSON.stringify({ plugins: [] }));
  } finally {
    s.cleanup();
  }
});

test('a catalog outside the repository root is refused', () => {
  const s = sandbox();
  try {
    const catalogFile = put(s.outside, 'catalog.json', JSON.stringify({ plugins: [] }));
    const source = { name: 'x', target_path: 'plugins/community/x', repo: 'o/x' };
    assert.throws(
      () => ensureCatalogEntry(source, { root: s.repo, catalogFile, dryRun: false }),
      /outside/,
    );
  } finally {
    s.cleanup();
  }
});

test('a source registered with capitals finds its lower-case catalog entry instead of adding a second one', () => {
  const s = sandbox();
  try {
    const catalogFile = put(
      s.repo,
      'marketplace.extended.json',
      '{\n  "plugins": [\n    {\n      "name": "a"\n    }\n  ]\n}\n',
    );
    const source = {
      name: 'MixedCase',
      target_path: 'plugins/community/mixedcase',
      repo: 'o/mixedcase',
      license: 'MIT',
    };
    assert.equal(ensureCatalogEntry(source, { root: s.repo, catalogFile, dryRun: false }), true);
    assert.equal(ensureCatalogEntry(source, { root: s.repo, catalogFile, dryRun: false }), false);
    const data = JSON.parse(fs.readFileSync(catalogFile, 'utf8'));
    assert.deepEqual(
      data.plugins.map((p) => p.name),
      ['a', 'mixedcase'],
    );
  } finally {
    s.cleanup();
  }
});

test('catalog append is atomic and leaves no temp file', () => {
  const s = sandbox();
  try {
    const catalogFile = put(
      s.repo,
      'marketplace.extended.json',
      '{\n  "plugins": [\n    {\n      "name": "a"\n    }\n  ]\n}\n',
    );
    const source = { name: 'x', target_path: 'plugins/community/x', repo: 'o/x', license: 'MIT' };
    assert.equal(ensureCatalogEntry(source, { root: s.repo, catalogFile, dryRun: false }), true);
    const data = JSON.parse(fs.readFileSync(catalogFile, 'utf8'));
    assert.deepEqual(
      data.plugins.map((p) => p.name),
      ['a', 'x'],
    );
    assert.deepEqual(
      fs.readdirSync(s.repo).filter((n) => n.endsWith('.tmp')),
      [],
    );
    assert.equal(ensureCatalogEntry(source, { root: s.repo, catalogFile, dryRun: false }), false);
  } finally {
    s.cleanup();
  }
});

test('a symlinked sources.lock.json fails closed on load and save', (t) => {
  const s = sandbox();
  try {
    const real = put(s.outside, 'lock.json', '{"version":1,"sources":{}}');
    const lockPath = path.join(s.repo, 'sources.lock.json');
    if (!linkFileOrSkip(t, real, lockPath)) return;
    assert.throws(() => loadLock(lockPath));
    assert.throws(() =>
      saveLock(lockPath, { version: 1, sources: { a: { repo: 'o/a', files: {} } } }),
    );
    assert.equal(fs.readFileSync(real, 'utf8'), '{"version":1,"sources":{}}');
  } finally {
    s.cleanup();
  }
});
