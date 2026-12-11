// Sitemap construction. The sitemap is derived from the built site: a page is
// listed when, and only when, it was built and declares itself canonical.
// Nothing here knows the names of routes, so a route cannot be listed without
// existing or exist without being considered.

const XML_ENTITIES = Object.freeze({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&apos;',
});

export function escapeXml(value) {
  const text = String(value);
  for (const character of text) {
    const codePoint = character.codePointAt(0);
    const valid =
      codePoint === 0x09 ||
      codePoint === 0x0a ||
      codePoint === 0x0d ||
      (codePoint >= 0x20 && codePoint <= 0xd7ff) ||
      (codePoint >= 0xe000 && codePoint <= 0xfffd) ||
      (codePoint >= 0x10000 && codePoint <= 0x10ffff);
    if (!valid) throw new TypeError(`XML value contains forbidden code point U+${codePoint.toString(16)}`);
  }
  return text.replace(/[&<>"']/g, (character) => XML_ENTITIES[character]);
}

function attribute(tag, name) {
  const match = tag.match(new RegExp(`\\s${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`, 'i'));
  return match ? (match[1] ?? match[2]) : null;
}

// `&amp;` is decoded last. Decoding it first would turn `&amp;lt;` into `<` in two steps,
// which is not what the document says.
function decodeEntities(value) {
  return value
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&');
}

/**
 * What one built HTML document says about itself, read from its <head>.
 * @param {string} html
 */
export function readPageHead(html) {
  const end = html.search(/<\/head>/i);
  const head = end === -1 ? html : html.slice(0, end);
  let canonical = null;
  let ogUrl = null;
  let noindex = false;
  let redirect = false;
  for (const [tag] of head.matchAll(/<(?:link|meta)\b[^>]*>/gi)) {
    if (/^<link/i.test(tag)) {
      if ((attribute(tag, 'rel') ?? '').toLowerCase() === 'canonical') {
        canonical = decodeEntities(attribute(tag, 'href') ?? '');
      }
      continue;
    }
    const name = (attribute(tag, 'name') ?? '').toLowerCase();
    const property = (attribute(tag, 'property') ?? '').toLowerCase();
    const equiv = (attribute(tag, 'http-equiv') ?? '').toLowerCase();
    const content = attribute(tag, 'content') ?? '';
    if (name === 'robots' && /\bnoindex\b/i.test(content)) noindex = true;
    if (property === 'og:url') ogUrl = decodeEntities(content);
    if (equiv === 'refresh') redirect = true;
  }
  return { canonical, ogUrl, noindex, redirect };
}

/**
 * Sort every built page into: listed, or left out for a stated reason, or a
 * defect. A defect is a page that is neither a redirect nor marked noindex
 * and yet has no usable canonical, or whose og:url disagrees with it.
 *
 * @param {{ siteUrl: string, pages: Array<{ route: string, html: string }> }} input
 *   `route` is the served path with its trailing slash, for example "/explore/".
 */
export function classifyPages({ siteUrl, pages }) {
  const listed = [];
  const excluded = [];
  const defects = [];
  for (const { route, html } of pages) {
    const head = readPageHead(html);
    const self = `${siteUrl}${route}`;
    if (head.redirect) {
      excluded.push({ route, reason: 'redirect' });
      continue;
    }
    if (head.noindex) {
      excluded.push({ route, reason: 'noindex' });
      continue;
    }
    if (!head.canonical) {
      defects.push(`${route}: no canonical link`);
      continue;
    }
    if (head.ogUrl !== null && head.ogUrl !== head.canonical) {
      defects.push(`${route}: og:url ${head.ogUrl} differs from canonical ${head.canonical}`);
      continue;
    }
    if (head.canonical === self) {
      listed.push(route);
      continue;
    }
    if (head.canonical.startsWith(`${siteUrl}/`) || head.canonical === siteUrl) {
      defects.push(`${route}: canonical ${head.canonical} points at another URL on this site (expected ${self})`);
      continue;
    }
    excluded.push({ route, reason: `canonical elsewhere (${new URL(head.canonical).host})` });
  }
  listed.sort((a, b) => (a === '/' ? -1 : b === '/' ? 1 : a.localeCompare(b)));
  return { listed, excluded, defects };
}

/**
 * @param {{ siteUrl: string, routes: string[] }} input
 */
export function buildSitemap({ siteUrl, routes }) {
  const seen = new Set();
  const entries = [];
  for (const route of routes) {
    if (!route.startsWith('/') || !route.endsWith('/')) {
      throw new TypeError(`sitemap route must start and end with "/": ${JSON.stringify(route)}`);
    }
    if (seen.has(route)) throw new TypeError(`sitemap route listed twice: ${route}`);
    seen.add(route);
    const location = siteUrl + route.split('/').map(encodeURIComponent).join('/');
    entries.push(`  <url>\n    <loc>${escapeXml(location)}</loc>\n  </url>`);
  }
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${entries.join('\n')}
</urlset>
`;
}

/** @param {string} xml */
export function sitemapLocations(xml) {
  return [...xml.matchAll(/<loc>([^<]*)<\/loc>/g)].map((match) => decodeEntities(match[1]));
}
