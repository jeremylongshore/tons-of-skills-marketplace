import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  firstError,
  pluginDirs,
  summarize,
  touchedPluginDirs,
} from './official-plugin-validate.mjs';

const TRACKED = [
  'plugins/a/one/.claude-plugin/plugin.json',
  'plugins/a/one/skills/x/SKILL.md',
  'plugins/b/two/.claude-plugin/plugin.json',
  'plugins/b/two-extra/.claude-plugin/plugin.json',
  'packages/cli/.claude-plugin/plugin.json',
  'plugins/README.md',
];

test('plugin folders come from tracked manifests under plugins/ only', () => {
  assert.deepEqual(pluginDirs(TRACKED), ['plugins/a/one', 'plugins/b/two', 'plugins/b/two-extra']);
});

test('a changed file selects its own plugin and not a sibling whose name it prefixes', () => {
  const dirs = pluginDirs(TRACKED);
  assert.deepEqual(touchedPluginDirs(dirs, ['plugins/b/two/README.md']), ['plugins/b/two']);
  assert.deepEqual(touchedPluginDirs(dirs, ['plugins/README.md', 'scripts/x.mjs']), []);
});

test('the first error is the detail line under the failure header', () => {
  const output =
    '\n✘ Found 1 error:\n\n  ❯ name: Plugin name "x" is reserved\n\n✘ Validation failed\n';
  assert.equal(firstError(output), 'name: Plugin name "x" is reserved');
  assert.equal(firstError('✔ Validation passed'), '');
  assert.equal(firstError('Error: cannot read manifest'), 'Error: cannot read manifest');
});

test('the summary counts first-party and mirror results apart', () => {
  const results = [
    { owner: 'first-party', passed: true },
    { owner: 'first-party', passed: false },
    { owner: 'mirror', passed: false },
    { owner: 'mirror', passed: false },
  ];
  assert.deepEqual(summarize(results), {
    firstPartyPassed: 1,
    firstPartyFailed: 1,
    mirrorPassed: 0,
    mirrorFailed: 2,
  });
});
