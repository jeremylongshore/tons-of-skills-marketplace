import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { brotliCompressSync, gzipSync } from 'node:zlib';
import { packItems, unpackItems } from '../src/lib/index-columns.js';
import {
  buildExploreIndex,
  EXPLORE_INDEX_VERSION,
  KEYWORD_FACET_FLOOR,
  projectItem,
  renderExploreIndexBytes,
  toolFamilies,
  toolFamily,
  toolFamilyLabel,
} from './search-projection.mjs';

const unified = JSON.parse(
  readFileSync(new URL('../src/data/unified-search-index.json', import.meta.url), 'utf8'),
);

test('a tool grant reduces to the family a visitor filters by', () => {
  assert.equal(toolFamily('Read'), 'Read');
  assert.equal(toolFamily('Bash(npm:*)'), 'Bash');
  assert.equal(toolFamily('Bash(command -v jq)'), 'Bash');
  assert.equal(toolFamily('mcp__servicegraph__get_row'), 'mcp:servicegraph');
  assert.equal(toolFamily('mcp__databricks-workspace-mcp__clusters_list'), 'mcp:databricks-workspace-mcp');
  assert.equal(toolFamilyLabel('mcp:servicegraph'), 'MCP: servicegraph');
  assert.equal(toolFamilyLabel('Bash'), 'Bash');
  assert.deepEqual(toolFamilies(['Bash(npm:*)', 'Read', 'Bash(git:*)']), ['Bash', 'Read']);
  assert.deepEqual(toolFamilies(undefined), []);
  assert.throws(() => toolFamily(3), /must be a string/);
});

test('a projected item carries only card, filter and search fields', () => {
  const plugin = projectItem({
    type: 'plugin',
    id: 'p',
    slug: 'p',
    name: 'p',
    displayName: 'p',
    description: 'd',
    category: 'devops',
    keywords: [],
    author: { name: 'x' },
    authorType: 'official',
    version: '1.0.0',
    isFeatured: false,
    isNew: false,
    badges: [],
    skillCount: 0,
    searchText: 'p d devops',
  });
  assert.deepEqual(plugin, { type: 'plugin', id: 'p', name: 'p', description: 'd', category: 'devops' });

  const community = projectItem({
    type: 'plugin',
    id: 'q',
    name: 'q',
    displayName: 'Q Tool',
    description: 'd',
    category: 'devops',
    keywords: ['docker'],
    authorType: 'community',
    skillCount: 4,
  });
  assert.deepEqual(community, {
    type: 'plugin',
    id: 'q',
    name: 'q',
    description: 'd',
    category: 'devops',
    displayName: 'Q Tool',
    authorType: 'community',
    skillCount: 4,
    keywords: ['docker'],
  });

  const docs = projectItem({
    type: 'docs',
    id: 'docs/a',
    name: 'A',
    description: 'd',
    category: 'guides',
    keywords: ['k'],
    url: '/docs/a/',
  });
  assert.equal(docs.url, '/docs/a/');
});

test('the projection keeps every item, in order, with unique keys', () => {
  const index = buildExploreIndex(unified);
  assert.equal(index.version, EXPLORE_INDEX_VERSION);
  assert.equal(index.items.length, unified.items.length);
  assert.deepEqual(
    index.items.map((item) => `${item.type}:${item.id}`),
    unified.items.map((item) => `${item.type}:${item.id}`),
  );
  assert.equal(index.counts.total, unified.stats.totalItems);
  assert.equal(index.counts.plugin, unified.stats.totalPlugins);
  assert.equal(index.counts.skill, unified.stats.totalSkills);
  assert.equal(index.counts.docs, unified.stats.totalDocs);
  assert.throws(
    () => buildExploreIndex({ items: [unified.items[0], unified.items[0]] }),
    /duplicate search item/,
  );
  assert.throws(() => buildExploreIndex({}), /items array/);
});

test('every filter option is short, selects at least one item, and no option repeats', () => {
  const { facets, items } = buildExploreIndex(unified);
  for (const [name, options] of Object.entries(facets)) {
    assert.ok(options.length > 0, name);
    assert.equal(new Set(options.map((option) => option.value)).size, options.length, name);
    for (const option of options) {
      assert.ok(option.count > 0, `${name}:${option.value}`);
      // The longest tool option used to be 217 characters and broke the layout.
      assert.ok(option.label.length <= 40, `${name}:${option.label}`);
    }
  }
  for (const option of facets.tools) {
    const matches = items.filter((item) => item.tools?.includes(option.value)).length;
    assert.equal(matches, option.count, option.value);
  }
  for (const option of facets.keywords) assert.ok(option.count >= KEYWORD_FACET_FLOOR, option.value);
  // Measured 2026-12-11: 21 tool families (was 379 exact grants), 69 keywords (was 1,349).
  assert.ok(facets.tools.length <= 40, `tool options: ${facets.tools.length}`);
  assert.ok(facets.keywords.length <= 120, `keyword options: ${facets.keywords.length}`);
});

test('the browser projection stays inside its size budget', () => {
  const bytes = renderExploreIndexBytes(unified);
  const gzipped = gzipSync(bytes, { level: 9 }).length;
  const brotli = brotliCompressSync(bytes).length;
  const canonical = gzipSync(JSON.stringify(unified, null, 2), { level: 9 }).length;
  // Measured 2026-12-12: 222,911 under brotli and 308,460 gzipped, against
  // 513,118 gzipped for the canonical index. The design target is 250 KB over
  // brotli, which every current browser accepts. The budgets leave room for
  // catalog growth, not for a regression: re-adding searchText alone would put
  // both over.
  assert.ok(brotli <= 250 * 1024, `explore-index under brotli is ${brotli} bytes`);
  assert.ok(gzipped <= 330 * 1024, `explore-index gzipped is ${gzipped} bytes`);
  assert.ok(gzipped <= canonical * 0.7, `explore-index ${gzipped} vs canonical ${canonical}`);
  assert.equal(bytes.includes('searchText'), false);
});

test('the column layout gives back exactly the items it was given', () => {
  const index = buildExploreIndex(unified);
  const served = JSON.parse(renderExploreIndexBytes(unified));
  assert.equal(served.version, EXPLORE_INDEX_VERSION);
  assert.deepEqual(served.facets, index.facets);
  assert.deepEqual(served.counts, index.counts);
  assert.equal(served.items.length, index.items.length);
  const unpacked = unpackItems(served.items);
  assert.deepEqual(unpacked, index.items);
  // Same keys in the same order, so a result card renders the same markup.
  assert.deepEqual(
    unpacked.map((item) => Object.keys(item)),
    index.items.map((item) => Object.keys(item)),
  );
  assert.deepEqual(unpackItems(packItems([])), []);
  assert.throws(() => packItems([{ type: 'skill', id: 'a', grade: 'A' }]), /has no column/);
  assert.throws(() => packItems([{ type: 'skill', id: 'a', url: null }]), /omitted, not empty/);
  assert.throws(() => unpackItems([{ type: 'skill' }]), /not in column layout/);
  assert.throws(
    () => unpackItems({ length: 2, columns: { type: ['skill'] } }),
    /wrong length/,
  );
});
