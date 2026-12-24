/** Website search for a query. The CLI has no search of its own. */
export function exploreUrl(query?: string): string {
  const base = 'https://tonsofskills.com/explore/';
  return query ? `${base}?q=${encodeURIComponent(query)}` : base;
}
