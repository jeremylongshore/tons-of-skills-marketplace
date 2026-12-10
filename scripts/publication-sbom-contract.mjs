/** Dependency-free contract for the CycloneDX 1.6 subset emitted by this repository. */
const fail = () => {
  throw new Error('INVALID_PUBLICATION_SBOM');
};
const object = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const keys = (v, allowed) => object(v) && Object.keys(v).every((k) => allowed.includes(k));
const text = (v) =>
  typeof v === 'string' && v.length > 0 && v.length <= 2048 && !/[\u0000-\u001f\u007f]/.test(v); // eslint-disable-line no-control-regex
export function npmPurl(name, version) {
  if (
    !text(name) ||
    !/^(?:@[a-z0-9._~-]+\/)?[a-z0-9._~-]+$/.test(name) ||
    !text(version) ||
    !/^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/.test(version)
  )
    fail();
  return `pkg:npm/${name.split('/').map(encodeURIComponent).join('/')}@${encodeURIComponent(version)}`;
}
function component(c, type) {
  if (
    !keys(c, ['type', 'bom-ref', 'name', 'version', 'purl', 'externalReferences']) ||
    c.type !== type ||
    c.purl !== npmPurl(c.name, c.version) ||
    c['bom-ref'] !== c.purl
  )
    fail();
  if (c.externalReferences !== undefined) {
    if (!Array.isArray(c.externalReferences)) fail();
    for (const ref of c.externalReferences) {
      if (!keys(ref, ['type', 'url']) || ref.type !== 'distribution' || !text(ref.url)) fail();
      let url;
      try {
        url = new URL(ref.url);
      } catch {
        fail();
      }
      // Never turn resolved credential-bearing URLs into a public attachment.
      if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash)
        fail();
    }
  }
}
export function validatePublicationBom(bom) {
  if (
    !keys(bom, [
      'bomFormat',
      'specVersion',
      'serialNumber',
      'version',
      'metadata',
      'components',
      'dependencies',
    ]) ||
    bom.bomFormat !== 'CycloneDX' ||
    bom.specVersion !== '1.6' ||
    bom.version !== 1 ||
    !keys(bom.metadata, ['component']) ||
    !Array.isArray(bom.components) ||
    !Array.isArray(bom.dependencies)
  )
    fail();
  if (
    bom.serialNumber !== undefined &&
    (typeof bom.serialNumber !== 'string' ||
      !/^urn:uuid:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(
        bom.serialNumber,
      ))
  )
    fail();
  component(bom.metadata.component, 'application');
  const refs = new Set([bom.metadata.component['bom-ref']]);
  for (const c of bom.components) {
    component(c, 'library');
    if (refs.has(c['bom-ref'])) fail();
    refs.add(c['bom-ref']);
  }
  const edges = new Set();
  for (const d of bom.dependencies) {
    if (!keys(d, ['ref', 'dependsOn']) || !refs.has(d.ref) || edges.has(d.ref)) fail();
    edges.add(d.ref);
    if (
      d.dependsOn !== undefined &&
      (!Array.isArray(d.dependsOn) ||
        new Set(d.dependsOn).size !== d.dependsOn.length ||
        d.dependsOn.some((ref) => !refs.has(ref)))
    )
      fail();
  }
  if (edges.size !== refs.size) fail();
  return bom;
}
