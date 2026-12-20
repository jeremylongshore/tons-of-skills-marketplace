// The homepage's promises, checked on every pull request (see marketplace/DESIGN.md § 6 and
// the 2026-12-20 changelog entry):
//   - the explainer film is press-to-play: no autoplay, preload="none", captions, a transcript;
//   - its files exist and the video stays under the 1 MB largest-file budget;
//   - the homepage carries no offset shadow;
//   - the "real result" panel in the built page shows exactly the counts in the Granola pack's
//     answer key, so no number on it is typed in by hand.
// The built-page checks run when marketplace/dist exists (CI builds before this suite).

import { strict as assert } from 'node:assert';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const MARKETPLACE = join(dirname(fileURLToPath(import.meta.url)), '..');
const REPO = join(MARKETPLACE, '..');
const PAGE = readFileSync(join(MARKETPLACE, 'src/pages/index.astro'), 'utf8');
const MEDIA = join(MARKETPLACE, 'public/media');
const TRUTH = JSON.parse(
  readFileSync(join(REPO, 'plugins/saas-packs/granola-pack/fixtures/ground-truth.json'), 'utf8'),
).notes;
const DIST_HOME = join(MARKETPLACE, 'dist/index.html');

const markupOnly = PAGE.slice(PAGE.indexOf('<BaseLayout'), PAGE.indexOf('<style>'));
const styleOnly = PAGE.slice(PAGE.indexOf('<style>'), PAGE.indexOf('</style>'));

test('the film never plays or downloads on its own', () => {
  const video = markupOnly.match(/<video[\s\S]*?<\/video>/);
  assert.ok(video, 'homepage has a <video>');
  assert.match(video[0], /preload="none"/);
  assert.doesNotMatch(video[0], /\bautoplay\b/);
  assert.match(video[0], /<track kind="captions" src="\/media\/homepage-tour\.en\.vtt"/);
  assert.match(markupOnly, /data-tour-transcript/, 'the transcript is on the page');
});

test('the film files exist and fit the size budget', () => {
  const mp4 = join(MEDIA, 'homepage-tour.mp4');
  assert.ok(existsSync(mp4));
  assert.ok(statSync(mp4).size < 1024 * 1024, 'video is under 1 MB (largest-file budget)');
  assert.ok(existsSync(join(MEDIA, 'homepage-tour-poster.jpg')));
  const vtt = readFileSync(join(MEDIA, 'homepage-tour.en.vtt'), 'utf8');
  assert.ok(vtt.startsWith('WEBVTT'));
  const ends = [...vtt.matchAll(/--> (\d\d):(\d\d):(\d\d\.\d{3})/g)].map(
    ([, h, m, s]) => Number(h) * 3600 + Number(m) * 60 + Number(s),
  );
  assert.ok(ends.length >= 7, 'one or more cues per narrated scene');
  assert.ok(Math.max(...ends) <= 48, 'no cue runs past the 48-second film');
});

test('the homepage has no offset shadow and no tracked capital labels', () => {
  assert.doesNotMatch(styleOnly, /shadow-hard/);
  assert.doesNotMatch(styleOnly, /box-shadow/);
  assert.doesNotMatch(styleOnly, /text-transform:\s*uppercase/);
});

test('the example panel in the built page matches the answer key', (t) => {
  if (!existsSync(DIST_HOME)) {
    t.skip('marketplace/dist not built');
    return;
  }
  const html = readFileSync(DIST_HOME, 'utf8');
  const text = html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  assert.match(
    text,
    new RegExp(
      `From ${TRUTH.listed} meeting notes: ${TRUTH.commitments} promises, ${TRUTH.status.overdue} overdue , ${TRUTH.status.closed} done\\.`,
    ),
  );
  const overdue = TRUTH.items.filter((i) => i.kind === 'commitment' && i.status === 'overdue');
  const rows = html.match(/<td class="[^"]*home-status-(?:overdue|open|done)"/g) ?? [];
  assert.equal(rows.filter((r) => r.includes('overdue')).length, overdue.length, 'every overdue promise is listed');
  assert.equal(rows.length, overdue.length + 2, 'plus the soonest open one and the latest kept one');
  assert.match(html, /src="\/media\/homepage-tour\.mp4"/);
});
