import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { TITLE, checkTitle } from './commit-rules.mjs';

const rules = JSON.parse(readFileSync('.github/.commit-rules.json', 'utf8'));
const workflow = readFileSync('.github/workflows/validate-plugins.yml', 'utf8');

test('accepts the subjects this repository actually uses', () => {
  for (const title of [
    'fix(ci): stop the bundled shell suites failing at random',
    'content(blog): dual-publish a field note',
    'feat(vercel-pack): rewrite the cost tuning skill',
    'feat(plugins-saas-packs)!: replace tutorials with operators',
    'chore: bump the pinned kernel version',
  ]) {
    assert.equal(checkTitle(title, rules).ok, true, title);
  }
});

test('rejects what the pull request title check rejects, with a reason', () => {
  const cases = [
    ['update stuff', /not a Conventional Commit/],
    ['wip(ci): try a different approach', /type "wip" is not allowed/],
    ['fix(not-a-real-area): repair the thing', /not a registered area/],
    ['fix(ci): short', /too short/],
    ['fix(ci): first line\nsecond line', /not a Conventional Commit/],
    ['Fix(ci): capitalised type is not a type', /not a Conventional Commit/],
  ];
  for (const [title, reason] of cases) {
    const verdict = checkTitle(title, rules);
    assert.equal(verdict.ok, false, title);
    assert.match(verdict.reason, reason);
  }
});

test('a required scope is enforced only when the rules say so', () => {
  assert.equal(checkTitle('chore: tidy the workspace files', rules).ok, true);
  const strict = { ...rules, scopeOptional: false };
  assert.match(checkTitle('chore: tidy the workspace files', strict).reason, /scope is required/);
});

// The CI job still carries its own inline copy of this logic. Until it calls this
// module, these assertions are what stop the local and hosted answers diverging.
test('the hosted title check uses the same pattern and the same rule keys', () => {
  assert.ok(workflow.includes(`/${TITLE.source}/`), 'title pattern differs from the workflow');
  for (const key of [
    'allowedTypes',
    'allowedScopes',
    'allowedScopePatterns',
    'scopeOptional',
    'subjectMinLength',
  ]) {
    assert.ok(workflow.includes(`rules.${key}`), `workflow no longer reads rules.${key}`);
    assert.ok(Object.hasOwn(rules, key), `.commit-rules.json lost ${key}`);
  }
});
