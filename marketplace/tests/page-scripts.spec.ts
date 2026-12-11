import { expect, test, type Page } from '@playwright/test';

// Behavior of the page- and component-scoped scripts that moved from
// is:inline <script> blocks to bundled modules, so script-src can drop
// 'unsafe-inline' (bead claude-i076). Each test exercises one script and
// passes on both the inline and the bundled build.

async function recordClipboard(page: Page) {
  await page.addInitScript(() => {
    (window as unknown as { __copied: string[] }).__copied = [];
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: {
        writeText: (text: string) => {
          (window as unknown as { __copied: string[] }).__copied.push(text);
          return Promise.resolve();
        },
      },
    });
  });
}

test.describe('page scripts', () => {
  test('skill page: Copy button copies the install command', async ({ page }) => {
    await recordClipboard(page);
    await page.goto('/skills/');
    const href = await page.locator('.skills-grid a[href^="/skills/"]').first().getAttribute('href');
    await page.goto(href!);
    const btn = page.locator('.install-steps .copy-btn[data-step="install"]');
    const text = await btn.getAttribute('data-copy');
    expect(text).toMatch(/^\/plugin install \S+@claude-code-plugins-plus$/);
    await expect(page.locator('.install-steps [data-install-primary]')).toHaveText(text!);
    await btn.click();
    await expect(btn).toHaveText('Copied');
    expect(await page.evaluate(() => (window as unknown as { __copied: string[] }).__copied)).toEqual([text]);
  });

  test('cowork: plugin search filters the list and updates the count', async ({ page }) => {
    await page.goto('/cowork/');
    const items = page.locator('#plugin-list .plugin-item');
    const total = await items.count();
    expect(total).toBeGreaterThan(1);
    const name = await items.first().getAttribute('data-name');
    await page.locator('#plugin-search').fill(name!);
    await expect(page.locator('#plugin-count')).toContainText('Showing');
    await expect(page.locator('#plugin-count')).not.toContainText(`Showing all`);
    const visible = await items.evaluateAll((els) => els.filter((e) => (e as HTMLElement).style.display !== 'none').length);
    expect(visible).toBeGreaterThan(0);
    expect(visible).toBeLessThan(total);
  });

  test('cowork: download button shows the download toast', async ({ page }) => {
    await page.route('**/downloads/**', (route) => route.abort());
    await page.goto('/cowork/');
    const btn = page.locator('.download-btn[data-category]').first();
    const category = await btn.getAttribute('data-category');
    // Fire the click without following the download link.
    await btn.evaluate((a) => a.addEventListener('click', (e) => e.preventDefault(), { once: true }));
    await btn.click();
    await expect(page.getByText(`Downloading ${category} pack...`)).toBeVisible();
  });

  test('community: contributor card expands and collapses', async ({ page }) => {
    await page.goto('/community/');
    // The disclosure state lives on the card's header button, not the card:
    // the card holds plugin links, so it must not itself be a control.
    const card = page.locator('.contributor-card').first();
    const toggle = card.locator('.contributor-toggle');
    await card.scrollIntoViewIfNeeded();
    const before = await toggle.getAttribute('aria-expanded');
    await card.locator('.contributor-name').click();
    await expect(toggle).toHaveAttribute('aria-expanded', before === 'true' ? 'false' : 'true');
    await toggle.press('Enter');
    await expect(toggle).toHaveAttribute('aria-expanded', before === 'true' ? 'true' : 'false');
  });

  test('collections: killer skill card opens its link', async ({ page, context }) => {
    await page.goto('/collections/');
    const card = page.locator('.killer-card');
    const href = await card.getAttribute('data-href');
    const external = (await card.getAttribute('data-external')) === 'true';
    await context.route(
      (url) => url.hostname === 'github.com',
      (route) => route.fulfill({ status: 200, body: 'ok' }),
    );
    if (external) {
      const popup = context.waitForEvent('page');
      await card.locator('.killer-headline').click();
      expect((await popup).url()).toBe(href);
    } else {
      await card.locator('.killer-headline').click();
      await expect(page).toHaveURL(new RegExp(href!.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
    }
  });

  test('explore: Favorites shows the bookmarks BookmarkManager loaded', async ({ page }) => {
    await page.goto('/explore/');
    const first = page.locator('[data-item-id]').first();
    await expect(first).toBeVisible();
    const id = await first.getAttribute('data-item-id');
    await page.evaluate((fav) => localStorage.setItem('plugin-favorites', JSON.stringify([fav])), id);
    await page.reload();
    await expect(page.locator('[data-item-id]').first()).toBeVisible();
    expect(await page.evaluate(() => (window as unknown as { BookmarkManager: { getAll(): string[] } }).BookmarkManager.getAll())).toEqual([id]);
    await page.locator('#favorites-btn').click();
    await expect(page.locator('[data-item-id]')).toHaveCount(1);
    await expect(page.locator('[data-item-id]').first()).toHaveAttribute('data-item-id', id!);
  });

  for (const path of ['/explore/', '/skills/']) {
    test(`${path} search works when a third-party CDN is unavailable`, async ({ page }) => {
      // Refuse the former runtime dependency before navigation: a CDN outage
      // must not prevent the page module from loading its same-origin index.
      await page.route('https://cdn.jsdelivr.net/**', (route) => route.abort('failed'));
      const cdn: string[] = [];
      page.on('request', (r) => {
        if (new URL(r.url()).hostname === 'cdn.jsdelivr.net') cdn.push(r.url());
      });
      await page.goto(path);
      await page.waitForLoadState('networkidle');
      const search = page.locator(path === '/explore/' ? '#main-search' : '#search-input');
      const cards = page.locator(path === '/explore/' ? '.pcard' : '.skills-grid a[href^="/skills/"]');
      await expect(cards.first()).toBeVisible();
      // The first page holds 60 cards before and after a broad query, so the
      // proof that search ran is the result total, not the card count.
      const info = page.locator(path === '/explore/' ? '#results-info' : '#results-count');
      const total = (text: string) => Number((text.match(/of ([\d,]+)/)?.[1] ?? '0').replace(/,/g, ''));
      const before = total((await info.textContent()) ?? '');
      expect(before).toBeGreaterThan(0);
      await search.fill('kubernetes');
      const matched = (text: string) => Number((text.match(/Showing ([\d,]+)/)?.[1] ?? '0').replace(/,/g, ''));
      await expect.poll(async () => matched((await info.textContent()) ?? '')).toBeLessThan(before);
      expect(matched((await info.textContent()) ?? '')).toBeGreaterThan(0);
      expect(await cards.count()).toBeGreaterThan(0);
      expect(cdn).toEqual([]);
    });
  }

  test('legal pages: GetTerms embed loader is present', async ({ page }) => {
    await page.route('**/gettermscdn.com/**', (route) => route.abort());
    for (const path of ['/privacy/', '/terms/', '/acceptable-use/']) {
      await page.goto(path);
      await expect(page.locator('script#getterms-embed-js')).toHaveAttribute(
        'src',
        'https://gettermscdn.com/dist/js/embed.js',
      );
    }
  });
});
