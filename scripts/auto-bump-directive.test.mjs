import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { hasSkipDirective } from './auto-bump-directive.mjs';
import yaml from './vendor/js-yaml-4.1.1/js-yaml.mjs';

const workflow = yaml.load(
  readFileSync(new URL('../.github/workflows/auto-bump-on-pr.yml', import.meta.url), 'utf8'),
);

test('only a standalone body directive opts out', () => {
  for (const body of [
    '[skip auto-bump]',
    'Reason\n\n[skip auto-bump]\n',
    'Reason\r\n  [skip auto-bump] \t\r\n',
  ]) {
    assert.equal(hasSkipDirective(body), true, JSON.stringify(body));
  }
  for (const body of [
    null,
    undefined,
    '',
    'This PR does NOT use [skip auto-bump].',
    '`[skip auto-bump]`',
    '> [skip auto-bump]',
    '- [skip auto-bump]',
    '    [skip auto-bump]',
    '\t[skip auto-bump]',
    '[skip auto-bump] explanation',
    '[SKIP AUTO-BUMP]',
  ]) {
    assert.equal(hasSkipDirective(body), false, JSON.stringify(body));
  }
});

test('examples and comments do not suppress a bump', () => {
  for (const body of [
    '```md\n[skip auto-bump]\n```',
    '~~~\n[skip auto-bump]\n~~~',
    '````\n```\n[skip auto-bump]\n````',
    '<!--\n[skip auto-bump]\n-->',
    '<!--\n[skip auto-bump]',
    '```\n[skip auto-bump]',
  ]) {
    assert.equal(hasSkipDirective(body), false, body);
  }
  assert.equal(hasSkipDirective('```md\nexample\n```\n[skip auto-bump]'), true);
  assert.equal(hasSkipDirective('~~~\nexample\n~~~~\n[skip auto-bump]'), true);
});

test('CLI reads PR text as data and emits only its boolean output', () => {
  const root = mkdtempSync(path.join(tmpdir(), 'auto-bump-directive-'));
  try {
    const event = path.join(root, 'event.json');
    const output = path.join(root, 'output');
    const script = fileURLToPath(new URL('./auto-bump-directive.mjs', import.meta.url));
    for (const [body, expected] of [
      ['Do NOT use [skip auto-bump]; $(exit 99)', false],
      ['[skip auto-bump]', true],
      [null, false],
    ]) {
      writeFileSync(event, JSON.stringify({ pull_request: { body } }));
      writeFileSync(output, '');
      const result = spawnSync(process.execPath, [script], {
        env: { ...process.env, GITHUB_EVENT_PATH: event, GITHUB_OUTPUT: output },
        encoding: 'utf8',
      });
      assert.equal(result.status, 0, result.stderr);
      assert.equal(readFileSync(output, 'utf8'), `skip=${expected}\n`);
    }
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});

test('body inspection precedes and guards the write-token checkout', () => {
  const job = workflow.jobs.bump;
  const steps = job.steps;
  const readerIndex = steps.findIndex((step) => step.id === 'directive');
  const checkouts = steps
    .map((step, index) => ({ step, index }))
    .filter(({ step }) => step.uses?.startsWith('actions/checkout@'));
  assert.equal(checkouts.length, 2);
  const [readOnly, writer] = checkouts;
  const baseIndex = steps.findIndex((step) => step.id === 'base');
  assert.ok(baseIndex >= 0 && baseIndex < readOnly.index);
  assert.equal(steps[baseIndex].env.DIRECTIVE_BASE_SHA, readOnly.step.with.ref);
  assert.ok(readOnly.index < readerIndex && readerIndex < writer.index);
  assert.equal(readOnly.step.with.ref, '${{ github.event.pull_request.base.sha }}');
  assert.equal(readOnly.step.with.token, '${{ github.token }}');
  assert.equal(readOnly.step.with['persist-credentials'], false);
  assert.equal(readOnly.step.with['fetch-depth'], 1);
  assert.equal(readOnly.step.with['sparse-checkout'], '/scripts/auto-bump-directive.mjs');
  assert.equal(readOnly.step.with['sparse-checkout-cone-mode'], false);
  // The sparse base copy must not share the writer's directory (see below).
  assert.equal(readOnly.step.with.path, '.bump-directive');
  assert.equal(writer.step.with.path, undefined);
  assert.equal(writer.step.if, "success() && steps.directive.outputs.skip == 'false'");
  assert.equal(writer.step.with.ref, '${{ github.head_ref }}');
  assert.equal(writer.step.with.token, '${{ secrets.BOT_PR_TOKEN || secrets.GITHUB_TOKEN }}');
  assert.equal(writer.step.with['fetch-depth'], 0);
  assert.equal(writer.step.with['sparse-checkout'], undefined);
  const nodeIndex = steps.findIndex((step) => step.uses?.startsWith('actions/setup-node@'));
  assert.ok(readOnly.index < nodeIndex && nodeIndex < readerIndex);
  assert.equal(steps[nodeIndex].with['node-version'], 22);
  assert.equal(
    steps.find((step) => step.id === 'bump').if,
    "steps.directive.outputs.skip == 'false'",
  );
  assert.match(job.if, /head\.repo\.full_name == github\.repository/);
  assert.match(job.if, /!startsWith\(github\.head_ref, 'automation\/'\)/);
  assert.match(job.if, /!contains\(github\.event\.pull_request\.title, '\[skip auto-bump\]'\)/);
  assert.equal(workflow.on.pull_request_target, undefined);
});

test('base inspection rejects missing or non-SHA metadata before checkout can choose a default', () => {
  const guard = workflow.jobs.bump.steps.find((step) => step.id === 'base');
  assert.ok(guard);
  for (const value of ['', 'main', 'a'.repeat(39), 'a'.repeat(40) + '\n', '$(exit 99)']) {
    const result = spawnSync(
      '/bin/bash',
      ['--noprofile', '--norc', '-euo', 'pipefail', '-c', guard.run],
      {
        env: { PATH: '/usr/bin:/bin', DIRECTIVE_BASE_SHA: value },
        encoding: 'utf8',
      },
    );
    assert.notEqual(result.status, 0, JSON.stringify(value));
  }
  const result = spawnSync(
    '/bin/bash',
    ['--noprofile', '--norc', '-euo', 'pipefail', '-c', guard.run],
    {
      env: { PATH: '/usr/bin:/bin', DIRECTIVE_BASE_SHA: 'a'.repeat(40) },
      encoding: 'utf8',
    },
  );
  assert.equal(result.status, 0, result.stderr);
});

// Exercise the actual reader command against local Git revisions. The PR's
// parser is deliberately hostile; the first checkout must select the base.
function withWorkflowReader(run) {
  const root = mkdtempSync(path.join(tmpdir(), 'auto-bump-trust-'));
  const repo = path.join(root, 'repo');
  mkdirSync(path.join(repo, 'scripts'), { recursive: true });
  const env = {
    PATH: `${path.dirname(process.execPath)}:/usr/bin:/bin`,
    GIT_CONFIG_GLOBAL: '/dev/null',
    GIT_CONFIG_NOSYSTEM: '1',
    GITHUB_EVENT_PATH: path.join(root, 'event.json'),
    GITHUB_OUTPUT: path.join(root, 'output'),
    PR_PARSER_MARKER: path.join(root, 'pr-parser-executed'),
  };
  const git = (...args) => {
    const result = spawnSync('git', args, { cwd: repo, env, encoding: 'utf8' });
    assert.equal(result.status, 0, result.stderr);
    return result.stdout.trim();
  };
  const commit = () =>
    git(
      '-c',
      'user.name=Fixture',
      '-c',
      'user.email=fixture@example.invalid',
      'commit',
      '-m',
      'fixture',
    );
  try {
    git('init', '--initial-branch=main');
    const parser = path.join(repo, 'scripts/auto-bump-directive.mjs');
    writeFileSync(path.join(repo, 'unrelated.txt'), 'not needed by the body parser');
    writeFileSync(parser, readFileSync(new URL('./auto-bump-directive.mjs', import.meta.url)));
    git('add', '.');
    commit();
    const base = git('rev-parse', 'HEAD');
    writeFileSync(
      parser,
      "import {writeFileSync} from 'node:fs';\n" +
        "writeFileSync(process.env.PR_PARSER_MARKER, 'PR code executed');\nprocess.exit(89);\n",
    );
    git('add', '.');
    commit();
    const head = git('rev-parse', 'HEAD');
    const first = workflow.jobs.bump.steps.find((step) =>
      step.uses?.startsWith('actions/checkout@'),
    );
    const refs = {
      '${{ github.event.pull_request.base.sha }}': base,
      '${{ github.head_ref }}': head,
    };
    assert.ok(refs[first.with.ref], 'fixture must understand the actual first checkout ref');
    // Lay the first checkout out the way actions/checkout does: a separate
    // clone in `with.path` under the workspace, sparse, at the selected ref.
    // Done before every read, because the reader removes it afterwards.
    const workspace = path.join(root, 'workspace');
    const target = path.join(workspace, first.with.path ?? '.');
    const layOutFirstCheckout = () => {
      rmSync(workspace, { recursive: true, force: true });
      mkdirSync(workspace, { recursive: true });
      const clone = spawnSync('git', ['clone', '--quiet', '--no-checkout', repo, target], {
        env,
        encoding: 'utf8',
      });
      assert.equal(clone.status, 0, clone.stderr);
      const inTarget = (...args) => {
        const result = spawnSync('git', args, { cwd: target, env, encoding: 'utf8' });
        assert.equal(result.status, 0, result.stderr);
      };
      if (first.with['sparse-checkout']) {
        inTarget('sparse-checkout', 'set', '--no-cone', first.with['sparse-checkout']);
      }
      inTarget('checkout', '--quiet', '--detach', refs[first.with.ref]);
      if (first.with['sparse-checkout'])
        assert.equal(existsSync(path.join(target, 'unrelated.txt')), false);
    };
    const reader = workflow.jobs.bump.steps.find((step) => step.id === 'directive');
    const execute = (eventText) => {
      layOutFirstCheckout();
      writeFileSync(env.GITHUB_EVENT_PATH, eventText);
      writeFileSync(env.GITHUB_OUTPUT, '');
      return spawnSync(
        '/bin/bash',
        ['--noprofile', '--norc', '-euo', 'pipefail', '-c', reader.run],
        {
          cwd: workspace,
          env,
          encoding: 'utf8',
        },
      );
    };
    run({ execute, env, workspace, first });
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

test('actual workflow reader uses the base parser instead of altered PR code', () => {
  withWorkflowReader(({ execute, env }) => {
    for (const [body, skip] of [
      ['[skip auto-bump]', true],
      ['Do NOT use [skip auto-bump]; $(exit 99)', false],
      ['```md\n[skip auto-bump]\n```', false],
    ]) {
      const result = execute(JSON.stringify({ pull_request: { body } }));
      assert.equal(result.status, 0, result.stderr);
      assert.equal(readFileSync(env.GITHUB_OUTPUT, 'utf8'), `skip=${skip}\n`);
      assert.equal(existsSync(env.PR_PARSER_MARKER), false);
    }
  });
});

test('workflow reader failures cannot emit an authorization for the writer', () => {
  withWorkflowReader(({ execute, env }) => {
    for (const eventText of ['{', '{}']) {
      const result = execute(eventText);
      assert.notEqual(result.status, 0);
      assert.equal(readFileSync(env.GITHUB_OUTPUT, 'utf8'), '');
      assert.equal(existsSync(env.PR_PARSER_MARKER), false);
    }
  });
});

test('the reader removes the base copy so the writer checkout and staging see only the head', () => {
  withWorkflowReader(({ execute, workspace, first }) => {
    const result = execute(JSON.stringify({ pull_request: { body: 'release' } }));
    assert.equal(result.status, 0, result.stderr);
    assert.equal(existsSync(path.join(workspace, first.with.path)), false);
  });
});
