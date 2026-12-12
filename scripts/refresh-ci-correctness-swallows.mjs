#!/usr/bin/env node
/**
 * Re-bind scripts/ci-correctness-swallows.json after a workflow or authority
 * file changed, without re-reviewing anything that was not touched.
 *
 * The register pins each reviewed step by content (step and run hashes) and by
 * position (workflow hash, job hash, step index, line numbers, step counts).
 * Position moves whenever anyone adds a line; content moves only when a
 * reviewed step itself is edited. This tool recomputes position and refuses to
 * touch content:
 *
 *   - a reviewed step whose content changed is a refusal, not a refresh. Pass
 *     --accept-site <id> after reading the diff of that step; the tool then
 *     re-binds it only if its anchored line still exists exactly once.
 *   - a changed aggregate policy (scripts/ci/fastlane.py) is always a refusal.
 *   - an authority or deadline line that is gone, or matches more than once,
 *     is a refusal.
 *
 * Default is a dry run that prints what would change. --write saves it.
 * --check is the dry run with exit 1 when anything is stale, for use as a gate.
 */
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import yaml from 'js-yaml';

const REGISTRY = 'scripts/ci-correctness-swallows.json';
const COVERAGE_KEYS = [
  'workflows',
  'jobs',
  'containers',
  'run_containers',
  'opaque_actions',
  'conditional_envelopes',
];
const hash = (text) => createHash('sha256').update(text).digest('hex');
// Same order-independent typed-value form the register's reader hashes.
function typed(value) {
  if (Array.isArray(value)) return `[${value.map(typed).join(',')}]`;
  if (value !== null && typeof value === 'object') {
    return `{${Object.keys(value)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${typed(value[key])}`)
      .join(',')}}`;
  }
  return JSON.stringify(value);
}

export class RefreshRefusal extends Error {}

/** Pure: returns the re-bound registry and a list of human-readable changes. */
export function refreshRegistry({ registry, read, acceptSites = [] }) {
  const next = JSON.parse(JSON.stringify(registry));
  const changes = [];
  const accepted = new Set(acceptSites);
  const set = (object, key, value, label) => {
    if (object[key] === value) return;
    changes.push(`${label}: ${object[key]} -> ${value}`);
    object[key] = value;
  };
  const relocate = (ref, label) => {
    const lines = read(ref.path).split('\n');
    if (lines[ref.line - 1] === ref.text) return;
    const hits = lines.flatMap((line, index) => (line === ref.text ? [index + 1] : []));
    if (hits.length !== 1) {
      throw new RefreshRefusal(
        `${label}: the pinned line in ${ref.path} now matches ${hits.length} times; needs review`,
      );
    }
    set(ref, 'line', hits[0], `${label} line in ${ref.path}`);
  };

  if (hash(read(next.aggregate_policy.path)) !== next.aggregate_policy.sha256) {
    throw new RefreshRefusal(
      `${next.aggregate_policy.path} changed; the aggregate policy is re-bound by review, not by this tool`,
    );
  }
  next.aggregate_policy.authority.forEach((ref) => relocate(ref, 'aggregate policy authority'));

  const parsed = new Map();
  const sources = new Map();
  const coverage = Object.fromEntries(COVERAGE_KEYS.map((key) => [key, 0]));
  for (const workflow of next.workflows) {
    const source = read(workflow.path);
    const data = yaml.load(source);
    parsed.set(workflow.path, data);
    sources.set(workflow.path, source);
    set(workflow, 'sha256', hash(source), `${workflow.path} sha256`);
    coverage.workflows += 1;
    for (const job of Object.values(data.jobs)) {
      coverage.jobs += 1;
      if (Object.hasOwn(job, 'if')) coverage.conditional_envelopes += 1;
      for (const step of job.steps) {
        coverage.containers += 1;
        coverage[typeof step.run === 'string' ? 'run_containers' : 'opaque_actions'] += 1;
        if (Object.hasOwn(step, 'if')) coverage.conditional_envelopes += 1;
      }
    }
  }
  for (const key of COVERAGE_KEYS) set(next.expected, key, coverage[key], `expected.${key}`);

  const containers = new Set();
  for (const site of next.sites) {
    const job = parsed.get(site.workflow)?.jobs?.[site.job];
    if (!job) throw new RefreshRefusal(`${site.id}: job ${site.job} no longer exists`);
    const matches = job.steps.flatMap((step, index) =>
      step.name === site.step_name && typeof step.run === 'string' ? [index] : [],
    );
    if (matches.length !== 1) {
      throw new RefreshRefusal(
        `${site.id}: step "${site.step_name}" matches ${matches.length} times in job ${site.job}`,
      );
    }
    const step = job.steps[matches[0]];
    const contentChanged =
      hash(typed(step)) !== site.step_sha256 || hash(step.run) !== site.run_sha256;
    if (contentChanged) {
      if (!accepted.has(site.id)) {
        throw new RefreshRefusal(
          `${site.id}: the reviewed step "${site.step_name}" changed; read its diff, then pass --accept-site ${site.id}`,
        );
      }
      const hits = step.run
        .split('\n')
        .flatMap((line, index) => (line === site.anchor.text ? [index + 1] : []));
      if (hits.length !== 1) {
        throw new RefreshRefusal(
          `${site.id}: the reviewed line is gone or repeated (${hits.length} matches); the site needs a new review, not a re-bind`,
        );
      }
      set(site.anchor, 'line', hits[0], `${site.id} anchor line`);
      set(site, 'step_sha256', hash(typed(step)), `${site.id} step_sha256 (accepted)`);
      set(site, 'run_sha256', hash(step.run), `${site.id} run_sha256 (accepted)`);
      accepted.delete(site.id);
    }
    set(site, 'step', matches[0], `${site.id} step index`);
    set(site, 'job_sha256', hash(typed(job)), `${site.id} job_sha256`);
    site.authority.forEach((ref) => relocate(ref, `${site.id} authority`));
    if (site.deadline_marker !== null) {
      const lines = sources.get(site.workflow).split('\n');
      const marker = site.deadline_marker;
      if (hash(lines[marker.line - 1] ?? '') !== marker.sha256) {
        const hits = lines.flatMap((line, index) =>
          hash(line) === marker.sha256 ? [index + 1] : [],
        );
        if (hits.length !== 1) {
          throw new RefreshRefusal(
            `${site.id}: its deadline marker line changed or repeats (${hits.length} matches); needs review`,
          );
        }
        set(marker, 'line', hits[0], `${site.id} deadline marker line`);
      }
    }
    containers.add(`${site.workflow}:${site.job}:${site.step}`);
  }
  if (accepted.size) {
    throw new RefreshRefusal(
      `--accept-site given for a site that did not change or does not exist: ${[...accepted].join(', ')}`,
    );
  }
  set(next.expected, 'site_containers', containers.size, 'expected.site_containers');
  return { registry: next, changes };
}

function main() {
  const args = process.argv.slice(2);
  const acceptSites = [];
  let write = false;
  let check = false;
  for (let i = 0; i < args.length; i += 1) {
    if (args[i] === '--write') write = true;
    else if (args[i] === '--check') check = true;
    else if (args[i] === '--accept-site' && args[i + 1]) acceptSites.push(args[++i]);
    else throw new RefreshRefusal(`unknown argument: ${args[i]}`);
  }
  const raw = readFileSync(REGISTRY, 'utf8');
  const { registry, changes } = refreshRegistry({
    registry: JSON.parse(raw),
    read: (path) => readFileSync(path, 'utf8'),
    acceptSites,
  });
  if (!changes.length) {
    console.log('swallows-register: already current');
    return;
  }
  for (const change of changes) console.log(`  ${change}`);
  if (write) {
    writeFileSync(REGISTRY, `${JSON.stringify(registry, null, 2)}\n`);
    console.log(`swallows-register: wrote ${changes.length} re-bound value(s)`);
  } else {
    console.log(`swallows-register: ${changes.length} value(s) would change; rerun with --write`);
    if (check) process.exit(1);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    main();
  } catch (error) {
    if (!(error instanceof RefreshRefusal)) throw error;
    console.error(`swallows-register: REFUSED: ${error.message}`);
    process.exit(1);
  }
}
