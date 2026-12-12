import { test, expect } from '@playwright/test';

/**
 * P8: SEO & Meta — Validates meta tags, Open Graph, and canonical URLs
 */

test.describe('P8: SEO & Meta', () => {
  const pages = [
    { path: '/', name: 'Homepage' },
    { path: '/explore', name: 'Explore' },
    { path: '/cowork', name: 'Cowork' },
    { path: '/skills/', name: 'Skills' },
    { path: '/plugins/', name: 'Plugins' },
  ];

  for (const pg of pages) {
    test(`${pg.name} has meta description`, async ({ page }) => {
      await page.goto(pg.path);

      const metaDesc = page.locator('meta[name="description"]');
      const content = await metaDesc.getAttribute('content');
      expect(content).toBeTruthy();
      expect(content!.length).toBeGreaterThan(20);
    });
  }

  test('Homepage has Open Graph tags', async ({ page }) => {
    await page.goto('/');

    const ogTitle = await page.locator('meta[property="og:title"]').getAttribute('content');
    expect(ogTitle).toBeTruthy();

    const ogDesc = await page.locator('meta[property="og:description"]').getAttribute('content');
    expect(ogDesc).toBeTruthy();

    const ogType = await page.locator('meta[property="og:type"]').getAttribute('content');
    expect(ogType).toBeTruthy();
  });

  for (const pg of pages) {
    test(`${pg.name} declares one canonical URL that og:url agrees with`, async ({ page }) => {
      await page.goto(pg.path);
      // A missing or empty canonical is a failure, not a pass.
      const canonical = page.locator('link[rel="canonical"]');
      await expect(canonical).toHaveCount(1);
      const href = await canonical.getAttribute('href');
      expect(href).toMatch(/^https:\/\/tonsofskills\.com\/([^?#]*\/)?$/);
      expect(await page.locator('meta[property="og:url"]').getAttribute('content')).toBe(href);
    });
  }

  test('Sitemap is served, lists canonical URLs only, and omits retired routes', async ({ request }) => {
    const response = await request.get('https://tonsofskills.com/sitemap.xml', { failOnStatusCode: false });
    expect(response.status()).toBe(200);
    const locations = [...(await response.text()).matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
    expect(locations.length).toBeGreaterThan(2800);
    expect(locations).toContain('https://tonsofskills.com/');
    expect(locations.filter((location) => !/^https:\/\/tonsofskills\.com\/([^?#]*\/)?$/.test(location))).toEqual([]);
    expect(locations.filter((location) => location.includes('/verification'))).toEqual([]);
  });

  test('Robots.txt is served and names the sitemap', async ({ request }) => {
    const response = await request.get('https://tonsofskills.com/robots.txt', { failOnStatusCode: false });
    // A 404 here is a failure: crawlers would get no sitemap pointer.
    expect(response.status()).toBe(200);
    expect(await response.text()).toContain('Sitemap: https://tonsofskills.com/sitemap.xml');
  });

  test('No pages reference the retired legacy domain in meta', async ({ page }) => {
    const retiredDomain = ['claudecode', 'plugins.io'].join('');
    await page.goto('/');

    const allMeta = page.locator('meta');
    const count = await allMeta.count();

    for (let i = 0; i < count; i++) {
      const content = await allMeta.nth(i).getAttribute('content');
      if (content) {
        expect(content.toLowerCase()).not.toContain(retiredDomain);
      }
    }

    // Check canonical too
    const canonical = page.locator('link[rel="canonical"]');
    const canonicalCount = await canonical.count();
    for (let i = 0; i < canonicalCount; i++) {
      const href = await canonical.nth(i).getAttribute('href');
      if (href) {
        expect(href.toLowerCase()).not.toContain(retiredDomain);
      }
    }
  });
});
