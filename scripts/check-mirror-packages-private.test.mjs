import { deepEqual, equal } from 'node:assert/strict';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { test } from 'node:test';
import { formatReport, scanMirrorPackages } from './check-mirror-packages-private.mjs';

function fixture(privateValue, extra = {}) {
  const root = mkdtempSync(join(tmpdir(), 'mirror-private-'));
  const plugin = join(root, 'plugins', 'fixture', 'example');
  mkdirSync(plugin, { recursive: true });
  writeFileSync(join(plugin, '.source.json'), '{"source":"upstream/example"}\n');
  writeFileSync(
    join(plugin, 'package.json'),
    JSON.stringify({ name: '@example/mirror', private: privateValue, ...extra }),
  );
  return root;
}

test('machine-provenance package passes only when private is true', () => {
  const root = fixture(true);
  try {
    const result = scanMirrorPackages(root);
    equal(result.markerCount, 1);
    equal(result.packageCount, 1);
    deepEqual(result.violations, []);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('machine-provenance package is reported when publishable', () => {
  const root = fixture(false);
  try {
    const result = scanMirrorPackages(root);
    equal(result.violations.length, 1);
    equal(result.violations[0].name, '@example/mirror');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('a private mirror package with no install lifecycle script is clean', () => {
  const root = fixture(true, { scripts: { test: 'vitest run', 'hooks:install': 'node hooks.js' } });
  try {
    const result = scanMirrorPackages(root);
    deepEqual(result.violations, []);
    deepEqual(result.lifecycleViolations, []);
    equal(formatReport(result).includes('Install lifecycle script violations: 0'), true);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

for (const name of ['preinstall', 'install', 'postinstall', 'prepare']) {
  test(`a private mirror package that declares ${name} is reported`, () => {
    const root = fixture(true, { scripts: { [name]: 'node anything.js', test: 'vitest run' } });
    try {
      const result = scanMirrorPackages(root);
      deepEqual(result.violations, []);
      equal(result.lifecycleViolations.length, 1);
      deepEqual(result.lifecycleViolations[0].lifecycle, [name]);
      equal(formatReport(result).includes(`package.json (${name})`), true);
    } finally {
      rmSync(root, { recursive: true, force: true });
    }
  });
}

test('a malformed scripts value is not read as a lifecycle declaration', () => {
  for (const scripts of [null, 'postinstall', ['postinstall']]) {
    const root = fixture(true, { scripts });
    try {
      deepEqual(scanMirrorPackages(root).lifecycleViolations, []);
    } finally {
      rmSync(root, { recursive: true, force: true });
    }
  }
});

test('the tracked repository has no mirror package with an install lifecycle script', () => {
  const result = scanMirrorPackages(join(import.meta.dirname, '..'));
  deepEqual(
    result.lifecycleViolations.map((item) => item.packagePath),
    [],
  );
});
