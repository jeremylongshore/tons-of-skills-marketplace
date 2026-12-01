/* global structuredClone */
import assert from 'node:assert/strict';
import process from 'node:process';
import { Buffer } from 'node:buffer';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync, symlinkSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { buildBom } from '../../scripts/generate-publication-sbom.mjs';
import { validatePublicationBom } from '../../scripts/publication-sbom-contract.mjs';
import {
  embedSboms,
  verifySbomFiles,
  validateArtifactOrigin,
  verifyRetainedManifest,
} from '../../scripts/retain-publication-sboms.mjs';
import { assemble } from './assemble-manifest.ts';
import { buildRows, publicationOutcomes, writeEmit, stableStringify } from './emit-evidence.ts';

const sha = 'a'.repeat(40);
const hash = (value) => `sha256:${createHash('sha256').update(value).digest('hex')}`;
function setup(t) {
  const root = mkdtempSync(join(tmpdir(), 'retained-sboms-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const directory = join(root, 'sboms');
  mkdirSync(directory);
  const bom = buildBom({
    name: '@fixture/package',
    version: '1.2.3',
    dependencies: { alpha: { name: 'alpha', version: '2.0.0' } },
  });
  const content = `${JSON.stringify(bom, null, 2)}\n`;
  const file = join(directory, '001-package.cdx.json');
  writeFileSync(file, content);
  const report = {
    schema_version: 'publication-report/v1',
    publications: [
      {
        channel: 'npm',
        name: '@fixture/package',
        version: '1.2.3',
        sbom_digest: hash(content),
        sbom_format: 'CycloneDX',
      },
    ],
  };
  const out = join(root, 'evidence');
  const rows = buildRows(publicationOutcomes(report), {
    nowIso: '2026-12-01T00:00:00Z',
    nowMs: 1796083200000,
    commitSha: sha,
    sourceSha: sha,
    policyHash: `sha256:${'f'.repeat(64)}`,
    runnerVersion: '0.1.0',
    rand16: () => new Uint8Array(16),
  });
  writeEmit(rows, 'refs/heads/main', out);
  // Assembly/binding fixtures are unsigned. They do not assert cryptographic verification.
  rows.forEach((_, i) => writeFileSync(join(out, `bundle-${i}.sigstore.json`), '{}'));
  return { root, directory, bom, content, file, report, out, manifest: assemble(out) };
}
test('real generator, evidence producer and assembler retain identical SBOM bytes without changing signed rows', (t) => {
  const f = setup(t),
    original = structuredClone(f.manifest);
  const files = verifySbomFiles(f.report, f.directory);
  const result = embedSboms(f.manifest, f.report, files, sha);
  assert.deepEqual(result.rows, original.rows);
  assert.deepEqual(result.signing, original.signing);
  assert.equal(result.publication_sboms[0].content, f.content);
  assert.equal(
    hash(result.publication_sboms[0].content),
    result.rows[0].evidencePayload[0].predicate.metadata.sbom_digest,
  );
  assert.deepEqual(f.manifest, original);
  assert.equal(verifyRetainedManifest(result, sha), true);
});
test('actual CLI verifies before writing and atomically embeds into the existing manifest', (t) => {
  const f = setup(t),
    manifest = join(f.root, 'manifest.json'),
    report = join(f.root, 'report.json');
  writeFileSync(manifest, JSON.stringify(f.manifest));
  writeFileSync(report, JSON.stringify(f.report));
  const args = [
    'scripts/retain-publication-sboms.mjs',
    '--report',
    report,
    '--sboms',
    f.directory,
    '--manifest',
    manifest,
    '--source-sha',
    sha,
  ];
  const result = spawnSync(process.execPath, args, { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(JSON.parse(readFileSync(manifest)).publication_sboms[0].content, f.content);
  const original = readFileSync(manifest);
  const second = spawnSync(process.execPath, args, { encoding: 'utf8' });
  assert.equal(second.status, 1);
  assert.deepEqual(readFileSync(manifest), original);
  const checked = spawnSync(
    process.execPath,
    ['scripts/retain-publication-sboms.mjs', '--check-manifest', manifest, '--source-sha', sha],
    { encoding: 'utf8' },
  );
  assert.equal(checked.status, 0, checked.stderr);
  assert.match(checked.stdout, /signatures are checked separately/);
  assert.deepEqual(readFileSync(manifest), original);
});
test('retained downloads reject changed content, missing attachment and source mismatch', (t) => {
  const f = setup(t);
  const retained = embedSboms(f.manifest, f.report, verifySbomFiles(f.report, f.directory), sha);
  for (const mutate of [
    (m) => (m.publication_sboms[0].content += ' '),
    (m) => (m.publication_sboms = []),
    (m) =>
      (m.rows[0].evidencePayload[0].predicate.metadata.sbom_digest = `sha256:${'f'.repeat(64)}`),
  ]) {
    const altered = structuredClone(retained);
    mutate(altered);
    assert.throws(() => verifyRetainedManifest(altered, sha));
  }
  assert.throws(() => verifyRetainedManifest(retained, 'b'.repeat(40)));
});
for (const variant of [
  'changed-byte',
  'missing-file',
  'unreported-file',
  'symlink',
  'directory',
  'invalid-json',
  'invalid-utf8',
  'wrong-spec',
  'wrong-package',
  'wrong-version',
  'duplicate-component',
  'unknown-edge',
  'secret-url',
  'unexpected-field',
]) {
  test(`SBOM files reject ${variant}`, (t) => {
    const f = setup(t);
    if (variant === 'changed-byte') writeFileSync(f.file, `${f.content} `);
    if (variant === 'missing-file') rmSync(f.file);
    if (variant === 'unreported-file')
      writeFileSync(join(f.directory, 'extra.cdx.json'), `${f.content} `);
    if (variant === 'symlink') {
      rmSync(f.file);
      writeFileSync(join(f.root, 'outside'), f.content);
      symlinkSync(join(f.root, 'outside'), f.file);
    }
    if (variant === 'directory') {
      rmSync(f.file);
      mkdirSync(f.file);
    }
    if (variant === 'invalid-json') writeFileSync(f.file, '{PRIVATE_CANARY');
    if (variant === 'invalid-utf8') writeFileSync(f.file, Buffer.from([0xff]));
    const mutate = {
      'wrong-spec': (b) => (b.specVersion = '1.5'),
      'wrong-package': (b) => {
        b.metadata.component.name = 'different';
        b.metadata.component.purl = 'pkg:npm/different@1.2.3';
        b.metadata.component['bom-ref'] = b.metadata.component.purl;
        b.dependencies[0].ref = b.metadata.component.purl;
      },
      'wrong-version': (b) => {
        b.metadata.component.version = '1.2.4';
        b.metadata.component.purl = 'pkg:npm/%40fixture/package@1.2.4';
        b.metadata.component['bom-ref'] = b.metadata.component.purl;
        b.dependencies[0].ref = b.metadata.component.purl;
      },
      'duplicate-component': (b) => b.components.push(b.components[0]),
      'unknown-edge': (b) => b.dependencies[0].dependsOn.push('missing'),
      'secret-url': (b) =>
        (b.components[0].externalReferences = [
          { type: 'distribution', url: 'https://user:PRIVATE_CANARY@registry.test/a.tgz' },
        ]),
      'unexpected-field': (b) => (b.secret = 'PRIVATE_CANARY'),
    }[variant];
    if (mutate) {
      mutate(f.bom);
      const bytes = JSON.stringify(f.bom);
      writeFileSync(f.file, bytes);
      f.report.publications[0].sbom_digest = hash(bytes);
    }
    assert.throws(() => verifySbomFiles(f.report, f.directory));
  });
}
for (const variant of [
  'metadata',
  'storage-key',
  'source',
  'predicate-source',
  'missing-row',
  'duplicate-row',
  'payload',
  'input-hash',
  'subject',
  'already-embedded',
]) {
  test(`embedding rejects ${variant}`, (t) => {
    const f = setup(t),
      row = f.manifest.rows[0];
    if (variant === 'metadata')
      row.evidencePayload[0].predicate.metadata.sbom_digest = `sha256:${'0'.repeat(64)}`;
    if (variant === 'storage-key') row.bundle.storage_key = `sha256:${'0'.repeat(64)}`;
    if (variant === 'source') row.sourceSha = 'b'.repeat(40);
    if (variant === 'predicate-source')
      row.evidencePayload[0].predicate.commit_sha = 'b'.repeat(40);
    if (variant === 'missing-row') f.manifest.rows = [];
    if (variant === 'duplicate-row') f.manifest.rows.push(row);
    if (variant === 'payload') row.evidencePayload = [];
    if (variant === 'input-hash')
      row.evidencePayload[0].predicate.input_hash = `sha256:${'0'.repeat(64)}`;
    if (variant === 'subject') row.evidencePayload[0].subject[0].digest.sha256 = '0'.repeat(64);
    if (variant === 'already-embedded') f.manifest.publication_sboms = [];
    if (['metadata', 'predicate-source', 'input-hash', 'subject'].includes(variant))
      row.bundle.storage_key = hash(stableStringify(row.evidencePayload));
    assert.throws(() =>
      embedSboms(f.manifest, f.report, verifySbomFiles(f.report, f.directory), sha),
    );
  });
}
test('duplicate attachment cannot hide a missing publication SBOM', (t) => {
  const f = setup(t);
  const content = JSON.stringify(buildBom({ name: 'other', version: '2.0.0' }));
  writeFileSync(join(f.directory, '002-other.cdx.json'), content);
  f.report.publications.push({
    channel: 'npm',
    name: 'other',
    version: '2.0.0',
    sbom_digest: hash(content),
    sbom_format: 'CycloneDX',
  });
  const rows = buildRows(publicationOutcomes(f.report), {
    nowIso: '2026-12-01T00:00:00Z',
    nowMs: 1796083200000,
    commitSha: sha,
    sourceSha: sha,
    policyHash: `sha256:${'f'.repeat(64)}`,
    runnerVersion: '0.1.0',
    rand16: () => new Uint8Array(16),
  });
  writeEmit(rows, 'refs/heads/main', f.out);
  rows.forEach((_, i) => writeFileSync(join(f.out, `bundle-${i}.sigstore.json`), '{}'));
  const files = verifySbomFiles(f.report, f.directory),
    manifest = assemble(f.out);
  assert.throws(() => embedSboms(manifest, f.report, [files[0], files[0]], sha));
});
test('artifact origin requires exact immutable ID, workflow run, head and nonexpired metadata', () => {
  const good = {
    id: 123,
    workflow_run: { id: 456, head_sha: sha },
    name: 'publication-sboms-456-1',
    expired: false,
  };
  const options = { artifactId: '123', runId: '456', headSha: sha };
  validateArtifactOrigin(good, options);
  for (const change of [
    { id: 999 },
    { workflow_run: { id: 999, head_sha: sha } },
    { workflow_run: { id: 456, head_sha: 'b'.repeat(40) } },
    { expired: true },
    { name: 'unrelated' },
  ])
    assert.throws(() => validateArtifactOrigin({ ...good, ...change }, options));
  assert.throws(() => validateArtifactOrigin(good, { ...options, artifactId: '123,999' }));
});
test('repeated dependency identities preserve every observed transitive edge', () => {
  const tree = {
    name: 'root',
    version: '1.0.0',
    dependencies: {
      a: {
        name: 'a',
        version: '1.0.0',
        dependencies: {
          shared: {
            name: 'shared',
            version: '1.0.0',
            dependencies: { x: { name: 'x', version: '1.0.0' } },
            resolved: 'https://registry.example.test/shared-one.tgz',
          },
        },
      },
      b: {
        name: 'b',
        version: '1.0.0',
        dependencies: {
          shared: {
            name: 'shared',
            version: '1.0.0',
            dependencies: { y: { name: 'y', version: '1.0.0' } },
            resolved: 'https://registry.example.test/shared-two.tgz',
          },
        },
      },
    },
  };
  const bom = validatePublicationBom(buildBom(tree));
  assert.deepEqual(bom.dependencies.find((x) => x.ref === 'pkg:npm/shared@1.0.0').dependsOn, [
    'pkg:npm/x@1.0.0',
    'pkg:npm/y@1.0.0',
  ]);
  assert.deepEqual(
    bom.components.find((c) => c.name === 'shared').externalReferences.map((r) => r.url),
    [
      'https://registry.example.test/shared-one.tgz',
      'https://registry.example.test/shared-two.tgz',
    ],
  );
  const reversed = {
    ...tree,
    dependencies: Object.fromEntries(Object.entries(tree.dependencies).reverse()),
  };
  assert.deepEqual(buildBom(reversed), bom);
});
