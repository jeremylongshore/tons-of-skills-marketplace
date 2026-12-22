import { expect, test } from '@playwright/test';

/**
 * Homepage analytics events other than the film's (homepage-film.spec.ts covers those):
 * opening an example's "how we know" panel, copying an install command, and picking a task
 * shortcut. Umami is replaced by a recorder, so the test needs no network and sends nothing.
 * No event carries anything the visitor typed.
 */
type Recorded = [string, Record<string, unknown>][];

test.describe('homepage events', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      (window as unknown as { __events: unknown[] }).__events = [];
      (window as unknown as { umami: unknown }).umami = {
        track: (name: string, data: unknown) =>
          (window as unknown as { __events: unknown[] }).__events.push([name, data]),
      };
    });
  });

  const events = (page: import('@playwright/test').Page) =>
    page.evaluate(() => (window as unknown as { __events: Recorded }).__events);

  test('opening an example panel reports which one, once per visit', async ({ page }) => {
    await page.goto('/');
    const demos = await page.locator('details[data-demo]').evaluateAll((els) =>
      els.map((el) => (el as HTMLElement).dataset.demo),
    );
    expect(demos[0]).toBe('meeting-ledger');
    expect(demos.length).toBeGreaterThanOrEqual(2);

    for (const demo of demos) {
      const summary = page.locator(`details[data-demo="${demo}"] > summary`);
      await summary.scrollIntoViewIfNeeded();
      await summary.click(); // open
      await summary.click(); // close
      await summary.click(); // open again: no second event
    }

    await expect.poll(async () => (await events(page)).filter(([n]) => n === 'demo_expand').length).toBe(demos.length);
    const sent = (await events(page)).filter(([n]) => n === 'demo_expand').map(([, d]) => d);
    expect(sent).toEqual(demos.map((demo) => ({ demo })));
  });

  test('copying an install command reports which step', async ({ page, context, browserName }) => {
    test.skip(browserName === 'webkit', 'clipboard permissions are Chromium-only here; WebKit cannot run on the dev box');
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await page.goto('/');
    const buttons = page.locator('button.install-copy[data-step]');
    const steps = await buttons.evaluateAll((els) => els.map((el) => (el as HTMLElement).dataset.step));
    expect(steps).toEqual(['any-agent', 'add-marketplace']);
    for (let i = 0; i < steps.length; i++) {
      await buttons.nth(i).scrollIntoViewIfNeeded();
      await buttons.nth(i).click();
    }
    await expect
      .poll(async () => (await events(page)).filter(([n]) => n === 'install_copied'))
      .toEqual(steps.map((step) => ['install_copied', { source: 'home', step }]));
  });

  test('a task shortcut reports its label', async ({ page }) => {
    await page.goto('/');
    const link = page.locator('a[data-shortcut]').first();
    const label = await link.getAttribute('data-shortcut');
    // Keep the page here so the recorder can be read after the click.
    await page.evaluate(() =>
      document.querySelectorAll('a[data-shortcut]').forEach((a) => a.addEventListener('click', (e) => e.preventDefault())),
    );
    await link.click();
    expect(await events(page)).toContainEqual(['task_shortcut', { shortcut: label }]);
  });
});
