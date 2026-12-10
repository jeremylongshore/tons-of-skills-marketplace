import assert from 'node:assert/strict';
import { test } from 'node:test';
import { daySlices, percentile, summarize, summarizeJobs } from './measure-ci-runs.mjs';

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
