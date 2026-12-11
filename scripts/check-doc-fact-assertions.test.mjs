import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import {
  cpSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  LIVE_GUIDES,
  actualCiRequiredNeeds,
  actualCuratedSources,
  citedWorkflowFiles,
  compareCiRequired,
  compareCurated,
  documentedCiRequiredClaim,
  documentedCuratedSources,
  missingContexts,
  schemaClaims,
  unknownWorkflowCitations,
  validatorSchemaVersion,
} from './check-doc-fact-assertions.mjs';

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');

const WF = `
jobs:
  ci-required:
    needs:
      - validate
      - verify
      - test
`;

test('workflow needs are extracted from the ci-required job', () => {
  assert.deepEqual(actualCiRequiredNeeds(WF), ['validate', 'verify', 'test']);
  assert.throws(() => actualCiRequiredNeeds('jobs: {}'), /no needs array/);
});

test('the prose enumeration parses count and names', () => {
  const claim = documentedCiRequiredClaim('… `needs:` all 3 gate jobs (validate, verify, test).');
  assert.equal(claim.count, 3);
  assert.deepEqual(claim.names, ['validate', 'verify', 'test']);
  assert.throws(() => documentedCiRequiredClaim('no anchor here'), /anchor moved/);
});

test('count and set mismatches are both reported', () => {
  const actual = ['validate', 'verify', 'test'];
  assert.deepEqual(compareCiRequired({ count: 3, names: actual }, actual), []);
  const wrong = compareCiRequired({ count: 2, names: ['validate', 'stale-job'] }, actual);
  assert.ok(wrong.some((p) => p.includes('count')));
  assert.ok(wrong.some((p) => p.includes('missing from prose: verify')));
  assert.ok(wrong.some((p) => p.includes('unknown job: stale-job')));
});

test('all three required contexts must be named', () => {
  assert.deepEqual(missingContexts('ci-required gitleaks skill-conform'), []);
  assert.deepEqual(missingContexts('ci-required + gitleaks are the two'), ['skill-conform']);
});

test('schema authority and claim surfaces parse', () => {
  assert.equal(validatorSchemaVersion('x\nSCHEMA_VERSION = "4.0.0"\ny'), '4.0.0');
  const claims = schemaClaims({
    claudeText: 'Validator (schema 4.0.0 — see changelog)',
    specText: 'CURRENT SCHEMA: 4.0.0',
    changelogText: '# log\n\n## [4.0.0] — 2026-08-16\n\n## [3.16.1] — old',
  });
  assert.deepEqual(
    claims.map((c) => c.version),
    ['4.0.0', '4.0.0', '4.0.0'],
  );
});

test('a missing claim surface is reported as null, never silently passed', () => {
  const claims = schemaClaims({ claudeText: 'no anchor', specText: 'none', changelogText: 'none' });
  assert.deepEqual(
    claims.map((c) => c.version),
    [null, null, null],
  );
});

const TRACKED = [
  '.github/workflows/validate-plugins.yml',
  '.github/workflows/sync-external.yaml',
  '.github/FUNDING.yml',
  'sources.yaml',
  'CLAUDE.md',
];

test('workflow citations are read by path and by bare name', () => {
  const cited = citedWorkflowFiles(
    'See `.github/workflows/validate-plugins.yml`, `sync-external.yaml` and `auto-bump-on-pr.yml`; data lives in `sources.yaml`.',
  );
  assert.deepEqual(cited.prefixed, ['validate-plugins.yml']);
  // A bare .yaml name is data or config here, never assumed to be a workflow.
  assert.deepEqual(cited.bare, ['auto-bump-on-pr.yml']);
});

test('a cited workflow that is not tracked is reported, by path and by bare name', () => {
  const cited = citedWorkflowFiles(
    'Off: `minimax-review.yml`. Also `.github/workflows/gone.yml`. Fine: `validate-plugins.yml`.',
  );
  assert.deepEqual(unknownWorkflowCitations(cited, TRACKED), ['gone.yml', 'minimax-review.yml']);
});

test('a file of the same name elsewhere does not vouch for a deleted workflow', () => {
  const tracked = [...TRACKED, 'plugins/example/ci.yml', 'plugins/other/docker-compose.yml'];
  const cited = citedWorkflowFiles('Runs in `ci.yml`; see also `FUNDING.yml`.');
  assert.deepEqual(unknownWorkflowCitations(cited, tracked), ['FUNDING.yml', 'ci.yml']);
});

test('the curated sentence is parsed from a bounded window, quickly', () => {
  const noise = '`a`, '.repeat(20000);
  const started = process.hrtime.bigint();
  const names = documentedCuratedSources(
    `${noise} end. \`tonone\` and \`servicegraph\` carry \`curated: true\` today`,
  );
  const elapsedMs = Number(process.hrtime.bigint() - started) / 1e6;
  assert.deepEqual(names, ['servicegraph', 'tonone']);
  assert.ok(elapsedMs < 500, `took ${elapsedMs} ms`);
});

test('a path citation must be a workflow, not just any file with that name', () => {
  const cited = citedWorkflowFiles('`.github/workflows/FUNDING.yml`');
  assert.deepEqual(unknownWorkflowCitations(cited, TRACKED), ['FUNDING.yml']);
});

test('a removed file named without backticks is not a citation', () => {
  const cited = citedWorkflowFiles('The minimax-review.yml workflow file was removed.');
  assert.deepEqual(unknownWorkflowCitations(cited, TRACKED), []);
});

const SOURCES = `
sources:
  - name: tonone
    curated: true
  - name: publishing-skills
    curated: true
  - name: hyperflow
    curated: false
  - name: plain
`;

test('the curated list is read from the data and from the prose', () => {
  assert.deepEqual(actualCuratedSources(SOURCES), ['publishing-skills', 'tonone']);
  assert.deepEqual(
    documentedCuratedSources(
      'guard. `tonone`, `publishing-skills`, and `servicegraph` carry `curated: true` today (x); `hyperflow` does NOT.',
    ),
    ['publishing-skills', 'servicegraph', 'tonone'],
  );
  assert.deepEqual(
    documentedCuratedSources('`tonone` and `servicegraph` carry `curated: true` today'),
    ['servicegraph', 'tonone'],
  );
});

test('a curated source missing from the prose, or extra in it, is reported', () => {
  assert.deepEqual(compareCurated(['tonone'], ['publishing-skills', 'tonone']), [
    'curated source missing from CLAUDE.md: publishing-skills',
  ]);
  assert.deepEqual(compareCurated(['hyperflow', 'tonone'], ['tonone']), [
    'CLAUDE.md names a source that is not curated in sources.yaml: hyperflow',
  ]);
  assert.deepEqual(compareCurated(['tonone'], ['tonone']), []);
});

test('a missing curated sentence or an empty sources file is never a pass', () => {
  assert.equal(documentedCuratedSources('nothing here'), null);
  assert.equal(compareCurated(null, ['tonone']).length, 1);
  assert.throws(() => actualCuratedSources('sources: []'), /no sources array/);
});

test('the live guides exist and the checker passes on this tree', () => {
  const out = execFileSync('node', ['scripts/check-doc-fact-assertions.mjs'], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
  });
  assert.match(out, /doc-fact-assertions: OK/);
  assert.ok(LIVE_GUIDES.length >= 7);
});

test('the checker goes red when a guide cites a deleted workflow or drops a curated source', (t) => {
  // A scratch copy of just the files the checker reads, in its own Git
  // repository, so the real tree is never edited.
  const root = mkdtempSync(join(tmpdir(), 'doc-facts-'));
  // rmSync removes the node_modules link below, not what it points at.
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const files = [
    ...LIVE_GUIDES,
    'sources.yaml',
    '.github/workflows/validate-plugins.yml',
    'scripts/check-doc-fact-assertions.mjs',
    'scripts/validate-skills-schema.py',
    '000-docs/6767-b-SPEC-DR-STND-claude-skills-standard.md',
    '000-docs/SCHEMA_CHANGELOG.md',
  ];
  for (const file of files) {
    mkdirSync(dirname(join(root, file)), { recursive: true });
    cpSync(join(REPO_ROOT, file), join(root, file));
  }
  const tracked = execFileSync('git', ['ls-files', '.github/workflows'], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
  })
    .split('\n')
    .filter(Boolean);
  for (const file of tracked) {
    mkdirSync(dirname(join(root, file)), { recursive: true });
    // Names only: the real validate-plugins.yml copied above must survive.
    if (!files.includes(file)) writeFileSync(join(root, file), '');
  }
  const git = (...args) => execFileSync('git', args, { cwd: root, encoding: 'utf8' });
  git('init', '-q');
  git('add', '-A');
  const run = () => {
    try {
      execFileSync('node', ['scripts/check-doc-fact-assertions.mjs'], {
        cwd: root,
        encoding: 'utf8',
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      return { status: 0, stderr: '' };
    } catch (error) {
      return { status: error.status, stderr: String(error.stderr) };
    }
  };
  // js-yaml is resolved from the real repository's dependencies.
  symlinkSync(join(REPO_ROOT, 'node_modules'), join(root, 'node_modules'));
  const clean = run();
  assert.equal(clean.status, 0, `the scratch copy must pass before it is broken: ${clean.stderr}`);

  const guide = join(root, 'CLAUDE.md');
  const original = readFileSync(guide, 'utf8');
  writeFileSync(guide, `${original}\nThe reviewer runs from \`minimax-review.yml\`.\n`);
  let result = run();
  assert.equal(result.status, 1);
  assert.match(result.stderr, /CLAUDE\.md cites `minimax-review\.yml`/);

  writeFileSync(guide, original.replace('`publishing-skills`, ', ''));
  result = run();
  assert.equal(result.status, 1);
  assert.match(result.stderr, /curated source missing from CLAUDE\.md: publishing-skills/);
});
