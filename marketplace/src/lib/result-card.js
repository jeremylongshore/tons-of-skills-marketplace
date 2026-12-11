import { MARKETPLACE_ID } from './install.js';
/**
 * One result card, as an HTML string.
 *
 * Explore and Skills render their first page on the server and every later
 * page in the browser. Both call this function, so the two can never drift:
 * the card a visitor sees before the script runs is the card the script draws.
 * Input is one item of the browser projection (scripts/search-projection.mjs).
 */

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export function escapeHtml(value) {
  if (value === undefined || value === null) return '';
  return String(value).replace(/[&<>"']/g, (char) => ESCAPES[char]);
}

/** Where a result goes. Skills go to their own page, not to a download page. */
export function itemHref(item) {
  if (item.type === 'plugin') return `/plugins/${encodeURIComponent(item.name)}/`;
  if (item.type === 'docs') return item.url || `/docs/${item.id.replace(/^docs\//, '')}/`;
  return `/skills/${encodeURIComponent(item.id)}/`;
}

export function itemTitle(item) {
  return item.type === 'plugin' && item.displayName ? item.displayName : item.name;
}

export function renderCard(item) {
  const title = escapeHtml(itemTitle(item));
  const installName = item.type === 'plugin' ? item.name : item.parent;
  // Docs are pages, not installables: no install command on their cards.
  const install =
    item.type === 'docs' || !installName
      ? ''
      : `<code>/plugin install ${escapeHtml(installName)}@${MARKETPLACE_ID}</code>`;

  const meta = [];
  if (item.type === 'skill' && item.parent) {
    meta.push(`<span>Provided by ${escapeHtml(item.parent)}</span>`);
  }
  if (item.type === 'docs') meta.push(`<span>Docs · ${escapeHtml(item.category)}</span>`);
  if (item.skillCount > 0) {
    meta.push(
      `<span data-count-provenance="entity-local">${Number(item.skillCount)} skills</span>`,
    );
  }

  return (
    `<div data-type="${escapeHtml(item.type)}" data-category="${escapeHtml(item.category)}"` +
    ` data-item-id="${escapeHtml(item.id)}" data-item-name="${title}"` +
    ` data-author-type="${escapeHtml(item.authorType || 'official')}">` +
    `<a class="pcard" href="${escapeHtml(itemHref(item))}">` +
    `<h3>${title}</h3>` +
    `<p>${escapeHtml(item.description || 'No description available')}</p>` +
    install +
    (meta.length ? `<small>${meta.join(' · ')}</small>` : '') +
    `</a></div>`
  );
}
