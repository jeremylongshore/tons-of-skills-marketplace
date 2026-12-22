// The homepage's promises, checked on every pull request (see marketplace/DESIGN.md and its
// 2026-12-20 and 2026-12-21 changelog entries):
//   - it speaks to every agent, not only Claude: the agents are named above the fold, "how to
//     start" leads with the any-agent install, and that command names a skill skills.sh can
//     actually find (it reads the root skills/.curated mirror);
//   - the homepage carries no offset shadow;
//   - the "real result" panel in the built page shows exactly the counts in the Granola pack's
//     answer key, so no number on it is typed in by hand;
//   - the film (2026-12-21, later) is press-to-play and small, and its one checkable claim holds:
//     the ledger file every agent wrote has the hash printed on the page. The test rebuilds that
//     file from this repository's skill and fixtures, so a change to the skill's output fails here
//     until the film is re-recorded or taken down.
// The built-page checks run when marketplace/dist exists (CI builds before this suite).

import { strict as assert } from 'node:assert';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const MARKETPLACE = join(dirname(fileURLToPath(import.meta.url)), '..');
const REPO = join(MARKETPLACE, '..');
const PAGE = readFileSync(join(MARKETPLACE, 'src/pages/index.astro'), 'utf8');
const TRUTH = JSON.parse(
  readFileSync(join(REPO, 'plugins/saas-packs/granola-pack/fixtures/ground-truth.json'), 'utf8'),
).notes;
const DIST_HOME = join(MARKETPLACE, 'dist/index.html');

const markupOnly = PAGE.slice(PAGE.indexOf('<BaseLayout'), PAGE.indexOf('<style>'));
const styleOnly = PAGE.slice(PAGE.indexOf('<style>'), PAGE.indexOf('</style>'));

test('the homepage is for every agent, not only Claude', () => {
  const subhead = markupOnly.match(/<p class="home-subhead">([\s\S]*?)<\/p>/)[1];
  for (const agent of ['Codex', 'Cursor', 'Gemini CLI', 'GitHub Copilot']) {
    assert.match(subhead, new RegExp(agent), `the first screen names ${agent}`);
  }
  const ways = [...markupOnly.matchAll(/<div class="home-way">\s*<h3>([^<]+)<\/h3>/g)].map((m) => m[1]);
  assert.equal(ways[0], 'In any AI agent', 'how to start leads with the any-agent install');
  assert.doesNotMatch(PAGE, /Free skills for Claude\./);
});

test('the any-agent command names a skill that skills.sh can find', () => {
  const cmd = PAGE.match(/const ANY_AGENT_CMD = `([^`]+)`/)[1];
  const m = cmd.match(/^npx skills add jeremylongshore\/tons-of-skills-marketplace --skill ([a-z0-9-]+)$/);
  assert.ok(m, `unexpected command: ${cmd}`);
  assert.ok(
    existsSync(join(REPO, 'skills/.curated', m[1], 'SKILL.md')),
    `${m[1]} is in the skills/.curated mirror that skills.sh reads`,
  );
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
  assert.match(html, /npx skills add jeremylongshore\/tons-of-skills-marketplace --skill granola-commitment-ledger/);
  const videos = html.match(/<video\b[^>]*>/g) ?? [];
  assert.equal(videos.length, 1, 'one film on the page');
  assert.match(videos[0], /preload="none"/, 'no video bytes before the visitor presses play');
  assert.doesNotMatch(videos[0], /autoplay/, 'never autoplays');
  const poster = videos[0].match(/poster="([^"]+)"/)?.[1];
  assert.ok(poster && existsSync(join(MARKETPLACE, 'dist', poster)), `poster ${poster} is in the build`);
  const src = html.match(/<source src="([^"]+\.mp4)"/)?.[1];
  assert.ok(src && existsSync(join(MARKETPLACE, 'dist', src)), `video ${src} is in the build`);
  assert.ok(statSync(join(MARKETPLACE, 'dist', src)).size <= 1024 * 1024, 'the film stays under 1 MiB');
});

test('the film\'s hash claim still holds: the skill rebuilds the same ledger file', () => {
  const claimed = markupOnly.match(/sha256sum out\/\*\.csv<\/code>\. All three print <code>([0-9a-f]{64})<\/code>/)?.[1];
  assert.ok(claimed, 'the page states the hash all three agents printed');
  // The commands the agents ran in the recordings, against the same fixtures (Larkspur, made up).
  const skill = join(REPO, 'plugins/saas-packs/granola-pack/skills/granola-commitment-ledger/scripts');
  const notes = join(REPO, 'plugins/saas-packs/granola-pack/fixtures/notes');
  const out = mkdtempSync(join(tmpdir(), 'homepage-ledger-'));
  const env = { ...process.env };
  delete env.GRANOLA_API_KEY;
  try {
    // build_ledger.py exits 1 by design when anything is overdue or flagged, as here.
    const run = (args, expected = 0) => {
      const r = spawnSync('python3', ['-I', ...args], { env, encoding: 'utf8' });
      assert.equal(r.status, expected, `${args[0]} exited ${r.status}: ${r.stderr}`);
    };
    run([join(skill, 'capture_ledger.py'), '--fixtures', notes, '--now', '2026-12-17T12:00:00Z',
      '--since', '2026-11-23', '--until', '2026-12-17', '--coverage-query', 'warehouse',
      '--out', join(out, 'ledger-receipt.json')]);
    run([join(skill, 'build_ledger.py'), join(out, 'ledger-receipt.json'), '--as-of', '2026-12-17',
      '--out-md', join(out, 'ledger.md'), '--out-csv', join(out, 'ledger.csv'), '--out-json', join(out, 'ledger.json')], 1);
    const actual = createHash('sha256').update(readFileSync(join(out, 'ledger.csv'))).digest('hex');
    assert.equal(actual, claimed, 'the skill no longer writes the file the film shows; re-record the film or take it down');
  } finally {
    rmSync(out, { recursive: true, force: true });
  }
});

// ── "See what the skills produce" ──────────────────────────────────────────
// output-gallery.json is written by generate-output-gallery.mjs from real runs of
// three skills' scripts on their made-up test data. Rerunning it must give the
// same file, byte for byte: if a skill's output changes, this fails until the
// example is regenerated (and its diff read) or removed.
test('the output gallery still matches a fresh run of the skills', async () => {
  const { generate, serialise, OUT } = await import('./generate-output-gallery.mjs');
  const fresh = serialise(generate());
  const current = readFileSync(OUT, 'utf8');
  assert.equal(
    current,
    fresh,
    'marketplace/src/data/output-gallery.json is stale: run `node marketplace/scripts/generate-output-gallery.mjs`, read the diff, commit it',
  );
});

test('the built homepage shows every gallery example as generated', (t) => {
  if (!existsSync(DIST_HOME)) {
    t.skip('marketplace/dist not built');
    return;
  }
  const gallery = JSON.parse(readFileSync(join(MARKETPLACE, 'src/data/output-gallery.json'), 'utf8'));
  const html = readFileSync(DIST_HOME, 'utf8');
  const decode = (s) =>
    s.replace(/&#39;|&#x27;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
  const text = decode(html.replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ');
  assert.doesNotMatch(text, /Picks we run/, 'the gallery replaced the old picks');
  assert.match(text, /See what the skills produce/);
  assert.ok(gallery.examples.length >= 3, 'three examples');
  for (const e of gallery.examples) {
    assert.match(html, new RegExp(`data-output="${e.id}"`), `${e.id} is on the page`);
    for (const piece of [e.title, e.summary, ...e.table.head, ...e.table.rows.flat().filter(Boolean), ...e.facts.map((f) => f.value), e.run.sha256]) {
      assert.ok(text.includes(piece.replace(/\s+/g, ' ')), `${e.id}: page shows "${piece}"`);
    }
    assert.match(html, new RegExp(`href="/plugins/${e.plugin}/"`), `${e.id} links its plugin page`);
    assert.ok(existsSync(join(MARKETPLACE, 'dist/plugins', e.plugin, 'index.html')), `${e.plugin} has a page`);
    assert.ok(existsSync(join(REPO, e.run.folder)) && existsSync(join(REPO, e.run.fixtures)), `${e.id}: the linked folders exist`);
  }
});
