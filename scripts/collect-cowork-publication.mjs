#!/usr/bin/env node
/** Confirm an authenticated deployment receipt and every currently served archive. */
import { createHash, randomUUID } from 'node:crypto';
import { TextDecoder } from 'node:util';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readdirSync, rmSync, lstatSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { safeReadFile, safeWriteFileAtomic } from './safe-fs.mjs';
import { validateCoworkSboms } from './validate-cowork-sboms.mjs';

const REPO = 'jeremylongshore/tons-of-skills-marketplace';
const ORIGIN = 'https://tonsofskills.com';
const digest = (v) => `sha256:${createHash('sha256').update(v).digest('hex')}`;
const fail = () => {
  throw new Error('UNCONFIRMED_COWORK_PUBLICATION');
};
const slug = (s) => typeof s === 'string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s);
const hex = (s) => typeof s === 'string' && /^[a-f0-9]{64}$/.test(s);

export function completedDeployment(run, pages, { runId, sourceSha }) {
  if (
    !/^[1-9][0-9]*$/.test(runId ?? '') ||
    !/^[a-f0-9]{40}$/.test(sourceSha ?? '') ||
    !Number.isSafeInteger(run?.id) ||
    run.id < 1 ||
    String(run.id) !== runId ||
    run?.status !== 'completed' ||
    run?.event !== 'push' ||
    run?.head_sha !== sourceSha ||
    run?.head_branch !== 'main' ||
    run?.repository?.full_name !== REPO ||
    run?.head_repository?.full_name !== REPO ||
    run?.path !== '.github/workflows/deploy-vps.yml' ||
    !Number.isSafeInteger(run.run_attempt) ||
    run.run_attempt < 1 ||
    !Array.isArray(pages) ||
    !pages.length
  )
    fail();
  const jobs = [],
    ids = new Set();
  let total;
  for (const page of pages) {
    if (
      !page ||
      !Number.isSafeInteger(page.total_count) ||
      page.total_count < 1 ||
      !Array.isArray(page.jobs) ||
      (total !== undefined && total !== page.total_count)
    )
      fail();
    total = page.total_count;
    for (const job of page.jobs) {
      if (
        !Number.isSafeInteger(job?.id) ||
        job.id < 1 ||
        ids.has(job.id) ||
        job.run_id !== run.id ||
        job.run_attempt !== run.run_attempt ||
        job.head_sha !== sourceSha
      )
        fail();
      ids.add(job.id);
      jobs.push(job);
    }
  }
  if (jobs.length !== total) fail();
  const matching = jobs.filter((j) => j.name === 'deploy / vps-deploy');
  if (
    matching.length !== 1 ||
    matching[0].status !== 'completed' ||
    !Array.isArray(matching[0].steps)
  )
    fail();
  // A later redirect/cleanup failure must not erase a positively completed deployment.
  for (const name of [
    'Trigger VPS deploy (command-restricted SSH over tailnet)',
    'Smoke test (post-deploy health check — hard-fails; no in-workflow auto-rollback yet)',
  ]) {
    const steps = matching[0].steps.filter((s) => s.name === name);
    if (steps.length !== 1 || steps[0].status !== 'completed') fail();
    if (['failure', 'cancelled', 'skipped'].includes(steps[0].conclusion)) return false;
    if (steps[0].conclusion !== 'success') fail();
  }
  return true;
}

function manifestUnits(m) {
  if (
    !m ||
    !Array.isArray(m.plugins) ||
    !m.plugins.length ||
    !Array.isArray(m.bundles) ||
    !m.bundles.length ||
    !m.megaZip ||
    typeof m.version !== 'string'
  )
    fail();
  const units = [];
  for (const p of m.plugins) {
    if (!slug(p.name)) fail();
    units.push({ unit: p, name: `plugins/${p.name}.zip` });
  }
  for (const b of m.bundles) {
    if (!slug(b.category)) fail();
    units.push({ unit: b, name: `bundles/${b.category}.zip` });
  }
  units.push({ unit: m.megaZip, name: 'claude-code-plugins-all.zip' });
  if (units.length > 1000 || new Set(units.map((u) => u.name)).size !== units.length) fail();
  let transfer = 0,
    bomBytes = 0;
  for (const { unit: u, name } of units) {
    if (
      u.path !== `/downloads/${name}` ||
      u.fileName !== name.split('/').at(-1) ||
      !Number.isSafeInteger(u.size) ||
      u.size < 1 ||
      u.size > 1024 * 1024 * 1024 ||
      !hex(u.checksum) ||
      u.sbom?.path !== `${u.path}.cdx.json` ||
      u.sbom?.format !== 'CycloneDX' ||
      u.sbom?.specVersion !== '1.6' ||
      !hex(u.sbom?.checksum) ||
      !Number.isSafeInteger(u.sbom?.size) ||
      u.sbom.size < 1 ||
      u.sbom.size > 8 * 1024 * 1024
    )
      fail();
    transfer += u.size + u.sbom.size;
    bomBytes += u.sbom.size;
  }
  if (transfer > 1024 * 1024 * 1024 || bomBytes > 32 * 1024 * 1024) fail();
  return units.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
}

export async function collectCoworkPublication({
  run,
  pages,
  runId,
  sourceSha,
  sbomDir,
  reportPath,
  fetchImpl = globalThis.fetch,
}) {
  try {
    lstatSync(reportPath);
    fail();
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
  if (!completedDeployment(run, pages, { runId, sourceSha })) return null;
  const temp = mkdtempSync(join(tmpdir(), 'cowork-publication-'));
  try {
    const downloads = join(temp, 'marketplace/public/downloads');
    mkdirSync(join(downloads, 'plugins'), { recursive: true });
    mkdirSync(join(downloads, 'bundles'), { recursive: true });
    const abort = new globalThis.AbortController();
    const fetchBytes = async (path, maximum) => {
      // Bypass stale caches on every read, including the final receipt recheck,
      // without putting file-derived deployment metadata into outbound URLs.
      const url = `${ORIGIN}${path}?publication_nonce=${randomUUID()}`;
      const response = await fetchImpl(url, {
        redirect: 'error',
        signal: globalThis.AbortSignal.any([abort.signal, globalThis.AbortSignal.timeout(30000)]),
        headers: { 'Cache-Control': 'no-cache', 'Accept-Encoding': 'identity' },
      });
      if (response.status !== 200 || response.redirected || response.url !== url || !response.body)
        fail();
      const reader = response.body.getReader(),
        chunks = [];
      let size = 0;
      try {
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          size += value.byteLength;
          if (size > maximum) {
            await reader.cancel();
            fail();
          }
          chunks.push(Buffer.from(value));
        }
      } finally {
        reader.releaseLock();
      }
      return Buffer.concat(chunks);
    };
    const receiptBytes = await fetchBytes('/cowork-build.json', 1024 * 1024);
    const receipt = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(receiptBytes));
    if (
      !receipt ||
      Object.keys(receipt).sort().join(',') !==
        'archive_count,catalog_version,manifest_digest,schema_version,source_dirty,source_sha' ||
      receipt.schema_version !== 'cowork-build/v1' ||
      receipt.source_sha !== sourceSha ||
      receipt.source_dirty !== false ||
      !/^sha256:[a-f0-9]{64}$/.test(receipt.manifest_digest ?? '')
    )
      fail();
    const manifestBytes = await fetchBytes('/downloads/manifest.json', 4 * 1024 * 1024);
    if (digest(manifestBytes) !== receipt.manifest_digest) fail();
    const manifest = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(manifestBytes));
    const units = manifestUnits(manifest);
    if (receipt.catalog_version !== manifest.version || receipt.archive_count !== units.length)
      fail();
    safeWriteFileAtomic(downloads, 'manifest.json', manifestBytes);
    let next = 0;
    const worker = async () => {
      try {
        while (next < units.length && !abort.signal.aborted) {
          const { unit, name } = units[next++];
          const zip = await fetchBytes(unit.path, unit.size);
          if (zip.length !== unit.size || digest(zip) !== `sha256:${unit.checksum}`) fail();
          safeWriteFileAtomic(downloads, name, zip);
          const bom = await fetchBytes(unit.sbom.path, unit.sbom.size);
          if (bom.length !== unit.sbom.size || digest(bom) !== `sha256:${unit.sbom.checksum}`)
            fail();
          safeWriteFileAtomic(downloads, `${name}.cdx.json`, bom);
        }
      } catch (error) {
        abort.abort();
        throw error;
      }
    };
    // Await all readers before removing the owned staging directory on any failure.
    const results = await Promise.allSettled(
      Array.from({ length: Math.min(4, units.length) }, worker),
    );
    if (results.some((r) => r.status === 'rejected')) fail();
    validateCoworkSboms({ root: temp });
    const inventory = spawnSync(
      'python3',
      [
        fileURLToPath(new URL('./verify-cowork-zip-inventories.py', import.meta.url)),
        '--root',
        downloads,
      ],
      { encoding: 'utf8', timeout: 60000, maxBuffer: 1024 * 1024 },
    );
    if (inventory.error || inventory.status !== 0) fail();
    const finalReceipt = await fetchBytes('/cowork-build.json', 1024 * 1024);
    if (!finalReceipt.equals(receiptBytes)) fail();
    const report = {
      schema_version: 'publication-report/v1',
      publications: units.map(({ unit, name }) => ({
        channel: 'cowork-download',
        name,
        version: manifest.version,
        artifact_digest: `sha256:${unit.checksum}`,
        sbom_digest: `sha256:${unit.sbom.checksum}`,
        sbom_format: 'CycloneDX',
        deployment_run_id: runId,
        deployment_run_attempt: String(run.run_attempt),
        build_receipt_digest: digest(receiptBytes),
        manifest_digest: digest(manifestBytes),
      })),
    };
    const reportText = `${JSON.stringify(report)}\n`;
    if (Buffer.byteLength(reportText, 'utf16le') > 900000) fail();
    mkdirSync(sbomDir, { recursive: true });
    if (readdirSync(sbomDir).length) fail();
    for (const [i, { name, unit }] of units.entries()) {
      const bytes = safeReadFile(downloads, `${name}.cdx.json`, {
        maxBytes: unit.sbom.size,
      }).content;
      safeWriteFileAtomic(
        sbomDir,
        `${String(i + 1).padStart(4, '0')}-${name.replaceAll('/', '-')}.cdx.json`,
        bytes,
      );
    }
    safeWriteFileAtomic(dirname(reportPath), basename(reportPath), reportText);
    return report;
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
}

export async function main(argv = process.argv.slice(2)) {
  const options = {};
  const allowed = ['--run', '--jobs', '--run-id', '--source-sha', '--sbom-dir', '--report'];
  for (let i = 0; i < argv.length; i += 2) {
    if (!allowed.includes(argv[i]) || options[argv[i]] !== undefined || !argv[i + 1]) fail();
    options[argv[i]] = argv[i + 1];
  }
  if (Object.keys(options).length !== allowed.length) fail();
  const readJson = (file) =>
    JSON.parse(
      safeReadFile(dirname(resolve(file)), basename(resolve(file)), { maxBytes: 4 * 1024 * 1024 })
        .content,
    );
  const report = await collectCoworkPublication({
    run: readJson(options['--run']),
    pages: readJson(options['--jobs']),
    runId: options['--run-id'],
    sourceSha: options['--source-sha'],
    sbomDir: resolve(options['--sbom-dir']),
    reportPath: resolve(options['--report']),
  });
  console.log(
    report
      ? `Confirmed ${report.publications.length} served Cowork archives`
      : 'No positively completed deployment receipt; no publication claimed',
  );
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  main().catch(() => {
    console.error('Cowork publication confirmation failed');
    process.exitCode = 1;
  });
}
