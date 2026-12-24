import { expect, test } from '@playwright/test';

/**
 * The homepage film (marketplace/DESIGN.md § 6, Recorded media): nothing is requested before
 * the visitor presses play, the big play button starts it, and each step reports to Umami
 * through window.trackEvent. Umami itself is replaced by a recorder so the test needs no
 * network and sends nothing anywhere.
 */
test.describe('homepage film', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      (window as unknown as { __events: unknown[] }).__events = [];
      (window as unknown as { umami: unknown }).umami = {
        track: (name: string, data: unknown) =>
          (window as unknown as { __events: unknown[] }).__events.push([name, data]),
      };
    });
  });

  test('requests no video before the press, then plays and reports', async ({ page, browserName }) => {
    test.skip(browserName === 'webkit', 'H.264 playback check runs on Chromium; WebKit cannot run on the dev box');
    const mediaRequests: string[] = [];
    page.on('request', (r) => {
      if (r.url().includes('/media/one-skill-any-agent.mp4')) mediaRequests.push(r.url());
    });

    await page.goto('/');
    const play = page.locator('[data-tour-player] .home-play');
    await play.scrollIntoViewIfNeeded();
    await expect(play).toBeVisible();
    await page.waitForTimeout(500);
    expect(mediaRequests, 'no video bytes before the press').toHaveLength(0);

    await play.click();
    await expect(play).toBeHidden();
    await expect.poll(() => page.evaluate(() => !document.querySelector('video')!.paused)).toBe(true);
    await page.evaluate(() => {
      const v = document.querySelector('video')!;
      v.muted = true;
      v.playbackRate = 16;
    });
    await expect
      .poll(() => page.evaluate(() => document.querySelector('video')!.ended), { timeout: 20_000 })
      .toBe(true);

    await page.locator('[data-tour-transcript] summary').click();
    await page.locator('[data-tour-chapters] summary').click();
    await page.locator('[data-tour-chapters] button[data-t="24.5"]').click();

    const events = await page.evaluate(() => (window as unknown as { __events: [string, unknown][] }).__events);
    const names = events.map(([n]) => n);
    expect(events[0]).toEqual(['video_play', { video: 'one-skill-any-agent', source: 'poster' }]);
    for (const percent of [25, 50, 75]) {
      expect(events).toContainEqual(['video_progress', { video: 'one-skill-any-agent', percent }]);
    }
    expect(names).toContain('video_complete');
    expect(names).toContain('video_transcript_open');
    expect(events).toContainEqual(['video_chapter', { video: 'one-skill-any-agent', at: 24.5 }]);
    expect(names.filter((n) => n === 'video_play')).toHaveLength(1);
  });

  test('works without JavaScript: native controls, no overlay', async ({ browser }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto('/');
    await expect(page.locator('[data-tour-player] .home-play')).toBeHidden();
    await expect(page.locator('video')).toHaveAttribute('controls', '');
    await expect(page.locator('.home-ledger tbody tr').first()).toBeVisible();
    await context.close();
  });
});
