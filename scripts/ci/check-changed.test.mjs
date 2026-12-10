import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';
import yaml from 'js-yaml';
import { globToRegExp, invocations, mirrorRoot, plan, validatePolicy } from './check-changed.mjs';

const policy = JSON.parse(readFileSync('scripts/ci/change-impact.json', 'utf8'));
// Built from parts so the citation check does not read a sample path as a real citation.
const DOCS = ['000', 'docs'].join('-') + '/';
const byId = Object.fromEntries(policy.checks.map((check) => [check.id, check]));
const run = (paths, extra = {}) =>
  plan({
    policy,
    changes: paths.map((path) => (typeof path === 'string' ? { path, deleted: false } : path)),
    // Every file exists, and no plugin folder is an external mirror, unless a test says so.
    exists: (path) => !path.endsWith('/.source.json'),
    ...extra,
  });
const ids = (entries) => entries.map((entry) => entry.check.id);

test('globs: ** crosses directories, * does not, braces alternate', () => {
  const yes = [
    ['plugins/**/skills/**', 'plugins/saas-packs/x-pack/skills/a/SKILL.md'],
    ['**/*.md', 'README.md'],
    ['**/*.md', 'a/b/c.md'],
    ['*.{js,mjs,json}', 'package.json'],
    ['scripts/**/*.{mjs,cjs}', 'scripts/ci/commit-rules.cjs'],
    ['000-docs/727-*', DOCS + '727-AT-PLAN-x.md'],
  ];
  const no = [
    ['*.md', 'plugins/x/README.md'],
    ['*.{js,mjs,json}', 'scripts/a.mjs'],
    ['plugins/**/skills/**', 'skills/.curated/a/SKILL.md'],
    ['scripts/**/*.py', 'scripts/a.pyc'],
    ['CLAUDE.md', 'CLAUDExmd'],
  ];
  for (const [glob, path] of yes) assert.ok(globToRegExp(glob).test(path), `${glob} ~ ${path}`);
  for (const [glob, path] of no) assert.ok(!globToRegExp(glob).test(path), `${glob} !~ ${path}`);
});

test('the shipped policy is valid', () => {
  assert.deepEqual(validatePolicy(policy), []);
  assert.ok(validatePolicy({ schema_version: 1, checks: [{ id: 'x' }] }).length >= 4);
});

test('every CI job the policy names exists in a workflow', () => {
  const jobs = new Set();
  for (const file of readdirSync('.github/workflows')) {
    if (!/\.ya?ml$/.test(file)) continue;
    const data = yaml.load(readFileSync(`.github/workflows/${file}`, 'utf8'));
    Object.keys(data?.jobs ?? {}).forEach((job) => jobs.add(job));
  }
  for (const entry of [...policy.checks, ...policy.ci_only]) {
    assert.ok(jobs.has(entry.ci_job), `${entry.id ?? 'ci_only'} names missing job ${entry.ci_job}`);
  }
});

test('every script and package script a command names exists', () => {
  const scripts = JSON.parse(readFileSync('package.json', 'utf8')).scripts;
  for (const check of policy.checks) {
    for (const arg of check.command) {
      if (/^(scripts|freshie|marketplace)\/.+\.(mjs|cjs|py|js)$/.test(arg)) {
        assert.ok(existsSync(arg), `${check.id}: ${arg} does not exist`);
      }
    }
    if (check.command[0] === 'pnpm' && check.command[1] === 'run') {
      const name = check.command.find((arg, index) => index > 1 && !arg.startsWith('-'));
      assert.ok(scripts[name], `${check.id}: no package script ${name}`);
    }
  }
});

test('the pinned ruff version is the one CI installs', () => {
  const workflow = readFileSync('.github/workflows/validate-plugins.yml', 'utf8');
  const pins = [...new Set([...workflow.matchAll(/ruff==([0-9.]+)/g)].map((m) => m[1]))];
  assert.equal(pins.length, 1, 'CI should pin exactly one ruff version');
  for (const id of ['ruff-check', 'ruff-format']) {
    assert.equal(byId[id].pinned_tool.version, pins[0]);
    assert.ok(byId[id].pinned_tool.runner.includes(`ruff==${pins[0]}`));
  }
});

test('a supporting file inside a skill is checked through its SKILL.md', () => {
  const base = 'plugins/saas-packs/x-pack/skills/x-cost';
  const { selected, deferred } = run([`${base}/scripts/collect.sh`, `${base}/references/a.md`]);
  const validator = selected.find((entry) => entry.check.id === 'skill-validator');
  assert.deepEqual(validator.inputs, [`${base}/SKILL.md`]);
  assert.deepEqual(invocations(validator), [
    ['python3', 'scripts/validate-skills-schema.py', '--marketplace', `${base}/SKILL.md`],
  ]);
  // Markdown inside a skill is not treated as harmless prose.
  assert.ok(ids(selected).includes('markdownlint'));
  assert.ok(ids(selected).includes('unicode-hygiene'));
  assert.ok(ids(deferred).includes('curated-mirror'));
});

test('slow checks are deferred by default and selected on request', () => {
  const paths = ['plugins/saas-packs/x-pack/skills/x-cost/SKILL.md'];
  const quick = run(paths);
  assert.ok(quick.selected.every((entry) => entry.check.tier === 'fast'));
  assert.ok(quick.deferred.length >= 4);
  const full = run(paths, { includeSlow: true });
  assert.equal(full.deferred.length, 0);
  assert.ok(ids(full.selected).includes('epic-1-scorecard'));
});

test('a deletion still triggers repository checks but is never passed as a file', () => {
  const gone = { path: DOCS + '123-AA-BBBB-old.md', deleted: true };
  const { selected } = run([gone]);
  assert.ok(ids(selected).includes('docs-index'));
  assert.ok(!ids(selected).includes('markdownlint'), 'nothing left to lint');
});

test('root-only formatting globs do not swallow nested files', () => {
  const { selected } = run(['plugins/community/x/README.md', 'CLAUDE.md']);
  assert.deepEqual(selected.find((e) => e.check.id === 'prettier').inputs, ['CLAUDE.md']);
  assert.deepEqual(selected.find((e) => e.check.id === 'markdownlint').inputs.sort(), [
    'CLAUDE.md',
    'plugins/community/x/README.md',
  ]);
});

test('a changed script runs its own unit suite; a script without one runs none', () => {
  const present = new Set([
    'scripts/a.mjs',
    'scripts/a.test.mjs',
    'scripts/b.mjs',
    'scripts/ci/c.cjs',
    'scripts/ci/c.test.mjs',
  ]);
  const { selected } = plan({
    policy,
    changes: ['scripts/a.mjs', 'scripts/b.mjs', 'scripts/ci/c.cjs'].map((path) => ({
      path,
      deleted: false,
    })),
    exists: (path) => present.has(path),
  });
  const suites = selected.find((entry) => entry.check.id === 'node-unit-tests');
  assert.deepEqual(suites.inputs, ['scripts/a.test.mjs', 'scripts/ci/c.test.mjs']);
  assert.deepEqual(invocations(suites), [
    ['node', '--test', 'scripts/a.test.mjs', 'scripts/ci/c.test.mjs'],
  ]);
});

test('a workflow edit selects the three pins that go stale with it', () => {
  const pinned = ['.github/workflows/validate-plugins.yml', 'package.json'];
  const { selected, deferred } = run(['.github/workflows/validate-plugins.yml'], {
    listedPaths: () => pinned,
  });
  for (const id of ['workflow-lint', 'harness-hash', 'swallows-register', 'doc-facts']) {
    assert.ok(ids(selected).includes(id), id);
  }
  assert.ok(ids(deferred).includes('epic-1-scorecard'));
});

test('the hash check is triggered by the files the hash file itself lists', () => {
  const listedPaths = (file) => (file === '.harness-hash' ? ['package.json'] : []);
  assert.ok(ids(run(['package.json'], { listedPaths }).selected).includes('harness-hash'));
  assert.ok(!ids(run(['README.md'], { listedPaths }).selected).includes('harness-hash'));
});

test('a path nothing maps is reported, not silently passed', () => {
  const { selected, unmapped } = run(['some/new/place/thing.bin']);
  assert.deepEqual(selected, []);
  assert.deepEqual(unmapped, ['some/new/place/thing.bin']);
});

test('a mirror is a plugin folder that carries the source marker, found the way CI finds it', () => {
  const marker = 'plugins/community/upstream-thing/.source.json';
  const exists = (path) => path === marker;
  assert.equal(
    mirrorRoot('plugins/community/upstream-thing/skills/a/SKILL.md', exists),
    'plugins/community/upstream-thing',
  );
  assert.equal(mirrorRoot('plugins/community/ours/skills/a/SKILL.md', exists), null);
  assert.equal(mirrorRoot('scripts/a.sh', exists), null);
  assert.equal(mirrorRoot('plugins/community/README.md', exists), null);
});

test('mirrored files are left out of the checks CI does not grade them with, and are reported', () => {
  const marker = 'plugins/community/upstream-thing/.source.json';
  const exists = (path) => !path.endsWith('/.source.json') || path === marker;
  const mirroredSkill = 'plugins/community/upstream-thing/skills/a/SKILL.md';
  const ownSkill = 'plugins/community/ours/skills/b/SKILL.md';
  const mirroredScript = 'plugins/community/upstream-thing/scripts/run.sh';
  const result = run([mirroredSkill, ownSkill, mirroredScript], { exists });

  const validator = result.selected.find((entry) => entry.check.id === 'skill-validator');
  assert.deepEqual(validator.inputs, [ownSkill]);
  // Every input of the shellcheck entry was mirrored, so the check does not run at all.
  assert.ok(!ids(result.selected).includes('shellcheck'));
  assert.deepEqual(
    result.mirrored.map((entry) => [entry.check.id, entry.skipped]),
    [
      ['skill-validator', [mirroredSkill]],
      ['shellcheck', [mirroredScript]],
    ],
  );
  // A mirrored file is still covered by the checks that do apply to it.
  assert.ok(ids(result.selected).includes('unicode-hygiene'));
  assert.ok(ids(result.selected).includes('mirror-file-ownership'));
  assert.ok(ids(result.deferred).includes('compliance-ratchet'));
});

test('a check that skips mirrors must say where CI grades them instead', () => {
  const bad = JSON.parse(JSON.stringify(policy));
  bad.checks.find((check) => check.id === 'shellcheck').skip_mirrors = true;
  assert.ok(validatePolicy(bad).some((problem) => problem.includes('skip_mirrors')));
});

test('ruff honours the exclude list in ruff.toml, as the directory run in CI does', () => {
  // Without --force-exclude ruff lints an explicitly named file even when ruff.toml excludes it.
  for (const id of ['ruff-check', 'ruff-format']) {
    assert.ok(byId[id].command.includes('--force-exclude'), id);
    assert.ok(
      byId[id].command.indexOf('--force-exclude') < byId[id].command.indexOf('{files}'),
      `${id}: the flag must come before the files`,
    );
  }
});

test('adding a mirror selects the check that pins the list of mirror package manifests', () => {
  const result = run(['plugins/community/new-mirror/package.json']);
  assert.ok(ids(result.selected).includes('generated-artifacts'));
});
