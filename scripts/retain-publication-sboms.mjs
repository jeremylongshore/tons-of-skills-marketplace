#!/usr/bin/env node
/** Offline SBOM byte binding. Signature verification remains the cosign/ingest responsibility. */
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { safeReadFile, safeWriteFileAtomic } from './safe-fs.mjs';
import { validatePublicationBom } from './publication-sbom-contract.mjs';
import { validateArchiveBom } from './cowork-archive-sbom.mjs';

const fail = (code) => {
  throw new Error(code);
};
const digest = (bytes) => `sha256:${createHash('sha256').update(bytes).digest('hex')}`;
const positive = (v) => typeof v === 'string' && /^[1-9][0-9]*$/.test(v);
function canonical(value) {
  const sort = (v) =>
    Array.isArray(v)
      ? v.map(sort)
      : v !== null && typeof v === 'object'
        ? Object.fromEntries(
            Object.entries(v)
              .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
              .map(([k, x]) => [k, sort(x)]),
          )
        : v;
  return JSON.stringify(sort(value));
}
function parse(bytes) {
  try {
    return JSON.parse(bytes.toString('utf8'));
  } catch {
    fail('INVALID_SBOM_JSON_INPUT');
  }
}
function readAbsolute(file, maxBytes) {
  return safeReadFile(path.dirname(path.resolve(file)), path.basename(file), { maxBytes }).content;
}
export function validateArtifactOrigin(artifact, { artifactId, runId, headSha }) {
  if (
    !positive(artifactId) ||
    !positive(runId) ||
    !/^[a-f0-9]{40}$/.test(headSha ?? '') ||
    String(artifact?.id) !== artifactId ||
    String(artifact?.workflow_run?.id) !== runId ||
    artifact?.workflow_run?.head_sha !== headSha ||
    artifact?.expired !== false ||
    !new RegExp(`^publication-sboms-${runId}-[1-9][0-9]*$`).test(artifact?.name ?? '')
  )
    fail('UNTRUSTED_SBOM_ARTIFACT');
}
function publications(report) {
  if (
    report?.schema_version !== 'publication-report/v1' ||
    !Array.isArray(report.publications) ||
    !report.publications.length ||
    report.publications.length > 1000
  )
    fail('INVALID_SBOM_PUBLICATION_REPORT');
  const names = new Set();
  return report.publications.map((p) => {
    if (
      !p ||
      !['npm', 'mcp-registry', 'github-release', 'cowork-download'].includes(p.channel) ||
      typeof p.name !== 'string' ||
      !p.name ||
      p.name.length > 2048 ||
      !/^sha256:[0-9a-f]{64}$/.test(p.sbom_digest ?? '') ||
      p.sbom_format !== 'CycloneDX' ||
      names.has(p.name)
    )
      fail('INVALID_SBOM_PUBLICATION_REPORT');
    if (p.channel === 'cowork-download') {
      if (
        !/^(?:(?:plugins|bundles)\/[a-z0-9]+(?:-[a-z0-9]+)*\.zip|claude-code-plugins-all\.zip)$/.test(
          p.name,
        )
      )
        fail('INVALID_COWORK_PUBLICATION_FACTS');
      const fields = [
        'channel',
        'name',
        'version',
        'artifact_digest',
        'sbom_digest',
        'sbom_format',
        'deployment_run_id',
        'deployment_run_attempt',
        'build_receipt_digest',
        'manifest_digest',
      ];
      if (
        Object.keys(p).length !== fields.length ||
        fields.some((key) => !Object.hasOwn(p, key)) ||
        !/^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/.test(p.version ?? '') ||
        !/^sha256:[a-f0-9]{64}$/.test(p.artifact_digest ?? '') ||
        !positive(p.deployment_run_id) ||
        !positive(p.deployment_run_attempt) ||
        !/^sha256:[a-f0-9]{64}$/.test(p.build_receipt_digest ?? '') ||
        !/^sha256:[a-f0-9]{64}$/.test(p.manifest_digest ?? '')
      )
        fail('INVALID_COWORK_PUBLICATION_FACTS');
    }
    names.add(p.name);
    const fact = Object.fromEntries(
      [
        'channel',
        'name',
        'package_name',
        'version',
        'release_tag',
        'artifact_digest',
        'sbom_digest',
        'sbom_format',
        'deployment_run_id',
        'deployment_run_attempt',
        'build_receipt_digest',
        'manifest_digest',
      ]
        .filter((k) => p[k] !== undefined)
        .map((k) => [k, p[k]]),
    );
    return fact;
  });
}
function validateForPublication(bom, fact) {
  if (fact.channel === 'cowork-download') {
    return validateArchiveBom(bom, {
      name: fact.name,
      version: fact.version,
      checksum: fact.artifact_digest.slice(7),
    });
  }
  validatePublicationBom(bom);
  const unit = bom.metadata.component;
  if (
    unit.name !== (fact.package_name ?? fact.name) ||
    (fact.channel === 'npm' && unit.version !== fact.version)
  )
    fail('SBOM_PUBLICATION_IDENTITY_MISMATCH');
  return bom;
}
export function verifySbomFiles(report, root) {
  const facts = publications(report);
  const st = fs.lstatSync(root);
  if (!st.isDirectory() || st.isSymbolicLink()) fail('UNSAFE_SBOM_DIRECTORY');
  const entries = fs.readdirSync(root).sort();
  if (!entries.length || entries.length > 1000) fail('INVALID_SBOM_FILE_COUNT');
  const byDigest = new Map();
  let total = 0;
  for (const name of entries) {
    if (!/^[A-Za-z0-9._-]+\.cdx\.json$/.test(name)) fail('UNEXPECTED_SBOM_FILE');
    const bytes = safeReadFile(root, name, { maxBytes: 8 * 1024 * 1024 }).content;
    total += bytes.length;
    if (total > 32 * 1024 * 1024) fail('SBOM_ATTACHMENTS_TOO_LARGE');
    const content = bytes.toString('utf8');
    if (!Buffer.from(content, 'utf8').equals(bytes)) fail('NON_UTF8_SBOM');
    const sha = digest(bytes);
    const bom = parse(bytes);
    byDigest.set(sha, { digest: sha, content, bom });
  }
  const used = new Set();
  for (const fact of facts) {
    const file = byDigest.get(fact.sbom_digest);
    if (!file) fail('MISSING_OR_CHANGED_SBOM_BYTES');
    validateForPublication(file.bom, fact);
    used.add(fact.sbom_digest);
  }
  if (used.size !== byDigest.size) fail('UNREPORTED_SBOM_BYTES');
  return [...used].sort().map((sha) => ({
    digest: sha,
    format: 'CycloneDX',
    spec_version: '1.6',
    content: byDigest.get(sha).content,
  }));
}
export function embedSboms(manifest, report, attachments, sourceSha) {
  if (
    !/^[a-f0-9]{40}$/.test(sourceSha ?? '') ||
    manifest?.repo !== 'ccp' ||
    !manifest.signing ||
    !Array.isArray(manifest.rows) ||
    manifest.publication_sboms !== undefined
  )
    fail('INVALID_SBOM_MANIFEST');
  const facts = publications(report);
  const expected = new Map(facts.map((fact, i) => [`publication-${i + 1}`, fact]));
  if (!Array.isArray(attachments) || !attachments.length || attachments.length > 1000)
    fail('INVALID_SBOM_ATTACHMENTS');
  let size = 0;
  for (const attachment of attachments) {
    if (
      !attachment ||
      Object.keys(attachment).sort().join(',') !== 'content,digest,format,spec_version' ||
      attachment.format !== 'CycloneDX' ||
      attachment.spec_version !== '1.6' ||
      typeof attachment.content !== 'string'
    )
      fail('INVALID_SBOM_ATTACHMENTS');
    const bytes = Buffer.from(attachment.content, 'utf8');
    size += bytes.length;
    if (
      bytes.length > 8 * 1024 * 1024 ||
      size > 32 * 1024 * 1024 ||
      digest(bytes) !== attachment.digest
    )
      fail('INVALID_SBOM_ATTACHMENTS');
    const bom = parse(bytes);
    for (const fact of facts.filter((f) => f.sbom_digest === attachment.digest)) {
      validateForPublication(bom, fact);
    }
  }
  const found = new Set();
  for (const row of manifest.rows) {
    const payload = row.evidencePayload;
    if (
      row.sourceSha !== sourceSha ||
      !Array.isArray(payload) ||
      !payload.length ||
      row.bundle?.storage_key !== digest(canonical(payload)) ||
      row.bundle.row_count !== payload.length ||
      (row.gateResults !== undefined &&
        canonical(row.gateResults) !== canonical(payload.map((s) => s.predicate)))
    )
      fail('SBOM_EVIDENCE_PAYLOAD_BINDING_MISMATCH');
    const subjects = [
      ...new Map(
        payload.flatMap((s) =>
          Array.isArray(s?.subject) ? s.subject.map((v) => [canonical(v), v]) : [],
        ),
      ).values(),
    ];
    const uris = [...new Set(payload.map((s) => s?.predicateType))];
    if (
      canonical(row.bundle.subject_set) !== canonical(subjects) ||
      canonical(row.bundle.predicate_uri_set) !== canonical(uris)
    )
      fail('SBOM_EVIDENCE_METADATA_MISMATCH');
    for (const s of payload) {
      const predicate = s?.predicate;
      if (predicate?.commit_sha !== sourceSha) fail('SBOM_EVIDENCE_SOURCE_MISMATCH');
      const name = predicate?.gate_name;
      if (typeof name !== 'string' || !name.startsWith('publication-')) continue;
      const fact = expected.get(name);
      if (
        !fact ||
        found.has(name) ||
        predicate.gate_decision !== 'pass' ||
        predicate.commit_sha !== sourceSha ||
        canonical(predicate.metadata) !== canonical(fact) ||
        predicate.input_hash !== digest(canonical(fact)) ||
        s.subject?.length !== 1 ||
        s.subject[0]?.name !== predicate.gate_id ||
        s.subject[0]?.digest?.sha256 !== predicate.input_hash.slice(7)
      )
        fail('SBOM_SIGNED_PUBLICATION_MISMATCH');
      found.add(name);
    }
  }
  const hashes = new Set(attachments.map((a) => a.digest));
  if (
    found.size !== expected.size ||
    hashes.size !== attachments.length ||
    hashes.size !== new Set(facts.map((f) => f.sbom_digest)).size ||
    attachments.some(
      (a) => digest(a.content) !== a.digest || !facts.some((f) => f.sbom_digest === a.digest),
    )
  )
    fail('MISSING_SIGNED_SBOM_PUBLICATION');
  return { ...manifest, publication_sboms: attachments };
}
/** Checks bytes and canonical row binding only; does not verify a Sigstore signature. */
export function verifyRetainedManifest(manifest, sourceSha) {
  if (!Array.isArray(manifest?.rows)) fail('INVALID_SBOM_MANIFEST');
  const predicates = manifest.rows.flatMap((row) =>
    Array.isArray(row.evidencePayload) ? row.evidencePayload.map((s) => s?.predicate) : [],
  );
  const publications = predicates
    .filter((p) => /^publication-[1-9][0-9]*$/.test(p?.gate_name ?? ''))
    .sort((a, b) => Number(a.gate_name.slice(12)) - Number(b.gate_name.slice(12)))
    .map((p) => p.metadata);
  const { publication_sboms: attachments, ...bare } = manifest;
  embedSboms(
    bare,
    { schema_version: 'publication-report/v1', publications },
    attachments,
    sourceSha,
  );
  return true;
}
export function main(args = process.argv.slice(2)) {
  const options = {};
  for (let i = 0; i < args.length; i += 2) {
    const name = args[i];
    if (
      ![
        '--artifact',
        '--artifact-id',
        '--run-id',
        '--head-sha',
        '--report',
        '--sboms',
        '--manifest',
        '--source-sha',
        '--check-manifest',
      ].includes(name) ||
      !args[i + 1] ||
      args[i + 1].startsWith('--') ||
      options[name] !== undefined
    )
      fail('INVALID_SBOM_ARGUMENTS');
    options[name] = args[i + 1];
  }
  if (options['--check-manifest']) {
    if (Object.keys(options).length !== 2 || !options['--source-sha'])
      fail('INVALID_SBOM_ARGUMENTS');
    verifyRetainedManifest(
      parse(readAbsolute(options['--check-manifest'], 128 * 1024 * 1024)),
      options['--source-sha'],
    );
  } else if (options['--artifact']) {
    if (Object.keys(options).length !== 4) fail('INVALID_SBOM_ARGUMENTS');
    validateArtifactOrigin(parse(readAbsolute(options['--artifact'], 256 * 1024)), {
      artifactId: options['--artifact-id'],
      runId: options['--run-id'],
      headSha: options['--head-sha'],
    });
  } else {
    if (
      !options['--report'] ||
      !options['--sboms'] ||
      Object.keys(options).length !== (options['--manifest'] ? 4 : 2) ||
      (options['--manifest'] && !options['--source-sha'])
    )
      fail('INVALID_SBOM_ARGUMENTS');
    const report = parse(readAbsolute(options['--report'], 1024 * 1024));
    const attachments = verifySbomFiles(report, options['--sboms']);
    if (options['--manifest']) {
      const file = path.resolve(options['--manifest']);
      const manifest = parse(readAbsolute(file, 64 * 1024 * 1024));
      const result = embedSboms(manifest, report, attachments, options['--source-sha']);
      safeWriteFileAtomic(path.dirname(file), path.basename(file), `${JSON.stringify(result)}\n`);
    }
  }
  console.log('publication-sboms: byte bindings verified; signatures are checked separately');
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    main();
  } catch {
    console.error('publication-sboms: verification failed');
    process.exitCode = 1;
  }
}
