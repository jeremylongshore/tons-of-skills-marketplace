import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import {
  ARTIFACT_WORDS,
  CATEGORY_SERVICE,
  DEFAULT_SERVICE,
  SERVICES,
  artifactContext,
  contextParams,
  serviceForCategory,
} from '../src/lib/services-match.js';

const catalog = JSON.parse(
  readFileSync(new URL('../../.claude-plugin/marketplace.extended.json', import.meta.url), 'utf8'),
);

// The eight service pages on intentsolutions.io. A slug that is not one of these is a dead link.
const LIVE_SERVICES = [
  'agentic-engineering',
  'ai-coding-agent-enablement',
  'ai-governance-and-roi',
  'ai-workflows',
  'legacy-modernization',
  'legacy-rescue',
  'own-your-software',
  'systems-integration',
];

test('the service list is exactly the eight live service pages', () => {
  assert.deepEqual(Object.keys(SERVICES).sort(), LIVE_SERVICES);
  assert.ok(LIVE_SERVICES.includes(DEFAULT_SERVICE));
});

test('every mapped category is a real catalog category and points at a live service', () => {
  const categories = new Set(catalog.plugins.map((plugin) => plugin.category));
  for (const [category, service] of Object.entries(CATEGORY_SERVICE)) {
    assert.ok(categories.has(category), `${category} is not a catalog category`);
    assert.ok(LIVE_SERVICES.includes(service), `${category} maps to unknown service ${service}`);
  }
});

test('every catalog category resolves to a live service', () => {
  for (const plugin of catalog.plugins) {
    assert.ok(LIVE_SERVICES.includes(serviceForCategory(plugin.category)), plugin.category);
  }
  assert.equal(serviceForCategory('saas-packs'), 'systems-integration');
  assert.equal(serviceForCategory('no-such-category'), DEFAULT_SERVICE);
  assert.equal(serviceForCategory('constructor'), DEFAULT_SERVICE);
});

test('a plugin in the packs category is sent as a pack', () => {
  assert.deepEqual(artifactContext({ type: 'plugin', slug: 'supabase-pack', category: 'saas-packs' }), {
    type: 'pack',
    slug: 'supabase-pack',
    service: 'systems-integration',
  });
  assert.deepEqual(artifactContext({ type: 'skill', slug: 'threat-model', category: 'security' }), {
    type: 'skill',
    slug: 'threat-model',
    service: 'ai-governance-and-roi',
  });
});

test('every real plugin name is a slug the contact form accepts', () => {
  for (const plugin of catalog.plugins) {
    assert.notEqual(artifactContext({ type: 'plugin', slug: plugin.name, category: plugin.category }), null, plugin.name);
  }
});

test('an unusable artifact yields no context at all', () => {
  for (const bad of [
    undefined,
    {},
    { type: 'plugin' },
    { type: 'plugin', slug: 'Has Spaces' },
    { type: 'plugin', slug: 'a/b' },
    { type: 'plugin', slug: 'https://example.test' },
    { type: 'plugin', slug: 'x'.repeat(101) },
    { type: 'toString', slug: 'ok' },
  ]) {
    assert.equal(artifactContext(bad), null);
  }
  assert.deepEqual(Object.keys(ARTIFACT_WORDS).sort(), ['pack', 'plugin', 'post', 'skill']);
});

test('link parameters always name the source and carry a whole context or none', () => {
  assert.deepEqual(contextParams(null), { src: 'tos' });
  assert.deepEqual(contextParams({ type: 'pack', slug: 'supabase-pack', service: 'systems-integration' }), {
    src: 'tos',
    art: 'pack',
    slug: 'supabase-pack',
    svc: 'systems-integration',
  });
});
