import { test, expect } from '@playwright/test';

// /explore/ and /skills/ render results a page at a time. Rendering the whole
// catalogue (3,000+ cards, ~24,000 elements) made both pages slow to settle.
// These checks pin the paging contract: a first page, a working "Show more"
// that moves focus to the first new card, and search over every item.
const PAGES = [
  { url: '/explore/', more: '#results-more', button: '#results-more-btn', search: '#main-search' },
  { url: '/skills/', more: '#skills-more', button: '#skills-more-btn', search: '#search-input' },
];

for (const pg of PAGES) {
  test.describe(`results paging on ${pg.url}`, () => {
    test('renders one page, then appends the next and focuses it', async ({ page }) => {
      await page.goto(pg.url);
      const button = page.locator(pg.button);
      await expect(button).toBeVisible({ timeout: 15000 });

      const cards = page.locator('.pcard');
      const first = await cards.count();
      expect(first).toBeGreaterThan(0);
      expect(first).toBeLessThanOrEqual(120);

      await button.click();
      await expect.poll(() => cards.count()).toBeGreaterThan(first);
      await expect(cards.nth(first)).toBeFocused();
    });

    test('search covers the whole catalogue and hides "Show more" when all matches fit', async ({ page }) => {
      await page.goto(pg.url);
      await expect(page.locator(pg.button)).toBeVisible({ timeout: 15000 });
      await page.fill(pg.search, 'terraform');
      await expect(page.locator(pg.more)).toBeHidden();
      await expect.poll(() => page.locator('.pcard').count()).toBeGreaterThan(0);
    });
  });
}
