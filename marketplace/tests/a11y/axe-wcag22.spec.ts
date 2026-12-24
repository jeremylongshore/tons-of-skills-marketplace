import { test, expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

/**
 * Accessibility gate: axe-core, WCAG 2.0, 2.1 and 2.2 at levels A and AA.
 *
 * Every page family is scanned whole, in both themes, and must have no violation. There is no
 * per-page allowance and no excluded region. If a scan finds something, fix the page; do not add
 * an allowance here.
 *
 * What this does not prove: axe finds the failures a machine can detect (contrast, names, roles,
 * structure, target size). It does not judge focus order, reading order or whether a label makes
 * sense. Those are checked by hand and by the keyboard tests beside this file.
 */

const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const THEMES = ['dark', 'light'] as const;

// One or two routes from every template family under src/pages.
const ROUTES = [
  '/',
  '/explore/',
  '/skills/',
  '/plugins/',
  '/plugins/git-commit-smart/',
  '/skills/cursor-advanced-composer/',
  '/docs/',
  '/docs/getting-started/installation/',
  '/blog/',
  '/blog/a-dead-socket-is-not-a-dead-host/',
  '/playbooks/',
  '/playbooks/01-multi-agent-rate-limits/',
  '/learn/',
  '/learn/cursor/',
  '/learning/',
  '/learning/overview/',
  '/research/',
  '/research/model-tiering-strategy/',
  '/collections/',
  '/cowork/',
  '/community/',
  '/compare/',
  '/compare-marketplaces/',
  '/getting-started/',
  '/grading/',
  '/skill-enhancers/',
  '/sponsor/',
  '/tools/',
  '/about/',
  '/changelog/',
  '/chats/',
  '/privacy/',
  '/terms/',
  '/acceptable-use/',
  '/404.html',
];

async function useTheme(page: Page, theme: (typeof THEMES)[number]) {
  await page.emulateMedia({ colorScheme: theme });
  await page.addInitScript((value) => {
    try {
      localStorage.setItem('theme', value);
    } catch {
      /* storage unavailable: the colour-scheme emulation above still applies */
    }
  }, theme);
}

// Best-practice rules held to the same zero. They are not WCAG success criteria, so the tags
// above do not select them; each is here because a skipped heading level or similar was found
// on the live site by another tool after the WCAG scan had passed.
const EXTRA_RULES = ['heading-order'];

async function expectNoViolations(page: Page, label: string) {
  const wcag = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const extra = await new AxeBuilder({ page }).withRules(EXTRA_RULES).analyze();
  const violations = [...wcag.violations, ...extra.violations];
  const summary = violations.map(
    (violation) =>
      `${violation.id} (${violation.nodes.length}): ${violation.nodes
        .slice(0, 3)
        .map((node) => node.target.join(' '))
        .join(' | ')}`,
  );
  expect(summary, `${label} has accessibility violations`).toEqual([]);
}

for (const theme of THEMES) {
  test.describe(`axe, WCAG 2.2 AA, ${theme} theme`, () => {
    test.setTimeout(120_000);

    test.beforeEach(async ({ page }) => {
      await useTheme(page, theme);
    });

    for (const route of ROUTES) {
      test(`${route} has no violations`, async ({ page }) => {
        const response = await page.goto(route, { waitUntil: 'load' });
        // A missing page would scan clean.
        expect(response?.status(), `${route} status`).toBe(200);
        await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
        await expectNoViolations(page, `${route} (${theme})`);
      });
    }

    test('/explore/ with more filters open has no violations', async ({ page }) => {
      await page.goto('/explore/', { waitUntil: 'load' });
      await page.locator('#more-filters > summary').click();
      await expect(page.locator('#tool-filter')).toBeVisible();
      await expectNoViolations(page, `/explore/ filters open (${theme})`);
    });

    test('/explore/ with no results has no violations', async ({ page }) => {
      await page.goto('/explore/?q=zzqqxxnotaskill', { waitUntil: 'load' });
      await expect(page.locator('#results-status')).toContainText(/0|No /i);
      await expectNoViolations(page, `/explore/ empty (${theme})`);
    });

    test('/explore/ after "Show more" has no violations', async ({ page }) => {
      await page.goto('/explore/', { waitUntil: 'load' });
      const before = await page.locator('#results-grid > *').count();
      await page.locator('#results-more-btn').click();
      await expect.poll(() => page.locator('#results-grid > *').count()).toBeGreaterThan(before);
      await expectNoViolations(page, `/explore/ paged (${theme})`);
    });

    test('/skills/ with a search that matches has no violations', async ({ page }) => {
      await page.goto('/skills/?q=docker', { waitUntil: 'load' });
      await expect(page.locator('#results-status')).not.toBeEmpty();
      await expectNoViolations(page, `/skills/ searched (${theme})`);
    });
  });
}
