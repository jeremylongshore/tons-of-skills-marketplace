/* global process */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

// gh api --paginate --slurp yields one array of page objects. The producer
// consumes one report object, with every check included before duplicate checks.
export function mergeCheckPages(pages) {
  assert.ok(Array.isArray(pages) && pages.length > 0, 'missing check-run pages');
  const total = pages[0].total_count;
  assert.ok(Number.isSafeInteger(total) && total >= 0, 'invalid check-run total');
  const checks = [];
  for (const page of pages) {
    assert.equal(page.total_count, total, 'check-run count changed during pagination');
    assert.ok(Array.isArray(page.check_runs), 'malformed check-run page');
    checks.push(...page.check_runs);
  }
  assert.equal(checks.length, total, 'check-run pages are incomplete or inconsistent');
  return { total_count: total, check_runs: checks };
}

const REQUIRED = new Set(['ci-required', 'gitleaks', 'skill-conform']);

// A scheduled or hand-started run can add a second result for a required check
// to the same commit. Only the push run on main decides a merge or a release,
// so other results for those names are left out. Two push results still fail.
export function keepMainPushChecks(report, runPages) {
  assert.ok(Array.isArray(runPages) && runPages.length > 0, 'missing workflow-run pages');
  const total = runPages[0].total_count;
  assert.ok(Number.isSafeInteger(total) && total >= 0, 'invalid workflow-run total');
  const runs = [];
  for (const page of runPages) {
    assert.equal(page.total_count, total, 'workflow-run count changed during pagination');
    assert.ok(Array.isArray(page.workflow_runs), 'malformed workflow-run page');
    runs.push(...page.workflow_runs);
  }
  assert.equal(runs.length, total, 'workflow-run pages are incomplete or inconsistent');
  const suites = new Set(
    runs
      .filter((run) => run.event === 'push' && run.head_branch === 'main')
      .map((run) => run.check_suite_id)
      .filter(Number.isSafeInteger),
  );
  const checks = report.check_runs.filter(
    (check) => !REQUIRED.has(check.name) || suites.has(check.check_suite?.id),
  );
  return { total_count: checks.length, check_runs: checks };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  assert.ok(process.argv[2] === '--push-runs' && process.argv[3], 'usage: --push-runs <file>');
  const report = mergeCheckPages(JSON.parse(readFileSync(0, 'utf8')));
  const runPages = JSON.parse(readFileSync(process.argv[3], 'utf8'));
  process.stdout.write(JSON.stringify(keepMainPushChecks(report, runPages)) + '\n');
}
