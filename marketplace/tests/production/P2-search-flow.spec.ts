import { test, expect, type Page } from '@playwright/test';

/**
 * P2: Search Flow — Tests search from homepage through explore page results
 */

/**
 * The explore page renders its first page of results at build time and loads
 * the same-origin /data/explore-index.json plus its search engine on the
 * first interaction. The grid carries aria-busy="true" only while that load
 * is in flight, so aria-busy="false" is the deterministic "ready" signal.
 */
async function waitForSearchIndex(page: Page): Promise<void> {
  await page.locator('#results-grid[aria-busy="false"]').waitFor({ timeout: 20_000 });
}

// A search narrows the list, so the shown count is below the total.
const RESULTS_INFO_PATTERN = /Showing [\d,]+ of [\d,]+ items/;

test.describe('P2: Search Flow', () => {
  // The homepage has led with a search box since 2026-12-11. Submitting it lands on Explore
  // with the query applied.
  test('Homepage search reaches explore with the query applied', async ({ page }) => {
    await page.goto('/');

    await page.locator('#home-search-input').fill('security');
    await Promise.all([
      page.waitForURL(/\/explore\/\?q=security$/),
      page.locator('button.home-search-submit').click(),
    ]);

    await expect(page.locator('.hero-search-input').first()).toHaveValue('security');
  });

  test('Explore page search input is functional', async ({ page }) => {
    await page.goto('/explore');

    const searchInput = page.locator('.hero-search-input').first();
    await expect(searchInput).toBeVisible();

    await searchInput.fill('security');
    await expect(searchInput).toHaveValue('security');
  });

  test('Search returns results for known plugin', async ({ page }) => {
    await page.goto('/explore');
    await waitForSearchIndex(page);

    const searchInput = page.locator('.hero-search-input').first();
    await searchInput.fill('prettier');

    // Should have at least one result card visible — scoped to the results
    // grid so the (mobile-hidden) header nav links can never satisfy this
    const resultCards = page
      .locator('#results-grid')
      .locator('a[href*="/plugins/"], a[href*="/skills/"]');
    await expect(resultCards.first()).toBeVisible({ timeout: 10_000 });
    await expect.poll(() => resultCards.count(), { timeout: 10_000 }).toBeGreaterThan(0);

    // Secondary signal: the client-side render updated the results counter
    await expect(page.locator('#results-info')).toHaveText(RESULTS_INFO_PATTERN);
  });

  test('Search returns results for known skill', async ({ page }) => {
    await page.goto('/explore');
    await waitForSearchIndex(page);

    const searchInput = page.locator('.hero-search-input').first();
    await searchInput.fill('genkit');

    // Scoped to the results grid so the (mobile-hidden) header nav /cowork
    // link can never satisfy this
    const resultCards = page
      .locator('#results-grid')
      .locator('a[href*="/plugins/"], a[href*="/skills/"], a[href*="/cowork"]');
    await expect(resultCards.first()).toBeVisible({ timeout: 10_000 });
    await expect.poll(() => resultCards.count(), { timeout: 10_000 }).toBeGreaterThan(0);

    // Secondary signal: the client-side render updated the results counter
    await expect(page.locator('#results-info')).toHaveText(RESULTS_INFO_PATTERN);
  });

  test('Empty search query shows no-results state gracefully', async ({ page }) => {
    await page.goto('/explore');
    await waitForSearchIndex(page);

    const searchInput = page.locator('.hero-search-input').first();
    await searchInput.fill('xyznonexistent999zzz');

    // Page should not crash — the results counter still renders
    await expect(page.locator('#results-info')).toHaveText(RESULTS_INFO_PATTERN);
    await expect(page).toHaveTitle(/Explore/);
  });

  test('Search results link to valid pages', async ({ page }) => {
    await page.goto('/explore');
    await waitForSearchIndex(page);

    const searchInput = page.locator('.hero-search-input').first();
    await searchInput.fill('security');

    // Scoped to the results grid so the (mobile-hidden) header nav /cowork
    // link can never satisfy this
    const firstResult = page
      .locator('#results-grid')
      .locator('a[href*="/plugins/"], a[href*="/skills/"], a[href*="/cowork"]')
      .first();
    await expect(firstResult).toBeVisible({ timeout: 10_000 });

    // Secondary signal: the client-side render updated the results counter
    await expect(page.locator('#results-info')).toHaveText(RESULTS_INFO_PATTERN);

    const href = await firstResult.getAttribute('href');
    expect(href).toBeTruthy();

    await firstResult.click();
    await page.waitForLoadState('networkidle');
    // Should land on a valid page (not 404)
    const title = await page.title();
    expect(title).not.toContain('404');
  });
});
