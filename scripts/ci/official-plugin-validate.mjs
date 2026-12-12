#!/usr/bin/env node
/**
 * Run Anthropic's own plugin validator (`claude plugin validate`) over plugin folders
 * and report the result by ownership. Advisory: the official validator's rules change
 * with each Claude Code release, so this never joins the required checks.
 *
 *   node scripts/ci/official-plugin-validate.mjs --all
 *   node scripts/ci/official-plugin-validate.mjs --base origin/main   # plugins the diff touches
 *
 * Exit 0: every first-party plugin checked passed (mirror failures are listed, never
 * counted: mirrors are fixed upstream). Exit 1: a first-party plugin failed.
 * Exit 2: the validator could not be run at all.
 */
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const MANIFEST_SUFFIX = '/.claude-plugin/plugin.json';
const SAFE_REF = /^[A-Za-z0-9._/-]+$/;

/** Every tracked plugin folder, from the list of tracked files. */
export function pluginDirs(trackedFiles) {
  return trackedFiles
    .filter((file) => file.startsWith('plugins/') && file.endsWith(MANIFEST_SUFFIX))
    .map((file) => file.slice(0, -MANIFEST_SUFFIX.length))
    .sort();
}

/** The plugin folders that contain at least one changed file. */
export function touchedPluginDirs(allDirs, changedFiles) {
  return allDirs.filter((dir) => changedFiles.some((file) => file.startsWith(`${dir}/`)));
}

/** The first error line of the validator's output, for the summary table. */
export function firstError(output) {
  const lines = output.split('\n').map((line) => line.trim());
  const at = lines.findIndex((line) => line.startsWith('✘'));
  if (at === -1) return lines.find((line) => /error/i.test(line)) ?? '';
  const detail = lines.slice(at + 1).find((line) => line.startsWith('❯'));
  return (detail ?? lines[at]).replace(/^❯\s*/, '').slice(0, 200);
}

export function summarize(results) {
  const count = (owner, passed) =>
    results.filter((r) => r.owner === owner && r.passed === passed).length;
  return {
    firstPartyPassed: count('first-party', true),
    firstPartyFailed: count('first-party', false),
    mirrorPassed: count('mirror', true),
    mirrorFailed: count('mirror', false),
  };
}

function git(args) {
  return execFileSync('git', args, { cwd: REPO_ROOT, encoding: 'utf8', maxBuffer: 64 << 20 })
    .split('\n')
    .filter(Boolean);
}

function main(argv) {
  const value = (name) => (argv.includes(name) ? argv[argv.indexOf(name) + 1] : undefined);
  const claude = value('--claude') ?? 'claude';
  const base = value('--base');
  if (!argv.includes('--all') && !base) {
    console.error('Give --all, or --base <ref> to check the plugins a diff touches.');
    return 2;
  }
  if (base && !SAFE_REF.test(base)) {
    console.error(`Refusing base ref with unexpected characters: ${base}`);
    return 2;
  }

  const version = spawnSync(claude, ['--version'], { encoding: 'utf8' });
  if (version.status !== 0) {
    console.error(`Cannot run the official validator (${claude} --version failed).`);
    return 2;
  }

  const all = pluginDirs(git(['ls-files', 'plugins']));
  const dirs = base
    ? touchedPluginDirs(all, git(['diff', '--name-only', `${base}...HEAD`, '--', 'plugins']))
    : all;
  console.log(
    `Official validator: ${version.stdout.trim()}; ${dirs.length} plugin folder(s) to check.`,
  );
  if (dirs.length === 0) return 0;

  // An empty config folder: the validator must not read this machine's or the runner's settings.
  const scratch = mkdtempSync(join(tmpdir(), 'official-validate-'));
  const env = { PATH: process.env.PATH, HOME: scratch, CLAUDE_CONFIG_DIR: join(scratch, 'config') };
  const results = dirs.map((dir) => {
    const run = spawnSync(claude, ['plugin', 'validate', join(REPO_ROOT, dir)], {
      cwd: scratch,
      env,
      encoding: 'utf8',
      timeout: 120_000,
    });
    const output = `${run.stdout ?? ''}${run.stderr ?? ''}`;
    return {
      dir,
      owner: existsSync(join(REPO_ROOT, dir, '.source.json')) ? 'mirror' : 'first-party',
      passed: run.status === 0,
      error: run.status === 0 ? '' : firstError(output) || `exit ${run.status ?? run.signal}`,
    };
  });

  for (const r of results.filter((r) => !r.passed)) {
    console.log(`FAIL  ${r.owner.padEnd(11)}  ${r.dir}\n      ${r.error}`);
  }
  const s = summarize(results);
  console.log(
    `first-party: ${s.firstPartyPassed} pass, ${s.firstPartyFailed} fail; mirrors: ${s.mirrorPassed} pass, ${s.mirrorFailed} fail (reported, not counted)`,
  );
  return s.firstPartyFailed > 0 ? 1 : 0;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  process.exitCode = main(process.argv.slice(2));
}
