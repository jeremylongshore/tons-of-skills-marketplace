import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import MiniSearch from 'minisearch';
import {
  MAX_SHOWN,
  PAGE_SIZE,
  createSearch,
  defaultState,
  describeResults,
  filterItems,
  isDefaultView,
  parseState,
  stateToQuery,
} from '../src/lib/catalog-state.js';
import { escapeHtml, itemHref, renderCard } from '../src/lib/result-card.js';
import { buildExploreIndex } from './search-projection.mjs';

const { items } = buildExploreIndex(
  JSON.parse(readFileSync(new URL('../src/data/unified-search-index.json', import.meta.url), 'utf8')),
);
const search = createSearch(items, MiniSearch);
const top = (query, count = 5) =>
  search(query)
    .items.slice(0, count)
    .map((item) => `${item.type}:${item.id}`);

test('a state survives the trip through the URL', () => {
  const state = {
    ...defaultState(),
    q: 'kubernetes deploy',
    type: 'skill',
    author: 'community',
    category: 'devops',
    keyword: 'docker',
    tool: 'mcp:servicegraph',
    sort: 'a-z',
    shown: 180,
  };
  assert.deepEqual(parseState(`?${stateToQuery(state)}`), state);
  assert.equal(stateToQuery(defaultState()), '');
  assert.equal(isDefaultView(defaultState()), true);
  assert.equal(isDefaultView({ ...defaultState(), shown: 240 }), true);
  assert.equal(isDefaultView({ ...defaultState(), q: 'x' }), false);
});

test('a hostile or malformed URL degrades to the default state', () => {
  const state = parseState(
    '?type=<script>&author=nobody&sort=drop&category=%3Cimg%20onerror%3Dx%3E&shown=-4&tool=' +
      'a'.repeat(200),
  );
  assert.deepEqual(state, defaultState());
  assert.equal(parseState('?shown=999999').shown, MAX_SHOWN);
  assert.equal(parseState('?shown=abc').shown, PAGE_SIZE);
  assert.equal(parseState('?q=%20%20').q, '');
  assert.equal(parseState(`?q=${'x'.repeat(500)}`).q.length, 200);
});

test('a page fixed to one type ignores and never writes type or author', () => {
  const state = parseState('?type=plugin&author=community&category=devops', 'skill');
  assert.equal(state.type, 'skill');
  assert.equal(state.author, 'all');
  assert.equal(stateToQuery(state, 'skill'), 'category=devops');
  assert.equal(isDefaultView(defaultState('skill'), 'skill'), true);
});

test('the favorites view is never written to a shareable URL', () => {
  assert.equal(stateToQuery({ ...defaultState(), type: 'favorites' }), '');
  assert.equal(parseState('?type=favorites').type, 'all');
});

test('an empty query returns the whole catalog in catalog order', () => {
  const result = search('   ');
  assert.equal(result.items.length, items.length);
  assert.equal(result.items[0], items[0]);
  assert.equal(result.partial, false);
});

// The fixed query set recorded on 2026-12-11 before the search engine changed.
// Each line names a result the old engine ranked first; it must stay in the top five.
test('the queries the old engine answered well are still answered', () => {
  const expected = {
    'kubernetes deploy': 'plugin:kubernetes-deployment-creator',
    terraform: 'plugin:terraform-module-builder',
    sentry: 'plugin:sentry-pack',
    'git commit': 'plugin:git-commit-smart',
    'security audit': 'plugin:security-audit-reporter',
    'test coverage': 'plugin:test-coverage-analyzer',
    docker: 'plugin:docker-compose-generator',
    accessibility: 'plugin:accessibility-test-scanner',
    'code review': 'plugin:code-cleanup',
  };
  for (const [query, key] of Object.entries(expected)) {
    assert.ok(top(query).includes(key), `${query} → ${top(query).join(', ')}`);
  }
});

test('every word must match, and recall is wider than the old two-result answers', () => {
  // Old engine: 2 results for each of these.
  assert.ok(search('kubernetes deploy').items.length >= 8);
  assert.ok(search('supabase auth').items.length >= 8);
  assert.ok(search('pdf').items.length >= 5);
  for (const item of search('supabase auth').items.slice(0, 5)) {
    assert.match(`${item.name} ${item.parent ?? ''} ${item.description}`.toLowerCase(), /supabase/);
  }
});

test('a typo and a prefix still find the plugin', () => {
  assert.ok(top('kubernets').includes('plugin:kubernetes-deployment-creator'));
  assert.ok(top('terraf').includes('plugin:terraform-module-builder'));
});

test('when no item has every word, partial matches are returned and flagged', () => {
  const nonsense = search('qxjvqxjvqxjvqxjv');
  assert.equal(nonsense.items.length, 0);
  assert.equal(nonsense.partial, false);
  const mixed = search('terraform qxjvqxjvqxjvqxjv');
  assert.equal(mixed.partial, true);
  assert.ok(mixed.items.length > 0);
});

test('filters narrow the result and sorts order it', () => {
  const all = search('').items;
  const skills = filterItems(all, { ...defaultState(), type: 'skill' });
  assert.ok(skills.length > 0 && skills.every((item) => item.type === 'skill'));

  const bash = filterItems(all, { ...defaultState(), tool: 'Bash' });
  assert.ok(bash.length > 0 && bash.every((item) => item.tools.includes('Bash')));

  const community = filterItems(all, { ...defaultState(), author: 'community' });
  assert.ok(community.length > 0 && community.every((item) => item.authorType === 'community'));

  const keyword = filterItems(all, { ...defaultState(), keyword: 'docker' });
  assert.ok(keyword.length > 0 && keyword.every((item) => item.keywords.includes('docker')));

  const sorted = filterItems(all, { ...defaultState(), type: 'plugin', sort: 'a-z' });
  const names = sorted.map((item) => (item.displayName || item.name).toLowerCase());
  assert.deepEqual(names, [...names].sort((a, b) => a.localeCompare(b)));
  const reversed = filterItems(all, { ...defaultState(), type: 'plugin', sort: 'z-a' });
  assert.equal(reversed[0], sorted.at(-1));

  const favorites = filterItems(all, { ...defaultState(), type: 'favorites' }, new Set([all[0].id]));
  assert.ok(favorites.includes(all[0]));
  assert.equal(filterItems(all, { ...defaultState(), type: 'favorites' }).length, 0);
});

test('the announcement names the count, the total and the query', () => {
  assert.equal(
    describeResults(12, 3175, { ...defaultState(), q: 'terraform' }),
    '12 of 3,175 items for “terraform”.',
  );
  assert.equal(describeResults(0, 3175, { ...defaultState(), q: 'zzz' }), 'No items match “zzz”.');
  assert.equal(
    describeResults(0, 2721, { ...defaultState('skill'), tool: 'Bash' }, 'skills'),
    'No skills match these filters.',
  );
});

test('a card escapes every field and links each type to its own page', () => {
  const hostile = {
    type: 'plugin',
    id: 'x"y',
    name: 'x"y',
    displayName: '<img src=x onerror=alert(1)>',
    description: '<script>alert(1)</script>',
    category: 'dev"ops',
    skillCount: 3,
  };
  const html = renderCard(hostile);
  assert.equal(html.includes('<img'), false);
  assert.equal(html.includes('<script'), false);
  assert.match(html, /data-category="dev&quot;ops"/);
  assert.match(html, /data-count-provenance="entity-local">3 skills</);
  assert.equal(escapeHtml(null), '');

  assert.equal(itemHref({ type: 'plugin', id: 'a', name: 'a-plugin' }), '/plugins/a-plugin/');
  // A skill result opens the skill, not the Cowork download page.
  assert.equal(itemHref({ type: 'skill', id: 'a-skill', name: 'A', parent: 'p' }), '/skills/a-skill/');
  assert.equal(
    itemHref({ type: 'docs', id: 'docs/guides/x', name: 'X', url: '/docs/guides/x/' }),
    '/docs/guides/x/',
  );
  const docs = renderCard({ type: 'docs', id: 'docs/a', name: 'A', description: 'd', category: 'guides', url: '/docs/a/' });
  assert.equal(docs.includes('/plugin install'), false);
  const skill = renderCard({ type: 'skill', id: 's', name: 'S', description: 'd', category: 'devops', parent: 'p-plugin' });
  assert.match(skill, /\/plugin install p-plugin@claude-code-plugins-plus/);
  assert.match(skill, /Provided by p-plugin/);
});
