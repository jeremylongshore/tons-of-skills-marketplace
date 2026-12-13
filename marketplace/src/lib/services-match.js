/**
 * Which Intent Solutions service fits what the visitor is looking at.
 *
 * A plugin or skill page knows its catalog category. This maps the category to the one service
 * on intentsolutions.io closest to that kind of work, so the block after the content names
 * something relevant instead of the same service on every page. It is a starting point for a
 * conversation, not a claim that the plugin needs the service.
 *
 * The link carries a small, fixed context (source, artifact type, artifact slug, service) that
 * intentsolutions.io shows the visitor on its contact form and sends with their request. The
 * names and rules here match that site's reader (intent-solutions-landing,
 * astro-site/src/lib/lead-context.mjs). Nothing else travels: no search text, no page URL.
 */

/** The services, keyed by their slug on intentsolutions.io, with the phrase a sentence can use. */
export const SERVICES = Object.freeze({
  'agentic-engineering': 'AI agents built into your product or operations',
  'ai-coding-agent-enablement': 'AI coding agents set up in your own repositories',
  'legacy-modernization': 'older applications modernized with AI agents',
  'ai-governance-and-roi': 'AI governance, evaluation and return-on-investment measurement',
  'ai-workflows': 'everyday operations work automated with AI',
  'systems-integration': 'your business systems connected so they work together',
  'own-your-software': 'rented software replaced with software you own',
  'legacy-rescue': 'legacy software rescued and made maintainable',
});

export const DEFAULT_SERVICE = 'ai-coding-agent-enablement';

/** Catalog category to service. A category not listed here gets DEFAULT_SERVICE. */
export const CATEGORY_SERVICE = Object.freeze({
  'saas-packs': 'systems-integration',
  'api-development': 'systems-integration',
  database: 'systems-integration',
  mcp: 'systems-integration',
  'ai-ml': 'agentic-engineering',
  'ai-agency': 'agentic-engineering',
  productivity: 'ai-workflows',
  'business-tools': 'ai-workflows',
  security: 'ai-governance-and-roi',
  analytics: 'ai-governance-and-roi',
  performance: 'legacy-modernization',
});

export function serviceForCategory(category) {
  return Object.hasOwn(CATEGORY_SERVICE, category) ? CATEGORY_SERVICE[category] : DEFAULT_SERVICE;
}

/** Artifact types the contact form understands, and the word a sentence uses for each. */
export const ARTIFACT_WORDS = Object.freeze({ plugin: 'plugin', skill: 'skill', pack: 'pack', post: 'post' });

const ARTIFACT_SLUG = /^[a-z0-9][a-z0-9._-]{0,99}$/;

/**
 * The context a page hands to a services link, or null when the page has no usable artifact.
 * A plugin in the saas-packs category is a pack. A slug the contact form would reject is not
 * sent at all, so a link never carries half a context.
 */
export function artifactContext({ type, slug, category } = {}) {
  if (!Object.hasOwn(ARTIFACT_WORDS, type) || typeof slug !== 'string' || !ARTIFACT_SLUG.test(slug)) {
    return null;
  }
  const artifactType = type === 'plugin' && category === 'saas-packs' ? 'pack' : type;
  return { type: artifactType, slug, service: serviceForCategory(category) };
}

/** Query parameters for a services link: always the source, plus the context when there is one. */
export function contextParams(context) {
  const params = { src: 'tos' };
  if (context) {
    params.art = context.type;
    params.slug = context.slug;
    params.svc = context.service;
  }
  return params;
}
