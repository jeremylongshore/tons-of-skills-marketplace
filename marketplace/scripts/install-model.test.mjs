// One install model: the commands come from src/lib/install.js, and no page,
// component, doc or playbook spells out syntax Claude Code does not accept.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import {
  MARKETPLACE_ID,
  MARKETPLACE_REPO,
  addMarketplaceCommand,
  installCommand,
  skillInvocation,
  uninstallCommand,
} from '../src/lib/install.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');

function walk(dir, extensions) {
  const found = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) found.push(...walk(path, extensions));
    else if (extensions.some((extension) => entry.name.endsWith(extension))) found.push(path);
  }
  return found;
}

const SOURCES = [
  ...walk(join(ROOT, 'src/pages'), ['.astro']),
  ...walk(join(ROOT, 'src/components'), ['.astro']),
  ...walk(join(ROOT, 'src/layouts'), ['.astro']),
  ...walk(join(ROOT, 'src/lib'), ['.js', '.mjs', '.ts']),
  ...walk(join(ROOT, 'src/content/docs'), ['.md']),
  ...walk(join(ROOT, 'src/content/playbooks'), ['.md']),
].map((path) => ({ path: relative(ROOT, path), text: readFileSync(path, 'utf8') }));

test('commands use the frozen install identity in both forms', () => {
  assert.equal(MARKETPLACE_REPO, 'jeremylongshore/claude-code-plugins');
  assert.equal(MARKETPLACE_ID, 'claude-code-plugins-plus');
  assert.equal(addMarketplaceCommand(), '/plugin marketplace add jeremylongshore/claude-code-plugins');
  assert.equal(addMarketplaceCommand('terminal'), 'claude plugin marketplace add jeremylongshore/claude-code-plugins');
  assert.equal(installCommand('git-commit-smart'), '/plugin install git-commit-smart@claude-code-plugins-plus');
  assert.equal(
    installCommand('git-commit-smart', 'terminal'),
    'claude plugin install git-commit-smart@claude-code-plugins-plus',
  );
  assert.equal(uninstallCommand('git-commit-smart'), '/plugin uninstall git-commit-smart@claude-code-plugins-plus');
  assert.equal(skillInvocation('git-commit-smart', 'commit'), '/git-commit-smart:commit');
});

test('a value that is not a plugin name never reaches a command', () => {
  for (const hostile of ['', 'a b', 'x; rm -rf ~', '../x', 'x@other', '<script>', 'A'.repeat(200)]) {
    assert.throws(() => installCommand(hostile), /not a plugin name/, hostile);
  }
});

test('every install command names the marketplace', () => {
  // "/plugin install foo" with no @marketplace fails for anyone who has more
  // than one marketplace, and is ambiguous for everyone else.
  const bare = /\/plugin install (?!&lt;|<|name@|\$\{[^}]+\}@|[a-z0-9$][\w.$-]*@|\.\.\.|…)[^\s<`"']+/g;
  const offenders = SOURCES.flatMap(({ path, text }) => (text.match(bare) ?? []).map((hit) => `${path}: ${hit}`));
  assert.deepEqual(offenders, []);
});

test('no page teaches flags or subcommands Claude Code does not have', () => {
  const rules = [
    [/plugin install[^\n<`]*--(global|project)\b/, 'install takes --scope user|project|local, not --global/--project'],
    [/<code>--(global|project)<\/code>/, 'install takes --scope, not --global/--project'],
    [/plugin marketplace add[^\n<`]*--path\b/, 'marketplace add has no --path flag'],
    // Only as a command on its own line: a doc may say in prose that it does not exist.
    [/^\s*(<pre><code[^>]*>)?\/plugin add\b/m, 'there is no /plugin add; use /plugin marketplace add or /plugin install'],
  ];
  const offenders = [];
  for (const { path, text } of SOURCES) {
    for (const [pattern, why] of rules) if (pattern.test(text)) offenders.push(`${path}: ${why}`);
  }
  assert.deepEqual(offenders, []);
});

test('add-marketplace commands all point at the frozen install repository', () => {
  const offenders = [];
  for (const { path, text } of SOURCES) {
    for (const match of text.matchAll(/plugin marketplace add (jeremylongshore\/[\w.-]+)/g)) {
      if (match[1] !== MARKETPLACE_REPO) offenders.push(`${path}: ${match[1]}`);
    }
  }
  assert.deepEqual(offenders, []);
});

test('detail pages render the shared install block instead of their own', () => {
  for (const path of ['src/pages/plugins/[name].astro', 'src/pages/skills/[slug].astro']) {
    const text = readFileSync(join(ROOT, path), 'utf8');
    assert.match(text, /<InstallSteps\b/, path);
    assert.doesNotMatch(text, /class="install-box"/, `${path} still hand-builds an install box`);
  }
});
