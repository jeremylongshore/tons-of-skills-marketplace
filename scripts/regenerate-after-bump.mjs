#!/usr/bin/env node
// Keep release projections in dependency order. --stage is for a disposable CI
// checkout: it stages the entire tree between writers for index-based consumers.
// --stage-written is for a working checkout: after each writer it stages only
// the files that writer created, changed or deleted, so nothing else in the tree
// is swept into the index. Without either, callers own index synchronization.
// This command never commits.
import { spawnSync } from 'node:child_process';
import { lstatSync, readlinkSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
export const GENERATORS = [
  // First: it rewrites recorded plugin verification results in the canonical
  // catalog, which every later projection reads. The verify job's --check
  // fails a pull request whose recorded results have drifted.
  ['node', ['scripts/run-verification-pipeline.mjs']],
  ['pnpm', ['run', 'sync-marketplace']],
  ['node', ['marketplace/scripts/discover-skills.mjs', '--level=full']],
  ['node', ['marketplace/scripts/sync-catalog.mjs']],
  ['node', ['marketplace/scripts/generate-unified-search.mjs']],
  ['node', ['scripts/generate-disposition-ledger.mjs']],
  ['python3', ['freshie/scripts/promote-to-curated.py']],
  ['node', ['scripts/generate-saas-tutorial-lattice.mjs']],
  ['node', ['scripts/generate-readme-toc.mjs']],
  ['pnpm', ['run', 'normalize:dead-domain-projections']],
  // Last: measure the final indexed inputs, including normalized projections.
  ['node', ['scripts/measure-epic-1.mjs']],
];
export const CHECKS = [
  ['node', ['scripts/run-verification-pipeline.mjs', '--check']],
  ['node', ['marketplace/scripts/discover-skills.mjs', '--level=full', '--check']],
  ['node', ['marketplace/scripts/sync-catalog.mjs', '--check']],
  ['node', ['marketplace/scripts/generate-unified-search.mjs', '--check']],
  ['node', ['scripts/generate-disposition-ledger.mjs', '--check']],
  ['python3', ['freshie/scripts/promote-to-curated.py', '--check']],
  ['node', ['scripts/generate-saas-tutorial-lattice.mjs', '--check']],
  ['node', ['scripts/measure-epic-1.mjs', '--check']],
];

// What a path looks like on disk right now. A writer that rewrites a file moves
// its modification time even when the bytes come out the same; staging an
// unchanged file is a no-op, so that is harmless.
function diskKey(root, path) {
  let stat;
  try {
    stat = lstatSync(join(root, path), { bigint: true });
  } catch (error) {
    if (error.code === 'ENOENT' || error.code === 'ENOTDIR') return 'absent';
    throw error;
  }
  if (stat.isSymbolicLink()) return `link:${readlinkSync(join(root, path))}`;
  return `${stat.mode}:${stat.size}:${stat.mtimeNs}`;
}

// Every path Git reports as changed, deleted or untracked, with its state on
// disk. Ignored files are never listed, so an ignored output is never staged.
export function worktreeState({ run = spawnSync, root = ROOT } = {}) {
  const result = run(
    'git',
    ['status', '--porcelain=v1', '-z', '--untracked-files=all', '--no-renames'],
    {
      cwd: root,
      encoding: 'utf8',
      maxBuffer: 256 * 1024 * 1024,
      shell: false,
      stdio: ['ignore', 'pipe', 'inherit'],
    },
  );
  if (result.error || result.status !== 0) throw new Error('Could not read the working tree state');
  const disk = new Map();
  const unstaged = [];
  for (const entry of result.stdout.split('\0')) {
    if (!entry) continue;
    const [index, worktree] = entry;
    const path = entry.slice(3);
    disk.set(path, diskKey(root, path));
    if (index !== '?' && worktree !== ' ') unstaged.push(path);
  }
  return { disk, unstaged: unstaged.sort() };
}

export function runPipeline({
  check = false,
  stage = false,
  stageWritten = false,
  run = spawnSync,
  root = ROOT,
} = {}) {
  if (check && (stage || stageWritten))
    throw new Error('--check is non-mutating; cannot combine with staging');
  if (stage && stageWritten) throw new Error('Choose one of --stage and --stage-written');
  const execute = (command, args) =>
    run(command, args, { cwd: root, stdio: 'inherit', shell: false });
  const stageTree = () => {
    const result = execute('git', ['add', '-A']);
    if (result.error || result.status !== 0) throw new Error('Projection staging failed');
  };
  let before;
  const stageWhatChanged = () => {
    const after = worktreeState({ run, root }).disk;
    const written = [...after.keys()].filter((path) => before.get(path) !== after.get(path));
    before = after;
    if (!written.length) return;
    const result = run(
      'git',
      ['--literal-pathspecs', 'add', '-A', '--pathspec-from-file=-', '--pathspec-file-nul'],
      {
        cwd: root,
        input: written.join('\0'),
        shell: false,
        stdio: ['pipe', 'inherit', 'inherit'],
      },
    );
    if (result.error || result.status !== 0) throw new Error('Projection staging failed');
  };
  if (stage) stageTree();
  if (stageWritten) {
    const start = worktreeState({ run, root });
    if (start.unstaged.length)
      throw new Error(
        'These tracked files have changes that are not staged. The writers that read the Git ' +
          'index would not see them.\nStage them (git add <path>) or restore them, then run ' +
          `this again:\n${start.unstaged.map((path) => `  ${path}`).join('\n')}`,
      );
    before = start.disk;
  }
  const failures = [];
  for (const [command, args] of check ? CHECKS : GENERATORS) {
    const result = execute(command, args);
    if (result.error || result.status !== 0) {
      failures.push(`${command} ${args.join(' ')}`);
      // Never generate downstream projections from a failed upstream output.
      // Checks are independent and non-mutating: report every drift in one run.
      if (!check) break;
    }
    if (stage) stageTree();
    if (stageWritten) stageWhatChanged();
  }
  if (failures.length)
    throw new Error(
      `Projection ${check ? 'checks' : 'regeneration'} failed:\n${failures.join('\n')}`,
    );
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const args = process.argv.slice(2);
    const modes = ['--check', '--stage', '--stage-written'];
    if (args.length > 1 || (args.length === 1 && !modes.includes(args[0]))) {
      throw new Error(
        'Usage: node scripts/regenerate-after-bump.mjs [--check | --stage | --stage-written]',
      );
    }
    runPipeline({
      check: args[0] === '--check',
      stage: args[0] === '--stage',
      stageWritten: args[0] === '--stage-written',
    });
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
