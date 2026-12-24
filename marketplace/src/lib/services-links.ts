/**
 * Links from Tons of Skills to Intent Solutions services.
 *
 * Every outbound services link is built here so each one carries the same
 * UTM source and campaign, and differs only in `utm_medium` (where on this
 * site the link sits). Umami on intentsolutions.io reads the UTM; the
 * `data-services-cta` attribute on each link feeds the `services_click`
 * event sent by public/scripts/analytics.js on this site.
 */
import { artifactContext, contextParams, SERVICES, DEFAULT_SERVICE } from './services-match.js';

const SITE = 'https://intentsolutions.io';

export type ServicesPlacement =
  | 'nav_teams'
  | 'footer'
  | 'about'
  | 'home_band'
  | 'detail_teams'
  | 'docs_end'
  | 'blog_end'
  | 'sponsor';

export interface ArtifactInput {
  type: 'plugin' | 'skill' | 'post';
  slug: string;
  category?: string;
}

export interface ServicesContext {
  type: string;
  slug: string;
  service: string;
}

/** What a page knows about itself, in the form a services link carries. Null when unusable. */
export function contextFor(artifact?: ArtifactInput): ServicesContext | null {
  return artifact ? artifactContext(artifact) : null;
}

/** The phrase for a service slug, for use inside a sentence. */
export function servicePhrase(service: string): string {
  return (SERVICES as Record<string, string>)[service] ?? (SERVICES as Record<string, string>)[DEFAULT_SERVICE];
}

export function servicePath(service: string): string {
  return `/services/${service}/`;
}

/**
 * Build an intentsolutions.io URL tagged as coming from this site. `content`
 * (utm_content) tells two links in the same placement apart. Every link says
 * which site it came from (`src`); a link from a plugin, skill or post page
 * also says which one and which service was matched (see services-match.js).
 */
export function servicesUrl(
  path: string,
  placement: ServicesPlacement,
  content?: string,
  context?: ServicesContext | null,
): string {
  const url = new URL(path, SITE);
  url.searchParams.set('utm_source', 'tonsofskills');
  url.searchParams.set('utm_medium', placement);
  url.searchParams.set('utm_campaign', 'services');
  if (content) url.searchParams.set('utm_content', content);
  for (const [key, value] of Object.entries(contextParams(context ?? null))) {
    url.searchParams.set(key, value as string);
  }
  return url.toString();
}

export const SERVICES_PATH = '/services/';
export const CODING_AGENTS_PATH = '/services/ai-coding-agent-enablement/';
export const REQUEST_PATH = '/contact/?door=outcome';
export const ASSESSMENT_PATH = '/assessment/';
