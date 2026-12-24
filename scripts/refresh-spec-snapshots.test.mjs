import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import {
  BASELINE_PATH,
  FACT_EXTRACTORS,
  ageInDays,
  checkFreshness,
  diffFacts,
  extractFacts,
  firstTableNames,
  refresh,
  section,
  sha256,
} from './refresh-spec-snapshots.mjs';

const HOOKS_PAGE = `# Hooks reference

## Configuration

### Hook handler fields

#### Common fields

| Field | Required | Description |
| :- | :- | :- |
| \`type\` | yes | kind |
| \`if\` | no | filter |

#### How \`if\` patterns match

| \`if\` pattern | Runs? |
| :- | :- |
| \`Bash(git *)\` | yes |

#### Command hook fields

| Field | Required | Description |
| :- | :- | :- |
| \`command\` | yes | what to run |
| \`onFailure\` | no | continue or block |

### Reference scripts by path

## Hook events

### SessionStart

\`\`\`json
### NotAnEvent
\`\`\`

#### SessionStart input

### Interrupt

## Next steps

### Unrelated
`;

test('section stops at the next heading of the same or a higher level', () => {
  const body = section(HOOKS_PAGE, /^## Hook events\s*$/).join('\n');
  assert.match(body, /### Interrupt/);
  assert.doesNotMatch(body, /Unrelated/);
  assert.deepEqual(section(HOOKS_PAGE, /^## Missing\s*$/), []);
});

test('hook events are the third-level headings under Hook events, outside code fences', () => {
  assert.deepEqual(FACT_EXTRACTORS.hookEvents.read(HOOKS_PAGE), ['SessionStart', 'Interrupt']);
});

test('hook handler fields come only from the "... fields" tables, once each', () => {
  assert.deepEqual(FACT_EXTRACTORS.hookHandlerFields.read(HOOKS_PAGE), [
    'type',
    'if',
    'command',
    'onFailure',
  ]);
});

test('firstTableNames reads linked and multi-name cells and stops after the first table', () => {
  const lines = [
    'intro',
    '| Field | Type |',
    '| :- | :- |',
    '| [`name`](#name) | String |',
    '| `metadata.description`, `metadata.version` | string |',
    '',
    '| `second-table` | x |',
  ];
  assert.deepEqual(firstTableNames(lines), ['name', 'metadata.description', 'metadata.version']);
});

test('plugin agent field lists are read from the labelled bullets', () => {
  const page = [
    '#### Frontmatter fields in plugin agents',
    '',
    '* **Supported fields**: `name`, `description`, and `model`. Later sentence with `noise`.',
    '* **Ignored fields**: `permissionMode`, `hooks`, `mcpServers`, and `initialPrompt`. An agent file can use `x`.',
  ].join('\n');
  const facts = extractFacts({ 'plugins-components': page });
  assert.deepEqual(facts.pluginAgentSupportedFields, ['name', 'description', 'model']);
  assert.deepEqual(facts.pluginAgentIgnoredFields, [
    'permissionMode',
    'hooks',
    'mcpServers',
    'initialPrompt',
  ]);
});

test('freshness: fresh up to the warning limit, ageing up to the failure limit, expired after it', () => {
  const baseline = {
    surfaces: [
      { id: 'a', url: 'u', captured: '2026-12-12' },
      { id: 'b', url: 'u', captured: '2026-09-13' },
      { id: 'c', url: 'u', captured: '2026-09-12' },
      { id: 'd', url: 'u', captured: '2026-08-14' },
      { id: 'e', url: 'u', captured: '2026-08-13' },
      { id: 'f', url: 'u' },
    ],
  };
  const result = checkFreshness(baseline, '2026-12-12');
  assert.deepEqual(
    result.rows.map((row) => [row.id, row.age, row.status]),
    [
      ['a', 0, 'fresh'],
      ['b', 90, 'fresh'],
      ['c', 91, 'ageing'],
      ['d', 120, 'ageing'],
      ['e', 121, 'expired'],
      ['f', null, 'never-captured'],
    ],
  );
  assert.equal(result.ok, false);
  assert.deepEqual(
    result.failing.map((row) => row.id),
    ['e', 'f'],
  );
});

test('ageInDays is null for an unparseable date', () => {
  assert.equal(ageInDays('soon', '2026-12-12'), null);
});

test('refresh records hash, size and dates, and a failed fetch leaves the old record alone', async () => {
  const baseline = {
    surfaces: [
      {
        id: 'hooks',
        url: 'https://example.test/hooks.md',
        captured: '2026-05-08',
        sha256: 'old',
        contentChanged: '2026-05-08',
      },
      {
        id: 'same',
        url: 'https://example.test/same.md',
        captured: '2026-05-08',
        sha256: sha256('same body'),
        contentChanged: '2026-05-08',
      },
      { id: 'down', url: 'https://example.test/down.md', captured: '2026-05-08', sha256: 'keep' },
    ],
    facts: { hookEvents: ['SessionStart'] },
  };
  const fetcher = async (url) => {
    if (url.endsWith('down.md')) throw new Error('HTTP 503');
    if (url.endsWith('same.md')) return { text: 'same body', finalUrl: url };
    return { text: HOOKS_PAGE, finalUrl: 'https://example.test/v2/hooks.md' };
  };
  const { baseline: next, report, bodies } = await refresh(baseline, '2026-12-12', fetcher);
  const [hooks, same, down] = next.surfaces;

  assert.equal(hooks.captured, '2026-12-12');
  assert.equal(hooks.contentChanged, '2026-12-12');
  assert.equal(hooks.sha256, sha256(HOOKS_PAGE));
  assert.equal(hooks.bytes, Buffer.byteLength(HOOKS_PAGE));
  assert.equal(hooks.resolvedUrl, 'https://example.test/v2/hooks.md');

  assert.equal(same.captured, '2026-12-12');
  assert.equal(
    same.contentChanged,
    '2026-05-08',
    'an unchanged page keeps the date its content last moved',
  );

  assert.deepEqual(down, baseline.surfaces[2]);
  assert.deepEqual(report.failed, [{ id: 'down', reason: 'HTTP 503' }]);
  assert.deepEqual(report.changed, ['hooks']);
  assert.deepEqual(report.unchanged, ['same']);
  assert.deepEqual(Object.keys(bodies), ['hooks', 'same']);
  assert.deepEqual(next.facts.hookEvents, ['SessionStart', 'Interrupt']);
  assert.deepEqual(report.factChanges, [
    { fact: 'hookEvents', added: ['Interrupt'], removed: [] },
    { fact: 'hookHandlerFields', added: ['type', 'if', 'command', 'onFailure'], removed: [] },
  ]);
});

test('refresh refuses to replace a recorded fact with an empty extraction', async () => {
  const baseline = {
    surfaces: [{ id: 'hooks', url: 'https://example.test/hooks.md' }],
    facts: { hookEvents: ['SessionStart'], hookHandlerFields: ['type'] },
  };
  const { baseline: next, report } = await refresh(baseline, '2026-12-12', async (url) => ({
    text: '# Hooks reference\n\nThe page was reorganised.\n',
    finalUrl: url,
  }));
  assert.deepEqual(next.facts.hookEvents, ['SessionStart']);
  assert.deepEqual(report.emptied.sort(), ['hookEvents', 'hookHandlerFields']);
});

test('--only limits which surfaces are fetched', async () => {
  const baseline = {
    surfaces: [
      { id: 'a', url: 'https://example.test/a.md', captured: '2026-05-08' },
      { id: 'b', url: 'https://example.test/b.md', captured: '2026-05-08' },
    ],
    facts: {},
  };
  const seen = [];
  const { baseline: next } = await refresh(
    baseline,
    '2026-12-12',
    async (url) => {
      seen.push(url);
      return { text: 'body', finalUrl: url };
    },
    ['b'],
  );
  assert.deepEqual(seen, ['https://example.test/b.md']);
  assert.equal(next.surfaces[0].captured, '2026-05-08');
  assert.equal(next.surfaces[1].captured, '2026-12-12');
});

test('diffFacts reports additions and removals per fact', () => {
  assert.deepEqual(diffFacts({ a: ['x', 'y'], b: ['k'] }, { a: ['y', 'z'], b: ['k'] }), [
    { fact: 'a', added: ['z'], removed: ['x'] },
  ]);
});

test('the tracked baseline is well formed and every fact names a surface it lists', () => {
  const baseline = JSON.parse(readFileSync(BASELINE_PATH, 'utf8'));
  const ids = baseline.surfaces.map((surface) => surface.id);
  assert.equal(new Set(ids).size, ids.length, 'surface ids are unique');
  for (const surface of baseline.surfaces) {
    assert.match(surface.url, /^https:\/\//);
    assert.match(surface.captured, /^\d{4}-\d{2}-\d{2}$/);
    assert.match(surface.sha256, /^[0-9a-f]{64}$/);
    assert.ok(surface.bytes > 0);
  }
  for (const [name, extractor] of Object.entries(FACT_EXTRACTORS)) {
    assert.ok(ids.includes(extractor.surface), `${name} reads a surface the baseline lists`);
    assert.ok(baseline.facts[name]?.length > 0, `${name} is recorded and non-empty`);
  }
});
