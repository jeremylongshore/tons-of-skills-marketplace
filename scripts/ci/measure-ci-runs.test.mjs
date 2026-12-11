import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  daySlices,
  isSetupStep,
  percentile,
  summarize,
  summarizeJobPhases,
  summarizeJobs,
  summarizePullRequests,
} from './measure-ci-runs.mjs';

const VALIDATE = '.github/workflows/validate-plugins.yml';
const run = (over) => ({
  id: Math.random(),
  name: 'Validate Plugins',
  path: VALIDATE,
  event: 'pull_request',
  status: 'completed',
  conclusion: 'success',
  run_attempt: 1,
  run_started_at: '2026-12-01T00:00:00Z',
  updated_at: '2026-12-01T00:05:00Z',
  created_at: '2026-12-01T00:00:00Z',
  ...over,
});

test('percentile uses nearest rank and handles empty input', () => {
  assert.equal(percentile([], 50), null);
  assert.equal(percentile([30, 10, 20], 50), 20);
  assert.equal(percentile([10, 20, 30, 40], 90), 40);
  assert.equal(percentile([7], 90), 7);
});

test('daySlices covers the window with contiguous one-day ranges', () => {
  const slices = daySlices('2026-12-10T00:00:00Z', 3);
  assert.deepEqual(slices, [
    { from: '2026-12-07T00:00:00Z', to: '2026-12-07T23:59:59Z' },
    { from: '2026-12-08T00:00:00Z', to: '2026-12-08T23:59:59Z' },
    { from: '2026-12-09T00:00:00Z', to: '2026-12-09T23:59:59Z' },
  ]);
  assert.throws(() => daySlices('not a date', 3));
  assert.throws(() => daySlices('2026-12-10T00:00:00Z', 0));
});

test('summarize measures wall clock on first attempts only', () => {
  const report = summarize([
    run({ updated_at: '2026-12-01T00:05:00Z' }),
    run({ updated_at: '2026-12-01T00:07:00Z', conclusion: 'failure' }),
    // A rerun: counted as a rerun, excluded from the wall-clock sample.
    run({ run_attempt: 2, updated_at: '2026-12-01T03:00:00Z' }),
    run({ conclusion: 'action_required' }),
    run({ conclusion: 'cancelled' }),
  ]);
  const pr = report.pull_request_validation;
  assert.equal(pr.runs, 5);
  assert.equal(pr.decided, 3);
  assert.equal(pr.failed, 1);
  assert.equal(pr.rerun, 1);
  assert.equal(pr.awaiting_fork_approval, 1);
  assert.equal(pr.cancelled, 1);
  assert.deepEqual(pr.first_attempt_seconds, { n: 2, p50: 300, p90: 420, max: 420 });
  assert.equal(report.by_workflow[VALIDATE].reruns, 1);
});

test('summarize counts scheduled failures per workflow', () => {
  const path = '.github/workflows/update-npm-stats.yml';
  const report = summarize([
    run({ path, name: 'stats', event: 'schedule', conclusion: 'failure' }),
    run({ path, name: 'stats', event: 'schedule', conclusion: 'success' }),
    run({ path, name: 'stats', event: 'workflow_dispatch', conclusion: 'failure' }),
  ]);
  assert.deepEqual(report.scheduled[path], { name: 'stats', runs: 2, failures: 1 });
  assert.equal(report.pull_request_validation.runs, 0);
  assert.equal(report.pull_request_validation.first_attempt_seconds.p50, null);
});

test('summarizeJobs ignores skipped jobs and sums runner seconds per run', () => {
  const job = (name, secs, conclusion = 'success') => ({
    name,
    conclusion,
    started_at: '2026-12-01T00:00:00Z',
    completed_at: new Date(Date.parse('2026-12-01T00:00:00Z') + secs * 1000).toISOString(),
  });
  const report = summarizeJobs([
    [job('validate', 100), job('test', 300), job('eslint', 5, 'skipped')],
    [job('validate', 200), job('test', 100)],
  ]);
  assert.equal(report.sampled_runs, 2);
  assert.deepEqual(report.runner_seconds_per_run, { p50: 300, p90: 400 });
  assert.deepEqual(report.jobs, [
    { name: 'validate', samples: 2, median_seconds: 100 },
    { name: 'test', samples: 2, median_seconds: 100 },
  ]);
});

const step = (name, from, to, over = {}) => ({
  name,
  started_at: `2026-12-01T00:${from}Z`,
  completed_at: `2026-12-01T00:${to}Z`,
  conclusion: 'success',
  ...over,
});

test('setup steps are recognised by name and everything else is work', () => {
  for (const name of [
    'Set up job',
    'Checkout repository',
    'Run actions/checkout@v7',
    'Run actions/setup-node@v7',
    'Run pnpm/action-setup@v6',
    'Setup Node.js',
    'Install dependencies',
    'Enable repository-pinned pnpm',
    'Post Run actions/checkout@v7',
    'Complete job',
    'Fetch the bot-token pre-flight',
  ]) {
    assert.equal(isSetupStep(name), true, name);
  }
  for (const name of [
    'Run validators',
    'Check deterministic marketplace projections',
    'Lint',
    '',
  ]) {
    assert.equal(isSetupStep(name), false, name);
  }
  assert.equal(isSetupStep(undefined), false);
});

test('job phases split a run into its longest queue wait, setup and work', () => {
  const jobs = [
    {
      created_at: '2026-12-01T00:00:00Z',
      started_at: '2026-12-01T00:00:10Z',
      completed_at: '2026-12-01T00:02:00Z',
      conclusion: 'success',
      steps: [
        step('Set up job', '00:10', '00:12'),
        step('Checkout repository', '00:12', '00:22'),
        step('Run validators', '00:22', '01:52'),
        step('Complete job', '01:52', '01:53'),
      ],
    },
    {
      created_at: '2026-12-01T00:00:00Z',
      started_at: '2026-12-01T00:00:40Z',
      completed_at: '2026-12-01T00:01:30Z',
      conclusion: 'success',
      steps: [step('Install dependencies', '00:40', '01:00'), step('Lint', '01:00', '01:30')],
    },
    // A skipped job and a skipped step add nothing.
    { created_at: '2026-12-01T00:00:00Z', conclusion: 'skipped', steps: [] },
  ];
  jobs[1].steps.push(step('Deploy', '01:30', '01:30', { conclusion: 'skipped' }));
  const phases = summarizeJobPhases([jobs]);
  assert.equal(phases.sampled_runs, 1);
  assert.deepEqual(phases.longest_queue_seconds, { p50: 40, p90: 40 });
  assert.deepEqual(phases.setup_seconds_per_run, { p50: 33, p90: 33 });
  assert.deepEqual(phases.work_seconds_per_run, { p50: 120, p90: 120 });
  assert.equal(phases.setup_share, 0.216);
});

test('job phases with nothing measured report nulls, not zero shares', () => {
  const phases = summarizeJobPhases([]);
  assert.equal(phases.sampled_runs, 0);
  assert.equal(phases.setup_share, null);
  assert.deepEqual(phases.longest_queue_seconds, { p50: null, p90: null });
});

const pr = (over) => ({
  number: 1,
  created_at: '2026-12-01T00:00:00Z',
  merged_at: '2026-12-01T02:00:00Z',
  head_sha: 'c',
  head_ref: 'fix/x',
  head_repo: 'owner/repo',
  ...over,
});

test('pull requests report validated heads, green-to-merge wait and merges without a green head', () => {
  const runs = [
    // Pull request 1: three heads, the merged one green 10 minutes before the merge.
    run({ pr_numbers: [1], head_sha: 'a', conclusion: 'failure' }),
    run({ pr_numbers: [1], head_sha: 'b' }),
    run({ pr_numbers: [1], head_sha: 'c', updated_at: '2026-12-01T01:50:00Z' }),
    run({ pr_numbers: [1], head_sha: 'c', updated_at: '2026-12-01T01:40:00Z' }),
    // Pull request 2: a fork, matched by repository and branch while it was open.
    run({
      pr_numbers: [],
      head_repo: 'fork/repo',
      head_branch: 'patch-1',
      head_sha: 'f',
      created_at: '2026-12-01T00:30:00Z',
      updated_at: '2026-12-01T00:35:00Z',
    }),
    // Same fork branch, but before the pull request existed: not its run.
    run({
      pr_numbers: [],
      head_repo: 'fork/repo',
      head_branch: 'patch-1',
      head_sha: 'old',
      created_at: '2026-11-20T00:00:00Z',
    }),
    // Pull request 3: its merged head never had a green run.
    run({ pr_numbers: [3], head_sha: 'x' }),
    run({ pr_numbers: [3], head_sha: 'y', conclusion: 'failure' }),
    // Not a validation run: ignored.
    run({ pr_numbers: [1], head_sha: 'zzz', path: '.github/workflows/other.yml' }),
  ];
  const summary = summarizePullRequests(
    [
      pr({ number: 1 }),
      pr({ number: 2, head_sha: 'f', head_ref: 'patch-1', head_repo: 'fork/repo' }),
      pr({ number: 3, head_sha: 'y' }),
      // Pull request 4 has no validation run in the window at all.
      pr({ number: 4, head_sha: 'q', head_ref: 'other' }),
    ],
    runs,
  );
  assert.equal(summary.merged, 4);
  assert.equal(summary.with_validation_runs, 3);
  assert.deepEqual(summary.validated_heads_per_pull_request, { p50: 2, p90: 3, max: 3 });
  assert.equal(summary.single_head, 1);
  assert.equal(summary.merged_without_green_validation_on_head, 1);
  // 600 s for pull request 1 (the later green run), 5,100 s for the fork.
  assert.deepEqual(summary.green_to_merge_seconds, { n: 2, p50: 600, p90: 5100 });
});

test('a green run that finished after the merge is not counted as a wait', () => {
  const summary = summarizePullRequests(
    [pr({ number: 9 })],
    [run({ pr_numbers: [9], head_sha: 'c', updated_at: '2026-12-01T03:00:00Z' })],
  );
  assert.equal(summary.merged_without_green_validation_on_head, 0);
  assert.deepEqual(summary.green_to_merge_seconds, { n: 0, p50: null, p90: null });
});
