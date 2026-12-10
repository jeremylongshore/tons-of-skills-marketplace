#!/usr/bin/env node
/** Offline observations only. Never syncs, executes payloads, or grants redistribution rights. */
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import yaml from 'js-yaml';
import { safeReadFile, splitSafeRelative } from './safe-fs.mjs';

const MODULE_ROOT = fileURLToPath(new URL('..', import.meta.url));
const NAME = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/;
const COMMIT = /^[0-9a-f]{40}$/;
const DIGEST = /^sha256:[0-9a-f]{64}$/;
const digest = (bytes) => `sha256:${createHash('sha256').update(bytes).digest('hex')}`;
const canonical = (value) => {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value !== null && typeof value === 'object') {
    return `{${Object.keys(value)
      .sort()
      .map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`)
      .join(',')}}`;
  }
  return JSON.stringify(value);
};
class InputError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}
function read(root, rel, maxBytes = 256 * 1024) {
  try {
    return safeReadFile(root, rel, { maxBytes }).content;
  } catch {
    throw new InputError('UNREADABLE_OR_UNSAFE_FILE');
  }
}
function json(raw) {
  try {
    // YAML's JSON schema additionally rejects duplicate object keys.
    yaml.load(raw.toString('utf8'), { schema: yaml.JSON_SCHEMA });
    return JSON.parse(raw.toString('utf8'));
  } catch {
    throw new InputError('INVALID_OR_DUPLICATE_JSON');
  }
}
function relative(rel) {
  try {
    splitSafeRelative(rel);
  } catch {
    throw new InputError('UNSAFE_RELATIVE_PATH');
  }
  return rel;
}
function under(base, candidate) {
  relative(base);
  relative(candidate);
  return candidate.startsWith(`${base}/`);
}
function authorship(author) {
  return { name: author?.name, github: author?.github ?? null };
}
function inputs(root) {
  let cfg;
  try {
    cfg = yaml.load(read(root, 'sources.yaml').toString('utf8'), { schema: yaml.JSON_SCHEMA });
  } catch {
    throw new InputError('INVALID_SOURCE_REGISTRY');
  }
  const lock = json(read(root, 'sources.lock.json'));
  if (
    !Array.isArray(cfg?.sources) ||
    !lock?.sources ||
    typeof lock.sources !== 'object' ||
    Array.isArray(lock.sources) ||
    lock.version !== 1
  )
    throw new InputError('INVALID_SOURCE_REGISTRY_OR_LOCK');
  const sources = new Map();
  for (const source of cfg.sources) {
    if (!NAME.test(source?.name) || source.name === 'schema' || sources.has(source.name))
      throw new InputError('DUPLICATE_OR_INVALID_SOURCE_NAME');
    sources.set(source.name, source);
  }
  if (canonical([...sources.keys()].sort()) !== canonical(Object.keys(lock.sources).sort()))
    throw new InputError('REGISTRY_LOCK_SET_MISMATCH');
  return { sources, locks: lock.sources };
}
function titleIdentifier(bytes) {
  const title = bytes.toString('utf8').slice(0, 512).trimStart();
  if (/^Apache License\s+Version 2\.0\b/.test(title)) return 'Apache-2.0';
  if (/^GNU AFFERO GENERAL PUBLIC LICENSE\s+Version 3\b/.test(title)) return 'AGPL-3.0';
  if (/^MIT No Attribution(?:\r?\n|$)/.test(title)) return 'MIT-0';
  if (/^MIT License(?:\r?\n|$)/.test(title)) return 'MIT';
  return null;
}
function snapshot(root, markerPath, marker) {
  if (
    !Array.isArray(marker.files) ||
    marker.files.length === 0 ||
    marker.files.length > 10000 ||
    new Set(marker.files).size !== marker.files.length ||
    marker.files_synced !== marker.files.length
  )
    throw new InputError('INVALID_MARKER_FILE_SET');
  const files = Object.create(null);
  let total = 0;
  for (const rel of [...marker.files].sort()) {
    relative(rel);
    const bytes = read(
      root,
      path.posix.join(path.posix.dirname(markerPath), rel),
      16 * 1024 * 1024,
    );
    total += bytes.length;
    if (total > 64 * 1024 * 1024) throw new InputError('PAYLOAD_SNAPSHOT_TOO_LARGE');
    files[rel] = digest(bytes);
  }
  return { digest: digest(canonical(files)), count: marker.files.length };
}
function licensePath(source) {
  const rel = source.license_path ?? 'LICENSE';
  relative(rel);
  if (/[\\/]/.test(rel) || !/^(LICENSE|COPYING)(?:[._-].+)?$/i.test(rel))
    throw new InputError('INVALID_ROOT_LICENSE_PATH');
  return rel;
}
function observe(root, source, lock, markerPath) {
  relative(source.target_path);
  if (
    !source.target_path.startsWith('plugins/') ||
    !under(source.target_path, markerPath) ||
    path.posix.basename(markerPath) !== '.source.json'
  )
    throw new InputError('MARKER_OUTSIDE_SOURCE_TARGET');
  if (
    !COMMIT.test(lock?.resolved_ref) ||
    !lock?.files ||
    Array.isArray(lock.files) ||
    !Object.keys(lock.files).length ||
    !Object.entries(lock.files).every(([p, hash]) => {
      relative(p);
      return DIGEST.test(hash);
    })
  )
    throw new InputError('INVALID_LOCK_COMMIT_OR_FILE_DIGESTS');
  const markerBytes = read(root, markerPath);
  const marker = json(markerBytes);
  if (!marker?.synced_from || !marker.author || typeof marker.last_sync !== 'string')
    throw new InputError('INVALID_SOURCE_MARKER');
  // Refuse to read payload paths that are not bound by both existing authorities.
  if (
    !Array.isArray(marker.files) ||
    !marker.files.every((p) => typeof p === 'string') ||
    canonical([...marker.files].sort()) !== canonical(Object.keys(lock.files).sort())
  )
    throw new InputError('LOCK_MARKER_FILE_SET_CONFLICT');
  const payload = snapshot(root, markerPath, marker);
  const licenseRel = licensePath(source);
  const localPath = path.posix.join(path.posix.dirname(markerPath), licenseRel);
  const licenseBytes = read(root, localPath);
  return { markerBytes, marker, payload, localPath, licenseRel, licenseBytes };
}
let validate;
function validManifest(value) {
  if (!validate) {
    const ajv = new Ajv2020({ strict: true, allErrors: true });
    addFormats(ajv);
    // Trusted tool schema, never a schema supplied by the inspected root/manifest.
    validate = ajv.compile(json(read(MODULE_ROOT, '.provenance/schema.json')));
  }
  return validate(value);
}

/** Returns an observation for explicit caller publication; performs no writes or network I/O. */
export function captureSourceObservation(
  root,
  name,
  { observedAt, repositoryCommit, markerPath } = {},
) {
  const { sources, locks } = inputs(root);
  const source = sources.get(name);
  if (!source) throw new InputError('UNCONFIGURED_SOURCE');
  markerPath ??= `${source.target_path}/.source.json`;
  const o = observe(root, source, locks[name], markerPath);
  return record(source, locks[name], markerPath, o, observedAt, repositoryCommit);
}
function record(source, lock, markerPath, o, observedAt, repositoryCommit) {
  const observed = titleIdentifier(o.licenseBytes);
  if (!observed) throw new InputError('UNRECOGNIZED_ROOT_LICENSE_TITLE');
  const result = {
    schema_version: 1,
    source_name: source.name,
    observed_at: observedAt,
    observed_repository_commit: repositoryCommit,
    upstream: {
      repo: source.repo,
      source_path: source.source_path,
      resolved_ref: lock.resolved_ref,
    },
    mirror: {
      target_path: source.target_path,
      marker_path: markerPath,
      marker_sha256: digest(o.markerBytes),
      content_sha256: o.payload.digest,
      files_count: o.payload.count,
    },
    authorship: authorship(o.marker.author),
    license: {
      declared_identifier: source.license,
      observed_root_identifier: observed,
      upstream_path: o.licenseRel,
      local_path: o.localPath,
      sha256: digest(o.licenseBytes),
      url: `https://github.com/${source.repo}/blob/${lock.resolved_ref}/${o.licenseRel}`,
      applicability: 'not_assessed',
    },
    scope: {
      include: source.include ?? [],
      exclude: source.exclude ?? [],
      locked_files_count: Object.keys(lock.files).length,
      lock_entry_sha256: digest(canonical(lock)),
      snapshot_scope: 'source_marker_files_bytes_and_paths',
    },
    sync: { last_sync: o.marker.last_sync, locked_at: lock.locked_at },
    rights_review: 'not_assessed',
  };
  if (!validManifest(result)) throw new InputError('INVALID_CAPTURE_FIELDS');
  return result;
}

export function reportSourceProvenance(root) {
  const report = {
    schema_version: 1,
    mode: 'advisory',
    execution_status: 'complete',
    coverage: null,
    sources: [],
    errors: [],
    rights_attestation: false,
    upstream_byte_parity: 'not_assessed',
    observation_commit_verification: 'not_performed',
  };
  try {
    root = fs.realpathSync(root);
    const { sources, locks } = inputs(root);
    const directory = path.join(root, '.provenance');
    let entries = [];
    try {
      const st = fs.lstatSync(directory);
      if (st.isSymbolicLink() || !st.isDirectory())
        throw new InputError('UNSAFE_MANIFEST_DIRECTORY');
      entries = fs.readdirSync(directory).sort();
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
    const recorded = new Set();
    for (const filename of entries) {
      if (filename === 'schema.json') continue;
      const name = filename.endsWith('.json') ? filename.slice(0, -5) : '';
      if (!NAME.test(name)) throw new InputError('UNEXPECTED_MANIFEST_ENTRY');
      const row = {
        name,
        status: 'observed',
        findings: [],
        rights_review: 'not_assessed',
        payload_snapshot: 'unavailable',
      };
      const finding = (code) => {
        row.findings.push(code);
        row.status = 'needs_review';
      };
      recorded.add(name);
      try {
        const manifest = json(read(root, `.provenance/${filename}`));
        if (!validManifest(manifest) || manifest.source_name !== name)
          throw new InputError('INVALID_MANIFEST_SCHEMA_OR_NAME');
        const source = sources.get(name);
        if (!source) {
          finding('UNCONFIGURED_SOURCE');
          report.sources.push(row);
          continue;
        }
        const lock = locks[name];
        const o = observe(root, source, lock, manifest.mirror.marker_path);
        const expected = record(
          source,
          lock,
          manifest.mirror.marker_path,
          o,
          manifest.observed_at,
          manifest.observed_repository_commit,
        );
        for (const field of ['upstream', 'mirror', 'authorship', 'license', 'scope', 'sync']) {
          if (canonical(manifest[field]) !== canonical(expected[field]))
            finding(`STALE_${field.toUpperCase()}_OBSERVATION`);
        }
        if (
          o.marker.synced_from.repo !== source.repo ||
          o.marker.synced_from.path !== source.source_path ||
          (o.marker.synced_from.branch ?? null) !== (source.branch ?? 'main') ||
          lock.repo !== source.repo
        )
          finding('REGISTRY_LOCK_MARKER_IDENTITY_CONFLICT');
        if (canonical(authorship(source.author)) !== canonical(authorship(o.marker.author)))
          finding('AUTHORSHIP_DECLARATION_CONFLICT');
        const actualLicense = titleIdentifier(o.licenseBytes);
        if (source.license !== actualLicense || o.marker.license !== actualLicense)
          finding('DECLARED_ROOT_LICENSE_CONFLICT');
        if (lock.files[o.licenseRel] !== digest(o.licenseBytes))
          finding('LOCKED_LICENSE_BYTES_CONFLICT');
        row.license = {
          declared: source.license,
          observed_root_title: actualLicense,
          applicability: 'not_assessed',
        };
        row.payload_snapshot =
          manifest.mirror.content_sha256 === o.payload.digest ? 'matches_observation' : 'drifted';
      } catch (error) {
        row.status = 'incomplete';
        row.findings.push(error instanceof InputError ? error.code : 'UNEXPECTED_INPUT_ERROR');
        report.execution_status = 'incomplete';
      }
      report.sources.push(row);
    }
    report.coverage = {
      configured_sources: sources.size,
      manifest_sources: report.sources.filter((r) => sources.has(r.name)).length,
      unrecorded_sources: [...sources.keys()].filter((name) => !recorded.has(name)).sort(),
    };
  } catch (error) {
    report.execution_status = 'incomplete';
    report.errors.push(error instanceof InputError ? error.code : 'UNREADABLE_INPUT_ROOT');
  }
  return report;
}

export function main(args = process.argv.slice(2)) {
  let root = MODULE_ROOT,
    asJson = false;
  try {
    for (let i = 0; i < args.length; i++) {
      if (args[i] === '--json') asJson = true;
      else if (args[i] === '--root' && args[i + 1] && !args[i + 1].startsWith('--'))
        root = path.resolve(args[++i]);
      else if (args[i] === '--help' && args.length === 1) {
        console.log(
          'Usage: report-source-provenance.mjs [--root DIRECTORY] [--json]\nRead-only advisory report; exit 0 for completed observations, 2 for incomplete inputs.',
        );
        return 0;
      } else throw new InputError('INVALID_ARGUMENTS');
    }
    const report = reportSourceProvenance(root);
    if (asJson) console.log(JSON.stringify(report, null, 2));
    else {
      console.log(
        `Source provenance observations (${report.mode}; execution ${report.execution_status})`,
      );
      if (report.coverage)
        console.log(
          `${report.coverage.manifest_sources}/${report.coverage.configured_sources} sources recorded; ${report.coverage.unrecorded_sources.length} unrecorded (not assessed)`,
        );
      for (const row of report.sources)
        console.log(
          `${row.name}: ${row.status}${row.findings.length ? ' — ' + row.findings.join(', ') : ''}`,
        );
      for (const code of report.errors) console.log(`Input error: ${code}`);
      console.log(
        'Rights, per-file license applicability, dependency notices and upstream byte parity are not attested.',
      );
    }
    return report.execution_status === 'complete' ? 0 : 2;
  } catch {
    console.error('Source provenance report incomplete: INVALID_ARGUMENTS');
    return 2;
  }
}
if (process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url)
  process.exitCode = main();
