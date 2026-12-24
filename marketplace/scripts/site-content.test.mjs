// Content truth: lengths are measured, lists are built from what is published,
// and no page prints a catalog total that someone typed.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import { WORDS_PER_MINUTE, countWords, readingMinutes } from '../src/lib/reading.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (path) => readFileSync(join(ROOT, path), 'utf8');
const PLAYBOOK_DIR = join(ROOT, 'src/content/playbooks');
const playbooks = readdirSync(PLAYBOOK_DIR).filter((name) => name.endsWith('.md'));

function splitFrontmatter(text) {
  const match = text.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  assert.ok(match, 'file has frontmatter');
  return { frontmatter: match[1], body: match[2] };
}

test('words are counted from text, not from markup', () => {
  assert.equal(countWords(''), 0);
  assert.equal(countWords('<p>One two <strong>three</strong></p>'), 3);
  assert.equal(countWords('<a href="https://example.com/a/b/c">link text</a>'), 2);
  assert.equal(countWords('Tom &amp; Jerry&nbsp;run'), 3);
  assert.equal(countWords('<pre><code>npm run build</code></pre>'), 3);
});

test('reading time rounds to whole minutes and is never zero', () => {
  assert.equal(readingMinutes(0), 1);
  assert.equal(readingMinutes(WORDS_PER_MINUTE), 1);
  assert.equal(readingMinutes(WORDS_PER_MINUTE * 10), 10);
});

test('no playbook declares its own length', () => {
  for (const name of playbooks) {
    const { frontmatter } = splitFrontmatter(readFileSync(join(PLAYBOOK_DIR, name), 'utf8'));
    assert.doesNotMatch(frontmatter, /^(wordCount|readTime):/m, name);
  }
  assert.doesNotMatch(read('src/content.config.ts'), /wordCount|readTime/);
});

test('the playbook index and template take their list and lengths from the collection', () => {
  const index = read('src/pages/playbooks/index.astro');
  assert.match(index, /getCollection\('playbooks'\)/);
  assert.doesNotMatch(index, /slug: '\d\d-/, 'index hard-codes a playbook');
  assert.doesNotMatch(index, /\b\d+ playbooks\b/, 'index states a typed playbook count');
  const template = read('src/components/PlaybookTemplate.astro');
  assert.doesNotMatch(template, /slug: '\d\d-/, 'template hard-codes the playbook order');
  assert.match(read('src/pages/playbooks/[...slug].astro'), /countWords\(entry\.body/);
});

test('a short playbook says it is short', () => {
  // A page under 400 words is an introduction. It may not call itself a
  // complete or comprehensive guide, in its title, description or body.
  for (const name of playbooks) {
    const text = readFileSync(join(PLAYBOOK_DIR, name), 'utf8');
    const { body } = splitFrontmatter(text);
    if (countWords(body) >= 400) continue;
    assert.doesNotMatch(text, /comprehensive|complete guide|production implementation patterns|enterprise-scale/i, name);
    assert.match(text, /introduction/i, `${name} is short and does not say so`);
  }
});

test('playbooks link to each other by route, not by source file name', () => {
  for (const name of playbooks) {
    const text = readFileSync(join(PLAYBOOK_DIR, name), 'utf8');
    assert.doesNotMatch(text, /href="\d\d-[a-z-]+\.md"/, name);
  }
});

test('research articles do not declare their own length', () => {
  const dir = join(ROOT, 'src/pages/research');
  for (const name of readdirSync(dir).filter((file) => file.endsWith('.astro'))) {
    assert.doesNotMatch(readFileSync(join(dir, name), 'utf8'), /wordCount=/, name);
  }
  assert.match(read('src/components/ResearchTemplate.astro'), /countWords\(articleHtml\)/);
});

test('the docs hub and Cowork pack list carry no typed catalog totals', () => {
  const hub = read('src/pages/docs/index.astro');
  assert.doesNotMatch(hub, /historical-copy|legacy wording|not a live total/);
  assert.doesNotMatch(hub, /\b\d[\d,]* (plugins|skills)\b/);
  const packs = JSON.parse(read('src/data/cowork-packs.json'));
  for (const pack of packs.packs) {
    assert.doesNotMatch(`${pack.name} ${pack.description}`, /\ball \d+\b/i, pack.id);
  }
});

test('the Learn page links to the vendor guides', () => {
  assert.match(read('src/pages/learning/index.astro'), /href="\/learn\/"/);
});

test('llms.txt follows the llmstxt.org shape and prints no typed catalog totals', () => {
  const text = read('public/llms.txt');
  const lines = text.split('\n');
  assert.match(lines[0], /^# \S/, 'starts with a one-line site name');
  assert.match(lines[2], /^> \S/, 'summary blockquote follows the name');
  assert.equal(lines.filter((line) => line.startsWith('# ')).length, 1, 'exactly one H1');
  const sections = lines.filter((line) => line.startsWith('## '));
  assert.equal(sections.at(-1), '## Optional', 'ends with the Optional section');
  const items = lines.filter((line) => line.startsWith('- '));
  assert.ok(items.length > 0);
  for (const item of items) {
    assert.match(item, /^- \[[^\]]+\]\(https:\/\/[^)\s]+\)(: .+)?$/, `list item is a link: ${item}`);
  }
  assert.doesNotMatch(text, /[\u2013\u2014]/, 'no em or en dashes');
  assert.doesNotMatch(text, /\b\d[\d,]*\+? (skills|plugins|agents|categories)\b/i, 'no typed catalog totals');
});
