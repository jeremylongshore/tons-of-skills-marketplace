import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { checkRegistry, registryLookup } from './publish-registry-check.mjs';

const row = (name, version = '1.0.1') => ({
  name: `@intentsolutionsio/${name}`,
  version,
  dir: `plugins/x/${name}`,
  reasonCode: 'FIRST_PARTY_CANDIDATE',
  versionIntent: 'VERSION_CHANGED',
});

const answers = (table) => async (name, version) => table[`${name}@${version}`] ?? 'unknown';

test('a candidate already on npm is left out and an absent one is kept unchanged', async () => {
  const report = { firstPartyCandidates: [row('on-npm'), row('new')], releaseTagSkipped: [] };
  const result = await checkRegistry(report, {
    lookup: answers({
      '@intentsolutionsio/on-npm@1.0.1': 'present',
      '@intentsolutionsio/new@1.0.1': 'absent',
    }),
  });
  assert.deepEqual(result.publish, [row('new')]);
  assert.deepEqual(result.alreadyOnNpm, [row('on-npm')]);
  assert.deepEqual(result.lookupFailed, []);
});

test('a candidate the registry could not answer for stays a candidate and is reported', async () => {
  const report = { firstPartyCandidates: [row('unsure')], releaseTagSkipped: [] };
  const result = await checkRegistry(report, { lookup: answers({}) });
  assert.deepEqual(result.publish, [row('unsure')]);
  assert.deepEqual(result.alreadyOnNpm, []);
  assert.deepEqual(result.lookupFailed, [{ ...row('unsure'), list: 'candidate' }]);
});

test('a tagged version missing from npm is reported and never becomes a candidate', async () => {
  const report = {
    firstPartyCandidates: [],
    releaseTagSkipped: [row('died-after-tag'), row('released'), row('unsure')],
  };
  const result = await checkRegistry(report, {
    lookup: answers({
      '@intentsolutionsio/died-after-tag@1.0.1': 'absent',
      '@intentsolutionsio/released@1.0.1': 'present',
    }),
  });
  assert.deepEqual(result.publish, []);
  assert.deepEqual(result.taggedNotOnNpm, [row('died-after-tag')]);
  assert.deepEqual(result.lookupFailed, [{ ...row('unsure'), list: 'tagged' }]);
});

test('the registry can never add a candidate', async () => {
  const report = {
    firstPartyCandidates: [],
    releaseTagSkipped: [],
    unchangedVersionSkipped: [row('old-and-missing-from-npm')],
    mirrorSkipped: [row('mirror')],
  };
  let asked = 0;
  const result = await checkRegistry(report, {
    lookup: async () => {
      asked += 1;
      return 'absent';
    },
  });
  assert.equal(asked, 0);
  assert.deepEqual(result, { publish: [], alreadyOnNpm: [], taggedNotOnNpm: [], lookupFailed: [] });
});

test('a report without a candidate list is refused', async () => {
  await assert.rejects(checkRegistry({}), /firstPartyCandidates/);
  await assert.rejects(checkRegistry(null), /firstPartyCandidates/);
});

test('only a 200 means present and only a 404 means absent', async () => {
  const seen = [];
  const reply = (status) => async (url, options) => {
    seen.push([url, options.method, options.redirect]);
    return { status };
  };
  const name = '@intentsolutionsio/example';
  assert.equal(await registryLookup(name, '1.0.1', { fetchImpl: reply(200) }), 'present');
  assert.equal(await registryLookup(name, '1.0.1', { fetchImpl: reply(404) }), 'absent');
  for (const status of [301, 401, 403, 429, 500, 503]) {
    assert.equal(await registryLookup(name, '1.0.1', { fetchImpl: reply(status) }), 'unknown');
  }
  assert.deepEqual(seen[0], [
    'https://registry.npmjs.org/@intentsolutionsio%2Fexample/1.0.1',
    'GET',
    'error',
  ]);
});

test('a network error or a timeout is unknown, not absent', async () => {
  const name = '@intentsolutionsio/example';
  const boom = async () => {
    throw new Error('getaddrinfo ENOTFOUND');
  };
  assert.equal(await registryLookup(name, '1.0.1', { fetchImpl: boom }), 'unknown');
  const never = (url, { signal }) =>
    new Promise((resolve, reject) => {
      signal.addEventListener('abort', () => reject(signal.reason));
    });
  assert.equal(await registryLookup(name, '1.0.1', { fetchImpl: never, timeoutMs: 20 }), 'unknown');
});

test('a name or version that could change the request path is never sent', async () => {
  let asked = 0;
  const count = async () => {
    asked += 1;
    return { status: 200 };
  };
  for (const [name, version] of [
    ['@other/example', '1.0.1'],
    ['@intentsolutionsio/../etc', '1.0.1'],
    ['@intentsolutionsio/a/b', '1.0.1'],
    ['@intentsolutionsio/Example', '1.0.1'],
    ['@intentsolutionsio/example', '1.0.1/../../x'],
    ['@intentsolutionsio/example', '1.0.1?x=1'],
    ['@intentsolutionsio/example', ''],
  ]) {
    assert.equal(await registryLookup(name, version, { fetchImpl: count }), 'unknown');
  }
  assert.equal(asked, 0);
});

test('the command reads a report file and refuses a missing argument', () => {
  const script = path.join(process.cwd(), 'scripts/publish-registry-check.mjs');
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'registry-check-'));
  try {
    const file = path.join(directory, 'report.json');
    fs.writeFileSync(file, JSON.stringify({ firstPartyCandidates: [], releaseTagSkipped: [] }));
    const ok = spawnSync(process.execPath, [script, file], { encoding: 'utf8' });
    assert.equal(ok.status, 0, ok.stderr);
    assert.deepEqual(JSON.parse(ok.stdout), {
      publish: [],
      alreadyOnNpm: [],
      taggedNotOnNpm: [],
      lookupFailed: [],
    });
    const none = spawnSync(process.execPath, [script], { encoding: 'utf8' });
    assert.equal(none.status, 2);
    assert.equal(none.stdout, '');
    fs.writeFileSync(file, '{not json');
    const bad = spawnSync(process.execPath, [script, file], { encoding: 'utf8' });
    assert.equal(bad.status, 2);
    assert.equal(bad.stdout, '');
  } finally {
    fs.rmSync(directory, { recursive: true, force: true });
  }
});
