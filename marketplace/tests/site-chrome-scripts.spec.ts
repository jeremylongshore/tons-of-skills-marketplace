import { expect, test } from '@playwright/test';

// Behavior of the site-wide scripts loaded by BaseLayout from public/scripts/
// (externalized from inline <script> blocks so script-src can drop
// 'unsafe-inline', bead claude-i076). Each test exercises one script.

test.describe('site-wide scripts', () => {
  test('theme-init applies a saved theme before first paint', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('theme', 'light'));
    await page.goto('/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  });

  test('theme-toggle flips the theme and persists the choice', async ({ page, isMobile }) => {
    test.skip(isMobile, 'the toggle sits in the desktop nav');
    await page.addInitScript(() => localStorage.setItem('theme', 'dark'));
    await page.goto('/');
    await page.locator('.theme-toggle').click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    expect(await page.evaluate(() => localStorage.getItem('theme'))).toBe('light');
  });

  test('nav-scroll marks the nav once the page scrolls', async ({ page }) => {
    await page.goto('/skills/');
    const nav = page.locator('nav').first();
    await expect(nav).not.toHaveClass(/scrolled/);
    await page.evaluate(() => window.scrollTo(0, 400));
    await expect(nav).toHaveClass(/scrolled/);
  });

  test('footer-accordion folds the site map into one row per group on phones', async ({
    page,
    isMobile,
  }) => {
    test.skip(!isMobile, 'the footer groups are plain columns on wider screens');
    await page.goto('/');
    const toggles = page.locator('footer .footer-toggle');
    await expect(toggles).toHaveCount(4);
    await expect(page.locator('footer .footer-col a:visible')).toHaveCount(0);
    const resources = toggles.nth(1);
    await expect(resources).toHaveAttribute('aria-expanded', 'false');
    await resources.click();
    await expect(resources).toHaveAttribute('aria-expanded', 'true');
    const panel = page.locator(`#${await resources.getAttribute('aria-controls')}`);
    await expect(panel.locator('a')).toHaveCount(7);
    await expect(panel.locator('a').first()).toBeVisible();
    await resources.click();
    await expect(panel).toBeHidden();
  });

  test('footer-accordion leaves desktop columns and no-script phones fully visible', async ({
    page,
    isMobile,
    browser,
  }) => {
    test.skip(isMobile, 'checks the desktop layout');
    await page.goto('/');
    await expect(page.locator('footer .footer-toggle')).toHaveCount(0);
    await expect(page.locator('footer .footer-col a:visible')).toHaveCount(20);
    const noScript = await browser.newContext({
      javaScriptEnabled: false,
      viewport: { width: 390, height: 844 },
    });
    const phone = await noScript.newPage();
    await phone.goto(page.url());
    await expect(phone.locator('footer .footer-col a:visible')).toHaveCount(20);
    await noScript.close();
  });

  test('mobile-menu opens and closes the nav links', async ({ page, isMobile }) => {
    test.skip(!isMobile, 'the menu toggle is only visible on mobile');
    await page.goto('/');
    const links = page.locator('.nav-links');
    await page.locator('.mobile-menu-toggle').click();
    await expect(links).toHaveClass(/active/);
    await test.info().attach('mobile-menu-open', {
      body: await page.screenshot(), contentType: 'image/png',
    });
    await page.locator('.mobile-menu-toggle').click();
    await expect(links).not.toHaveClass(/active/);
  });

  test('analytics sends events to Umami only, and Google Analytics never loads', async ({ page }) => {
    const googleHosts = new Set([
      'www.googletagmanager.com',
      'www.google-analytics.com',
      'analytics.google.com',
      'region1.google-analytics.com',
      'stats.g.doubleclick.net',
    ]);
    const google: string[] = [];
    page.on('request', (r) => {
      if (googleHosts.has(new URL(r.url()).hostname)) google.push(r.url());
    });
    // Keep the real Umami script from replacing the recorder below.
    await page.route('https://analytics.intentsolutions.io/**', (route) => route.abort());
    await page.addInitScript(() => {
      const w = window as unknown as { umami: { track: (n: string, p: unknown) => void }; __tracked: unknown[] };
      w.__tracked = [];
      w.umami = { track: (name, params) => w.__tracked.push([name, params]) };
    });
    await page.goto('/');
    await page.evaluate(() => (window as unknown as { trackEvent: (n: string, p: unknown) => void }).trackEvent('probe', { a: 1 }));
    expect(await page.evaluate(() => (window as unknown as { __tracked: unknown[] }).__tracked)).toEqual([['probe', { a: 1 }]]);
    expect(await page.evaluate(() => typeof (window as unknown as { gtag?: unknown }).gtag)).toBe('undefined');
    expect(google).toEqual([]);
  });

  test('site-forms validates the footer signup without a network call', async ({ page }) => {
    let posted = false;
    await page.route('**/api/forms/**', (route) => {
      posted = true;
      return route.abort();
    });
    await page.goto('/');
    const form = page.locator('form[data-signup-form="footer"]');
    // Bypass the browser's own type=email check so the submit reaches the
    // script's validator, which is the code under test.
    await form.evaluate((el) => ((el as HTMLFormElement).noValidate = true));
    await form.locator('input[type="email"]').fill('not-an-email');
    await form.locator('button[type="submit"]').click();
    await expect(form.locator('button[type="submit"]')).toHaveText('Invalid email');
    expect(posted).toBe(false);
  });
});
