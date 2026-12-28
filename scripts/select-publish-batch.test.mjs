import assert from 'node:assert/strict';
import test from 'node:test';
import { changeKind, latestOnNpm, MAX_BATCH, selectBatch } from './select-publish-batch.mjs';

const row = (name, version) => ({
  name: `@intentsolutionsio/${name}`,
  version,
  dir: `plugins/x/${name}`,
});
const names = (rows) => rows.map((entry) => entry.name.split('/')[1]);

test('names the part of the version that moved, and refuses to call a downgrade a release', () => {
  assert.equal(changeKind('1.0.2', '1.0.3'), 'patch');
  assert.equal(changeKind('1.0.9', '1.10.0'), 'minor');
  assert.equal(changeKind('1.9.9', '2.0.0'), 'major');
  assert.equal(changeKind(null, '0.1.0'), 'new');
  assert.equal(changeKind('1.0.3', '1.0.3'), 'not-newer');
  assert.equal(changeKind('2.0.0', '1.9.9'), 'not-newer');
  assert.equal(changeKind('1.2.0', '1.1.9'), 'not-newer');
  assert.throws(() => changeKind('1.0.0', '1.0.1-beta.1'), /plain/);
  assert.throws(() => changeKind('1.0.0-rc.1', '1.0.1'), /plain/);
});

test('releases one kind, capped at the batch size, in a stable order', async () => {
  const table = { a: '1.0.0', b: '1.0.0', c: '1.0.0', d: '1.0.0', e: null, f: '3.0.0' };
  const rows = [
    row('c', '1.0.1'),
    row('a', '1.0.1'),
    row('d', '2.0.0'),
    row('b', '1.0.1'),
    row('e', '0.1.0'),
    row('f', '2.0.0'),
  ];
  const latest = async (name) => table[name.split('/')[1]];
  const patch = await selectBatch(rows, { kind: 'patch', size: 2, latest });
  assert.deepEqual(names(patch.batch), ['a', 'b']);
  assert.deepEqual(names(patch.waiting), ['c']);
  assert.deepEqual(names(patch.notNewer), ['f']);
  assert.deepEqual(patch.counts, { patch: 3, minor: 0, major: 1, new: 1 });
  assert.equal(patch.batch[0].npmLatest, '1.0.0');
  const fresh = await selectBatch(rows, { kind: 'new', size: 25, latest });
  assert.deepEqual(names(fresh.batch), ['e']);
});

test('a held package stays out, frees its place, and a misspelled name stops the run', async () => {
  const rows = [row('a', '0.1.0'), row('b', '0.1.0'), row('c', '0.1.0')];
  const options = { kind: 'new', size: 2, latest: async () => null };
  const result = await selectBatch(rows, { ...options, hold: ['@intentsolutionsio/a'] });
  assert.deepEqual(names(result.batch), ['b', 'c']);
  assert.deepEqual(names(result.held), ['a']);
  assert.deepEqual(result.waiting, []);
  assert.equal(result.counts.new, 3);
  for (const typo of ['@intentsolutionsio/aa', 'a']) {
    await assert.rejects(selectBatch(rows, { ...options, hold: [typo] }), /Cannot hold/);
  }
});

test('a package npm gives no clear answer about is reported and never published', async () => {
  const latest = async () => {
    throw new Error('npm answered 429');
  };
  const result = await selectBatch([row('a', '1.0.1')], { kind: 'patch', size: 5, latest });
  assert.deepEqual(result.batch, []);
  assert.equal(result.lookupFailed[0].reason, 'npm answered 429');
});

test('refuses an unknown kind or a batch outside the limit', async () => {
  for (const size of [0, 1.5, MAX_BATCH + 1, NaN]) {
    await assert.rejects(selectBatch([], { kind: 'patch', size }), /Batch size/);
  }
  await assert.rejects(selectBatch([], { kind: 'all', size: 5 }), /Kind must be/);
});

test('only a 404 means the package is not on npm', async () => {
  const reply = (status, body) => ({ fetchImpl: async () => ({ status, json: async () => body }) });
  assert.equal(await latestOnNpm('@intentsolutionsio/a', reply(404)), null);
  assert.equal(
    await latestOnNpm('@intentsolutionsio/a', reply(200, { 'dist-tags': { latest: '1.0.0' } })),
    '1.0.0',
  );
  await assert.rejects(latestOnNpm('@intentsolutionsio/a', reply(429)), /429/);
  await assert.rejects(latestOnNpm('@intentsolutionsio/a', reply(401)), /401/);
  await assert.rejects(latestOnNpm('@intentsolutionsio/a', reply(200, {})), /no latest/);
  await assert.rejects(latestOnNpm('../evil', reply(404)), /unexpected package name/);
});
