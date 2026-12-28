#!/usr/bin/env node
/**
 * Pick one small batch from the packages the registry check says are not on npm.
 *
 * npm documents no limit on how many versions an account may publish, but
 * publishers do report being refused with 429 part way through a long list. The
 * manual bulk publisher therefore releases one kind of change at a time, a few
 * packages per run, so a refusal costs one short batch and a person can look at
 * the result before starting the next.
 *
 * The kind compares the repository version with npm's `latest`:
 *   new | major | minor | patch
 *
 * Three things are reported and never published:
 *   notNewer      the repository version is not above `latest`. `npm publish`
 *                 moves `latest`, so releasing it would downgrade users.
 *   lookupFailed  npm gave no clear answer about `latest`.
 *   held          the operator named the package to keep it out of this run.
 *
 * Usage: node scripts/select-publish-batch.mjs <registry-check.json> <kind> <size> [held]
 *        held: package names separated by commas or spaces
 */

import fs from 'node:fs';

const NAME = /^@intentsolutionsio\/[a-z0-9][a-z0-9._-]*$/;
const PLAIN = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/;
export const KINDS = ['patch', 'minor', 'major', 'new'];
export const MAX_BATCH = 50;

/** npm's `latest` for a package: a version, null when the package is not on npm. Throws otherwise. */
export async function latestOnNpm(name, { fetchImpl = fetch, timeoutMs = 10000 } = {}) {
  if (!NAME.test(name)) throw new Error('unexpected package name');
  const [scope, bare] = name.split('/');
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(new Error('timed out')), timeoutMs);
  try {
    // Not the dist-tags endpoint: it answers 401, not 404, for a missing package.
    const response = await fetchImpl(
      `https://registry.npmjs.org/${scope}%2F${encodeURIComponent(bare)}`,
      {
        redirect: 'error',
        headers: { accept: 'application/vnd.npm.install-v1+json' },
        signal: controller.signal,
      },
    );
    if (response.status === 404) return null;
    if (response.status !== 200) throw new Error(`npm answered ${response.status}`);
    const latest = (await response.json())['dist-tags']?.latest;
    if (typeof latest !== 'string') throw new Error('npm returned no latest version');
    return latest;
  } finally {
    clearTimeout(deadline);
  }
}

/** Which part moved, or 'not-newer'. Prereleases are refused: they need a dist-tag decision. */
export function changeKind(latest, version) {
  const next = PLAIN.exec(version)?.slice(1).map(Number);
  if (!next) throw new Error('not a plain X.Y.Z version');
  if (latest === null) return 'new';
  const current = PLAIN.exec(latest)?.slice(1).map(Number);
  if (!current) throw new Error('npm latest is not a plain X.Y.Z version');
  const at = next.findIndex((value, index) => value !== current[index]);
  if (at < 0 || next[at] < current[at]) return 'not-newer';
  return ['major', 'minor', 'patch'][at];
}

export async function selectBatch(rows, { kind, size, hold = [], latest = latestOnNpm }) {
  if (!Array.isArray(rows)) throw new Error('Expected the publish list of a registry check.');
  if (!KINDS.includes(kind)) throw new Error(`Kind must be one of ${KINDS.join(', ')}.`);
  if (!Number.isInteger(size) || size < 1 || size > MAX_BATCH) {
    throw new Error(`Batch size must be a whole number from 1 to ${MAX_BATCH}.`);
  }
  // A misspelled name would otherwise release the package it was meant to hold.
  const unknown = hold.filter((name) => !rows.some((row) => row.name === name));
  if (unknown.length) {
    throw new Error(`Cannot hold what is not waiting for release: ${unknown.join(', ')}.`);
  }
  const counts = Object.fromEntries(KINDS.map((name) => [name, 0]));
  const result = { batch: [], waiting: [], notNewer: [], lookupFailed: [], held: [], counts };
  const sorted = [...rows].sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
  for (const row of sorted) {
    let npmLatest;
    let change;
    try {
      npmLatest = await latest(row.name);
      change = changeKind(npmLatest, row.version);
    } catch (error) {
      result.lookupFailed.push({ ...row, reason: error.message });
      continue;
    }
    const entry = { ...row, npmLatest };
    if (change === 'not-newer') {
      result.notNewer.push(entry);
      continue;
    }
    counts[change] += 1;
    if (change !== kind) continue;
    if (hold.includes(row.name)) {
      result.held.push(entry);
      continue;
    }
    (result.batch.length < size ? result.batch : result.waiting).push(entry);
  }
  return result;
}

async function main() {
  const [file, kind, size, held = '', ...extra] = process.argv.slice(2);
  if (!file || !kind || !/^\d+$/.test(size ?? '') || extra.length) {
    throw new Error('usage: select-publish-batch.mjs <registry-check.json> <kind> <size> [held]');
  }
  const hold = held.split(/[\s,]+/).filter(Boolean);
  const { publish } = JSON.parse(fs.readFileSync(file, 'utf8'));
  process.stdout.write(
    `${JSON.stringify(await selectBatch(publish, { kind, size: Number(size), hold }))}\n`,
  );
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().catch((error) => {
    process.stderr.write(`select-publish-batch: ${error.message}\n`);
    process.exit(2);
  });
}
