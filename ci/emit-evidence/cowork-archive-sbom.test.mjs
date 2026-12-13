/* global structuredClone */
import assert from 'node:assert/strict';
import { Buffer } from 'node:buffer';
import { createHash } from 'node:crypto';
import {
  mkdtempSync,
  mkdirSync,
  writeFileSync,
  readFileSync,
  readdirSync,
  rmSync,
  symlinkSync,
  utimesSync,
  chmodSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import {
  buildArchiveBom,
  inventoryFile,
  validateArchiveBom,
} from '../../scripts/cowork-archive-sbom.mjs';
import { buildCoworkDownloads, zipMultipleDirs } from '../../scripts/build-cowork-zips.mjs';
import { validateCoworkSboms } from '../../scripts/validate-cowork-sboms.mjs';

const hash = (b) => createHash('sha256').update(b).digest('hex');
function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), 'cowork-bom-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const write = (name, content) => {
    const file = join(root, name);
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, content);
    return file;
  };
  const plugins = [
    { name: 'alpha', source: './plugins/testing/alpha' },
    { name: 'beta', source: './plugins/testing/beta' },
    { name: 'gamma', source: './plugins/security/gamma' },
    { name: 'held', source: './plugins/testing/held', publication: 'quarantined' },
    { name: 'server', source: './plugins/mcp/server' },
  ];
  write(
    '.claude-plugin/marketplace.extended.json',
    JSON.stringify({ metadata: { version: '1.2.3' }, plugins }),
  );
  for (const p of plugins) {
    write(`${p.source}/README.md`, `${p.name} fixture\n`);
    write(`${p.source}/skills/example/SKILL.md`, 'Synthetic fixture skill\n');
  }
  chmodSync(join(root, 'plugins/testing/alpha/README.md'), 0o755);
  write('plugins/testing/alpha/.env', 'PRIVATE_CANARY');
  write('plugins/testing/alpha/node_modules/example.js', 'PRIVATE_CANARY');
  write('plugins/testing/alpha/.claude-plugin/plugin.json', '{}');
  write('plugins/testing/alpha/client.key', 'PRIVATE_CANARY');
  write('outside.md', 'PRIVATE_CANARY');
  symlinkSync(join(root, 'outside.md'), join(root, 'plugins/testing/alpha/linked.md'));
  return { root, write, downloads: join(root, 'marketplace/public/downloads') };
}
function bill() {
  return buildArchiveBom({
    name: 'plugins/alpha.zip',
    version: '1.2.3',
    checksum: 'a'.repeat(64),
    files: [inventoryFile('alpha/README.md', Buffer.from('fixture'))],
  });
}
test('content bill is deterministic and rejects duplicate or unsafe inventory paths', () => {
  const input = {
    name: 'bundles/testing.zip',
    version: '1.2.3',
    checksum: 'a'.repeat(64),
    files: [
      inventoryFile('beta/a.md', Buffer.from('b')),
      inventoryFile('alpha/a.md', Buffer.from('a')),
    ],
  };
  assert.deepEqual(
    buildArchiveBom(input),
    buildArchiveBom({ ...input, files: [...input.files].reverse() }),
  );
  assert.equal(validateArchiveBom(bill()).specVersion, '1.6');
  for (const path of [
    '../escape',
    '/outside',
    'alpha/../escape',
    'C:/file',
    'alpha\\file',
    'alpha/NUL',
  ])
    assert.throws(() => inventoryFile(path, Buffer.from('fixture')));
  assert.throws(() => buildArchiveBom({ ...input, files: [input.files[0], input.files[0]] }));
  assert.throws(() => buildArchiveBom({ ...input, files: [] }));
});
for (const mutation of [
  (b) => {
    b.components[0].hashes[0].content = 'invalid';
  },
  (b) => {
    b.components[0].name = '../outside';
  },
  (b) => {
    b.components[0].properties[0].value = '9007199254740992';
  },
  (b) => {
    b.components.push(structuredClone(b.components[0]));
  },
  (b) => {
    b.dependencies[0].dependsOn = [];
  },
  (b) => {
    b.dependencies[1].dependsOn = ['unknown'];
  },
  (b) => {
    b.metadata.component.type = 'library';
  },
  (b) => {
    b.specVersion = '1.5';
  },
  (b) => {
    b.metadata.timestamp = 'unsupported';
  },
])
  test(`archive contract rejects mutation ${mutation.toString()}`, () => {
    const b = bill();
    mutation(b);
    assert.throws(() => validateArchiveBom(b));
  });
test('real builder covers each plugin, category and aggregate ZIP; independent ZIP reader verifies every file byte', async (t) => {
  const f = fixture(t);
  const manifest = await buildCoworkDownloads({ root: f.root });
  assert.equal(manifest.totalPlugins, 3);
  assert.deepEqual(validateCoworkSboms({ root: f.root }), { archives: 6, plugins: 3, bundles: 2 });
  assert.equal(
    readdirSync(join(f.downloads, 'plugins')).some((p) => /held|server/.test(p)),
    false,
  );
  const proof = spawnSync(
    'python3',
    [
      '-c',
      `
import pathlib,json,zipfile,hashlib,sys
root=pathlib.Path(sys.argv[1]); m=json.loads((root/'manifest.json').read_text())
count=0
for unit in m['plugins']+m['bundles']+[m['megaZip']]:
 p=root/unit['path'].removeprefix('/downloads/')
 bom=json.loads(pathlib.Path(str(p)+'.cdx.json').read_text())
 assert bom['metadata']['component']['hashes'][0]['content']==hashlib.sha256(p.read_bytes()).hexdigest()
 with zipfile.ZipFile(p) as z:
  names=z.namelist(); assert len(names)==len(set(names))
  assert sorted(names)==sorted(c['name'] for c in bom['components'])
  for c in bom['components']:
   data=z.read(c['name']); assert hashlib.sha256(data).hexdigest()==c['hashes'][0]['content']
   info=z.getinfo(c['name']); assert info.date_time==(1980,1,1,0,0,0)
   if c['name']=='alpha/README.md': assert (info.external_attr >> 16) & 0o111 == 0o111
   assert len(data)==int(c['properties'][0]['value'])
   assert b'PRIVATE_CANARY' not in data
   count+=1
print(json.dumps({'archives':len(m['plugins'])+len(m['bundles'])+1,'files':count}))
`,
      f.downloads,
    ],
    { encoding: 'utf8' },
  );
  assert.equal(proof.status, 0, proof.stderr);
  assert.deepEqual(JSON.parse(proof.stdout), { archives: 6, files: 18 });
  const before = readFileSync(join(f.downloads, 'claude-code-plugins-all.zip'));
  const billBefore = readFileSync(join(f.downloads, 'claude-code-plugins-all.zip.cdx.json'));
  utimesSync(join(f.root, 'plugins/testing/alpha/README.md'), new Date(), new Date());
  // Rebuild overwrites only this fixture's generated output and removes stale bills.
  f.write('marketplace/public/downloads/plugins/orphan.zip.cdx.json', '{}');
  await buildCoworkDownloads({ root: f.root });
  assert.deepEqual(readFileSync(join(f.downloads, 'claude-code-plugins-all.zip')), before);
  assert.deepEqual(
    readFileSync(join(f.downloads, 'claude-code-plugins-all.zip.cdx.json')),
    billBefore,
  );
  assert.equal(validateCoworkSboms({ root: f.root }).archives, 6);
});
for (const variant of [
  'changed-zip',
  'changed-bill',
  'missing-bill',
  'orphan-bill',
  'wrong-archive',
  'wrong-version',
  'missing-bundle',
  'wrong-members',
  'bill-link',
  'duplicate-unit',
]) {
  test(`generated binding rejects ${variant}`, async (t) => {
    const f = fixture(t);
    await buildCoworkDownloads({ root: f.root });
    const manifestPath = join(f.downloads, 'manifest.json');
    const m = JSON.parse(readFileSync(manifestPath));
    const p = join(f.downloads, 'plugins/alpha.zip.cdx.json');
    if (variant === 'changed-zip') writeFileSync(join(f.downloads, 'plugins/alpha.zip'), 'changed');
    if (variant === 'changed-bill') writeFileSync(p, `${readFileSync(p)} `);
    if (variant === 'missing-bill') rmSync(p);
    if (variant === 'orphan-bill')
      writeFileSync(join(f.downloads, 'plugins/orphan.zip.cdx.json'), '{}');
    if (variant === 'bill-link') {
      rmSync(p);
      symlinkSync(join(f.root, 'outside.md'), p);
    }
    if (variant === 'wrong-version') m.version = '9.9.9';
    if (variant === 'missing-bundle') m.bundles.pop();
    if (variant === 'duplicate-unit') m.plugins.push(m.plugins[0]);
    if (variant === 'wrong-archive') {
      const b = JSON.parse(readFileSync(p));
      b.metadata.component.hashes[0].content = 'b'.repeat(64);
      const bytes = JSON.stringify(b);
      writeFileSync(p, bytes);
      m.plugins[0].sbom.checksum = hash(bytes);
      m.plugins[0].sbom.size = Buffer.byteLength(bytes);
    }
    if (variant === 'wrong-members') m.plugins[0].category = 'security';
    writeFileSync(manifestPath, JSON.stringify(m));
    assert.throws(() => validateCoworkSboms({ root: f.root }));
  });
}
test('builder refuses duplicate paths, a linked source root and a source outside the read root', async (t) => {
  const f = fixture(t),
    sourceDir = join(f.root, 'plugins/testing/alpha');
  const options = { readRoot: f.root, name: 'bundles/testing.zip', version: '1.2.3' };
  const entry = { sourceDir, archiveName: 'alpha' };
  await assert.rejects(zipMultipleDirs([entry, entry], join(f.root, 'dup.zip'), options));
  symlinkSync(sourceDir, join(f.root, 'linked'));
  await assert.rejects(
    zipMultipleDirs(
      [{ ...entry, sourceDir: join(f.root, 'linked') }],
      join(f.root, 'link.zip'),
      options,
    ),
  );
  mkdirSync(join(f.root, 'contained'));
  await assert.rejects(
    zipMultipleDirs([entry], join(f.root, 'outside.zip'), {
      ...options,
      readRoot: join(f.root, 'contained'),
    }),
  );
});
