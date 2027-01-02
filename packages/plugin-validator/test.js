const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { test } = require('node:test');

const PluginValidator = require('./index.js');

const VALIDATOR_PATH = path.join(__dirname, 'index.js');

function makeTempDir(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'claude-plugin-validator-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

function writePlugin(dir, { valid = true } = {}) {
  fs.mkdirSync(path.join(dir, '.claude-plugin'), { recursive: true });
  if (!valid) {
    fs.writeFileSync(path.join(dir, '.claude-plugin', 'plugin.json'), '{}');
    return dir;
  }

  fs.writeFileSync(path.join(dir, 'README.md'), '# Example Plugin\n');
  fs.writeFileSync(path.join(dir, 'LICENSE'), 'MIT License\n');
  fs.writeFileSync(
    path.join(dir, '.claude-plugin', 'plugin.json'),
    JSON.stringify({
      name: 'example-plugin',
      version: '1.0.0',
      description: 'Example plugin for validator tests',
      author: { name: 'Test Author' },
    })
  );
  fs.mkdirSync(path.join(dir, 'skills', 'example-skill'), { recursive: true });
  fs.writeFileSync(
    path.join(dir, 'skills', 'example-skill', 'SKILL.md'),
    '---\nname: example-skill\ndescription: Example skill\n---\n# Example\n'
  );
  return dir;
}

function runCli(args, env = {}) {
  return spawnSync(process.execPath, [VALIDATOR_PATH, ...args], {
    encoding: 'utf8',
    env: { ...process.env, ...env },
  });
}

test('validate() returns the generated report object', (t) => {
  const root = makeTempDir(t);
  const goodDir = writePlugin(path.join(root, 'good-plugin'), { valid: true });
  const badDir = writePlugin(path.join(root, 'bad-plugin'), { valid: false });

  const goodResult = new PluginValidator(goodDir, { showFixes: false }).validate();
  assert.ok(goodResult && typeof goodResult === 'object', 'validate() should return a report object');
  assert.equal(typeof goodResult.errors, 'number');
  assert.equal(goodResult.errors, 0);
  assert.ok(goodResult.score > 0);

  const badResult = new PluginValidator(badDir, { showFixes: false }).validate();
  assert.ok(badResult && typeof badResult === 'object', 'validate() should return a report object');
  assert.ok(badResult.errors > 0);
});

test('single-plugin CLI exits 0 without TypeError for a valid plugin', (t) => {
  const root = makeTempDir(t);
  const goodDir = writePlugin(path.join(root, 'good-plugin'), { valid: true });

  const res = runCli([goodDir, '--no-fixes']);
  assert.equal(res.status, 0, `expected exit 0, got ${res.status}: ${res.stderr}`);
  assert.doesNotMatch(res.stderr, /TypeError/);
});

test('single-plugin CLI exits 1 for a plugin with validation errors', (t) => {
  const root = makeTempDir(t);
  const badDir = writePlugin(path.join(root, 'bad-plugin'), { valid: false });

  const res = runCli([badDir, '--no-fixes']);
  assert.equal(res.status, 1, `expected exit 1, got ${res.status}: ${res.stderr}`);
  assert.doesNotMatch(res.stderr, /TypeError/);
});

test('--installed exits 1 when an installed plugin has errors', (t) => {
  const home = makeTempDir(t);
  const pluginsDir = path.join(home, '.claude', 'plugins');
  writePlugin(path.join(pluginsDir, 'good-plugin'), { valid: true });
  writePlugin(path.join(pluginsDir, 'bad-plugin'), { valid: false });

  const res = runCli(['--installed', '--no-fixes'], { HOME: home, USERPROFILE: home });
  assert.equal(res.status, 1, `expected exit 1, got ${res.status}: ${res.stderr}`);
  assert.doesNotMatch(res.stderr, /TypeError|NaN/);
});
