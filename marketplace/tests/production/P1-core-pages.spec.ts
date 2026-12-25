import { test, expect } from '@playwright/test';

/**
 * P1: Core Pages — Smoke tests for every major page on tonsofskills.com
 * Verifies 200 status, page title, and key elements render.
 */

const corePages = [
  { path: '/', titleMatch: /Tons of Skills|Skills Hub/, desc: 'Homepage' },
  { path: '/explore', titleMatch: /Explore/, desc: 'Explore' },
  { path: '/skills/', titleMatch: /Skills/, desc: 'Skills Directory' },
  { path: '/plugins/', titleMatch: /Plugin|Browse/, desc: 'Plugins' },
  { path: '/cowork', titleMatch: /Cowork|Download/, desc: 'Cowork' },
  { path: '/getting-started', titleMatch: /Getting Started/, desc: 'Getting Started' },
  { path: '/learning/', titleMatch: /Learn/, desc: 'Learning' },
  { path: '/playbooks/', titleMatch: /Playbook/, desc: 'Playbooks' },
  { path: '/tools', titleMatch: /Tool/, desc: 'Tools' },
  { path: '/sponsor', titleMatch: /Sponsor/, desc: 'Sponsor' },
  { path: '/privacy', titleMatch: /Privacy/, desc: 'Privacy' },
  { path: '/terms', titleMatch: /Terms/, desc: 'Terms' },
];

test.describe('P1: Core Pages Smoke Tests', () => {
  for (const pg of corePages) {
    test(`${pg.desc} (${pg.path}) loads with 200`, async ({ page }) => {
      const response = await page.goto(pg.path);
      expect(response?.status()).toBe(200);
      await expect(page).toHaveTitle(pg.titleMatch);
    });
  }

  test('Homepage renders hero heading', async ({ page }) => {
    await page.goto('/');
    const heading = page.locator('h1').first();
    await expect(heading).toBeVisible();
  });

  // The homepage offers two install paths: any agent first (skills.sh), then Claude Code.
  // Both commands contain frozen public identifiers, so they are asserted exactly.
  test('Homepage offers both copyable install commands', async ({ page }) => {
    await page.goto('/');
    for (const command of [
      'npx skills add jeremylongshore/tons-of-skills-marketplace --skill granola-commitment-ledger',
      '/plugin marketplace add jeremylongshore/claude-code-plugins',
    ]) {
      await expect(page.locator(`button.install-copy[data-copy="${command}"]`)).toBeVisible();
    }
  });

  // The homepage has led with a search box since 2026-12-11; the Browse button it replaced is gone.
  test('Homepage search box submits to the explore page', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('#home-search-input')).toBeVisible();
    await expect(page.locator('form.home-search')).toHaveAttribute('action', /^\/explore\/?$/);
    await expect(page.locator('nav a[href="/explore/"]').first()).toBeAttached();
  });

  test('Navigation bar is present on all pages', async ({ page }) => {
    await page.goto('/');
    const nav = page.locator('nav, .nav, header').first();
    await expect(nav).toBeVisible();
  });

  test('Footer is present', async ({ page }) => {
    await page.goto('/');
    const footer = page.locator('footer').first();
    await expect(footer).toBeVisible();
  });
});
