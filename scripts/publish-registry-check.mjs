#!/usr/bin/env node
/**
 * Ask the public npm registry about the versions the candidate report named.
 *
 * This only ever REMOVES a candidate or adds a warning. A version is a
 * candidate because Git says its version changed (publish-candidate-report);
 * nothing the registry answers can create one.
 *
 *   publish         candidates that are not known to be on npm. The publish
 *                   job checks npm again before each publish.
 *   alreadyOnNpm    candidates whose exact version the registry returned.
 *                   Left out so that a run with nothing new does not ask a
 *                   person to approve a no-op.
 *   taggedNotOnNpm  versions with a release tag that the registry does not
 *                   have. The tag is pushed before `npm publish`, so a run
 *                   that died between the two leaves this state. Not
 *                   retried: a person bumps the patch version.
 *   lookupFailed    anything other than a clear yes or no. Candidates stay in
 *                   `publish`; tagged versions are reported, not guessed.
 *
 * Usage: node scripts/publish-registry-check.mjs <candidate-report.json>
 */

import fs from 'node:fs';

const REGISTRY = 'https://registry.npmjs.org';
const NAME = /^@intentsolutionsio\/[a-z0-9][a-z0-9._-]*$/;
const VERSION = /^[0-9A-Za-z.+-]+$/;

export async function registryLookup(name, version, { fetchImpl = fetch, timeoutMs = 10000 } = {}) {
  if (!NAME.test(name) || !VERSION.test(version)) return 'unknown';
  // NAME allows exactly one slash; build the path from the two halves rather
  // than rewriting the string.
  const [scope, bare] = name.split('/');
  const url = `${REGISTRY}/${scope}%2F${encodeURIComponent(bare)}/${encodeURIComponent(version)}`;
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(new Error('timed out')), timeoutMs);
  try {
    const response = await fetchImpl(url, {
      method: 'GET',
      redirect: 'error',
      signal: controller.signal,
    });
    if (response.status === 200) return 'present';
    if (response.status === 404) return 'absent';
    return 'unknown';
  } catch {
    return 'unknown';
  } finally {
    clearTimeout(deadline);
  }
}

export async function checkRegistry(report, { lookup = registryLookup } = {}) {
  if (!report || !Array.isArray(report.firstPartyCandidates)) {
    throw new Error('Expected a candidate report with firstPartyCandidates.');
  }
  const result = { publish: [], alreadyOnNpm: [], taggedNotOnNpm: [], lookupFailed: [] };
  for (const row of report.firstPartyCandidates) {
    const state = await lookup(row.name, row.version);
    if (state === 'present') {
      result.alreadyOnNpm.push(row);
      continue;
    }
    result.publish.push(row);
    if (state !== 'absent') result.lookupFailed.push({ ...row, list: 'candidate' });
  }
  for (const row of report.releaseTagSkipped ?? []) {
    const state = await lookup(row.name, row.version);
    if (state === 'absent') result.taggedNotOnNpm.push(row);
    else if (state !== 'present') result.lookupFailed.push({ ...row, list: 'tagged' });
  }
  return result;
}

async function main() {
  const file = process.argv[2];
  if (!file || process.argv.length !== 3) {
    process.stderr.write('usage: publish-registry-check.mjs <candidate-report.json>\n');
    process.exit(2);
  }
  const report = JSON.parse(fs.readFileSync(file, 'utf8'));
  process.stdout.write(`${JSON.stringify(await checkRegistry(report))}\n`);
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().catch((error) => {
    process.stderr.write(`publish-registry-check: ${error.message}\n`);
    process.exit(2);
  });
}
