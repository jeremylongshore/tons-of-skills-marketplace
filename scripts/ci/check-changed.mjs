#!/usr/bin/env node
/**
 * Run the local checks that apply to what you changed, and nothing else.
 *
 *   pnpm run check:changed                 # checks for this branch's changes
 *   pnpm run check:changed -- --explain    # what would run, and why; runs nothing
 *   pnpm run check:changed -- --slow       # include checks that take minutes
 *   pnpm run check:changed -- --title "fix(ci): ..."   # also check a PR title
 *
 * What applies is decided by scripts/ci/change-impact.json, never by this file.
 * The same policy names the CI job that owns each check, so the local answer
 * and the CI answer come from one place.
 *
 * Exit 0: every applicable check ran and passed.
 * Exit 1: a check failed.
 * Exit 2: nothing failed, but a check could not run (missing tool) — the
 *         change is not verified, and this command will not say it is.
 */
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { checkTitle } from './commit-rules.mjs';

const POLICY = 'scripts/ci/change-impact.json';
const TARGETS = new Set(['files', 'each', 'repo', 'owning-skill', 'sibling-node-test']);

/** `**` crosses directories, `*` stays inside one, `{a,b}` is alternation. */
export function globToRegExp(glob) {
  let out = '';
  for (let i = 0; i < glob.length; i += 1) {
    const ch = glob[i];
    if (ch === '*' && glob[i + 1] === '*') {
      if (glob[i + 2] === '/') {
        out += '(?:.*/)?';
        i += 2;
      } else {
        out += '.*';
        i += 1;
      }
    } else if (ch === '*') out += '[^/]*';
    else if (ch === '{') out += '(?:';
    else if (ch === '}') out += ')';
    else if (ch === ',') out += '|';
    else out += /[.+^$()|[\]\\?]/.test(ch) ? `\\${ch}` : ch;
  }
  return new RegExp(`^${out}$`);
}
const matchesAny = (path, globs) => globs.some((glob) => globToRegExp(glob).test(path));

export function validatePolicy(policy) {
  const problems = [];
  if (policy.schema_version !== 1) problems.push('schema_version must be 1');
  const seen = new Set();
  for (const check of policy.checks ?? []) {
    const where = `check ${check.id ?? '(no id)'}`;
    if (!check.id || seen.has(check.id)) problems.push(`${where}: id missing or repeated`);
    seen.add(check.id);
    for (const key of ['protects', 'ci_job']) {
      if (typeof check[key] !== 'string' || !check[key]) problems.push(`${where}: ${key} missing`);
    }
    if (!Array.isArray(check.when) || !check.when.length) problems.push(`${where}: when missing`);
    if (!TARGETS.has(check.target)) problems.push(`${where}: unknown target ${check.target}`);
    if (!['fast', 'slow'].includes(check.tier)) problems.push(`${where}: tier must be fast|slow`);
    if (!Array.isArray(check.command) || !check.command.length) {
      problems.push(`${where}: command missing`);
    }
    if (check.skip_mirrors !== undefined && typeof check.skip_mirrors !== 'string') {
      problems.push(`${where}: skip_mirrors must say where CI grades mirrored files instead`);
    }
  }
  if (!seen.size) problems.push('no checks declared');
  return problems;
}

/**
 * The plugin folder a path belongs to when that folder is an external mirror
 * (it carries a `.source.json` marker), else null. CI finds mirrors the same
 * way: `find plugins -maxdepth 3 -name .source.json`.
 */
export function mirrorRoot(path, exists) {
  const match = path.match(/^(plugins\/[^/]+\/[^/]+)\//);
  return match && exists(`${match[1]}/.source.json`) ? match[1] : null;
}

/** Decide what each check would run on. Pure: `exists` is the only I/O. */
export function plan({ policy, changes, exists, includeSlow = false, listedPaths = () => [] }) {
  const selected = [];
  const deferred = [];
  const mirrored = [];
  const mapped = new Set();
  for (const check of policy.checks) {
    const listed = check.when_listed_in ? new Set(listedPaths(check.when_listed_in)) : null;
    const triggers = changes.filter(
      (change) => matchesAny(change.path, check.when) || listed?.has(change.path),
    );
    if (!triggers.length) continue;
    triggers.forEach((change) => mapped.add(change.path));
    const present = triggers.filter((c) => !c.deleted && exists(c.path)).map((c) => c.path);
    const only = check.only ? present.filter((path) => matchesAny(path, check.only)) : present;
    let inputs;
    if (check.target === 'repo') inputs = [null];
    else if (check.target === 'owning-skill') {
      const skills = triggers
        .map((change) => change.path.match(/^(.*\/skills\/[^/]+)\//))
        .filter(Boolean)
        .map((match) => `${match[1]}/SKILL.md`);
      inputs = [...new Set(skills)].filter(exists);
    } else if (check.target === 'sibling-node-test') {
      const tests = only.map((path) =>
        /\.test\.mjs$/.test(path) ? path : path.replace(/\.(mjs|cjs|js)$/, '.test.mjs'),
      );
      inputs = [...new Set(tests)].filter((path) => /\.test\.mjs$/.test(path) && exists(path));
    } else inputs = only;
    if (check.skip_mirrors && check.target !== 'repo') {
      // CI does not grade a mirrored file with this check, so neither do we.
      const skipped = inputs.filter((path) => mirrorRoot(path, exists));
      if (skipped.length) {
        mirrored.push({ check, skipped });
        inputs = inputs.filter((path) => !skipped.includes(path));
      }
    }
    if (!inputs.length) continue;
    const entry = { check, inputs, because: triggers.map((change) => change.path) };
    (check.tier === 'slow' && !includeSlow ? deferred : selected).push(entry);
  }
  const unmapped = changes.map((change) => change.path).filter((path) => !mapped.has(path));
  return { selected, deferred, unmapped, mirrored };
}

/** Expand `{files}` (all inputs, one run) or `{each}` (one run per input). */
export function invocations({ check, inputs }) {
  const expand = (argv, files) =>
    argv.flatMap((arg) => (arg === '{files}' ? files : [arg === '{each}' ? files[0] : arg]));
  if (check.target === 'repo') return [check.command];
  if (check.command.includes('{each}'))
    return inputs.map((input) => expand(check.command, [input]));
  return [expand(check.command, inputs)];
}

function resolveBinary(argv) {
  const [first, ...rest] = argv;
  if (!first.startsWith('bin:')) return argv;
  const name = first.slice(4);
  const local = join('node_modules', '.bin', name);
  return existsSync(local) ? [local, ...rest] : ['pnpm', 'exec', name, ...rest];
}

const onPath = (name) =>
  name.includes('/')
    ? existsSync(name)
    : spawnSync('sh', ['-c', 'command -v "$1"', 'sh', name], { stdio: 'ignore' }).status === 0;

/** A pinned tool must be the pinned version, or the check does not run. */
function pickCommand(check, argv) {
  const pin = check.pinned_tool;
  if (!pin) return { argv: resolveBinary(argv) };
  const probe = spawnSync(pin.probe[0], pin.probe.slice(1), { encoding: 'utf8' });
  if (probe.status === 0 && `${probe.stdout}`.includes(pin.version)) return { argv };
  if (pin.runner && onPath(pin.runner[0])) return { argv: [...pin.runner, ...argv] };
  const found = probe.status === 0 ? `${probe.stdout}`.trim() : 'not installed';
  return { missing: `needs ${pin.name} ${pin.version} (found: ${found}); ${pin.install}` };
}

const git = (...args) => {
  const result = spawnSync('git', args, { encoding: 'utf8', maxBuffer: 1 << 28 });
  if (result.status !== 0) throw new Error(`git ${args.join(' ')} failed: ${result.stderr}`);
  return result.stdout;
};
const names = (raw) => raw.split('\0').filter(Boolean);

export function collectChanges({ base, untracked }) {
  const mergeBase = git('merge-base', base, 'HEAD').trim();
  const sets = {
    committed: names(git('diff', '--name-only', '-z', '--no-renames', mergeBase, 'HEAD')),
    staged: names(git('diff', '--cached', '--name-only', '-z', '--no-renames')),
    unstaged: names(git('diff', '--name-only', '-z', '--no-renames')),
    untracked: names(git('ls-files', '--others', '--exclude-standard', '-z')),
  };
  const paths = new Set([...sets.committed, ...sets.staged, ...sets.unstaged]);
  if (untracked) sets.untracked.forEach((path) => paths.add(path));
  const changes = [...paths].sort().map((path) => ({ path, deleted: !existsSync(path) }));
  return { changes, mergeBase, sets };
}

function parseArgs(argv) {
  const options = { base: 'origin/main', files: [], slow: false, explain: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--') continue;
    else if (arg === '--slow') options.slow = true;
    else if (arg === '--explain') options.explain = true;
    else if (arg === '--untracked') options.untracked = true;
    else if (arg === '--base' && argv[i + 1]) options.base = argv[++i];
    else if (arg === '--title' && argv[i + 1] !== undefined) options.title = argv[++i];
    else if (arg === '--files')
      while (argv[i + 1] && !argv[i + 1].startsWith('--')) options.files.push(argv[++i]);
    else throw new Error(`unknown argument: ${arg}`);
  }
  return options;
}

function main() {
  const options = parseArgs(process.argv.slice(2));
  const policy = JSON.parse(readFileSync(POLICY, 'utf8'));
  const problems = validatePolicy(policy);
  if (problems.length) throw new Error(`${POLICY} is invalid:\n  ${problems.join('\n  ')}`);

  let changes;
  if (options.files.length) {
    changes = options.files.map((path) => ({ path, deleted: !existsSync(path) }));
    console.log(`Checking ${changes.length} named file(s).`);
  } else {
    const collected = collectChanges(options);
    changes = collected.changes;
    const { sets } = collected;
    console.log(
      `Changes against ${options.base} (merge base ${collected.mergeBase.slice(0, 9)}): ` +
        `${sets.committed.length} committed, ${sets.staged.length} staged, ${sets.unstaged.length} unstaged.`,
    );
    if (sets.unstaged.length) {
      console.log(
        `  Note: checks read the working tree. ${sets.unstaged.length} file(s) have edits that are not staged, ` +
          `so a commit made now would not contain what was checked.`,
      );
    }
    if (sets.untracked.length && !options.untracked) {
      console.log(
        `  Note: ${sets.untracked.length} untracked file(s) are not checked. Stage them, or pass --untracked.`,
      );
    }
  }

  const { selected, deferred, unmapped, mirrored } = plan({
    policy,
    changes,
    exists: existsSync,
    includeSlow: options.slow,
    // "<sha256>  <path>" per line: the file that pins hashes names its own inputs.
    listedPaths: (file) =>
      readFileSync(file, 'utf8')
        .split('\n')
        .map((line) => line.replace(/^[0-9a-f]{64}\s+/, '').trim())
        .filter(Boolean),
  });
  const failures = [];
  const notRun = [];

  if (options.title !== undefined) {
    const rules = JSON.parse(readFileSync('.github/.commit-rules.json', 'utf8'));
    const verdict = checkTitle(options.title, rules);
    console.log(`${verdict.ok ? 'PASS' : 'FAIL'}        pr-title  (CI job: commit-scope-check)`);
    if (!verdict.ok) {
      console.log(
        `  Requirement: the pull request title is the commit subject that lands on main.`,
      );
      console.log(`  Problem: ${verdict.reason}`);
      failures.push('pr-title');
    }
  }

  if (options.explain) {
    for (const { check, inputs, because } of [...selected, ...deferred]) {
      const slow = check.tier === 'slow' && !options.slow ? '  [slow: only with --slow]' : '';
      console.log(`\n${check.id}  (CI job: ${check.ci_job})${slow}`);
      console.log(`  Protects: ${check.protects}`);
      console.log(
        `  Because you changed: ${because.slice(0, 5).join(', ')}${because.length > 5 ? `, +${because.length - 5} more` : ''}`,
      );
      for (const argv of invocations({ check, inputs }).slice(0, 3))
        console.log(`  Would run: ${argv.join(' ')}`);
    }
  } else {
    const logs = mkdtempSync(join(tmpdir(), 'check-changed-'));
    const started = Date.now();
    for (const { check, inputs } of selected) {
      const t0 = Date.now();
      let failed = null;
      let missing = null;
      for (const argv of invocations({ check, inputs })) {
        const picked = pickCommand(check, argv);
        if (picked.missing || !onPath(picked.argv[0])) {
          missing = picked.missing ?? `needs \`${picked.argv[0]}\` on PATH`;
          break;
        }
        const run = spawnSync(picked.argv[0], picked.argv.slice(1), {
          encoding: 'utf8',
          maxBuffer: 1 << 28,
        });
        if (run.status !== 0) {
          failed = {
            argv: picked.argv,
            output: `${run.stdout ?? ''}${run.stderr ?? ''}`,
            status: run.status,
          };
          break;
        }
      }
      const seconds = ((Date.now() - t0) / 1000).toFixed(1).padStart(5);
      const count = check.target === 'repo' ? '' : `  [${inputs.length} file(s)]`;
      const label = `${check.id}  (CI job: ${check.ci_job})${count}`;
      if (missing) {
        notRun.push(check.id);
        console.log(`NOT RUN     ${label}\n  ${missing}`);
      } else if (failed) {
        failures.push(check.id);
        const log = join(logs, `${check.id}.log`);
        writeFileSync(log, failed.output);
        console.log(`FAIL ${seconds}s ${label}`);
        console.log(`  Requirement: ${check.protects}`);
        console.log(`  Reproduce:   ${failed.argv.join(' ')}`);
        if (check.fix) console.log(`  To fix:      ${check.fix}`);
        console.log(`  Full output: ${log}`);
        const lines = failed.output.trimEnd().split('\n');
        // A test runner's last lines are totals; the failing test names are what help.
        const named = lines
          .filter((line) => /^\s*(not ok|FAILED|ERROR|✖|error:)/.test(line))
          .slice(0, 10);
        const tail = [...named, ...lines.slice(-15).filter((line) => !named.includes(line))];
        console.log(tail.map((line) => `  | ${line}`).join('\n'));
      } else console.log(`PASS ${seconds}s ${label}`);
    }
    console.log(`\n${selected.length} check(s) in ${((Date.now() - started) / 1000).toFixed(1)}s.`);
  }

  if (deferred.length && !options.explain) {
    console.log(`\nNot run here (slow; CI runs them, or pass --slow):`);
    for (const { check } of deferred)
      console.log(`  ${check.id}  (CI job: ${check.ci_job}) — ${check.protects}`);
  }
  if (unmapped.length) {
    console.log(`\nNo local check is mapped for ${unmapped.length} path(s); CI still checks them:`);
    unmapped.slice(0, 10).forEach((path) => console.log(`  ${path}`));
    if (unmapped.length > 10) console.log(`  … and ${unmapped.length - 10} more`);
  }
  for (const { check, skipped } of mirrored) {
    console.log(
      `\n${check.id} skipped ${skipped.length} mirrored file(s), as CI does. In CI: ${check.skip_mirrors}`,
    );
    skipped.slice(0, 5).forEach((path) => console.log(`  ${path}`));
    if (skipped.length > 5) console.log(`  … and ${skipped.length - 5} more`);
  }
  const ciOnly = (policy.ci_only ?? []).filter((entry) =>
    changes.some((change) => matchesAny(change.path, entry.when)),
  );
  if (ciOnly.length) {
    console.log(`\nCI also runs these for your change; they have no quick local equivalent:`);
    for (const entry of ciOnly) console.log(`  ${entry.ci_job} — ${entry.why}`);
  }
  if (!changes.length) console.log('Nothing changed against the base.');

  if (failures.length) {
    console.log(`\nFAILED: ${failures.join(', ')}`);
    process.exit(1);
  }
  if (notRun.length) {
    console.log(
      `\nNOT VERIFIED: ${notRun.join(', ')} could not run. Nothing failed, but this is not a pass.`,
    );
    process.exit(2);
  }
  if (!options.explain)
    console.log('\nAll applicable local checks passed. CI remains the authority for merge.');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    process.chdir(git('rev-parse', '--show-toplevel').trim());
    main();
  } catch (error) {
    console.error(`check-changed: ${error.message}`);
    process.exit(2);
  }
}
