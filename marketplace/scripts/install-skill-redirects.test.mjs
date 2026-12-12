import assert from 'node:assert/strict';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { matcherId } from './build-retired-path-redirects.mjs';

const installer = fileURLToPath(new URL('../ops/install-skill-redirects.sh', import.meta.url));
const source = fileURLToPath(new URL('../ops/snowflake-v2-redirects.caddy', import.meta.url));

// A stand-in for `caddy adapt` that reproduces the one behaviour these tests depend on:
// Caddy resolves a relative `import` against the directory of the file that contains it, and
// fails when the imported file is absent. Snippet imports (no `.caddy` suffix) are ignored.
const CADDY_STUB = `#!/usr/bin/env sh
[ "$1" = "adapt" ] || exit 2
[ "$2" = "--config" ] || exit 2
config=$3
directory=$(dirname "$config")
status=0
while read -r word argument _; do
  [ "$word" = "import" ] || continue
  case "$argument" in
    /*) path=$argument ;;
    *.caddy) path=$directory/$argument ;;
    *) continue ;;
  esac
  if [ ! -e "$path" ]; then
    echo "Error: File to import not found: $argument, at $config" >&2
    status=1
  fi
done < "$config"
exit $status
`;

function fixture() {
  const directory = mkdtempSync(join(tmpdir(), 'skill-redirect-install-'));
  const target = join(directory, 'redirects.caddy');
  const main = join(directory, 'Caddyfile');
  const bin = join(directory, 'bin');
  const caddy = join(bin, 'caddy');
  mkdirSync(bin);
  writeFileSync(caddy, CADDY_STUB);
  chmodSync(caddy, 0o755);
  writeFileSync(target, '@redir083 path /old\nredir @redir083 /new permanent\n');
  writeFileSync(main, `example.invalid {\n  import ${target}\n}\n`);
  return { directory, target, main, bin };
}

function check(target, main, bin) {
  return spawnSync('bash', [installer, '--check', source, target, main], {
    encoding: 'utf8',
    env: { ...process.env, PATH: `${bin}:${process.env.PATH}` },
  });
}

test('installer accepts a non-colliding full Caddy candidate without mutation', () => {
  const paths = fixture();
  try {
    const before = readFileSync(paths.target, 'utf8');
    const result = check(paths.target, paths.main, paths.bin);
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, /candidate valid; sha256=[0-9a-f]{64}/);
    assert.equal(readFileSync(paths.target, 'utf8'), before);
  } finally {
    rmSync(paths.directory, { recursive: true, force: true });
  }
});

test('installer refuses a matcher collision before touching live state', () => {
  const paths = fixture();
  try {
    writeFileSync(paths.target, '@redir084 path /collision\nredir @redir084 /new permanent\n');
    const result = check(paths.target, paths.main, paths.bin);
    assert.equal(result.status, 65);
    assert.match(result.stderr, /matcher collision/);
  } finally {
    rmSync(paths.directory, { recursive: true, force: true });
  }
});

test('installer defaults to every generated fragment, in order, without matcher collisions', () => {
  const paths = fixture();
  try {
    const result = spawnSync('bash', [installer, '--check', '', paths.target, paths.main], {
      encoding: 'utf8',
      env: { ...process.env, PATH: `${paths.bin}:${process.env.PATH}` },
    });
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, /candidate valid; sha256=[0-9a-f]{64}/);
  } finally {
    rmSync(paths.directory, { recursive: true, force: true });
  }
});

test('installer refuses a retired-path matcher already present in the live file', () => {
  const paths = fixture();
  try {
    const taken = matcherId(
      JSON.parse(readFileSync(new URL('../src/data/retired-path-redirects.json', import.meta.url), 'utf8'))
        .entries.find((entry) => entry.status === 301).from,
    );
    writeFileSync(paths.target, `${taken} path /collision\nredir ${taken} /new permanent\n`);
    const result = spawnSync('bash', [installer, '--check', '', paths.target, paths.main], {
      encoding: 'utf8',
      env: { ...process.env, PATH: `${paths.bin}:${process.env.PATH}` },
    });
    assert.equal(result.status, 65);
    assert.match(result.stderr, /matcher collision/);
  } finally {
    rmSync(paths.directory, { recursive: true, force: true });
  }
});

test('installer resolves a sibling fragment imported by relative path', () => {
  const paths = fixture();
  try {
    // The production Caddyfile gained `import result-links.caddy` for another site on
    // 2026-12-02. The candidate was validated from a scratch directory, the sibling could not
    // be found, and every deploy failed and rolled back until this was fixed.
    writeFileSync(join(paths.directory, 'result-links.caddy'), 'respond /r 200\n');
    writeFileSync(
      paths.main,
      `example.invalid {\n  import ${paths.target}\n}\nother.invalid {\n  import result-links.caddy\n}\n`,
    );
    const before = readFileSync(paths.target, 'utf8');
    const result = check(paths.target, paths.main, paths.bin);
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, /candidate valid; sha256=[0-9a-f]{64}/);
    assert.equal(readFileSync(paths.target, 'utf8'), before);
    assert.equal(readFileSync(join(paths.directory, 'result-links.caddy'), 'utf8'), 'respond /r 200\n');
  } finally {
    rmSync(paths.directory, { recursive: true, force: true });
  }
});

test('installer still refuses a relative import whose file does not exist', () => {
  const paths = fixture();
  try {
    writeFileSync(
      paths.main,
      `example.invalid {\n  import ${paths.target}\n}\nother.invalid {\n  import absent.caddy\n}\n`,
    );
    const result = check(paths.target, paths.main, paths.bin);
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /File to import not found: absent\.caddy/);
  } finally {
    rmSync(paths.directory, { recursive: true, force: true });
  }
});

function runRollback(validateSucceeds) {
  const directory = mkdtempSync(join(tmpdir(), 'skill-redirect-rollback-'));
  const bin = join(directory, 'bin');
  mkdirSync(bin);
  const reloaded = join(directory, 'reloaded');
  writeFileSync(join(bin, 'sudo'), `#!/usr/bin/env sh\nexit ${validateSucceeds ? 0 : 1}\n`);
  writeFileSync(join(bin, 'systemctl'), `#!/usr/bin/env sh\ntouch '${reloaded}'\n`);
  chmodSync(join(bin, 'sudo'), 0o755);
  chmodSync(join(bin, 'systemctl'), 0o755);
  const backup = join(directory, 'backup.caddy');
  const target = join(directory, 'target.caddy');
  writeFileSync(backup, 'good\n');
  writeFileSync(target, 'bad\n');
  // Load only the rollback handler from the real installer and drive it directly.
  const script = `
    eval "$(sed -n '/^cleanup()/,/^}/p;/^rollback_on_error()/,/^}/p' '${installer}')"
    TMP_DIR='${join(directory, 'tmp')}'; mkdir -p "$TMP_DIR"
    INSTALLED=1; BACKUP='${backup}'; TARGET='${target}'; MAIN_CONFIG=/dev/null
    false || rollback_on_error
  `;
  const result = spawnSync('bash', ['-c', script], {
    encoding: 'utf8',
    env: { ...process.env, PATH: `${bin}:${process.env.PATH}` },
  });
  const outcome = {
    status: result.status,
    stderr: result.stderr,
    reloaded: existsSync(reloaded),
    restored: readFileSync(target, 'utf8'),
  };
  rmSync(directory, { recursive: true, force: true });
  return outcome;
}

test('rollback reloads Caddy only when the restored config validates', () => {
  const ok = runRollback(true);
  assert.equal(ok.restored, 'good\n');
  assert.equal(ok.reloaded, true);
  assert.match(ok.stderr, /rolled back to/);

  const bad = runRollback(false);
  assert.equal(bad.restored, 'good\n');
  assert.equal(bad.reloaded, false, 'must not reload an unvalidated config');
  assert.equal(bad.status, 70);
  assert.match(bad.stderr, /CRITICAL: .* does not validate; NOT reloading Caddy/);
});

test('after a successful install only the newest backups of the target are kept', () => {
  const directory = mkdtempSync(join(tmpdir(), 'skill-redirect-prune-'));
  const target = join(directory, 'tonsofskills-redirects.caddy');
  writeFileSync(target, 'live\n');
  const stamps = Array.from({ length: 14 }, (_, i) => `202612${String(i + 1).padStart(2, '0')}T000000Z`);
  for (const stamp of stamps) writeFileSync(`${target}.bak.${stamp}`, stamp);
  // Look-alikes that are not this installer's backups must survive.
  const strangers = [`${target}.bak.manual`, `${target}.bak-2026-09-04`, join(directory, 'Caddyfile.bak.20261201T000000Z')];
  for (const path of strangers) writeFileSync(path, 'keep');
  const script = `
    set -euo pipefail
    eval "$(sed -n '/^prune_backups()/,/^}/p' '${installer}')"
    TARGET='${target}' REDIRECT_BACKUP_KEEP=3 prune_backups
  `;
  const result = spawnSync('bash', ['-c', script], { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  const left = stamps.filter((stamp) => existsSync(`${target}.bak.${stamp}`));
  assert.deepEqual(left, stamps.slice(-3));
  for (const path of [target, ...strangers]) assert.equal(existsSync(path), true, path);
  rmSync(directory, { recursive: true, force: true });
});
