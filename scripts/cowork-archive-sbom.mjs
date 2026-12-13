/** Deterministic CycloneDX 1.6 content inventories for static Cowork archives. */
import { createHash } from 'node:crypto';
import { splitSafeRelative } from './safe-fs.mjs';

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const hex = (v) => typeof v === 'string' && /^[0-9a-f]{64}$/.test(v);
const fail = () => {
  throw new Error('INVALID_COWORK_ARCHIVE_SBOM');
};
const object = (v, keys) =>
  v !== null &&
  typeof v === 'object' &&
  !Array.isArray(v) &&
  Object.keys(v).length === keys.length &&
  keys.every((k) => Object.hasOwn(v, k));
const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
function archivePath(value) {
  if (typeof value !== 'string' || value.length > 4096 || value.includes('\\')) fail();
  splitSafeRelative(value);
  return value;
}

export function inventoryFile(path, bytes) {
  archivePath(path);
  return { path, size: bytes.length, sha256: hash(bytes) };
}

export function buildArchiveBom({ name, version, checksum, files }) {
  archivePath(name);
  if (
    !name.endsWith('.zip') ||
    !hex(checksum) ||
    typeof version !== 'string' ||
    !/^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/.test(version) ||
    !Array.isArray(files) ||
    files.length === 0 ||
    files.length > 100000
  )
    fail();
  const paths = new Set();
  for (const file of files) {
    if (
      !object(file, ['path', 'size', 'sha256']) ||
      !hex(file.sha256) ||
      !Number.isSafeInteger(file.size) ||
      file.size < 0
    )
      fail();
    archivePath(file.path);
    if (paths.has(file.path.toLowerCase())) fail();
    paths.add(file.path.toLowerCase());
  }
  const rootRef = `archive:${name}`;
  const components = [...files]
    .sort((a, b) => compare(a.path, b.path))
    .map((file) => ({
      type: 'file',
      'bom-ref': `file:${file.path}`,
      name: file.path,
      hashes: [{ alg: 'SHA-256', content: file.sha256 }],
      properties: [{ name: 'ccpi:archive:file-size', value: String(file.size) }],
    }));
  return {
    bomFormat: 'CycloneDX',
    specVersion: '1.6',
    version: 1,
    metadata: {
      component: {
        type: 'application',
        'bom-ref': rootRef,
        name,
        version,
        hashes: [{ alg: 'SHA-256', content: checksum }],
      },
    },
    components,
    dependencies: [
      { ref: rootRef, dependsOn: components.map((c) => c['bom-ref']) },
      ...components.map((c) => ({ ref: c['bom-ref'], dependsOn: [] })),
    ],
  };
}

/** Exact supported subset, not a general schema or archive decompressor. */
export function validateArchiveBom(bom, { name, version, checksum } = {}) {
  if (
    !object(bom, [
      'bomFormat',
      'specVersion',
      'version',
      'metadata',
      'components',
      'dependencies',
    ]) ||
    !object(bom.metadata, ['component']) ||
    !Array.isArray(bom.components)
  )
    fail();
  const root = bom.metadata.component;
  if (
    !object(root, ['type', 'bom-ref', 'name', 'version', 'hashes']) ||
    !Array.isArray(root.hashes) ||
    root.hashes.length !== 1 ||
    !object(root.hashes[0], ['alg', 'content']) ||
    root.hashes[0].alg !== 'SHA-256'
  )
    fail();
  const files = bom.components.map((c) => {
    if (
      !object(c, ['type', 'bom-ref', 'name', 'hashes', 'properties']) ||
      c.type !== 'file' ||
      c['bom-ref'] !== `file:${c.name}` ||
      !Array.isArray(c.hashes) ||
      c.hashes.length !== 1 ||
      !object(c.hashes[0], ['alg', 'content']) ||
      c.hashes[0].alg !== 'SHA-256' ||
      !Array.isArray(c.properties) ||
      c.properties.length !== 1 ||
      !object(c.properties[0], ['name', 'value']) ||
      c.properties[0].name !== 'ccpi:archive:file-size' ||
      typeof c.properties[0].value !== 'string' ||
      !/^(0|[1-9][0-9]*)$/.test(c.properties[0].value)
    )
      fail();
    return { path: c.name, size: Number(c.properties[0].value), sha256: c.hashes[0].content };
  });
  const canonical = buildArchiveBom({
    name: root.name,
    version: root.version,
    checksum: root.hashes[0].content,
    files,
  });
  // Compare values independently of JSON object key order; array order is canonical.
  function stable(v) {
    if (Array.isArray(v)) return v.map(stable);
    if (v !== null && typeof v === 'object')
      return Object.fromEntries(
        Object.keys(v)
          .sort()
          .map((k) => [k, stable(v[k])]),
      );
    return v;
  }
  if (
    JSON.stringify(stable(bom)) !== JSON.stringify(stable(canonical)) ||
    (name !== undefined && name !== root.name) ||
    (version !== undefined && version !== root.version) ||
    (checksum !== undefined && checksum !== root.hashes[0].content)
  )
    fail();
  return bom;
}
