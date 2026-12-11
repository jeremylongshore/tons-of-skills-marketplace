import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { isPathInside, resolvePluginProvenance } from './plugin-provenance.mjs';

const ROOT = process.cwd();

function parseArgs(argv) {
  const args = {
    all: false,
    changedFiles: null,
    scope: null,
    requireVersionChange: null,
    sinceFloor: null,
  };
  for (let index = 2; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === '--all') args.all = true;
    else if (arg === '--changed-files') args.changedFiles = argv[++index];
    else if (arg === '--scope') args.scope = argv[++index];
    else if (arg === '--require-version-change') {
      args.requireVersionChange = argv[++index];
      if (!args.requireVersionChange) throw new Error('--require-version-change needs a SHA.');
    } else if (arg === '--since-floor') {
      args.sinceFloor = argv[++index];
      if (!args.sinceFloor) throw new Error('--since-floor needs a SHA.');
    } else if (arg === '--json') args.json = true;
    else throw new Error(`Unknown argument: ${arg}`);
  }
  if ((args.all ? 1 : 0) + (args.changedFiles ? 1 : 0) !== 1) {
    throw new Error('Choose exactly one of --all or --changed-files <file>.');
  }
  if (args.sinceFloor && !args.requireVersionChange) {
    throw new Error('--since-floor needs --require-version-change <sha>.');
  }
  return args;
}

// This is an additional admission gate, never a replacement for provenance.
// Read immutable Git blobs so an npm 404 cannot turn an old, unchanged version
// into release intent. A shallow boundary or unreadable object must refuse.
//
// Without a floor the comparison is the publication commit against its first
// parent. That loses a package whenever the run for its commit never
// publishes (cancelled, superseded, never approved): no later commit changes
// the version again, so no later run sees it.
//
// With a floor the comparison is the publication commit against one fixed
// older commit on main's first-parent line, and a version that already has a
// release tag is left out. A version changed after the floor stays a candidate
// on every run until it is released. A version last changed before the floor
// is still never a candidate, whatever npm says.
function requireVersionIntent(report, root, sha, floor = null) {
  if (!/^[a-f0-9]{40}$/.test(sha)) throw new Error('Expected a full publication commit SHA.');
  if (floor !== null && !/^[a-f0-9]{40}$/.test(floor)) {
    throw new Error('Expected a full floor commit SHA.');
  }
  const git = (...args) =>
    execFileSync('git', ['--no-replace-objects', '--literal-pathspecs', ...args], {
      cwd: root,
      encoding: 'utf8',
      timeout: 10000,
      maxBuffer: 16 * 1024 * 1024,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
  if (git('rev-parse', '--is-shallow-repository').trim() !== 'false') {
    throw new Error('Version intent requires complete Git history.');
  }
  if (git('rev-parse', 'HEAD').trim() !== sha) {
    throw new Error('Publication SHA does not match the checked-out commit.');
  }
  const [head, parent = null] = git('rev-list', '--parents', '-n', '1', sha).trim().split(' ');
  if (head !== sha) throw new Error('Cannot establish the publication first parent.');
  let base = parent;
  let releaseTags = null;
  if (floor !== null) {
    // The floor must be on the publication commit's own first-parent line. A
    // commit that is merely reachable (a merged side branch) or unrelated
    // would compare against history main never had.
    const line = git('rev-list', '--first-parent', sha).split('\n');
    if (!line.includes(floor)) {
      throw new Error('The floor is not on the first-parent line of the publication commit.');
    }
    base = floor;
    releaseTags = new Set(
      git('for-each-ref', '--format=%(refname)', 'refs/tags/').split('\n').filter(Boolean),
    );
  }

  const readManifest = (revision, file) => {
    const entries = git('ls-tree', '-z', revision, '--', file).split('\0').filter(Boolean);
    if (entries.length === 0) return null;
    if (entries.length !== 1 || !/^100(?:644|755) blob [a-f0-9]+\t/.test(entries[0])) {
      throw new Error('Package manifest is not a regular tracked blob.');
    }
    const value = JSON.parse(git('show', `${revision}:${file}`));
    const part = '(?:0|[1-9][0-9]*)';
    const pre = '(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)';
    const semver = new RegExp(
      `^${part}\\.${part}\\.${part}(?:-${pre}(?:\\.${pre})*)?(?:\\+[0-9A-Za-z-]+(?:\\.[0-9A-Za-z-]+)*)?$`,
    );
    if (
      !value ||
      Array.isArray(value) ||
      typeof value !== 'object' ||
      typeof value.name !== 'string' ||
      !value.name ||
      typeof value.version !== 'string' ||
      !semver.test(value.version)
    ) {
      throw new Error('Package manifest lacks a valid name or version.');
    }
    return value;
  };

  const result = {
    ...report,
    firstPartyCandidates: [],
    refused: [...report.refused],
    unchangedVersionSkipped: [],
    releaseTagSkipped: [],
    identityChangedSkipped: [],
    versionIntent: floor
      ? { headSha: sha, baseSha: base, mode: 'SINCE_FLOOR' }
      : { headSha: sha, baseSha: base },
  };
  for (const row of report.firstPartyCandidates) {
    try {
      if (
        !row.dir.startsWith('plugins/') ||
        row.dir.includes('\\') ||
        row.dir.split('/').some((segment) => !segment || segment === '.' || segment === '..')
      ) {
        throw new Error('Invalid plugin directory.');
      }
      const file = `${row.dir}/package.json`;
      const current = readManifest(sha, file);
      if (
        !current ||
        current.private === true ||
        current.name !== row.name ||
        current.version !== row.version
      ) {
        throw new Error('Candidate identity differs from the publication commit.');
      }
      const previous = base ? readManifest(base, file) : null;
      if (previous && previous.name !== current.name) {
        if (floor !== null && !releaseTags.has(`refs/tags/${current.name}@${current.version}`)) {
          // Against a parent commit a rename refuses one run. Against a fixed
          // floor it would refuse every run and stop every other package, so
          // it is set aside and reported instead. It is still never a
          // candidate: a person releases a renamed package.
          result.identityChangedSkipped.push({ ...row, reasonCode: 'PACKAGE_IDENTITY_CHANGED' });
          continue;
        }
        if (floor === null) {
          throw new Error('Package identity changed; review publication separately.');
        }
      }
      if (previous?.version === current.version) {
        result.unchangedVersionSkipped.push({ ...row, reasonCode: 'UNCHANGED_PACKAGE_VERSION' });
      } else if (releaseTags?.has(`refs/tags/${current.name}@${current.version}`)) {
        // Released, or tagged by a release that then failed. Either way a
        // person decides what happens next; this run does not try again.
        result.releaseTagSkipped.push({ ...row, reasonCode: 'RELEASE_TAG_EXISTS' });
      } else {
        result.firstPartyCandidates.push({
          ...row,
          versionIntent: previous ? 'VERSION_CHANGED' : 'NEW_PACKAGE',
        });
      }
    } catch {
      result.refused.push({ ...row, reasonCode: 'VERSION_INTENT_REFUSED' });
    }
  }
  return result;
}

function walkPackageDirs(root) {
  const result = [];
  const walk = (directory) => {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
      if (entry.name === 'node_modules' || entry.name === '.git') continue;
      const fullPath = path.join(directory, entry.name);
      if (entry.isDirectory()) walk(fullPath);
      else if (entry.name === 'package.json') {
        const packageDir = path.dirname(fullPath);
        if (
          fs.existsSync(path.join(packageDir, '.claude-plugin')) ||
          fs.existsSync(path.join(packageDir, 'plugin.json'))
        ) {
          result.push(packageDir);
        }
      }
    }
  };
  walk(path.join(root, 'plugins'));
  return result.sort();
}

function readPackage(directory) {
  try {
    const value = JSON.parse(fs.readFileSync(path.join(directory, 'package.json'), 'utf8'));
    if (!value || typeof value !== 'object' || typeof value.name !== 'string') return null;
    return value;
  } catch {
    return null;
  }
}

function changedFilesFrom(filePath) {
  return fs
    .readFileSync(filePath, 'utf8')
    .split(/\r?\n/)
    .map((value) => value.trim())
    .filter(Boolean)
    .map((value) => path.resolve(ROOT, value));
}

export function buildPublishCandidateReport({
  root = ROOT,
  all = false,
  changedFiles = [],
  scope = null,
  requireVersionChange = null,
  sinceFloor = null,
} = {}) {
  if (sinceFloor && !requireVersionChange) {
    throw new Error('A floor needs a publication commit to compare with.');
  }
  const rootPath = path.resolve(root);
  const packageDirs = walkPackageDirs(rootPath).filter((directory) => {
    if (all) return true;
    return changedFiles.some(
      (file) => isPathInside(rootPath, file) && isPathInside(directory, file),
    );
  });

  const report = {
    firstPartyCandidates: [],
    mirrorSkipped: [],
    refused: [],
    privateSkipped: [],
    nonPackageIgnored: [],
  };

  for (const directory of packageDirs) {
    const packageJson = readPackage(directory);
    const relativeDir = path.relative(rootPath, directory);
    if (!packageJson || (scope && !packageJson.name.startsWith(scope))) {
      report.nonPackageIgnored.push(relativeDir);
      continue;
    }

    const provenance = resolvePluginProvenance(relativeDir, { root: rootPath });
    const row = {
      name: packageJson.name,
      version: packageJson.version ?? '0.0.0',
      dir: relativeDir,
    };
    if (provenance.status === 'refused') {
      report.refused.push({ ...row, reasonCode: provenance.reasonCode });
    } else if (provenance.status === 'mirror') {
      report.mirrorSkipped.push({ ...row, reasonCode: provenance.reasonCode });
    } else if (packageJson.private === true) {
      report.privateSkipped.push({ ...row, reasonCode: 'PRIVATE_PACKAGE' });
    } else {
      report.firstPartyCandidates.push({ ...row, reasonCode: 'FIRST_PARTY_CANDIDATE' });
    }
  }

  return requireVersionChange
    ? requireVersionIntent(report, rootPath, requireVersionChange, sinceFloor)
    : report;
}

function main() {
  const args = parseArgs(process.argv);
  const report = buildPublishCandidateReport({
    all: args.all,
    changedFiles: args.changedFiles ? changedFilesFrom(args.changedFiles) : [],
    scope: args.scope,
    requireVersionChange: args.requireVersionChange,
    sinceFloor: args.sinceFloor,
  });
  process.stdout.write(`${JSON.stringify(report)}\n`);
  if (report.refused.length > 0) process.exitCode = 1;
}

if (import.meta.url === `file://${process.argv[1]}`) main();
