// The homepage's promises, checked on every pull request (see marketplace/DESIGN.md and its
// 2026-12-20 and 2026-12-21 changelog entries):
//   - it speaks to every agent, not only Claude: the agents are named above the fold, "how to
//     start" leads with the any-agent install, and that command names a skill skills.sh can
//     actually find (it reads the root skills/.curated mirror);
//   - the homepage carries no offset shadow;
//   - the "real result" panel in the built page shows exactly the counts in the Granola pack's
//     answer key, so no number on it is typed in by hand.
// The built-page checks run when marketplace/dist exists (CI builds before this suite).

import { strict as assert } from 'node:assert';
import { existsSync, readFileSync } from 'node:fs';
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
  assert.doesNotMatch(html, /<video/, 'the rejected film stays off the page until it is remade');
});
