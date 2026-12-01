import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { afterEach, test } from 'node:test';
import { syncTemplates } from './sync-skill-doc-templates.mjs';

const fixtures = [];
const TARGET = 'plugins/skill-enhancers/skill-creator/skills/skill-creator/references';
function fixture() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'skill-doc-templates-'));
  fixtures.push(root);
  fs.mkdirSync(path.join(root, 'templates/skill-docs'), { recursive: true });
  fs.writeFileSync(
    path.join(root, 'templates/skill-docs/PRD.md'),
    '# PRD\n\nOriginal requirement.\n',
  );
  fs.writeFileSync(path.join(root, 'templates/skill-docs/ADR.md'), '# ADR\n\nOriginal decision.\n');
  return root;
}
afterEach(() => {
  for (const root of fixtures.splice(0)) fs.rmSync(root, { recursive: true, force: true });
});

test('generates self-contained copies without changing canonical inputs or unrelated resources', () => {
  const root = fixture();
  const other = path.join(root, TARGET, 'operator-notes.md');
  fs.mkdirSync(path.dirname(other), { recursive: true });
  fs.writeFileSync(other, 'Preserve this resource.');
  assert.equal(syncTemplates(root).length, 2);
  for (const [source, output] of [
    ['PRD.md', 'prd-template.md'],
    ['ADR.md', 'ard-template.md'],
  ]) {
    const canonical = fs.readFileSync(path.join(root, 'templates/skill-docs', source), 'utf8');
    const installed = fs.readFileSync(path.join(root, TARGET, output), 'utf8');
    assert.ok(installed.endsWith('\n\n' + canonical));
  }
  assert.equal(fs.readFileSync(other, 'utf8'), 'Preserve this resource.');
  assert.deepEqual(syncTemplates(root, { check: true }), []);
  assert.deepEqual(syncTemplates(root), []);
});

test('check reports a stale copy without rewriting it', () => {
  const root = fixture();
  syncTemplates(root);
  const output = path.join(root, TARGET, 'prd-template.md');
  fs.writeFileSync(output, 'Stale installed document.');
  assert.deepEqual(syncTemplates(root, { check: true }), [path.join(TARGET, 'prd-template.md')]);
  assert.equal(fs.readFileSync(output, 'utf8'), 'Stale installed document.');
});

test('canonical changes require regeneration and propagate exactly', () => {
  const root = fixture();
  syncTemplates(root);
  const source = path.join(root, 'templates/skill-docs/ADR.md');
  fs.appendFileSync(source, '\nA changed trust boundary.\n');
  assert.deepEqual(syncTemplates(root, { check: true }), [path.join(TARGET, 'ard-template.md')]);
  syncTemplates(root);
  assert.deepEqual(syncTemplates(root, { check: true }), []);
  assert.ok(
    fs
      .readFileSync(path.join(root, TARGET, 'ard-template.md'), 'utf8')
      .endsWith(fs.readFileSync(source, 'utf8')),
  );
});

test('missing copies fail the read-only check without creating directories', () => {
  const root = fixture();
  assert.equal(syncTemplates(root, { check: true }).length, 2);
  assert.equal(fs.existsSync(path.join(root, 'plugins')), false);
});

test('missing canonical input fails before any output is written', () => {
  const root = fixture();
  fs.unlinkSync(path.join(root, 'templates/skill-docs/ADR.md'));
  assert.throws(() => syncTemplates(root), /ENOENT/);
  assert.equal(fs.existsSync(path.join(root, 'plugins')), false);
});

function invoke(root, ...args) {
  const script = path.join(root, 'scripts/sync-skill-doc-templates.mjs');
  fs.mkdirSync(path.dirname(script), { recursive: true });
  fs.copyFileSync(
    fileURLToPath(new URL('./sync-skill-doc-templates.mjs', import.meta.url)),
    script,
  );
  return spawnSync(process.execPath, [script, ...args], { encoding: 'utf8', timeout: 10_000 });
}

test('CLI fails on missing/stale copies, succeeds after generation and never repairs in check mode', () => {
  const root = fixture();
  assert.equal(invoke(root, '--check').status, 1);
  assert.equal(fs.existsSync(path.join(root, 'plugins')), false);
  assert.equal(invoke(root).status, 0);
  assert.equal(invoke(root, '--check').status, 0);
  const output = path.join(root, TARGET, 'prd-template.md');
  const before = fs.readFileSync(output, 'utf8');
  fs.appendFileSync(path.join(root, 'templates/skill-docs/PRD.md'), '\nNew requirement.\n');
  assert.equal(invoke(root, '--check').status, 1);
  assert.equal(fs.readFileSync(output, 'utf8'), before);
});

test('CLI rejects unsupported flags before writing', () => {
  const root = fixture();
  assert.equal(invoke(root, '--check=false').status, 2);
  assert.equal(fs.existsSync(path.join(root, 'plugins')), false);
});
