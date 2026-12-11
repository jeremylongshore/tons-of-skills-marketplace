import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { HOSTS, PREFLIGHTS, describe, parseHost, render, runPreflight } from './session-start.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, '..', '..');
const SCRIPT = join(HERE, 'session-start.mjs');

const CHECK = {
  id: 'sample',
  script: 'check.mjs',
  args: ['--flag'],
  timeoutMs: 4000,
  passStatus: 0,
  failStatus: 1,
  onFail: 'fix it',
};
// Real subprocesses get a deadline they cannot reach unless the test is about the deadline:
// starting node on a busy runner can take seconds.
const PATIENT = { ...CHECK, timeoutMs: 60000 };

/** A stand-in for spawnSync that returns a fixed result and records the call. */
function fixed(result, calls = []) {
  return (...args) => {
    calls.push(args);
    return { status: null, signal: null, stdout: '', stderr: '', ...result };
  };
}

function sandbox(t, body) {
  const root = mkdtempSync(join(tmpdir(), 'session-start-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  mkdirSync(join(root, 'scripts'), { recursive: true });
  writeFileSync(join(root, 'check.mjs'), body);
  return root;
}

test('a passing check reports its own line and nothing else', () => {
  const calls = [];
  const result = runPreflight(CHECK, {
    run: fixed({ status: 0, stdout: 'sample: OK (2 files)\n' }, calls),
    root: '/r',
    node: 'node',
  });
  assert.equal(result.state, 'ok');
  assert.deepEqual(describe(result), ['sample: OK (2 files)']);
  assert.deepEqual(calls[0].slice(0, 2), ['node', ['check.mjs', '--flag']]);
  assert.equal(calls[0][2].cwd, '/r');
  assert.equal(calls[0][2].timeout, 4000);
});

test('a passing check with no output still says OK', () => {
  assert.deepEqual(describe(runPreflight(CHECK, { run: fixed({ status: 0 }) })), ['sample: OK']);
});

test('the documented failure status is reported as a finding, with the check output and the fix', () => {
  const result = runPreflight(CHECK, {
    run: fixed({ status: 1, stderr: 'sample: VIOLATION in a.json\nsample: FAIL\n' }),
  });
  assert.equal(result.state, 'failed');
  assert.deepEqual(describe(result), [
    'PRE-FLIGHT FAILED (sample): fix it',
    'sample: VIOLATION in a.json',
    'sample: FAIL',
  ]);
});

test('a check that did not finish is never a pass and never a finding', async (t) => {
  const timeout = Object.assign(new Error('spawnSync node ETIMEDOUT'), { code: 'ETIMEDOUT' });
  const cases = {
    'timed out': [{ error: timeout }, 'no result after 4000 ms'],
    'could not start': [
      { error: Object.assign(new Error('spawn node ENOENT'), { code: 'ENOENT' }) },
      'spawn node ENOENT',
    ],
    'killed by a signal': [{ signal: 'SIGKILL' }, 'stopped by SIGKILL'],
    'unexpected exit status': [{ status: 2 }, 'unexpected exit status 2'],
    'crashed with a usage error status': [
      { status: 127, stderr: 'not found\n' },
      'unexpected exit status 127',
    ],
  };
  for (const [name, [outcome, reason]] of Object.entries(cases)) {
    await t.test(name, () => {
      const result = runPreflight(CHECK, { run: fixed(outcome) });
      assert.equal(result.state, 'could-not-run');
      const text = describe(result);
      assert.equal(text[0], `PRE-FLIGHT COULD NOT RUN (sample): ${reason}. This is not a pass.`);
      assert.equal(text[1], 'Run it yourself: node check.mjs --flag');
      assert.ok(!text.join('\n').includes('FAILED'));
      assert.ok(!text.join('\n').includes('OK'));
    });
  }
});

test('a runner that throws is reported as could not run', () => {
  const result = runPreflight(CHECK, {
    run: () => {
      throw new Error('boom');
    },
  });
  assert.equal(result.state, 'could-not-run');
  assert.equal(result.reason, 'boom');
});

test('real subprocesses: pass, finding, crash and a missing script are told apart', async (t) => {
  await t.test('exit 0', () => {
    const root = sandbox(t, 'console.log("sample: OK"); process.exit(0);');
    assert.equal(runPreflight(PATIENT, { root }).state, 'ok');
  });
  await t.test('exit 1', () => {
    const root = sandbox(t, 'console.error("sample: FAIL"); process.exit(1);');
    assert.equal(runPreflight(PATIENT, { root }).state, 'failed');
  });
  await t.test('an uncaught error is not the failure status of the check', () => {
    const root = sandbox(t, 'process.exit(7);');
    assert.equal(runPreflight(PATIENT, { root }).state, 'could-not-run');
  });
  await t.test(
    'a script that does not exist exits with a status the check never uses for findings',
    () => {
      const root = sandbox(t, '');
      const result = runPreflight({ ...PATIENT, script: 'absent.mjs', failStatus: 3 }, { root });
      assert.equal(result.state, 'could-not-run');
    },
  );
  await t.test('a check that overruns its deadline', () => {
    const root = sandbox(t, 'setTimeout(() => {}, 60000);');
    const result = runPreflight({ ...CHECK, timeoutMs: 300 }, { root });
    assert.equal(result.state, 'could-not-run');
    assert.match(result.reason, /no result after 300 ms|stopped by SIG/);
  });
});

test('Claude Code gets plain text; Codex gets one JSON object carrying the same text', () => {
  const results = [
    { id: 'a', state: 'ok', detail: ['a: OK'], command: 'node a' },
    {
      id: 'b',
      state: 'failed',
      reason: 'fix b',
      detail: ['b: FAIL "quoted" \\ value'],
      command: 'node b',
    },
  ];
  const text = render(results, 'claude');
  assert.equal(text, 'a: OK\nPRE-FLIGHT FAILED (b): fix b\nb: FAIL "quoted" \\ value');
  const envelope = JSON.parse(render(results, 'codex'));
  assert.deepEqual(envelope, {
    continue: true,
    hookSpecificOutput: { hookEventName: 'SessionStart', additionalContext: text },
  });
  assert.equal(render(results, 'codex').includes('\n'), false);
});

test('the host must be named', () => {
  assert.deepEqual(HOSTS, ['claude', 'codex']);
  assert.equal(parseHost(['--host', 'claude']), 'claude');
  assert.equal(parseHost(['--host', 'codex']), 'codex');
  assert.equal(parseHost([]), null);
  assert.equal(parseHost(['--host']), null);
  assert.equal(parseHost(['--host', 'cursor']), null);
  const result = spawnSync(process.execPath, [SCRIPT], { encoding: 'utf8' });
  assert.equal(result.status, 2);
  assert.match(
    result.stderr,
    /Usage: node scripts\/hooks\/session-start\.mjs --host <claude\|codex>/,
  );
  assert.equal(result.stdout, '');
});

test('every registered check is a real, read-only script with a deadline', () => {
  assert.ok(PREFLIGHTS.length >= 1);
  const ids = new Set();
  for (const preflight of PREFLIGHTS) {
    assert.ok(!ids.has(preflight.id), `duplicate id ${preflight.id}`);
    ids.add(preflight.id);
    assert.match(preflight.script, /^scripts\/[\w./-]+\.mjs$/);
    const probe = spawnSync('git', ['ls-files', '--error-unmatch', preflight.script], {
      cwd: ROOT,
      encoding: 'utf8',
    });
    assert.equal(probe.status, 0, `${preflight.script} is not a tracked file`);
    assert.ok(preflight.timeoutMs > 0 && preflight.timeoutMs <= 5000);
    assert.notEqual(preflight.passStatus, preflight.failStatus);
    assert.ok(preflight.onFail.length > 20);
  }
});

test('the real hook exits 0 on both hosts and never blocks a session', async (t) => {
  for (const host of HOSTS) {
    await t.test(host, () => {
      const result = spawnSync(process.execPath, [SCRIPT, '--host', host], {
        cwd: ROOT,
        encoding: 'utf8',
      });
      assert.equal(result.status, 0, result.stderr);
      const text =
        host === 'codex'
          ? JSON.parse(result.stdout).hookSpecificOutput.additionalContext
          : result.stdout;
      assert.match(text, /mcp-plaintext-creds/);
    });
  }
});

test('a finding on this machine does not change the exit status', (t) => {
  // The hook reports; the commit path blocks. Run the real script against a checkout
  // whose registered check always reports a finding.
  const root = mkdtempSync(join(tmpdir(), 'session-start-finding-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  mkdirSync(join(root, 'scripts', 'hooks'), { recursive: true });
  spawnSync('cp', [SCRIPT, join(root, 'scripts', 'hooks', 'session-start.mjs')]);
  writeFileSync(
    join(root, 'scripts', 'check-mcp-plaintext-creds.mjs'),
    'console.error("mcp-plaintext-creds: FAIL — 1 plaintext credential(s)."); process.exit(1);',
  );
  const result = spawnSync(
    process.execPath,
    [join(root, 'scripts', 'hooks', 'session-start.mjs'), '--host', 'claude'],
    {
      encoding: 'utf8',
    },
  );
  assert.equal(result.status, 0);
  assert.match(result.stdout, /^PRE-FLIGHT FAILED \(mcp-plaintext-creds\): /);
  assert.match(result.stdout, /mcp-plaintext-creds: FAIL/);
});
