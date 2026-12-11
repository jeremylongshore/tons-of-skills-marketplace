import { test, expect, type Page } from '@playwright/test';

/**
 * The link from a plugin, skill or post to Intent Solutions carries what the visitor was looking
 * at and which service was matched, in the form the contact form on intentsolutions.io reads
 * (src, art, slug, svc). Nothing else travels, and no event records what a visitor typed.
 */

const params = (href: string | null) => Object.fromEntries(new URL(href ?? '').searchParams);

async function recordEvents(page: Page) {
  await page.evaluate(() => {
    const events: unknown[] = [];
    Object.assign(window, { __events: events });
    (window as any).trackEvent = (name: string, data: unknown) => events.push([name, data]);
    // Stay on the page: the click is still delivered to the site's own listener.
    document.addEventListener('click', (event) => event.preventDefault(), true);
  });
}

test.describe('services handoff', () => {
  test('a plugin page names the matched service and hands over its context', async ({ page }) => {
    await page.goto('/plugins/git-commit-smart/');
    const block = page.locator('aside.teams-fit');
    await expect(block).toContainText('If this plugin is one piece of a bigger job');

    const service = block.locator('a[data-services-cta="detail_teams_service"]');
    await expect(service).toHaveText('AI coding agents set up in your own repositories');
    const serviceUrl = new URL((await service.getAttribute('href'))!);
    expect(serviceUrl.origin + serviceUrl.pathname).toBe('https://intentsolutions.io/services/ai-coding-agent-enablement/');
    expect(params(serviceUrl.href)).toMatchObject({
      src: 'tos',
      art: 'plugin',
      slug: 'git-commit-smart',
      svc: 'ai-coding-agent-enablement',
      utm_source: 'tonsofskills',
    });

    const request = block.locator('a[data-services-cta="detail_teams"]');
    const requestUrl = new URL((await request.getAttribute('href'))!);
    expect(requestUrl.pathname).toBe('/contact/');
    expect(params(requestUrl.href)).toMatchObject({
      door: 'outcome',
      src: 'tos',
      art: 'plugin',
      slug: 'git-commit-smart',
      svc: 'ai-coding-agent-enablement',
    });
  });

  test('a pack page is sent as a pack and matched to systems integration', async ({ page }) => {
    await page.goto('/plugins/supabase-pack/');
    const block = page.locator('aside.teams-fit');
    await expect(block).toContainText('If this pack is one piece of a bigger job');
    const service = block.locator('a[data-services-cta="detail_teams_service"]');
    await expect(service).toHaveText('your business systems connected so they work together');
    expect(new URL((await service.getAttribute('href'))!).pathname).toBe('/services/systems-integration/');
    expect(params(await service.getAttribute('href'))).toMatchObject({
      art: 'pack',
      slug: 'supabase-pack',
      svc: 'systems-integration',
    });
  });

  test('a skill page hands over the skill', async ({ page }) => {
    await page.goto('/skills/cursor-advanced-composer/');
    const request = page.locator('aside.teams-fit a[data-services-cta="detail_teams"]');
    expect(params(await request.getAttribute('href'))).toMatchObject({
      src: 'tos',
      art: 'skill',
      slug: 'cursor-advanced-composer',
    });
    expect(params(await request.getAttribute('href')).svc).toMatch(/^[a-z-]+$/);
  });

  test('a docs page names only the source', async ({ page }) => {
    await page.goto('/docs/getting-started/installation/');
    const request = page.locator('aside.teams-fit a[data-services-cta="docs_end"]');
    const sent = params(await request.getAttribute('href'));
    expect(sent.src).toBe('tos');
    expect(sent).not.toHaveProperty('art');
    expect(sent).not.toHaveProperty('slug');
    expect(sent).not.toHaveProperty('svc');
  });

  test('no services link anywhere on a page carries a page URL or free text', async ({ page }) => {
    await page.goto('/plugins/supabase-pack/');
    const hrefs = await page.locator('a[data-services-cta]').evaluateAll((links) =>
      links.map((link) => (link as HTMLAnchorElement).href),
    );
    expect(hrefs.length).toBeGreaterThan(3);
    const allowed = new Set(['door', 'src', 'art', 'slug', 'svc', 'utm_source', 'utm_medium', 'utm_campaign', 'utm_content']);
    for (const href of hrefs) {
      for (const [key, value] of new URL(href).searchParams) {
        expect(allowed.has(key), `${key} in ${href}`).toBe(true);
        expect(value, `${key} in ${href}`).toMatch(/^[A-Za-z0-9._-]+$/);
      }
    }
  });

  test('a services click reports the matched service and the kind of page', async ({ page }) => {
    await page.goto('/plugins/supabase-pack/');
    await recordEvents(page);
    await page.locator('aside.teams-fit a[data-services-cta="detail_teams"]').click();
    expect(await page.evaluate(() => (window as any).__events)).toEqual([
      [
        'services_click',
        { placement: 'detail_teams', page_type: 'plugins', service: 'systems-integration', artifact_type: 'pack' },
      ],
    ]);
  });

  test('opening a search result reports its kind and position, never the search text', async ({ page }) => {
    await page.goto('/explore/?q=docker');
    await expect(page.locator('#results-grid [data-item-id]').first()).toBeVisible();
    await expect(page.locator('#results-grid')).toHaveAttribute('aria-busy', 'false');
    await recordEvents(page);
    const second = page.locator('#results-grid [data-item-id]').nth(1);
    const expected = {
      item_type: await second.getAttribute('data-type'),
      category: await second.getAttribute('data-category'),
      position: 2,
      searched: 'yes',
      page_type: 'explore',
    };
    await second.locator('a.pcard').click();
    const events = await page.evaluate(() => (window as any).__events);
    expect(events).toEqual([['result_opened', expected]]);
    expect(JSON.stringify(events)).not.toContain('docker');
  });
});
