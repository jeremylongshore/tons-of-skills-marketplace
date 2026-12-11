/**
 * Links from Tons of Skills to Intent Solutions services.
 *
 * Every outbound services link is built here so each one carries the same
 * UTM source and campaign, and differs only in `utm_medium` (where on this
 * site the link sits). Umami on intentsolutions.io reads the UTM; the
 * `data-services-cta` attribute on each link feeds the `services_click`
 * event sent by public/scripts/analytics.js on this site.
 */
const SITE = 'https://intentsolutions.io';

export type ServicesPlacement =
  | 'detail_cta'
  | 'cross_property'
  | 'nav'
  | 'partner_strip'
  | 'footer'
  | 'hero'
  | 'blog_end'
  | 'docs_end'
  | 'sponsor';

/**
 * Build an intentsolutions.io URL tagged as coming from this site. `content`
 * (utm_content) tells two links in the same placement apart.
 */
export function servicesUrl(path: string, placement: ServicesPlacement, content?: string): string {
  const url = new URL(path, SITE);
  url.searchParams.set('utm_source', 'tonsofskills');
  url.searchParams.set('utm_medium', placement);
  url.searchParams.set('utm_campaign', 'services');
  if (content) url.searchParams.set('utm_content', content);
  return url.toString();
}

export const SERVICES_PATH = '/services/';
export const CODING_AGENTS_PATH = '/services/ai-coding-agent-enablement/';
export const REQUEST_PATH = '/contact/?door=outcome';
export const ASSESSMENT_PATH = '/assessment/';
