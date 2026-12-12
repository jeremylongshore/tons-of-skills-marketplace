/**
 * Page controller for Explore and Skills.
 *
 * The server renders the first page of results, so a visitor who never
 * touches a control downloads no catalog data and no search library. The first
 * interaction (or a URL that already carries a search or filter) loads
 * `/data/explore-index.json` and the search engine.
 *
 * Every filter, the search text and the number of cards shown live in the
 * URL. A deliberate change adds a history entry, so Back undoes it; typing
 * and "Show more" rewrite the current entry instead of flooding history.
 */
import {
  PAGE_SIZE,
  createSearch,
  defaultState,
  describeResults,
  filterItems,
  isDefaultView,
  parseState,
  stateToQuery,
} from './catalog-state.js';
import { unpackItems } from './index-columns.js';
import { renderCard } from './result-card.js';

const INDEX_URL = '/data/explore-index.json';
const INDEX_VERSION = 2;
/** Typing counts as one history entry until the visitor pauses this long. */
const TYPING_SESSION_MS = 1500;
const ANNOUNCE_DELAY_MS = 600;

export function initCatalogBrowser(config) {
  const {
    fixedType = null,
    noun = 'items',
    total,
    keyboard = false,
    trackSource = null,
    clearAction = 'clear-all-filters',
    clearLabel = 'Clear all filters',
    renderCount = (el, shown, all) => {
      el.textContent = `Showing ${shown} of ${all} ${noun}`;
    },
  } = config;
  const $ = (id) => (id ? document.getElementById(id) : null);
  const grid = $(config.grid);
  const searchInput = $(config.search);
  const info = $(config.info);
  const status = $(config.status);
  const note = $(config.note);
  const moreWrap = $(config.more);
  const moreButton = $(config.moreButton);
  const selects = {
    category: $(config.category),
    keyword: $(config.keyword),
    tool: $(config.tool),
    sort: $(config.sort),
  };
  const typeButtons = [...document.querySelectorAll('[data-type]')].filter((el) =>
    el.matches('button'),
  );
  const authorButtons = [...document.querySelectorAll('button[data-author]')];
  const moreFilters = $(config.moreFilters);

  let state = parseState(window.location.search, fixedType);
  let allItems = null;
  let search = null;
  let loading = null;
  let serverPage = true;
  let current = [];
  let rendered = grid.querySelectorAll('.pcard').length;
  let applySeq = 0;
  let typingTimer = null;
  let typing = false;
  let announceTimer = null;
  let trackTimer = null;

  function load() {
    if (!loading) {
      grid.setAttribute('aria-busy', 'true');
      loading = Promise.all([fetch(INDEX_URL), import('minisearch')])
        .then(async ([response, library]) => {
          if (!response.ok) throw new Error(`catalog request failed: ${response.status}`);
          const index = await response.json();
          if (index.version !== INDEX_VERSION) throw new Error('catalog format not recognised');
          const items = unpackItems(index.items);
          allItems = fixedType ? items.filter((item) => item.type === fixedType) : items;
          search = createSearch(allItems, library.default);
        })
        .catch((error) => {
          loading = null;
          throw error;
        })
        .finally(() => grid.setAttribute('aria-busy', 'false'));
    }
    return loading;
  }

  function favorites() {
    return new Set(window.BookmarkManager ? window.BookmarkManager.getAll() : []);
  }

  function writeUrl(mode) {
    if (mode === 'none') return;
    const query = stateToQuery(state, fixedType);
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    if (url === `${window.location.pathname}${window.location.search}`) return;
    if (mode === 'push') window.history.pushState(null, '', url);
    else window.history.replaceState(null, '', url);
  }

  function ensureOption(select, value) {
    if (!select || !value) return;
    if ([...select.options].some((option) => option.value === value)) return;
    // A link can carry a value that is below the facet floor; keep it selectable.
    select.add(new Option(value.replace(/-/g, ' '), value));
  }

  function syncControls() {
    if (searchInput && searchInput.value !== state.q) searchInput.value = state.q;
    for (const [key, select] of Object.entries(selects)) {
      if (!select) continue;
      ensureOption(select, state[key]);
      select.value = state[key] ?? '';
    }
    for (const button of typeButtons) {
      const active = button.dataset.type === state.type;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    }
    for (const button of authorButtons) {
      const active = button.dataset.author === state.author;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    }
    if (moreFilters && (state.author !== 'all' || state.keyword || state.tool)) {
      moreFilters.open = true;
    }
  }

  function setCount(count) {
    if (info) renderCount(info, count.toLocaleString('en-US'), total.toLocaleString('en-US'));
  }

  function announce(text) {
    if (!status) return;
    clearTimeout(announceTimer);
    announceTimer = setTimeout(() => {
      status.textContent = text;
    }, ANNOUNCE_DELAY_MS);
  }

  function appendCards(upTo) {
    const next = current.slice(rendered, upTo);
    if (next.length) grid.insertAdjacentHTML('beforeend', next.map(renderCard).join(''));
    rendered += next.length;
    moreWrap.hidden = rendered >= current.length;
    if (window.CompareManager) window.CompareManager.updateCardStates();
    return next.length;
  }

  function showFailure() {
    moreWrap.hidden = true;
    const message =
      'The catalog could not be loaded. Check your connection, then try again.';
    if (note) {
      note.hidden = false;
      note.innerHTML = `${message} <button type="button" data-action="retry-catalog">Try again</button>`;
    }
    announce(message);
  }

  async function apply(history = 'push') {
    const seq = ++applySeq;
    syncControls();
    writeUrl(history);
    if (note) note.hidden = true;

    // The unfiltered first page is already in the document.
    if (serverPage && isDefaultView(state, fixedType) && state.shown <= rendered) {
      setCount(total);
      return;
    }

    try {
      await load();
    } catch (error) {
      console.error(error);
      if (seq === applySeq) showFailure();
      return;
    }
    if (seq !== applySeq) return;

    const found = search(state.q);
    current = filterItems(found.items, state, favorites());
    serverPage = false;
    rendered = 0;
    if (current.length === 0) {
      moreWrap.hidden = true;
      grid.innerHTML =
        `<div class="no-results"><h3>No results found</h3>` +
        `<p>Try fewer words, or clear the filters.</p>` +
        `<button type="button" data-action="${clearAction}">${clearLabel}</button></div>`;
    } else {
      grid.innerHTML = '';
      appendCards(Math.max(PAGE_SIZE, state.shown));
    }
    if (note && found.partial && current.length > 0) {
      note.hidden = false;
      note.textContent = 'Nothing matches every word. Showing results that match any of them.';
    }
    setCount(current.length);
    announce(describeResults(current.length, total, state, noun));
  }

  function change(patch, history = 'push') {
    state = { ...state, ...patch, shown: PAGE_SIZE };
    return apply(history);
  }

  function track(name, payload) {
    if (window.trackEvent) window.trackEvent(name, payload);
  }

  // ── Search ───────────────────────────────────────────────────────────────
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      const history = typing ? 'replace' : 'push';
      typing = true;
      clearTimeout(typingTimer);
      typingTimer = setTimeout(() => {
        typing = false;
      }, TYPING_SESSION_MS);
      change({ q: searchInput.value }, history);

      clearTimeout(trackTimer);
      if (trackSource && searchInput.value.length >= 2) {
        const value = searchInput.value;
        trackTimer = setTimeout(() => track('search', { query: value, source: trackSource }), 1000);
      }
    });
    searchInput.addEventListener('change', () => {
      typing = false;
    });
    // Warm the catalog as soon as the visitor shows intent to search.
    searchInput.addEventListener('focus', () => load().catch(() => {}), { once: true });
  }

  // ── Filters ──────────────────────────────────────────────────────────────
  for (const [key, select] of Object.entries(selects)) {
    if (!select) continue;
    select.addEventListener('change', () => {
      change({ [key]: select.value || (key === 'sort' ? 'relevance' : '') });
      if (select.value) track('filter_applied', { filter_type: key, value: select.value });
    });
  }
  for (const button of typeButtons) {
    button.addEventListener('click', () => {
      change({ type: button.dataset.type });
      track('filter_applied', { filter_type: 'type', value: button.dataset.type });
    });
  }
  for (const button of authorButtons) {
    button.addEventListener('click', () => {
      change({ author: button.dataset.author });
      track('filter_applied', { filter_type: 'author', value: button.dataset.author });
    });
  }

  function clearAll() {
    state = defaultState(fixedType);
    typing = false;
    return apply('push');
  }
  window.clearAllFilters = clearAll;
  window.clearFilters = clearAll;

  document.addEventListener('click', (event) => {
    if (event.target.closest('[data-action="clear-all-filters"], [data-action="clear-filters"]')) {
      clearAll();
    }
    if (event.target.closest('[data-action="retry-catalog"]')) apply('none');
  });

  // ── Paging ───────────────────────────────────────────────────────────────
  moreButton.addEventListener('click', async () => {
    if (serverPage) {
      try {
        await load();
      } catch (error) {
        console.error(error);
        showFailure();
        return;
      }
      // The server page is the first cards of the same list, in the same order.
      current = filterItems(search('').items, state, favorites());
    }
    const firstNew = rendered;
    if (appendCards(rendered + PAGE_SIZE) > 0) {
      state = { ...state, shown: rendered };
      writeUrl('replace');
      // Keyboard users continue from the first card that was just added.
      const cards = grid.querySelectorAll('.pcard');
      if (cards[firstNew]) cards[firstNew].focus();
    }
  });

  // ── History ──────────────────────────────────────────────────────────────
  window.addEventListener('popstate', () => {
    state = parseState(window.location.search, fixedType);
    typing = false;
    apply('none');
  });

  window.addEventListener('reapply-filters', () => apply('none'));

  // ── Keyboard ─────────────────────────────────────────────────────────────
  if (keyboard) {
    let focused = -1;
    const moveFocus = (index) => {
      const cards = grid.querySelectorAll('.pcard');
      if (cards.length === 0) return;
      if (cards[focused]) cards[focused].classList.remove('keyboard-focused');
      focused = Math.max(0, Math.min(index, cards.length - 1));
      cards[focused].classList.add('keyboard-focused');
      cards[focused].scrollIntoView({
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
        block: 'center',
      });
    };
    document.addEventListener('keydown', (event) => {
      // Ctrl+K / ⌘K focuses search from anywhere, including from inside a field.
      if ((event.metaKey || event.ctrlKey) && !event.altKey && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        searchInput.focus();
        searchInput.select();
        return;
      }
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      const tag = document.activeElement.tagName;
      const inField = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
      if (event.key === '/' && !inField) {
        event.preventDefault();
        searchInput.focus();
        return;
      }
      if (event.key === 'Escape') {
        if (document.activeElement === searchInput) {
          searchInput.blur();
          if (state.q) change({ q: '' });
        }
        const card = grid.querySelector('.pcard.keyboard-focused');
        if (card) card.classList.remove('keyboard-focused');
        focused = -1;
        return;
      }
      if (inField) return;
      if (event.key === 'j') {
        event.preventDefault();
        moveFocus(focused + 1);
      } else if (event.key === 'k') {
        event.preventDefault();
        moveFocus(focused - 1);
      } else if (event.key === 'Enter') {
        const card = grid.querySelector('.pcard.keyboard-focused');
        if (card && document.activeElement === document.body) {
          event.preventDefault();
          window.location.href = card.href;
        }
      }
    });
  }

  // ── First paint ──────────────────────────────────────────────────────────
  grid.setAttribute('aria-busy', 'false');
  syncControls();
  if (!isDefaultView(state, fixedType) || state.shown > rendered) apply('none');

  return { load, apply, getState: () => ({ ...state }) };
}
