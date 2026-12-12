/**
 * search-projection.mjs — the browser's view of the catalog.
 *
 * Canonical: `src/data/unified-search-index.json` (tracked, pretty-printed,
 * every field). It is 3.8 MB raw and about 513 KB gzipped, and the Explore and
 * Skills pages used to download it (Skills downloaded the 4.9 MB-gzipped full
 * skill catalog and threw the bodies away).
 *
 * Projection: `public/data/explore-index.json` (untracked, minified, items
 * stored by column: see `src/lib/index-columns.js`). It holds only what a
 * result card, a filter and the search engine read. Nothing here
 * is a second source of truth: every value is copied or derived from the
 * canonical index, and `copy-public-data.mjs` rewrites the file on every build.
 *
 * The same functions render the filter options at build time, so the options a
 * visitor can pick and the values the projection carries cannot disagree.
 */

import { ITEM_FIELDS, packItems } from '../src/lib/index-columns.js';

/** A keyword becomes a filter option once this many plugins or docs carry it. */
export const KEYWORD_FACET_FLOOR = 5;

/** Bump when a field is renamed or removed; the browser checks it. */
export const EXPLORE_INDEX_VERSION = 2;

/**
 * Reduce one exact tool grant to the family a visitor filters by.
 *   `Bash(npm:*)`                 → `Bash`
 *   `mcp__servicegraph__get_row`  → `mcp:servicegraph`
 *   `Read`                        → `Read`
 * The exact grants stay on the skill's own page; this is only the facet.
 */
export function toolFamily(tool) {
  if (typeof tool !== 'string') throw new TypeError('tool must be a string');
  const base = tool.replace(/\(.*$/s, '').trim();
  const mcp = /^mcp__(.+?)__/.exec(base);
  if (mcp) return `mcp:${mcp[1]}`;
  return base;
}

/** Human label for a tool family value. */
export function toolFamilyLabel(family) {
  return family.startsWith('mcp:') ? `MCP: ${family.slice(4)}` : family;
}

/** Distinct tool families of one skill, in first-seen order. */
export function toolFamilies(allowedTools) {
  return [...new Set((allowedTools ?? []).map(toolFamily).filter(Boolean))];
}

function compareOrdinal(left, right) {
  return left < right ? -1 : left > right ? 1 : 0;
}

function countValues(lists) {
  const counts = new Map();
  for (const list of lists) {
    for (const value of new Set(list)) counts.set(value, (counts.get(value) ?? 0) + 1);
  }
  return counts;
}

function facet(counts, { floor = 1, label = (value) => value } = {}) {
  return [...counts]
    .filter(([, count]) => count >= floor)
    .map(([value, count]) => ({ value, label: label(value), count }))
    .sort((left, right) => compareOrdinal(left.label.toLowerCase(), right.label.toLowerCase()));
}

function categoryLabel(category) {
  return category.replace(/-/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

/**
 * Project one canonical search item to what the browser needs. Optional fields
 * are omitted, not nulled, so the default (official author, no skills, no
 * keywords) costs no bytes.
 */
export function projectItem(item) {
  const projected = {
    type: item.type,
    id: item.id,
    name: item.name,
    description: item.description,
    category: item.category,
  };
  if (item.type === 'plugin') {
    if (item.displayName && item.displayName !== item.name) projected.displayName = item.displayName;
    if (item.authorType && item.authorType !== 'official') projected.authorType = item.authorType;
    if (item.skillCount > 0) projected.skillCount = item.skillCount;
  }
  if (item.type === 'skill') {
    projected.parent = item.parentPlugin.name;
    const families = toolFamilies(item.allowedTools);
    if (families.length > 0) projected.tools = families;
  }
  if (item.type === 'docs') projected.url = item.url;
  if (Array.isArray(item.keywords) && item.keywords.length > 0) projected.keywords = item.keywords;
  for (const key of Object.keys(projected)) {
    if (!ITEM_FIELDS.includes(key)) throw new Error(`projected field "${key}" has no column`);
  }
  return projected;
}

/**
 * Build the browser projection and its filter options from the canonical index.
 */
export function buildExploreIndex(unifiedIndex) {
  if (!unifiedIndex || !Array.isArray(unifiedIndex.items)) {
    throw new Error('unified search index must carry an items array');
  }
  const items = unifiedIndex.items.map(projectItem);
  const ids = new Set();
  for (const item of items) {
    const key = `${item.type}:${item.id}`;
    if (ids.has(key)) throw new Error(`duplicate search item ${key}`);
    ids.add(key);
  }
  const skills = items.filter((item) => item.type === 'skill');
  return {
    version: EXPLORE_INDEX_VERSION,
    counts: {
      total: items.length,
      plugin: items.filter((item) => item.type === 'plugin').length,
      skill: skills.length,
      docs: items.filter((item) => item.type === 'docs').length,
    },
    facets: {
      categories: facet(countValues(items.map((item) => [item.category])), { label: categoryLabel }),
      skillCategories: facet(countValues(skills.map((item) => [item.category])), {
        label: categoryLabel,
      }),
      keywords: facet(countValues(items.map((item) => item.keywords ?? [])), {
        floor: KEYWORD_FACET_FLOOR,
        label: (keyword) => keyword.replace(/-/g, ' '),
      }),
      tools: facet(countValues(skills.map((item) => item.tools ?? [])), { label: toolFamilyLabel }),
    },
    items,
  };
}

/**
 * Minified bytes of the projection, newline-terminated. Items are written by
 * column; the browser turns them back into objects with `unpackItems`.
 */
export function renderExploreIndexBytes(unifiedIndex) {
  const index = buildExploreIndex(unifiedIndex);
  return `${JSON.stringify({ ...index, items: packItems(index.items) })}\n`;
}
