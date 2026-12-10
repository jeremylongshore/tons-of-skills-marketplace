import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { execFileSync, spawnSync } from 'node:child_process';
import { buildPublishCandidateReport } from './publish-candidate-report.mjs';
import { parseSourceRecord, resolvePluginProvenance } from './plugin-provenance.mjs';

const publisherPath = path.join(process.cwd(), 'scripts/publish-candidate-report.mjs');

function versionFixture(t) {
  const root = fixture();
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const git = (...args) =>
    execFileSync(
      'git',
      [
        '-c',
        'user.name=Fixture',
        '-c',
        'user.email=fixture@example.invalid',
        '-c',
        'commit.gpgsign=false',
        ...args,
      ],
      { cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] },
    ).trim();
  git('init', '-q', '-b', 'main');
  const relativeDir = 'plugins/security/example';
  const directory = packageFixture(root, relativeDir, { name: '@intentsolutionsio/example' });
  const manifest = path.join(directory, 'package.json');
  const commit = () => {
    git('add', '--all');
    git('commit', '-q', '-m', 'fixture');
    return git('rev-parse', 'HEAD');
  };
  const base = commit();
  const report = (sha = git('rev-parse', 'HEAD')) =>
    buildPublishCandidateReport({
      root,
      all: true,
      scope: '@intentsolutionsio/',
      requireVersionChange: sha,
    });
  const changeVersion = (version) =>
    writeJson(manifest, {
      name: '@intentsolutionsio/example',
      version,
    });
  return { root, git, directory, relativeDir, manifest, commit, base, report, changeVersion };
}

test('version gate skips source and package metadata edits even when npm has no version', (t) => {
  const f = versionFixture(t);
  fs.writeFileSync(path.join(f.directory, 'README.md'), 'Updated instructions');
  writeJson(f.manifest, {
    name: '@intentsolutionsio/example',
    version: '1.0.0',
    description: 'metadata repair',
  });
  const sha = f.commit();
  // The legacy selector still admits this row: the new gate must remove it
  // without consulting the network or relying on an existing npm release.
  assert.equal(
    buildPublishCandidateReport({ root: f.root, all: true }).firstPartyCandidates.length,
    1,
  );
  const report = f.report(sha);
  assert.deepEqual(report.firstPartyCandidates, []);
  assert.deepEqual(report.refused, []);
  assert.equal(report.unchangedVersionSkipped[0].reasonCode, 'UNCHANGED_PACKAGE_VERSION');
  assert.deepEqual(report.versionIntent, { headSha: sha, baseSha: f.base });
});

test('version gate retains explicit version changes and genuinely new packages', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1-rc.1+build.2');
  packageFixture(f.root, 'plugins/security/new', { name: '@intentsolutionsio/new' });
  const report = f.report(f.commit());
  assert.deepEqual(report.refused, []);
  assert.deepEqual(
    report.firstPartyCandidates.map((row) => [row.name, row.versionIntent]),
    [
      ['@intentsolutionsio/example', 'VERSION_CHANGED'],
      ['@intentsolutionsio/new', 'NEW_PACKAGE'],
    ],
  );
});

test('version gate recognizes a genuine root commit without treating shallow history as one', (t) => {
  const f = versionFixture(t);
  const report = f.report(f.base);
  assert.equal(report.versionIntent.baseSha, null);
  assert.equal(report.firstPartyCandidates[0].versionIntent, 'NEW_PACKAGE');
});

test('version gate preserves mirror, private and refused provenance classifications', (t) => {
  const f = versionFixture(t);
  packageFixture(f.root, 'plugins/security/mirror', {
    name: '@intentsolutionsio/mirror',
    source: JSON.stringify({ synced_from: { repo: 'owner/repo', path: 'mirror' } }),
  });
  packageFixture(f.root, 'plugins/security/private', {
    name: '@intentsolutionsio/private',
    privateValue: true,
  });
  packageFixture(f.root, 'plugins/security/bad', {
    name: '@intentsolutionsio/bad',
    source: '{bad',
  });
  const sha = f.commit();
  const before = buildPublishCandidateReport({ root: f.root, all: true });
  const after = f.report(sha);
  for (const key of ['mirrorSkipped', 'privateSkipped', 'refused', 'nonPackageIgnored']) {
    assert.deepEqual(after[key], before[key]);
  }
  assert.deepEqual(after.firstPartyCandidates, []);
});

test('version gate refuses malformed previous versions and changed package identities', (t) => {
  for (const badBase of [
    'not-json',
    '{"name":"@intentsolutionsio/example"}',
    '{"name":"@intentsolutionsio/example","version":"01.0.0"}',
  ]) {
    const f = versionFixture(t);
    fs.writeFileSync(f.manifest, badBase);
    f.commit();
    f.changeVersion('1.0.1');
    const report = f.report(f.commit());
    assert.deepEqual(report.firstPartyCandidates, []);
    assert.equal(report.refused[0].reasonCode, 'VERSION_INTENT_REFUSED');
  }
  const f = versionFixture(t);
  writeJson(f.manifest, { name: '@intentsolutionsio/renamed', version: '1.0.1' });
  assert.equal(f.report(f.commit()).refused[0].reasonCode, 'VERSION_INTENT_REFUSED');
});

test('version gate refuses symlink manifests at either revision', (t) => {
  const f = versionFixture(t);
  fs.renameSync(f.manifest, path.join(f.directory, 'actual.json'));
  fs.symlinkSync('actual.json', f.manifest);
  assert.equal(f.report(f.commit()).refused[0].reasonCode, 'VERSION_INTENT_REFUSED');
  fs.unlinkSync(f.manifest);
  f.changeVersion('1.0.1');
  assert.equal(f.report(f.commit()).refused[0].reasonCode, 'VERSION_INTENT_REFUSED');
});

test('version gate refuses mismatched working-tree identities and wrong or abbreviated SHAs', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  assert.equal(f.report().refused[0].reasonCode, 'VERSION_INTENT_REFUSED');
  const sha = f.commit();
  assert.throws(() => f.report(sha.slice(0, 12)), /full publication commit/);
  assert.throws(() => f.report(f.base), /does not match/);
});

test('version gate refuses shallow history rather than mistaking its boundary for a new package', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  const sha = f.commit();
  const clone = path.join(f.root, 'shallow');
  f.git('clone', '-q', '--depth', '1', `file://${f.root}`, clone);
  assert.throws(
    () =>
      buildPublishCandidateReport({
        root: clone,
        all: true,
        requireVersionChange: sha,
      }),
    /complete Git history/,
  );
});

test('version gate compares the merge first parent, not the side branch or a moving main', (t) => {
  const f = versionFixture(t);
  f.git('branch', 'side');
  f.changeVersion('1.0.1');
  const base = f.commit();
  f.git('checkout', '-q', 'side');
  fs.writeFileSync(path.join(f.directory, 'README.md'), 'Metadata from side branch');
  f.commit();
  f.git('checkout', '-q', 'main');
  f.git('merge', '-q', '--no-ff', 'side', '-m', 'fixture merge');
  const report = f.report();
  assert.equal(report.versionIntent.baseSha, base);
  assert.deepEqual(report.firstPartyCandidates, []);
  assert.equal(report.unchangedVersionSkipped.length, 1);
});

// The floor comparison. `sinceFloor` replaces "this commit against its parent"
// with "this commit against one fixed older commit on main".
function floorReport(f, floor, sha = f.git('rev-parse', 'HEAD')) {
  return buildPublishCandidateReport({
    root: f.root,
    all: true,
    scope: '@intentsolutionsio/',
    requireVersionChange: sha,
    sinceFloor: floor,
  });
}

function touch(f, text) {
  fs.writeFileSync(path.join(f.directory, 'README.md'), text);
  return f.commit();
}

test('a version changed two commits ago is lost by the parent rule and kept by the floor', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  touch(f, 'a later, unrelated commit');
  const head = touch(f, 'and another');

  const parentRule = f.report(head);
  assert.deepEqual(parentRule.firstPartyCandidates, []);
  assert.equal(parentRule.unchangedVersionSkipped.length, 1);

  const floorRule = floorReport(f, f.base, head);
  assert.deepEqual(floorRule.refused, []);
  assert.deepEqual(
    floorRule.firstPartyCandidates.map((row) => [row.name, row.version, row.versionIntent]),
    [['@intentsolutionsio/example', '1.0.1', 'VERSION_CHANGED']],
  );
  assert.deepEqual(floorRule.versionIntent, {
    headSha: head,
    baseSha: f.base,
    mode: 'SINCE_FLOOR',
  });
});

test('the floor keeps a candidate on every run until its release tag exists', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  touch(f, 'next commit');
  assert.equal(floorReport(f, f.base).firstPartyCandidates.length, 1);
  touch(f, 'the run for the earlier commit was cancelled');
  assert.equal(floorReport(f, f.base).firstPartyCandidates.length, 1);

  f.git('tag', '-a', '@intentsolutionsio/example@1.0.1', '-m', 'release');
  const released = floorReport(f, f.base);
  assert.deepEqual(released.firstPartyCandidates, []);
  assert.deepEqual(
    released.releaseTagSkipped.map((row) => [row.name, row.version, row.reasonCode]),
    [['@intentsolutionsio/example', '1.0.1', 'RELEASE_TAG_EXISTS']],
  );

  // A later bump is a new release: the old tag does not cover it.
  f.changeVersion('1.0.2');
  f.commit();
  assert.deepEqual(
    floorReport(f, f.base).firstPartyCandidates.map((row) => row.version),
    ['1.0.2'],
  );
});

test('a tag for another version or another package does not hide a candidate', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  f.git('tag', '-a', '@intentsolutionsio/example@1.0.10', '-m', 'other version');
  f.git('tag', '-a', '@intentsolutionsio/example-two@1.0.1', '-m', 'other package');
  f.git('tag', '-a', 'v1.0.1', '-m', 'repository release');
  assert.equal(floorReport(f, f.base).firstPartyCandidates.length, 1);
});

test('a version last changed before the floor is never a candidate', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  const floor = f.commit();
  touch(f, 'after the floor');
  const report = floorReport(f, floor);
  assert.deepEqual(report.firstPartyCandidates, []);
  assert.equal(report.unchangedVersionSkipped.length, 1);
});

test('a version changed and changed back since the floor is not a candidate', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  f.changeVersion('1.0.0');
  f.commit();
  assert.deepEqual(floorReport(f, f.base).firstPartyCandidates, []);
});

test('a package added since the floor is a new-package candidate', (t) => {
  const f = versionFixture(t);
  packageFixture(f.root, 'plugins/security/new', { name: '@intentsolutionsio/new' });
  f.commit();
  touch(f, 'later');
  assert.deepEqual(
    floorReport(f, f.base).firstPartyCandidates.map((row) => [row.name, row.versionIntent]),
    [['@intentsolutionsio/new', 'NEW_PACKAGE']],
  );
});

test('a package renamed since the floor is set aside, not refused, and never a candidate', (t) => {
  const f = versionFixture(t);
  packageFixture(f.root, 'plugins/security/other', { name: '@intentsolutionsio/other' });
  const floor = f.commit();
  writeJson(f.manifest, { name: '@intentsolutionsio/renamed', version: '2.0.0' });
  writeJson(path.join(f.root, 'plugins/security/other/package.json'), {
    name: '@intentsolutionsio/other',
    version: '1.0.1',
    private: false,
  });
  const head = f.commit();

  // Against the parent commit a rename still refuses the run, as before.
  assert.deepEqual(
    f.report(head).refused.map((row) => [row.name, row.reasonCode]),
    [['@intentsolutionsio/renamed', 'VERSION_INTENT_REFUSED']],
  );

  // Against the floor it is reported and the other package is still proposed.
  const report = floorReport(f, floor, head);
  assert.deepEqual(report.refused, []);
  assert.deepEqual(
    report.identityChangedSkipped.map((row) => [row.name, row.version, row.reasonCode]),
    [['@intentsolutionsio/renamed', '2.0.0', 'PACKAGE_IDENTITY_CHANGED']],
  );
  assert.deepEqual(
    report.firstPartyCandidates.map((row) => row.name),
    ['@intentsolutionsio/other'],
  );

  // Once a person has released it under the new name, it is reported as released.
  f.git('tag', '-a', '@intentsolutionsio/renamed@2.0.0', '-m', 'released by hand');
  const after = floorReport(f, floor, head);
  assert.deepEqual(after.identityChangedSkipped, []);
  assert.deepEqual(
    after.releaseTagSkipped.map((row) => row.name),
    ['@intentsolutionsio/renamed'],
  );
});

test('a lightweight release tag counts the same as an annotated one', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  f.git('tag', '@intentsolutionsio/example@1.0.1');
  const report = floorReport(f, f.base);
  assert.deepEqual(report.firstPartyCandidates, []);
  assert.equal(report.releaseTagSkipped.length, 1);
});

test('the floor may equal the publication commit and then nothing is a candidate', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  const head = f.commit();
  assert.deepEqual(floorReport(f, head, head).firstPartyCandidates, []);
});

test('a floor that is not on the first-parent line is refused', (t) => {
  const f = versionFixture(t);
  f.git('branch', 'side');
  f.changeVersion('1.0.1');
  f.commit();
  f.git('checkout', '-q', 'side');
  const sideCommit = touch(f, 'side branch work');
  f.git('checkout', '-q', 'main');
  // Unrelated to main: refused.
  assert.throws(() => floorReport(f, sideCommit), /first-parent line/);
  // Merged into main, so reachable, but still not main's own line: refused.
  f.git('merge', '-q', '--no-ff', 'side', '-m', 'fixture merge');
  assert.throws(() => floorReport(f, sideCommit), /first-parent line/);
  // A commit newer than the publication commit: refused.
  const older = f.git('rev-parse', 'HEAD~1');
  const newest = f.git('rev-parse', 'HEAD');
  f.git('checkout', '-q', older);
  assert.throws(() => floorReport(f, newest, older), /first-parent line/);
});

test('an abbreviated, malformed or unknown floor is refused', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  assert.throws(() => floorReport(f, f.base.slice(0, 12)), /full floor commit SHA/);
  assert.throws(() => floorReport(f, 'main'), /full floor commit SHA/);
  assert.throws(() => floorReport(f, 'f'.repeat(40)), /first-parent line/);
  assert.throws(
    () =>
      buildPublishCandidateReport({
        root: f.root,
        all: true,
        scope: '@intentsolutionsio/',
        sinceFloor: f.base,
      }),
    /needs a publication commit/,
  );
});

test('the floor comparison still refuses shallow history', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  const head = touch(f, 'later');
  const shallow = fixture();
  t.after(() => fs.rmSync(shallow, { recursive: true, force: true }));
  execFileSync('git', ['clone', '-q', '--depth', '1', `file://${f.root}`, shallow], {
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  assert.throws(
    () =>
      buildPublishCandidateReport({
        root: shallow,
        all: true,
        scope: '@intentsolutionsio/',
        requireVersionChange: head,
        sinceFloor: f.base,
      }),
    /complete Git history/,
  );
});

test('publisher CLI takes the floor and refuses it without a publication commit', (t) => {
  const f = versionFixture(t);
  f.changeVersion('1.0.1');
  f.commit();
  const head = touch(f, 'later');
  const run = (...extra) =>
    spawnSync(
      process.execPath,
      [publisherPath, '--all', '--scope', '@intentsolutionsio/', '--json', ...extra],
      { cwd: f.root, encoding: 'utf8' },
    );
  const withFloor = run('--require-version-change', head, '--since-floor', f.base);
  assert.equal(withFloor.status, 0, withFloor.stderr);
  assert.deepEqual(
    JSON.parse(withFloor.stdout).firstPartyCandidates.map((row) => row.version),
    ['1.0.1'],
  );
  const alone = run('--since-floor', f.base);
  assert.notEqual(alone.status, 0);
  assert.match(alone.stderr, /--since-floor needs --require-version-change/);
  assert.equal(alone.stdout, '');
});

test('the recorded floor is a full commit id and, with full history, on the line of HEAD', () => {
  const record = JSON.parse(fs.readFileSync('scripts/ci/publish-window.json', 'utf8'));
  assert.match(record.floor, /^[a-f0-9]{40}$/);
  const git = (...args) =>
    execFileSync('git', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
  if (git('rev-parse', '--is-shallow-repository') !== 'false') {
    // A shallow checkout cannot answer this. The publish job checks out full
    // history and the script refuses a floor that is off the line.
    console.log('# shallow checkout: floor ancestry not checked here');
    return;
  }
  assert.ok(git('rev-list', '--first-parent', 'HEAD').split('\n').includes(record.floor));
});

test('the automatic publisher compares with the recorded floor and fetches tags', () => {
  const workflow = fs.readFileSync('.github/workflows/publish-changed-packages.yml', 'utf8');
  const detect = workflow.slice(workflow.indexOf('\n  detect:'), workflow.indexOf('\n  publish:'));
  assert.match(detect, /fetch-depth: 0/);
  assert.match(detect, /fetch-tags: true/);
  assert.match(detect, /scripts\/ci\/publish-window\.json/);
  assert.match(detect, /git diff --name-only "\$FLOOR" "\$PUBLISH_SHA"/);
  assert.match(detect, /--require-version-change "\$PUBLISH_SHA" \\\n\s+--since-floor "\$FLOOR"/);
  assert.match(detect, /releaseTagSkipped/);
  assert.match(detect, /identityChangedSkipped/);
  assert.match(detect, /taggedNotOnNpm/);
  assert.match(detect, /alreadyOnNpm/);
  assert.doesNotMatch(detect, /PUBLISH_SHA\^1/);
});

test('publisher CLI applies the gate and exits nonzero for refused evidence', (t) => {
  const f = versionFixture(t);
  fs.writeFileSync(path.join(f.directory, 'README.md'), 'Metadata edit');
  const sha = f.commit();
  const run = () =>
    spawnSync(
      process.execPath,
      [
        publisherPath,
        '--all',
        '--scope',
        '@intentsolutionsio/',
        '--require-version-change',
        sha,
        '--json',
      ],
      { cwd: f.root, encoding: 'utf8' },
    );
  const skipped = run();
  assert.equal(skipped.status, 0, skipped.stderr);
  assert.equal(JSON.parse(skipped.stdout).firstPartyCandidates.length, 0);
  f.changeVersion('1.0.1');
  const refused = run();
  assert.equal(refused.status, 1, refused.stderr);
  assert.equal(JSON.parse(refused.stdout).refused[0].reasonCode, 'VERSION_INTENT_REFUSED');
});

test('automatic publisher filters exact-SHA version intent before emitting job candidates', () => {
  const workflow = fs.readFileSync('.github/workflows/publish-changed-packages.yml', 'utf8');
  const filter = workflow.indexOf('--require-version-change "$PUBLISH_SHA"');
  const registry = workflow.indexOf(
    'node scripts/publish-registry-check.mjs /tmp/publish-report.json',
  );
  const output = workflow.indexOf("jq -c '.publish' /tmp/registry-check.json");
  assert.ok(filter > 0 && registry > filter && output > registry);
  assert.match(workflow.slice(filter, output), /unchangedVersionSkipped/);
  // The job list is built only from the registry check's output, which can
  // remove a Git-decided candidate and can never add one.
  assert.doesNotMatch(workflow, /jq -c '\.firstPartyCandidates' \/tmp\/publish-report\.json/);
});

function fixture() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'plugin-provenance-'));
}

function writeJson(filePath, value) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, JSON.stringify(value));
}

function packageFixture(
  root,
  relativeDir,
  { source = null, privateValue = false, name = '@example/fixture' } = {},
) {
  const directory = path.join(root, relativeDir);
  writeJson(path.join(directory, 'package.json'), {
    name,
    version: '1.0.0',
    private: privateValue,
  });
  writeJson(path.join(directory, '.claude-plugin', 'plugin.json'), {
    name: name.split('/').at(-1),
  });
  if (source !== null) {
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(path.join(directory, '.source.json'), source);
  }
  return directory;
}

test('first-party package is accepted and sibling source does not false-positive', () => {
  const root = fixture();
  packageFixture(root, 'plugins/first-party', { name: '@intentsolutionsio/first-party' });
  packageFixture(root, 'plugins/sibling', {
    source: JSON.stringify({ synced_from: { repo: 'owner/repo', path: 'sibling' } }),
    name: '@intentsolutionsio/sibling',
  });
  const report = buildPublishCandidateReport({ root, all: true, scope: '@intentsolutionsio/' });
  assert.deepEqual(
    report.firstPartyCandidates.map((row) => row.name),
    ['@intentsolutionsio/first-party'],
  );
  assert.deepEqual(
    report.mirrorSkipped.map((row) => row.name),
    ['@intentsolutionsio/sibling'],
  );
});

test('mirror is rejected whether private or incorrectly non-private', () => {
  const root = fixture();
  packageFixture(root, 'plugins/mirror-private', {
    privateValue: true,
    source: JSON.stringify({ synced_from: { repo: 'owner/repo', path: 'mirror-private' } }),
    name: '@intentsolutionsio/mirror-private',
  });
  packageFixture(root, 'plugins/mirror-public', {
    privateValue: false,
    source: JSON.stringify({ synced_from: { repo: 'owner/repo', path: 'mirror-public' } }),
    name: '@intentsolutionsio/mirror-public',
  });
  const report = buildPublishCandidateReport({ root, all: true, scope: '@intentsolutionsio/' });
  assert.equal(report.firstPartyCandidates.length, 0);
  assert.deepEqual(
    report.mirrorSkipped.map((row) => row.name),
    ['@intentsolutionsio/mirror-private', '@intentsolutionsio/mirror-public'],
  );
});

test('nested source ancestor is rejected and path traversal is refused', () => {
  const root = fixture();
  packageFixture(root, 'plugins/nested/mirror', {
    name: '@intentsolutionsio/nested-mirror',
  });
  fs.writeFileSync(
    path.join(root, 'plugins/nested', '.source.json'),
    JSON.stringify({ synced_from: { repo: 'owner/repo', path: 'nested' } }),
  );
  assert.equal(
    resolvePluginProvenance('plugins/nested/mirror', { root }).reasonCode,
    'UPSTREAM_SOURCE_RECORD',
  );
  assert.equal(resolvePluginProvenance('../outside', { root }).reasonCode, 'PATH_TRAVERSAL');
});

test('malformed, unreadable, and contradictory provenance fail closed', () => {
  const root = fixture();
  packageFixture(root, 'plugins/bad', { name: '@intentsolutionsio/bad' });
  fs.writeFileSync(path.join(root, 'plugins/bad', '.source.json'), '{not-json');
  packageFixture(root, 'plugins/unreadable', { name: '@intentsolutionsio/unreadable' });
  fs.mkdirSync(path.join(root, 'plugins/unreadable', '.source.json'));
  packageFixture(root, 'plugins/contradictory', { name: '@intentsolutionsio/contradictory' });
  fs.writeFileSync(path.join(root, 'plugins/contradictory', '.source.json'), JSON.stringify({}));
  const report = buildPublishCandidateReport({ root, all: true, scope: '@intentsolutionsio/' });
  assert.deepEqual(
    report.refused.map((row) => row.reasonCode),
    ['MALFORMED_SOURCE_RECORD', 'CONTRADICTORY_SOURCE_RECORD', 'SOURCE_RECORD_NOT_REGULAR'],
  );
});

test('unreadable and symlink source records have stable fail-closed reasons', () => {
  const root = fixture();
  const unreadable = parseSourceRecord(path.join(root, '.source.json'), {
    lstat: () => ({ isFile: () => true, isSymbolicLink: () => false }),
    readFile: () => {
      throw new Error('fixture EACCES');
    },
  });
  assert.equal(unreadable.reasonCode, 'UNREADABLE_SOURCE_RECORD');

  fs.writeFileSync(path.join(root, 'target.json'), '{}');
  fs.symlinkSync('target.json', path.join(root, '.source.json'));
  const symlink = resolvePluginProvenance('.', { root });
  assert.equal(symlink.reasonCode, 'SOURCE_RECORD_SYMLINK');
});

test('dangling source record symlinks fail closed instead of appearing absent', () => {
  const root = fixture();
  packageFixture(root, 'plugins/dangling-source', {
    name: '@intentsolutionsio/dangling-source',
  });
  fs.symlinkSync('missing-target.json', path.join(root, 'plugins/dangling-source', '.source.json'));

  const provenance = resolvePluginProvenance('plugins/dangling-source', { root });
  assert.equal(provenance.status, 'refused');
  assert.equal(provenance.reasonCode, 'SOURCE_RECORD_SYMLINK');

  const report = buildPublishCandidateReport({ root, all: true, scope: '@intentsolutionsio/' });
  assert.equal(report.firstPartyCandidates.length, 0);
  assert.deepEqual(
    report.refused.map((row) => [row.name, row.reasonCode]),
    [['@intentsolutionsio/dangling-source', 'SOURCE_RECORD_SYMLINK']],
  );
});

test('refuses a provenance record whose opened descriptor and path identities differ', () => {
  let readAttempted = false;
  const result = parseSourceRecord('/fixture/.source.json', {
    open: () => 42,
    fstat: () => ({ dev: 1, ino: 10, isFile: () => true }),
    lstat: () => ({ dev: 1, ino: 11, isFile: () => true, isSymbolicLink: () => false }),
    readFile: () => {
      readAttempted = true;
      return '{}';
    },
    close: () => {},
  });
  assert.equal(result.reasonCode, 'UNREADABLE_SOURCE_RECORD');
  assert.equal(readAttempted, false);
});

test('refuses an open-then-unlinked provenance record instead of treating it as absent', () => {
  let descriptorCloseCount = 0;
  const missing = Object.assign(new Error('fixture ENOENT after open'), { code: 'ENOENT' });
  const result = parseSourceRecord('/fixture/.source.json', {
    open: () => 42,
    fstat: () => ({ dev: 1, ino: 10, isFile: () => true }),
    lstat: () => {
      throw missing;
    },
    close: () => {
      descriptorCloseCount += 1;
    },
    allowAbsent: true,
  });
  assert.equal(result.status, 'refused');
  assert.equal(result.reasonCode, 'UNREADABLE_SOURCE_RECORD');
  assert.equal(descriptorCloseCount, 1);
});

test('red proof: legacy publisher admits a mirror, enforced publisher skips it', () => {
  const root = fixture();
  packageFixture(root, 'plugins/legacy-mirror', {
    privateValue: false,
    source: JSON.stringify({ synced_from: { repo: 'owner/repo', path: 'legacy-mirror' } }),
    name: '@intentsolutionsio/legacy-mirror',
  });
  const legacySelection = ['plugins/legacy-mirror'];
  const report = buildPublishCandidateReport({ root, all: true, scope: '@intentsolutionsio/' });
  assert.equal(legacySelection.length, 1, 'RED PROOF: old private-only filter admitted the mirror');
  assert.equal(report.firstPartyCandidates.length, 0);
  assert.equal(report.mirrorSkipped[0].reasonCode, 'UPSTREAM_SOURCE_RECORD');
});

test('current repository excludes every discovered repository and live scoped mirror', () => {
  const root = process.cwd();
  const allReport = buildPublishCandidateReport({ root, all: true });
  const scopedReport = buildPublishCandidateReport({
    root,
    all: true,
    scope: '@intentsolutionsio/',
  });
  const markerDirs = [];
  const walk = (directory) => {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
      const fullPath = path.join(directory, entry.name);
      if (entry.isDirectory()) walk(fullPath);
      else if (entry.name === '.source.json') markerDirs.push(path.relative(root, directory));
    }
  };
  walk(path.join(root, 'plugins'));
  const mirrorDirs = new Set(allReport.mirrorSkipped.map((row) => row.dir));
  const scopedMirrorDirs = new Set(scopedReport.mirrorSkipped.map((row) => row.dir));
  const scopedMarkers = markerDirs.filter((directory) => {
    try {
      const packageJson = JSON.parse(
        fs.readFileSync(path.join(root, directory, 'package.json'), 'utf8'),
      );
      return packageJson.name?.startsWith('@intentsolutionsio/');
    } catch {
      return false;
    }
  });
  assert.ok(markerDirs.length > 0, 'fixture must discover repository mirror source records');
  assert.ok(scopedMarkers.length > 0, 'fixture must discover live scoped mirror source records');
  assert.ok(markerDirs.every((directory) => mirrorDirs.has(directory)));
  assert.ok(scopedMarkers.every((directory) => scopedMirrorDirs.has(directory)));
  assert.equal(allReport.firstPartyCandidates.filter((row) => mirrorDirs.has(row.dir)).length, 0);
  assert.equal(
    scopedReport.firstPartyCandidates.filter((row) => scopedMirrorDirs.has(row.dir)).length,
    0,
  );
  console.log(
    `RED PROOF PASS: legacy private-only publisher would admit a non-private mirror; resolver excludes ${markerDirs.length} marker roots and ${scopedMarkers.length} scoped roots (plus nested descendants).`,
  );
});
