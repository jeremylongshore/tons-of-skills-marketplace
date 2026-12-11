import { test, expect } from '@playwright/test';

/**
 * Nothing leaves the viewport at any supported width.
 *
 * For each page and width: the document does not scroll sideways, and every visible control
 * (link, button, input, select, summary) sits inside the viewport. A page can avoid a horizontal
 * scrollbar with overflow:hidden and still clip a control; the second check catches that.
 *
 * Runs in the desktop project only: the widths are set here, so a second device profile would
 * repeat the same measurements.
 */

const WIDTHS = [320, 390, 768, 1024, 1366, 1440, 1920];

const ROUTES = [
  '/',
  '/explore/',
  '/skills/',
  '/plugins/',
  '/plugins/git-commit-smart/',
  '/skills/cursor-advanced-composer/',
  '/docs/getting-started/installation/',
  '/blog/a-dead-socket-is-not-a-dead-host/',
  '/playbooks/01-multi-agent-rate-limits/',
  '/learn/cursor/',
  '/research/model-tiering-strategy/',
  '/cowork/',
  '/collections/',
  '/compare-marketplaces/',
  '/sponsor/',
  '/tools/',
];

interface Clipped {
  what: string;
  left: number;
  right: number;
}

test.describe('responsive bounds', () => {
  test.setTimeout(120_000);

  for (const route of ROUTES) {
    test(`${route} keeps every control inside the viewport from 320 to 1920 px`, async ({ page }, testInfo) => {
      test.skip(testInfo.project.name !== 'chromium-desktop', 'widths are set by the test');
      const failures: string[] = [];
      for (const width of WIDTHS) {
        await page.setViewportSize({ width, height: 900 });
        const response = await page.goto(route, { waitUntil: 'load' });
        expect(response?.status(), `${route} status`).toBe(200);

        const result = await page.evaluate(() => {
          const viewport = document.documentElement.clientWidth;
          const clipped: Clipped[] = [];
          const controls = document.querySelectorAll<HTMLElement>(
            'a[href], button, input:not([type="hidden"]), select, textarea, summary',
          );
          for (const el of controls) {
            const style = getComputedStyle(el);
            if (style.display === 'none' || style.visibility === 'hidden') continue;
            // Content of a closed <details> keeps a box but is not rendered.
            if (typeof el.checkVisibility === 'function' && !el.checkVisibility()) continue;
            const box = el.getBoundingClientRect();
            if (box.width === 0 || box.height === 0) continue;
            // Off-canvas on purpose: skip links and closed menus are moved out of view, and
            // anything inside a horizontally scrollable region (a wide table or code block) is
            // reachable by scrolling that region.
            if (el.closest('.skip-link, .sr-only, [hidden], [aria-hidden="true"], [inert]')) continue;
            let scroller = el.parentElement;
            let insideScroller = false;
            while (scroller && scroller !== document.body) {
              const overflowX = getComputedStyle(scroller).overflowX;
              if ((overflowX === 'auto' || overflowX === 'scroll') && scroller.scrollWidth > scroller.clientWidth) {
                insideScroller = true;
                break;
              }
              scroller = scroller.parentElement;
            }
            if (insideScroller) continue;
            if (box.left < -1 || box.right > viewport + 1) {
              const label = (el.getAttribute('aria-label') || el.textContent || el.id || '').trim().slice(0, 40);
              clipped.push({
                what: `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''} "${label}"`,
                left: Math.round(box.left),
                right: Math.round(box.right),
              });
            }
          }
          return { viewport, scrollWidth: document.documentElement.scrollWidth, clipped };
        });

        if (result.scrollWidth > result.viewport + 1) {
          failures.push(`${width}px: page is ${result.scrollWidth}px wide in a ${result.viewport}px viewport`);
        }
        for (const item of result.clipped.slice(0, 5)) {
          failures.push(`${width}px: ${item.what} spans ${item.left} to ${item.right}`);
        }
      }
      expect(failures, `${route} has clipped or overflowing content`).toEqual([]);
    });
  }
});
