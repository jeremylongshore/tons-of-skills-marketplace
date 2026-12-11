/**
 * Pure state, filtering and search for the Explore and Skills pages.
 * No DOM here: catalog-browser.js owns the page, and node:test covers this file.
 */

export const PAGE_SIZE = 60;
/** Upper bound on cards restored from a `shown` URL value. */
export const MAX_SHOWN = 1200;

const TYPES = new Set(['all', 'plugin', 'skill', 'docs']);
const AUTHORS = new Set(['all', 'official', 'community']);
const SORTS = new Set(['relevance', 'a-z', 'z-a', 'category']);
/** A filter value is a slug-like token; anything else in the URL is ignored. */
const TOKEN = /^[\w .:+#-]{1,80}$/;

export function defaultState(fixedType = null) {
  return {
    q: '',
    type: fixedType ?? 'all',
    author: 'all',
    category: '',
    keyword: '',
    tool: '',
    sort: 'relevance',
    shown: PAGE_SIZE,
  };
}

/** Read the state a URL describes. Unknown or malformed values fall back to the default. */
export function parseState(search, fixedType = null) {
  const params = new URLSearchParams(search);
  const state = defaultState(fixedType);
  const q = (params.get('q') ?? '').slice(0, 200);
  if (q.trim()) state.q = q;
  if (!fixedType) {
    const type = params.get('type');
    if (TYPES.has(type)) state.type = type;
    const author = params.get('author');
    if (AUTHORS.has(author)) state.author = author;
  }
  for (const key of ['category', 'keyword', 'tool']) {
    const value = params.get(key);
    if (value && TOKEN.test(value)) state[key] = value;
  }
  const sort = params.get('sort');
  if (SORTS.has(sort)) state.sort = sort;
  const shown = Number.parseInt(params.get('shown') ?? '', 10);
  if (Number.isInteger(shown) && shown > PAGE_SIZE) state.shown = Math.min(shown, MAX_SHOWN);
  return state;
}

/** The query string for a state; defaults are left out so a default page has a bare URL. */
export function stateToQuery(state, fixedType = null) {
  const base = defaultState(fixedType);
  const params = new URLSearchParams();
  if (state.q.trim()) params.set('q', state.q);
  // "favorites" is a view of this browser's saved items, not a shareable filter.
  if (!fixedType && state.type !== base.type && TYPES.has(state.type)) params.set('type', state.type);
  if (!fixedType && state.author !== base.author) params.set('author', state.author);
  for (const key of ['category', 'keyword', 'tool']) {
    if (state[key]) params.set(key, state[key]);
  }
  if (state.sort !== base.sort) params.set('sort', state.sort);
  if (state.shown > PAGE_SIZE) params.set('shown', String(state.shown));
  return params.toString();
}

/** True when the state shows the unfiltered first page, which the server already rendered. */
export function isDefaultView(state, fixedType = null) {
  const base = defaultState(fixedType);
  return Object.keys(base).every((key) => key === 'shown' || state[key] === base[key]);
}

export function itemKey(item) {
  return `${item.type}:${item.id}`;
}

function titleOf(item) {
  return (item.displayName || item.name).toLowerCase();
}

/**
 * Build the search engine. `MiniSearch` is passed in so the page can load the
 * library only when a visitor searches. The index is built on first use.
 *
 * Every word must match (prefix and small typos allowed); when nothing matches
 * every word, results that match any word are returned and `partial` is true.
 */
export function createSearch(items, MiniSearch) {
  let engine = null;
  const byKey = new Map(items.map((item) => [itemKey(item), item]));

  function build() {
    engine = new MiniSearch({
      idField: 'key',
      fields: ['title', 'keywords', 'parent', 'category', 'description'],
      extractField: (item, field) => {
        if (field === 'key') return itemKey(item);
        if (field === 'title') return `${item.displayName ?? ''} ${item.name}`;
        if (field === 'keywords') return (item.keywords ?? []).join(' ');
        return item[field] ?? '';
      },
      searchOptions: {
        boost: { title: 4, keywords: 2.5, parent: 1.5, category: 1.2 },
        prefix: true,
        fuzzy: (term) => (term.length > 4 ? 0.2 : false),
        combineWith: 'AND',
        // A plugin is the installable unit; on equal text relevance it leads its own skills.
        boostDocument: (key) => (key.startsWith('plugin:') ? 1.25 : key.startsWith('docs:') ? 1.1 : 1),
      },
    });
    engine.addAll(items);
  }

  return function search(query) {
    const text = query.trim();
    if (!text) return { items, partial: false };
    if (!engine) build();
    let hits = engine.search(text);
    let partial = false;
    if (hits.length === 0 && /\s/.test(text)) {
      hits = engine.search(text, { combineWith: 'OR' });
      partial = hits.length > 0;
    }
    return { items: hits.map((hit) => byKey.get(hit.id)), partial };
  };
}

/**
 * Apply every filter and the sort. `searched` is the output of the search
 * function (or all items when there is no query); `favorites` is a Set of ids.
 */
export function filterItems(searched, state, favorites = new Set()) {
  let result = searched;
  if (state.type === 'favorites') {
    result = result.filter((item) => favorites.has(item.id) || favorites.has(item.name));
  } else if (state.type !== 'all') {
    result = result.filter((item) => item.type === state.type);
  }
  if (state.author !== 'all') {
    result = result.filter((item) => (item.authorType || 'official') === state.author);
  }
  if (state.category) result = result.filter((item) => item.category === state.category);
  if (state.keyword) result = result.filter((item) => item.keywords?.includes(state.keyword));
  if (state.tool) result = result.filter((item) => item.tools?.includes(state.tool));

  if (state.sort === 'a-z' || state.sort === 'z-a') {
    const direction = state.sort === 'a-z' ? 1 : -1;
    result = [...result].sort((a, b) => direction * titleOf(a).localeCompare(titleOf(b)));
  } else if (state.sort === 'category') {
    result = [...result].sort(
      (a, b) => a.category.localeCompare(b.category) || titleOf(a).localeCompare(titleOf(b)),
    );
  }
  return result;
}

/** The sentence a screen reader hears after results change. */
export function describeResults(count, total, state, noun = 'items') {
  if (count === 0) return state.q.trim() ? `No ${noun} match “${state.q.trim()}”.` : `No ${noun} match these filters.`;
  const scope = state.q.trim() ? ` for “${state.q.trim()}”` : '';
  return `${count.toLocaleString('en-US')} of ${total.toLocaleString('en-US')} ${noun}${scope}.`;
}
