import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { test } from 'node:test';
import yaml from 'js-yaml';
import { inspectCorrectnessSwallows } from './ci-correctness-swallows.mjs';
import { RefreshRefusal, refreshRegistry } from './refresh-ci-correctness-swallows.mjs';

const MAIN = '.github/workflows/validate-plugins.yml';
const SECRET = '.github/workflows/secret-scan.yml';
const CONFORM = '.github/workflows/skill-conform.yml';
const POLICY = 'scripts/ci/fastlane.py';
const REGISTRY = 'scripts/ci-correctness-swallows.json';
const hash = (text) => createHash('sha256').update(text).digest('hex');
const typed = (value) => {
  if (Array.isArray(value)) return `[${value.map(typed).join(',')}]`;
  if (value !== null && typeof value === 'object') {
    return `{${Object.keys(value)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${typed(value[key])}`)
      .join(',')}}`;
  }
  return JSON.stringify(value);
};

const workflow = ({ extraStep = '', pytest = 'pytest -n 2', guard = '  grep x || true' } = {}) =>
  [
    'jobs:',
    '  test:',
    '    steps:',
    '      - uses: actions/checkout@v4',
    extraStep,
    '      - name: Run tests',
    '        run: |',
    `        ${guard}`,
    `          ${pytest}`,
    '  ci-required:',
    '    needs: [test]',
    '    steps:',
    '      - name: Gate',
    '        run: python3 scripts/ci/fastlane.py gate',
    '',
  ]
    .filter((line) => line !== '')
    .join('\n');
const small = 'jobs:\n  only:\n    steps:\n      - uses: actions/checkout@v4\n';

function fixture() {
  const files = {
    [MAIN]: workflow(),
    [SECRET]: small,
    [CONFORM]: small,
    [POLICY]: '# policy\n',
    'CLAUDE.md': 'intro\n## CI gate architecture\n',
  };
  const read = (path) => files[path];
  const data = yaml.load(files[MAIN]);
  const job = data.jobs.test;
  const step = job.steps[1];
  const registry = {
    schema_version: 1,
    repository_complete: false,
    workflows: [MAIN, SECRET, CONFORM].map((path) => ({ path, sha256: hash(files[path]) })),
    aggregate_policy: {
      path: POLICY,
      sha256: hash(files[POLICY]),
      authority: [{ path: 'CLAUDE.md', line: 2, text: '## CI gate architecture' }],
    },
    expected: {
      sites: 1,
      site_containers: 1,
      workflows: 3,
      jobs: 4,
      containers: 5,
      run_containers: 2,
      opaque_actions: 3,
      conditional_envelopes: 0,
    },
    sites: [
      {
        id: 'grep-guard',
        workflow: MAIN,
        job: 'test',
        step: 1,
        step_name: 'Run tests',
        job_sha256: hash(typed(job)),
        step_sha256: hash(typed(step)),
        run_sha256: hash(step.run),
        anchor: { line: 1, text: step.run.split('\n')[0] },
        classification: 'unresolved',
        rationale: 'fixture',
        owner: null,
        promotion: null,
        authority: [{ path: MAIN, line: 5, text: '      - name: Run tests' }],
        deadline_marker: null,
      },
    ],
  };
  return { files, read, registry };
}

// The real reader is the acceptance test: a refreshed register must be one it accepts.
const accepts = (registry, files) =>
  inspectCorrectnessSwallows({
    reader: { text: (path) => (path === REGISTRY ? JSON.stringify(registry) : files[path]) },
    requiredNeeds: { needs: ['test'] },
  });

test('the fixture is valid and a current register needs no change', () => {
  const { files, read, registry } = fixture();
  assert.equal(accepts(registry, files).valid, true);
  assert.deepEqual(refreshRegistry({ registry, read }).changes, []);
});

test('an inserted step re-binds position and the real reader accepts the result', () => {
  const { files, read, registry } = fixture();
  files[MAIN] = workflow({ extraStep: '      - name: New\n        run: echo new' });
  files['CLAUDE.md'] = 'intro\nmore\n## CI gate architecture\n';
  assert.equal(accepts(registry, files).valid, false);
  const { registry: next, changes } = refreshRegistry({ registry, read });
  assert.equal(next.sites[0].step, 2);
  assert.equal(next.sites[0].authority[0].line, 7);
  assert.equal(next.aggregate_policy.authority[0].line, 3);
  assert.equal(next.expected.containers, 6);
  assert.equal(next.expected.run_containers, 3);
  // Content bindings are untouched: only position moved.
  assert.equal(next.sites[0].step_sha256, registry.sites[0].step_sha256);
  assert.equal(next.sites[0].run_sha256, registry.sites[0].run_sha256);
  assert.ok(changes.length >= 6);
  assert.equal(accepts(next, files).valid, true);
  // The input is not mutated.
  assert.equal(registry.sites[0].step, 1);
});

test('a changed reviewed step is refused until it is named', () => {
  const { files, read, registry } = fixture();
  files[MAIN] = workflow({ pytest: 'pytest -n 4' });
  assert.throws(() => refreshRegistry({ registry, read }), /reviewed step "Run tests" changed/);
  const { registry: next } = refreshRegistry({ registry, read, acceptSites: ['grep-guard'] });
  assert.notEqual(next.sites[0].run_sha256, registry.sites[0].run_sha256);
  assert.equal(accepts(next, files).valid, true);
});

test('accepting a site whose reviewed line was removed or duplicated is refused', () => {
  const removed = fixture();
  removed.files[MAIN] = workflow({ guard: '  grep x' });
  assert.throws(
    () => refreshRegistry({ ...removed, acceptSites: ['grep-guard'] }),
    /gone or repeated \(0 matches\)/,
  );
  const repeated = fixture();
  repeated.files[MAIN] = workflow({ pytest: 'pytest -n 4\n          grep x || true' });
  assert.throws(
    () => refreshRegistry({ ...repeated, acceptSites: ['grep-guard'] }),
    /gone or repeated \(2 matches\)/,
  );
});

test('a changed aggregate policy is always refused', () => {
  const { files, read, registry } = fixture();
  files[POLICY] = '# policy v2\n';
  assert.throws(() => refreshRegistry({ registry, read }), RefreshRefusal);
});

test('a missing or ambiguous authority line is refused', () => {
  const gone = fixture();
  gone.files['CLAUDE.md'] = 'intro\n## Renamed heading\n';
  assert.throws(() => refreshRegistry(gone), /matches 0 times/);
  const twice = fixture();
  twice.files['CLAUDE.md'] = '## CI gate architecture\nx\nintro\n## CI gate architecture\n';
  assert.throws(() => refreshRegistry(twice), /matches 2 times/);
});

test('an unused --accept-site is refused so a stale flag cannot hide in a command', () => {
  const { read, registry } = fixture();
  assert.throws(
    () => refreshRegistry({ registry, read, acceptSites: ['grep-guard'] }),
    /did not change or does not exist/,
  );
});

test('a renamed or duplicated reviewed step is refused', () => {
  const { files, read, registry } = fixture();
  files[MAIN] = files[MAIN].replace('name: Run tests', 'name: Run all tests');
  assert.throws(() => refreshRegistry({ registry, read }), /matches 0 times in job test/);
});
