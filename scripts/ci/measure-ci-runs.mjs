#!/usr/bin/env node
/**
 * Read-only CI baseline: what the Actions runs of a window actually cost.
 *
 * Enumerates workflow runs day by day (GitHub caps one `created` query at
 * 1,000 results, so a wide window undercounts), then reports per-workflow
 * volume, rerun rate, first-attempt wall clock for pull-request validation,
 * scheduled-job failures, and per-job seconds from a sample of green runs.
 * Writes nothing to GitHub. Usage:
 *
 *   node scripts/ci/measure-ci-runs.mjs --repo OWNER/REPO --days 30 \
 *     [--until 2026-12-10T00:00:00Z] [--job-sample 30] [--out report.json]
 */
import { spawnSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const VALIDATE = '.github/workflows/validate-plugins.yml';
const DAY_MS = 86_400_000;
const seconds = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / 1000);

export function percentile(values, p) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.min(sorted.length - 1, Math.ceil((p / 100) * sorted.length) - 1)];
}

export function daySlices(untilIso, days) {
  const end = Date.parse(untilIso);
  if (!Number.isFinite(end) || !Number.isInteger(days) || days < 1) {
    throw new Error('daySlices needs an ISO end time and a whole number of days');
  }
  const iso = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');
  return Array.from({ length: days }, (_, i) => {
    const from = end - (days - i) * DAY_MS;
    return { from: iso(from), to: iso(from + DAY_MS - 1000) };
  });
}

/** Aggregate run records into the baseline. Pure: no clock, no network. */
export function summarize(runs) {
  const byWorkflow = {};
  for (const run of runs) {
    const row = (byWorkflow[run.path] ??= { name: run.name, runs: 0, reruns: 0, conclusions: {} });
    row.runs += 1;
    if (run.run_attempt > 1) row.reruns += 1;
    const key = run.conclusion ?? run.status;
    row.conclusions[key] = (row.conclusions[key] ?? 0) + 1;
  }

  const prValidate = runs.filter((r) => r.path === VALIDATE && r.event === 'pull_request');
  const decided = prValidate.filter((r) => ['success', 'failure'].includes(r.conclusion));
  // A rerun keeps the run id and moves updated_at, so only attempt 1 has an
  // honest start-to-finish span.
  const firstAttempt = decided
    .filter((r) => r.run_attempt === 1 && r.run_started_at)
    .map((r) => seconds(r.run_started_at, r.updated_at))
    .filter((s) => s > 0);

  const scheduled = {};
  for (const run of runs.filter((r) => r.event === 'schedule')) {
    const row = (scheduled[run.path] ??= { name: run.name, runs: 0, failures: 0 });
    row.runs += 1;
    if (run.conclusion === 'failure') row.failures += 1;
  }

  return {
    total_runs: runs.length,
    by_workflow: byWorkflow,
    pull_request_validation: {
      runs: prValidate.length,
      decided: decided.length,
      failed: decided.filter((r) => r.conclusion === 'failure').length,
      rerun: decided.filter((r) => r.run_attempt > 1).length,
      awaiting_fork_approval: prValidate.filter((r) => r.conclusion === 'action_required').length,
      cancelled: prValidate.filter((r) => r.conclusion === 'cancelled').length,
      first_attempt_seconds: {
        n: firstAttempt.length,
        p50: percentile(firstAttempt, 50),
        p90: percentile(firstAttempt, 90),
        max: firstAttempt.length ? Math.max(...firstAttempt) : null,
      },
    },
    scheduled,
  };
}

/** Per-job medians and the summed runner seconds of each sampled run. */
export function summarizeJobs(jobsPerRun) {
  const perJob = {};
  const sums = [];
  for (const jobs of jobsPerRun) {
    let sum = 0;
    for (const job of jobs) {
      if (!job.started_at || !job.completed_at || job.conclusion === 'skipped') continue;
      const s = seconds(job.started_at, job.completed_at);
      if (s < 0) continue;
      (perJob[job.name] ??= []).push(s);
      sum += s;
    }
    sums.push(sum);
  }
  const jobs = Object.entries(perJob)
    .map(([name, v]) => ({ name, samples: v.length, median_seconds: percentile(v, 50) }))
    .sort((a, b) => b.median_seconds - a.median_seconds);
  return {
    sampled_runs: jobsPerRun.length,
    runner_seconds_per_run: { p50: percentile(sums, 50), p90: percentile(sums, 90) },
    jobs,
  };
}

function gh(path) {
  const result = spawnSync('gh', ['api', path], { encoding: 'utf8', maxBuffer: 256 * 1024 * 1024 });
  if (result.status !== 0) throw new Error(`gh api ${path} failed: ${result.stderr.trim()}`);
  return JSON.parse(result.stdout);
}

function collectRuns(repo, slices) {
  const runs = new Map();
  for (const { from, to } of slices) {
    for (let page = 1; page <= 10; page += 1) {
      const body = gh(
        `repos/${repo}/actions/runs?created=${from}..${to}&per_page=100&page=${page}`,
      );
      if (page === 1 && body.total_count > 1000) {
        throw new Error(
          `${from}: ${body.total_count} runs in one day exceeds the 1,000-result cap`,
        );
      }
      for (const r of body.workflow_runs) {
        runs.set(r.id, {
          id: r.id,
          name: r.name,
          path: r.path,
          event: r.event,
          status: r.status,
          conclusion: r.conclusion,
          run_attempt: r.run_attempt,
          run_started_at: r.run_started_at,
          updated_at: r.updated_at,
          created_at: r.created_at,
        });
      }
      if (body.workflow_runs.length < 100) break;
    }
  }
  return [...runs.values()];
}

function parseArgs(argv) {
  const args = { days: 30, jobSample: 30, until: new Date().toISOString() };
  for (let i = 0; i < argv.length; i += 2) {
    const value = argv[i + 1];
    if (value === undefined) throw new Error(`missing value for ${argv[i]}`);
    if (argv[i] === '--repo') args.repo = value;
    else if (argv[i] === '--days') args.days = Number(value);
    else if (argv[i] === '--until') args.until = value;
    else if (argv[i] === '--job-sample') args.jobSample = Number(value);
    else if (argv[i] === '--out') args.out = value;
    else throw new Error(`unknown option ${argv[i]}`);
  }
  if (!/^[\w.-]+\/[\w.-]+$/.test(args.repo ?? '')) throw new Error('--repo OWNER/REPO is required');
  return args;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  const slices = daySlices(args.until, args.days);
  const runs = collectRuns(args.repo, slices);
  const sample = runs
    .filter((r) => r.path === VALIDATE && r.event === 'pull_request')
    .filter((r) => r.conclusion === 'success' && r.run_attempt === 1)
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
    .slice(0, args.jobSample);
  const jobsPerRun = sample.map(
    (r) => gh(`repos/${args.repo}/actions/runs/${r.id}/jobs?per_page=100`).jobs,
  );
  const report = {
    schema_version: 1,
    repo: args.repo,
    window: { from: slices[0].from, to: slices.at(-1).to, days: args.days },
    method:
      'Runs enumerated per UTC day by created time. Wall clock is run_started_at to updated_at on attempt 1 only. Job seconds come from the newest green first-attempt pull-request validation runs. Not measured: bot-written heads without checks (the bump job does not record whether it pushed).',
    ...summarize(runs),
    job_sample: summarizeJobs(jobsPerRun),
  };
  const text = `${JSON.stringify(report, null, 2)}\n`;
  if (args.out) writeFileSync(args.out, text);
  else process.stdout.write(text);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    main();
  } catch (error) {
    console.error(`measure-ci-runs: ${error.message}`);
    process.exit(1);
  }
}
