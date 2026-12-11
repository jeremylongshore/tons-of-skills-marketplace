/**
 * Give every <pre> and <table> in rendered Markdown a tabindex. Both are styled
 * to scroll sideways when wide, and a scrolling region must be reachable from
 * the keyboard (axe scrollable-region-focusable, WCAG 2.1.1). Applied where
 * Markdown is injected with set:html, which bypasses component markup.
 */
export function focusableScrollers(html: string): string {
  return html.replace(/<(pre|table)(?=[\s>])(?![^>]*\btabindex=)/g, '<$1 tabindex="0"');
}
