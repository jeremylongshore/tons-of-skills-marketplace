import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

// Execute the actual published recipe, with a synthetic SDK and no network.
// Transpilation checks these runtime paths, not SDK-version compatibility.
const recipeUrl = new URL(
  '../plugins/saas-packs/sentry-pack/skills/sentry-reliability-patterns/references/graceful-degradation.md',
  import.meta.url,
);

function recipe(overrides = {}) {
  const markdown = fs.readFileSync(recipeUrl, 'utf8');
  const block = markdown.match(/```typescript\r?\n([\s\S]*?)\r?\n```/);
  assert.ok(block, 'published safe-init TypeScript example exists');
  const compiled = ts.transpileModule(block[1], {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const logs = [];
  let options;
  const sdk = {
    init(value) {
      options = value;
    },
    getClient: () => ({}),
    withScope: (callback) => callback({ setContext() {} }),
    captureException: () => 'synthetic-event',
    ...overrides,
  };
  const exports = {};
  const record = (...args) => logs.push(args.map(String).join(' '));
  const sandbox = {
    exports,
    require: (name) => {
      assert.equal(name, '@sentry/node', 'recipe must not acquire other dependencies');
      return sdk;
    },
    process: { env: {} },
    console: { error: record, warn: record, log: record },
  };
  new vm.Script(compiled, { filename: 'published-sentry-safe-fixture.cjs' }).runInNewContext(
    sandbox,
    { timeout: 1000 },
  );
  return { exports, logs, options: () => options };
}

test('an absent hook keeps the event without inventing a delivery receipt', async () => {
  const fixture = recipe();
  assert.equal(fixture.exports.initSentrySafe('synthetic-dsn'), true);
  const event = { message: 'synthetic' };
  assert.equal(await fixture.options().beforeSend(event, {}), event);
});

test('malformed configured hooks are dropped rather than treated as absent', async () => {
  for (const hook of [false, null, 0, '']) {
    const fixture = recipe();
    fixture.exports.initSentrySafe('synthetic-dsn', { beforeSend: hook });
    assert.equal(await fixture.options().beforeSend({ message: 'private-event-canary' }, {}), null);
    assert.doesNotMatch(fixture.logs.join('\n'), /private-/);
  }
});

test('an intentional null drop is preserved and the hook is called once', async () => {
  const fixture = recipe();
  let calls = 0;
  fixture.exports.initSentrySafe('synthetic-dsn', {
    beforeSend: () => {
      calls += 1;
      return null;
    },
  });
  assert.equal(await fixture.options().beforeSend({ message: 'drop-me' }, {}), null);
  assert.equal(calls, 1);
});

test('a hook can return its sanitized replacement event', async () => {
  const fixture = recipe();
  const sanitized = { message: 'sanitized' };
  fixture.exports.initSentrySafe('synthetic-dsn', { beforeSend: () => sanitized });
  assert.equal(await fixture.options().beforeSend({ message: 'private-canary' }, {}), sanitized);
});

test('invalid hook results are dropped rather than restoring the original payload', async () => {
  for (const result of [undefined, false, 'invalid', []]) {
    const fixture = recipe();
    fixture.exports.initSentrySafe('synthetic-dsn', { beforeSend: () => result });
    assert.equal(await fixture.options().beforeSend({ message: 'private-canary' }, {}), null);
  }
});

test('a throwing privacy hook drops the event without logging the error contents', async () => {
  const fixture = recipe();
  fixture.exports.initSentrySafe('synthetic-dsn', {
    beforeSend: () => {
      throw new Error('private-hook-canary');
    },
  });
  assert.equal(await fixture.options().beforeSend({ message: 'private-event-canary' }, {}), null);
  assert.doesNotMatch(fixture.logs.join('\n'), /private-/);
});

test('a rejected asynchronous hook is contained without a raw-event fallback', async () => {
  const fixture = recipe();
  fixture.exports.initSentrySafe('synthetic-dsn', {
    beforeSend: async () => {
      throw new Error('private-rejection-canary');
    },
  });
  assert.equal(await fixture.options().beforeSend({ message: 'private-event-canary' }, {}), null);
  assert.doesNotMatch(fixture.logs.join('\n'), /private-/);
});

test('an asynchronous intentional drop is preserved', async () => {
  const fixture = recipe();
  fixture.exports.initSentrySafe('synthetic-dsn', { beforeSend: async () => null });
  assert.equal(await fixture.options().beforeSend({ message: 'synthetic' }, {}), null);
});

test('degraded capture emits no raw error, stack or context into fallback logs', () => {
  const fixture = recipe();
  assert.equal(
    fixture.exports.captureError(new Error('private-error-canary'), {
      token: 'private-context-canary',
    }),
    undefined,
  );
  assert.doesNotMatch(fixture.logs.join('\n'), /private-/);
});

test('initialization failures do not echo secret-bearing exception text', () => {
  const fixture = recipe({
    init() {
      throw new Error('private-init-canary');
    },
  });
  assert.equal(fixture.exports.initSentrySafe('synthetic-dsn'), false);
  assert.doesNotMatch(fixture.logs.join('\n'), /private-/);
});

test('capture failures keep fallback diagnostics bounded and sanitized', () => {
  const fixture = recipe({
    captureException() {
      throw new Error('private-capture-canary');
    },
  });
  fixture.exports.initSentrySafe('synthetic-dsn');
  assert.equal(fixture.exports.captureError(new Error('private-error-canary')), undefined);
  assert.doesNotMatch(fixture.logs.join('\n'), /private-/);
});
