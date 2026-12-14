import { test, expect, type Page } from '@playwright/test';

/**
 * Search, filter and history contract for /explore/ and /skills/.
 *
 * - The first page of results is in the HTML; no catalog data is downloaded
 *   until the visitor searches, filters or asks for more.
 * - Every filter, the query and the number of cards shown live in the URL.
 * - A deliberate change adds a history entry, so Back undoes it.
 * - No control is clipped or pushes the page sideways at any release width.
 */

const WIDTHS = [320, 390, 768, 1024, 1366, 1920];
const cards = (page: Page) => page.locator('.pcard');
const param = (page: Page, key: string) => new URL(page.url()).searchParams.get(key);

function dataRequests(page: Page) {
  const seen: string[] = [];
  page.on('request', (request) => {
    const { pathname } = new URL(request.url());
    if (pathname.startsWith('/data/')) seen.push(pathname);
  });
  return seen;
}

test.describe('explore', () => {
  test('the first page and the search label are in the HTML without JavaScript', async ({ browser }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto('/explore/');
    await expect(cards(page)).toHaveCount(60);
    await expect(page.getByLabel('Search plugins, skills and docs')).toBeVisible();
    await expect(page.locator('noscript')).toHaveCount(1);
    await context.close();
  });

  test('no catalog data is downloaded until the visitor interacts, and then only the small index', async ({ page }) => {
    const seen = dataRequests(page);
    await page.goto('/explore/');
    await page.waitForLoadState('networkidle');
    expect(seen).toEqual([]);

    await page.locator('#main-search').fill('terraform');
    await expect.poll(() => seen).toContain('/data/explore-index.json');
    await expect(cards(page).first()).toBeVisible();
    await expect(page.locator('#results-info')).toHaveText(/Showing \d+ of [\d,]+ items/);
    expect(seen).not.toContain('/data/unified-search-index.json');
    expect(seen).not.toContain('/data/skills-catalog.json');
  });

  test('query and filters go to the URL, and Back undoes them one at a time', async ({ page }) => {
    await page.goto('/explore/');
    await page.locator('#main-search').fill('docker');
    await expect.poll(() => param(page, 'q')).toBe('docker');
    // Leaving the field ends the typing session, so the next change is its own entry.
    await page.locator('#main-search').blur();

    await page.locator('.type-btn[data-type="plugin"]').click();
    await expect.poll(() => param(page, 'type')).toBe('plugin');
    await expect(page.locator('#results-grid > [data-type="skill"]')).toHaveCount(0);

    await page.locator('#sort-filter').selectOption('a-z');
    await expect.poll(() => param(page, 'sort')).toBe('a-z');

    await page.goBack();
    await expect.poll(() => param(page, 'sort')).toBeNull();
    await expect(page.locator('#sort-filter')).toHaveValue('relevance');
    expect(param(page, 'type')).toBe('plugin');

    await page.goBack();
    await expect.poll(() => param(page, 'type')).toBeNull();
    await expect(page.locator('.type-btn[data-type="all"]')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('#main-search')).toHaveValue('docker');

    await page.goBack();
    await expect.poll(() => new URL(page.url()).search).toBe('');
    await expect(page.locator('#main-search')).toHaveValue('');
    await expect(cards(page)).toHaveCount(60);

    await page.goForward();
    await expect(page.locator('#main-search')).toHaveValue('docker');
  });

  test('typing a query adds one history entry, not one per keystroke', async ({ page }) => {
    await page.goto('/');
    await page.goto('/explore/');
    await page.locator('#main-search').pressSequentially('kubernetes', { delay: 20 });
    await expect.poll(() => param(page, 'q')).toBe('kubernetes');
    await page.goBack();
    await expect.poll(() => new URL(page.url()).pathname + new URL(page.url()).search).toBe('/explore/');
    await page.goBack();
    await expect.poll(() => new URL(page.url()).pathname).toBe('/');
  });

  test('a shared link restores every control and the result set', async ({ page }) => {
    await page.goto('/explore/?q=security&type=skill&category=security&tool=Bash&sort=a-z');
    await expect(page.locator('#main-search')).toHaveValue('security');
    await expect(page.locator('#category-filter')).toHaveValue('security');
    await expect(page.locator('#tool-filter')).toHaveValue('Bash');
    await expect(page.locator('#sort-filter')).toHaveValue('a-z');
    await expect(page.locator('.type-btn[data-type="skill"]')).toHaveAttribute('aria-pressed', 'true');
    // A filter that lives under "More filters" opens the disclosure so it is visible.
    await expect(page.locator('#more-filters')).toHaveAttribute('open', '');
    await expect(cards(page).first()).toBeVisible();
    await expect(page.locator('#results-grid > :not([data-type="skill"])')).toHaveCount(0);
    await expect(page.locator('#results-grid > :not([data-category="security"])')).toHaveCount(0);
  });

  test('"Show more" is kept in the URL and restored on reload', async ({ page }) => {
    await page.goto('/explore/');
    await page.locator('#results-more-btn').click();
    await expect(cards(page)).toHaveCount(120);
    await expect.poll(() => param(page, 'shown')).toBe('120');
    await page.reload();
    await expect(cards(page)).toHaveCount(120);
  });

  test('a skill result opens the skill page', async ({ page }) => {
    await page.goto('/explore/?type=skill&q=terraform');
    const link = page.locator('#results-grid > [data-type="skill"] a.pcard').first();
    await expect(link).toHaveAttribute('href', /^\/skills\/[^/]+\/$/);
  });

  test('the result count is announced, and partial matches are labelled', async ({ page }) => {
    await page.goto('/explore/');
    await expect(page.locator('#results-status')).toHaveAttribute('role', 'status');
    // The grid itself must not be a live region: it would read out every card.
    await expect(page.locator('#results-grid')).not.toHaveAttribute('aria-live', /.*/);

    await page.locator('#main-search').fill('terraform');
    await expect(page.locator('#results-status')).toHaveText(/^\d+ of [\d,]+ items for “terraform”\.$/);
    await expect(page.locator('#results-note')).toBeHidden();

    await page.locator('#main-search').fill('terraform qxjvqxjvqxjv');
    await expect(page.locator('#results-note')).toHaveText(/match any of them/);

    await page.locator('#main-search').fill('qxjvqxjvqxjv');
    await expect(page.locator('#results-status')).toHaveText('No items match “qxjvqxjvqxjv”.');
    await expect(page.locator('.no-results')).toBeVisible();
  });

  test('"/" and Ctrl+K focus the search field', async ({ page }) => {
    await page.goto('/explore/');
    await page.locator('#results-more-btn').focus();
    await page.keyboard.press('/');
    await expect(page.locator('#main-search')).toBeFocused();
    await expect(page.locator('#main-search')).toHaveValue('');
    await page.locator('#results-more-btn').focus();
    await page.keyboard.press('Control+k');
    await expect(page.locator('#main-search')).toBeFocused();
  });

  test('a failed catalog request says so and recovers on retry', async ({ page }) => {
    await page.route('**/data/explore-index.json', (route) => route.abort('failed'));
    await page.goto('/explore/');
    await page.locator('.type-btn[data-type="docs"]').click();
    await expect(page.locator('#results-note')).toContainText('could not be loaded');
    // The server-rendered page stays usable while the catalog is unavailable.
    await expect(cards(page)).toHaveCount(60);

    await page.unroute('**/data/explore-index.json');
    await page.locator('[data-action="retry-catalog"]').click();
    await expect(page.locator('#results-grid > [data-type="docs"]').first()).toBeVisible();
    await expect(page.locator('#results-grid > :not([data-type="docs"])')).toHaveCount(0);
    await expect(page.locator('#results-note')).toBeHidden();
  });
});

test.describe('skills', () => {
  test('filters live in the URL, Back restores them, and only skills are listed', async ({ page }) => {
    const seen = dataRequests(page);
    await page.goto('/skills/');
    await page.waitForLoadState('networkidle');
    expect(seen).toEqual([]);
    await expect(cards(page)).toHaveCount(60);

    await page.locator('#tool-filter').selectOption('WebSearch');
    await expect.poll(() => param(page, 'tool')).toBe('WebSearch');
    await expect(page.locator('#results-count')).toHaveText(/Showing \d+ of [\d,]+ skills/);
    await expect(page.locator('#skills-grid > :not([data-type="skill"])')).toHaveCount(0);
    expect(seen).toEqual(['/data/explore-index.json']);

    await page.locator('#search-input').fill('research');
    await expect.poll(() => param(page, 'q')).toBe('research');

    await page.goBack();
    await expect.poll(() => param(page, 'q')).toBeNull();
    expect(param(page, 'tool')).toBe('WebSearch');
    await page.goBack();
    await expect.poll(() => new URL(page.url()).search).toBe('');
    await expect(page.locator('#tool-filter')).toHaveValue('');
  });

  test('a shared link restores the controls', async ({ page }) => {
    await page.goto('/skills/?q=deploy&category=devops');
    await expect(page.locator('#search-input')).toHaveValue('deploy');
    await expect(page.locator('#category-filter')).toHaveValue('devops');
    await expect(cards(page).first()).toBeVisible();
    await expect(page.locator('#skills-grid > :not([data-category="devops"])')).toHaveCount(0);
  });
});

for (const target of [
  { url: '/explore/', bar: '.filters-bar', open: '#more-filters > summary' },
  { url: '/skills/', bar: '.filters-section', open: null },
]) {
  test(`${target.url} filter controls fit at every release width`, async ({ page }) => {
    for (const width of WIDTHS) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(target.url);
      if (target.open) await page.locator(target.open).click();

      const report = await page.evaluate((bar) => {
        const viewport = document.documentElement.clientWidth;
        const problems: string[] = [];
        if (document.documentElement.scrollWidth > viewport) {
          problems.push(`page scrolls sideways: ${document.documentElement.scrollWidth} > ${viewport}`);
        }
        for (const el of document.querySelectorAll(`${bar} select, ${bar} input, ${bar} button, ${bar} summary`)) {
          const box = el.getBoundingClientRect();
          if (box.width === 0) continue;
          const name = el.id || el.textContent!.trim().slice(0, 24);
          if (box.left < -0.5 || box.right > viewport + 0.5) {
            problems.push(`${name}: ${Math.round(box.left)}–${Math.round(box.right)} outside ${viewport}`);
          }
          if (box.height < 24 || box.width < 24) {
            problems.push(`${name}: target ${Math.round(box.width)}×${Math.round(box.height)} under 24px`);
          }
        }
        return problems;
      }, target.bar);
      expect(report, `width ${width}`).toEqual([]);
    }
  });
}

test('no filter option is long enough to break a control', async ({ page }) => {
  for (const url of ['/explore/', '/skills/']) {
    await page.goto(url);
    const longest = await page.evaluate(() =>
      Math.max(...[...document.querySelectorAll('select option')].map((o) => o.textContent!.length)),
    );
    // The longest tool option was 217 characters before tools were grouped into families.
    expect(longest, url).toBeLessThanOrEqual(48);
  }
});
