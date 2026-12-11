import { test, expect } from '@playwright/test';

// The install block and facts strip on plugin and skill pages. The commands
// themselves are pinned by scripts/install-model.test.mjs; this checks what a
// visitor sees and can do.

const PLUGIN = '/plugins/git-commit-smart/';

test.describe('install steps and facts', () => {
  test('a plugin page gives the three steps in order, with both commands', async ({ page }) => {
    await page.goto(PLUGIN);
    const block = page.locator('.install-steps');
    await expect(block.getByRole('heading', { level: 2 })).toHaveText('Install');
    const steps = block.locator('.install-list > li');
    await expect(steps).toHaveCount(3);
    await expect(steps.nth(0)).toContainText('/plugin marketplace add jeremylongshore/claude-code-plugins');
    await expect(steps.nth(0)).toContainText('once per computer');
    await expect(steps.nth(1)).toContainText('/plugin install git-commit-smart@claude-code-plugins-plus');
    await expect(steps.nth(2)).toContainText('/reload-plugins');
    await expect(block).not.toContainText('--global');
    await expect(block).toContainText('Plugins can run code on your computer');
  });

  test('terminal, project scope and removal are one disclosure away', async ({ page }) => {
    await page.goto(PLUGIN);
    const more = page.locator('.install-more');
    await expect(more.locator('dl')).toBeHidden();
    await more.locator('summary').click();
    await expect(more).toContainText('claude plugin install git-commit-smart@claude-code-plugins-plus --scope project');
    await expect(more).toContainText('/plugin uninstall git-commit-smart@claude-code-plugins-plus');
    await expect(more).toContainText('claude plugin list');
  });

  test('each copy button copies its own command and reports the step', async ({ page }) => {
    await page.addInitScript(() => {
      const copied: string[] = [];
      const events: unknown[] = [];
      Object.assign(window, { __copied: copied, __events: events });
      Object.defineProperty(navigator, 'clipboard', {
        value: { writeText: async (text: string) => void copied.push(text) },
        configurable: true,
      });
    });
    await page.goto(PLUGIN);
    await page.evaluate(() => {
      (window as any).trackEvent = (name: string, data: unknown) => (window as any).__events.push([name, data]);
    });
    await page.locator('.install-steps .copy-btn[data-step="add-marketplace"]').click();
    const install = page.locator('.install-steps .copy-btn[data-step="install"]');
    await install.click();
    await expect(install).toHaveText('Copied');
    expect(await page.evaluate(() => (window as any).__copied)).toEqual([
      '/plugin marketplace add jeremylongshore/claude-code-plugins',
      '/plugin install git-commit-smart@claude-code-plugins-plus',
    ]);
    expect(await page.evaluate(() => (window as any).__events)).toEqual([
      ['install_copied', { plugin_name: 'git-commit-smart', source: 'plugin_detail', step: 'add-marketplace' }],
      ['install_copied', { plugin_name: 'git-commit-smart', source: 'plugin_detail', step: 'install' }],
    ]);
    await expect(install).toHaveText('Copy', { timeout: 4000 });
  });

  test('the facts strip states version, licence, origin, contents and source without a grade', async ({ page }) => {
    await page.goto(PLUGIN);
    const facts = page.locator('dl.facts');
    for (const label of ['Version', 'Licence', 'Maintained', 'Installs', 'Tools its skills ask for', 'Source']) {
      await expect(facts.locator('dt', { hasText: new RegExp(`^${label}$`) })).toHaveCount(1);
    }
    await expect(facts).toContainText("In this marketplace's repository");
    await expect(facts.getByRole('link', { name: 'Read the files on GitHub' })).toHaveAttribute(
      'href',
      /^https:\/\/github\.com\/jeremylongshore\/tons-of-skills-marketplace\/tree\/main\/plugins\//,
    );
    await expect(facts).not.toContainText(/grade|score|verified|badge/i);
  });

  test('a mirrored plugin names its upstream repository', async ({ page }) => {
    await page.goto('/plugins/brand-forge/');
    const row = page.locator('dl.facts > div', { has: page.locator('dt', { hasText: /^Maintained$/ }) });
    await expect(row).toContainText('Upstream, at localplugins/plugins');
    await expect(row.getByRole('link')).toHaveAttribute('href', 'https://github.com/localplugins/plugins');
  });

  test('a skill page installs the plugin that carries the skill', async ({ page }) => {
    await page.goto('/skills/');
    const href = await page.locator('.skills-grid a[href^="/skills/"]').first().getAttribute('href');
    await page.goto(href!);
    const block = page.locator('.install-steps');
    await expect(block.getByRole('heading', { level: 2 })).toContainText('comes with the');
    await expect(block.locator('[data-install-primary]')).toHaveText(/^\/plugin install \S+@claude-code-plugins-plus$/);
  });

  for (const width of [320, 390, 1366]) {
    test(`commands wrap inside the page at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(PLUGIN);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow).toBeLessThanOrEqual(0);
      for (const box of await page.locator('.install-steps .install-box').all()) {
        const rect = await box.boundingBox();
        expect(rect!.x).toBeGreaterThanOrEqual(0);
        expect(rect!.x + rect!.width).toBeLessThanOrEqual(width);
      }
    });
  }
});
