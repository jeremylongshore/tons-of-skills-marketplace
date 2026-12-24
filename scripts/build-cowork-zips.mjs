#!/usr/bin/env node
/**
 * build-cowork-zips.mjs
 *
 * Generates downloadable zip files for Claude Cowork users who cannot use CLI.
 * Reads marketplace.extended.json, zips each plugin individually, creates
 * category bundles, a mega-zip, and a manifest.json with metadata.
 *
 * Output: marketplace/public/downloads/
 *   plugins/                      - Individual plugin zips
 *   bundles/                      - Category bundle zips
 *   claude-code-plugins-all.zip   - Mega-zip (every non-MCP plugin)
 *   manifest.json                 - Sizes, counts, checksums
 *
 * Idempotency contract: this script wipes `plugins/` and `bundles/` before
 * each run so the on-disk state after every invocation is exactly what the
 * catalog declares — no more, no less. The drift gate
 * `scripts/validate-cowork-manifest.mjs` enforces the same invariant in CI.
 * See CLAUDE.md § "Auto-cowork contract".
 *
 * Skip rule: plugins with `category: mcp` (or path `./plugins/mcp/*`) are
 * not zipped — MCP servers cannot be installed by Cowork users (they need
 * a host process, not a static drop-in).
 */

import {
  copyFileSync,
  createWriteStream,
  existsSync,
  lstatSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  renameSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import * as nodePath from 'node:path';
import { dirname, join, resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { safeReadFile, safeWriteFileAtomic, splitSafeRelative } from './safe-fs.mjs';
import { buildArchiveBom, inventoryFile } from './cowork-archive-sbom.mjs';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');

// Resolve archiver — available in both root and marketplace node_modules
const require = createRequire(join(ROOT, 'marketplace', 'package.json'));
// archiver 8 is an ES module that exports archive classes and does not export its
// package.json, so the version (part of the zip cache key) is read from beside its entry point.
const { ZipArchive } = require('archiver');
const ARCHIVER_VERSION = JSON.parse(
  readFileSync(join(dirname(require.resolve('archiver')), 'package.json'), 'utf8'),
).version;
const ZLIB_LEVEL = 6;
// Fixed entry date: with sorted entries this makes every zip a pure function of
// its entries, which is what lets the cache below reuse one byte for byte.
const ENTRY_DATE = new Date('1980-01-01T00:00:00Z');

// Compressed-archive cache (2026-12-11). Compressing every plugin three times
// (alone, in its category bundle, in the mega-zip) took ~95 s on the VPS deploy
// host on every deploy, changed or not. An archive's bytes depend only on its
// ordered entries (path, mode, content), the fixed date, the zlib level and the
// archiver version, so the key below hashes exactly those and a hit copies the
// previous zip instead of recompressing. Inventories, SBOMs and checksums are
// still computed from the real files on every run. Entries unused by a run are
// pruned at the end. Only buildCoworkDownloads opts in (<root>/.cache/cowork-zips);
// a direct zipMultipleDirs call without `cacheDir` never caches.
// Disable with COWORK_ZIP_CACHE=0.
const ZIP_CACHE_FORMAT = 1;
const zipCacheEnabled = () => process.env.COWORK_ZIP_CACHE !== '0';
const zipCacheUsed = new Set();
export const zipCacheStats = { hits: 0, misses: 0 };
// Every plugin file lands in three archives. buildCoworkDownloads passes one
// `readCache` Map for the whole run so each file is read and verified once and the
// same buffer is reused: the safe reader's per-ancestor lstat checks were most of
// the remaining time, and one buffer per path also guarantees the three archives
// carry identical bytes. A direct zipMultipleDirs call without it reads fresh.

export function archiveCacheKey(entries) {
  const h = createHash('sha256');
  h.update(
    `cowork-zip-cache:${ZIP_CACHE_FORMAT}:archiver@${ARCHIVER_VERSION}:zlib${ZLIB_LEVEL}:${ENTRY_DATE.toISOString()}\n`,
  );
  for (const e of entries) {
    const sha = e.sha256 ?? createHash('sha256').update(e.content).digest('hex');
    h.update(`${e.name}\0${e.mode.toString(8)}\0${sha}\n`);
  }
  return h.digest('hex');
}

function pruneZipCache(cacheDir) {
  if (!zipCacheEnabled() || !existsSync(cacheDir)) return 0;
  let pruned = 0;
  for (const f of readdirSync(cacheDir)) {
    if (!zipCacheUsed.has(f)) {
      rmSync(join(cacheDir, f), { force: true });
      pruned++;
    }
  }
  return pruned;
}
const { publishedPlugins } = require(join(ROOT, 'scripts', 'publication-policy.cjs'));
const PLUGINS_DIR = join(ROOT, 'plugins');

// Categories to skip (MCP plugins need node_modules, not suitable for zip)
const SKIP_CATEGORIES = new Set(['mcp']);
// Directories to skip inside plugin folders
const SKIP_DIRS = new Set(['node_modules', '.git', 'dist', '__pycache__', '.pytest_cache']);
const SKIP_FILES = new Set(['.DS_Store', 'Thumbs.db', '.env', '.env.local']);
// Patterns for sensitive files that should never be included in downloads
const SKIP_PATTERNS = [/^id_rsa/, /credentials/i, /secrets?\./i, /token\./i, /\.key$/, /\.pem$/];

// Human-friendly category names. Unknown slugs auto-title via labelFor().
const CATEGORY_LABELS = {
  'ai-ml': 'AI & Machine Learning',
  'ai-agency': 'AI Agents & Agency',
  'api-development': 'API Development',
  'business-tools': 'Business Tools',
  community: 'Community',
  crypto: 'Crypto & Web3',
  database: 'Database',
  design: 'Design',
  devops: 'DevOps & Infrastructure',
  examples: 'Examples & Templates',
  mcp: 'MCP Servers',
  packages: 'Packages',
  performance: 'Performance',
  productivity: 'Productivity',
  'saas-packs': 'SaaS Skill Packs',
  security: 'Security',
  'skill-enhancers': 'Skill Enhancers',
  testing: 'Testing',
};

// Fallback: auto-title from slug when CATEGORY_LABELS has no entry.
// "data-engineering" → "Data Engineering"
function labelFor(slug) {
  if (CATEGORY_LABELS[slug]) return CATEGORY_LABELS[slug];
  return slug
    .split(/[-_]/)
    .map((w) => (w ? w[0].toUpperCase() + w.slice(1) : ''))
    .join(' ');
}

function sha256File(filePath) {
  const data = readFileSync(filePath);
  return createHash('sha256').update(data).digest('hex');
}

function fileSize(filePath) {
  return statSync(filePath).size;
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function countSkills(pluginDir) {
  const skillsDir = join(pluginDir, 'skills');
  if (!existsSync(skillsDir)) return 0;
  let count = 0;
  try {
    for (const entry of readdirSync(skillsDir, { withFileTypes: true })) {
      if (entry.isDirectory()) {
        const skillMd = join(skillsDir, entry.name, 'SKILL.md');
        if (existsSync(skillMd)) count++;
      }
    }
  } catch (err) {
    console.warn(`  Warning: Could not count skills in ${skillsDir}: ${err.message}`);
  }
  return count;
}

function countCommands(pluginDir) {
  const cmdDir = join(pluginDir, 'commands');
  if (!existsSync(cmdDir)) return 0;
  try {
    return readdirSync(cmdDir).filter((f) => f.endsWith('.md')).length;
  } catch (err) {
    console.warn(`  Warning: Could not count commands in ${cmdDir}: ${err.message}`);
    return 0;
  }
}

function countAgents(pluginDir) {
  const agentDir = join(pluginDir, 'agents');
  if (!existsSync(agentDir)) return 0;
  try {
    return readdirSync(agentDir).filter((f) => f.endsWith('.md')).length;
  } catch (err) {
    console.warn(`  Warning: Could not count agents in ${agentDir}: ${err.message}`);
    return 0;
  }
}

function shouldInclude(entryName) {
  if (SKIP_DIRS.has(entryName) || SKIP_FILES.has(entryName) || entryName.startsWith('.'))
    return false;
  if (SKIP_PATTERNS.some((p) => p.test(entryName))) return false;
  return true;
}

/**
 * Validate that a resolved path is within the allowed plugins directory.
 * Prevents path traversal attacks from malicious catalog entries.
 */
export function isWithinPluginsDir(
  resolvedPath,
  { pluginsDir = PLUGINS_DIR, pathApi = nodePath } = {},
) {
  const rel = pathApi.relative(pathApi.resolve(pluginsDir), pathApi.resolve(resolvedPath));
  return (
    rel === '' || (rel !== '..' && !rel.startsWith(`..${pathApi.sep}`) && !pathApi.isAbsolute(rel))
  );
}

/**
 * Recursively add files from a directory to an archive, skipping symlinks.
 */
function addDirToArchive(dirPath, archivePrefix, archiveName, context) {
  for (const entry of readdirSync(dirPath, { withFileTypes: true }).sort((a, b) =>
    a.name < b.name ? -1 : a.name > b.name ? 1 : 0,
  )) {
    if (!shouldInclude(entry.name)) continue;
    const fullPath = join(dirPath, entry.name);
    const archivePath = `${archiveName}/${archivePrefix ? `${archivePrefix}/` : ''}${entry.name}`;
    splitSafeRelative(archivePath);
    const stats = lstatSync(fullPath);
    if (stats.isSymbolicLink()) continue;
    if (stats.isDirectory()) {
      addDirToArchive(
        fullPath,
        archivePrefix ? `${archivePrefix}/${entry.name}` : entry.name,
        archiveName,
        context,
      );
    } else if (stats.isFile()) {
      // Hash exactly the same buffer that is appended, rather than reopening a
      // path later through archiver's lazy file queue. Ancestor links fail closed.
      const readKey = `${context.readRoot}\0${fullPath}`;
      let content = context.readCache?.get(readKey);
      if (!content) {
        ({ content } = safeReadFile(
          context.readRoot,
          nodePath.relative(context.readRoot, fullPath),
          { maxBytes: 64 * 1024 * 1024 },
        ));
        context.readCache?.set(readKey, content);
      }
      context.bytes += content.length;
      if (context.files.length >= 100000 || context.bytes > 1024 * 1024 * 1024)
        throw new Error('Cowork archive exceeds supported inventory limits');
      const item = inventoryFile(archivePath, content);
      context.files.push(item);
      context.entries.push({
        name: archivePath,
        content,
        sha256: item.sha256,
        mode: stats.mode & 0o111 ? 0o100755 : 0o100644,
      });
    } else {
      throw new Error('Cowork archive contains an unsupported filesystem entry');
    }
  }
}

async function writeArchive(entries, outputPath) {
  const output = createWriteStream(outputPath);
  const archive = new ZipArchive({ zlib: { level: ZLIB_LEVEL } });
  const done = new Promise((res, rej) => {
    output.on('close', res);
    output.on('error', rej);
    archive.on('error', rej);
    archive.on('warning', rej);
  });
  archive.pipe(output);
  try {
    for (const e of entries)
      archive.append(e.content, { name: e.name, date: ENTRY_DATE, mode: e.mode });
    await archive.finalize();
    await done;
  } catch (err) {
    archive.abort();
    output.destroy();
    await done.catch(() => {});
    throw err;
  }
}

async function zipDirectory(sourceDir, outputPath, archiveName, options) {
  return zipMultipleDirs([{ sourceDir, archiveName }], outputPath, options);
}

/** Build a ZIP and an adjacent bill from the exact buffers written into it. */
export async function zipMultipleDirs(
  entries,
  outputPath,
  { readRoot = ROOT, name, version, cacheDir = null, readCache = null },
) {
  mkdirSync(dirname(outputPath), { recursive: true });
  const context = { readRoot, readCache, files: [], entries: [], bytes: 0 };
  for (const { sourceDir, archiveName } of [...entries].sort((a, b) =>
    a.archiveName < b.archiveName ? -1 : a.archiveName > b.archiveName ? 1 : 0,
  )) {
    splitSafeRelative(archiveName);
    if (
      archiveName.includes('/') ||
      archiveName.includes('\\') ||
      !lstatSync(sourceDir).isDirectory()
    )
      throw new Error('Invalid Cowork archive root');
    addDirToArchive(sourceDir, '', archiveName, context);
  }
  const checksumPaths = new Set(context.files.map((f) => f.path.toLowerCase()));
  if (checksumPaths.size !== context.files.length) throw new Error('Duplicate Cowork archive path');

  const cacheKey = cacheDir && zipCacheEnabled() ? `${archiveCacheKey(context.entries)}.zip` : null;
  const cached = cacheKey ? join(cacheDir, cacheKey) : null;
  if (cached && existsSync(cached)) {
    copyFileSync(cached, outputPath);
    zipCacheUsed.add(cacheKey);
    zipCacheStats.hits++;
  } else {
    await writeArchive(context.entries, outputPath);
    if (cached) {
      mkdirSync(cacheDir, { recursive: true });
      const tmp = `${cached}.${process.pid}.tmp`;
      copyFileSync(outputPath, tmp);
      renameSync(tmp, cached);
      zipCacheUsed.add(cacheKey);
    }
    zipCacheStats.misses++;
  }
  const checksum = sha256File(outputPath);
  const bom = buildArchiveBom({ name, version, checksum, files: context.files });
  const content = `${JSON.stringify(bom)}\n`;
  const sbomName = `${nodePath.basename(outputPath)}.cdx.json`;
  safeWriteFileAtomic(dirname(outputPath), sbomName, content);
  return {
    format: 'CycloneDX',
    specVersion: '1.6',
    path: `/downloads/${name}.cdx.json`,
    checksum: createHash('sha256').update(content).digest('hex'),
    size: Buffer.byteLength(content),
    files: context.files.length,
  };
}

export async function buildCoworkDownloads({ root = ROOT } = {}) {
  const EXTENDED_JSON = join(root, '.claude-plugin', 'marketplace.extended.json');
  const OUTPUT_DIR = join(root, 'marketplace', 'public', 'downloads');
  const cacheDir = join(root, '.cache', 'cowork-zips');
  const readCache = new Map();
  console.log('=== Building Cowork Download Zips ===\n');

  // Read catalog
  const catalog = JSON.parse(readFileSync(EXTENDED_JSON, 'utf-8'));
  const plugins = publishedPlugins(catalog.plugins || [], 'extended catalog');

  console.log(`Found ${plugins.length} plugins in catalog\n`);

  // Wipe + recreate output subdirs so the script is idempotent.
  // Without this, zips from removed/renamed catalog entries linger on disk
  // and drift away from the manifest (which is regenerated from the catalog).
  rmSync(join(OUTPUT_DIR, 'plugins'), { recursive: true, force: true });
  rmSync(join(OUTPUT_DIR, 'bundles'), { recursive: true, force: true });
  mkdirSync(join(OUTPUT_DIR, 'plugins'), { recursive: true });
  mkdirSync(join(OUTPUT_DIR, 'bundles'), { recursive: true });

  const manifest = {
    generated: new Date().toISOString(),
    version: catalog.metadata?.version || '1.0.0',
    plugins: [],
    bundles: [],
    megaZip: null,
  };

  // Group plugins by category
  const byCategory = new Map();
  const allEntries = []; // For mega-zip

  let skippedCount = 0;
  let builtCount = 0;
  const failedBuilds = [];

  // Phase 1: Individual plugin zips
  console.log('Phase 1: Building individual plugin zips...');

  for (const plugin of plugins) {
    const { name, source, category } = plugin;
    if (!source) continue;
    if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(name)) throw new Error('Invalid Cowork plugin name');

    // Resolve plugin directory with path traversal protection
    const pluginDir = resolve(root, source);
    if (!isWithinPluginsDir(pluginDir, { pluginsDir: join(root, 'plugins') })) {
      console.warn(`  SKIP: ${name} - path outside plugins directory: ${source}`);
      skippedCount++;
      continue;
    }
    if (!existsSync(pluginDir)) {
      console.warn(`  SKIP: ${name} - directory not found: ${source}`);
      skippedCount++;
      continue;
    }

    // Detect category from directory structure if not in JSON
    const dirParts = source.replace(/^\.?\/?plugins\//, '').split('/');
    const dirCategory = dirParts.length > 1 ? dirParts[0] : category || 'uncategorized';

    if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(dirCategory)) throw new Error('Invalid Cowork category');

    // Skip MCP plugins
    if (SKIP_CATEGORIES.has(dirCategory)) {
      console.log(`  SKIP (MCP): ${name}`);
      skippedCount++;
      continue;
    }

    const zipName = `${name}.zip`;
    const zipPath = join(OUTPUT_DIR, 'plugins', zipName);

    try {
      const sbom = await zipDirectory(pluginDir, zipPath, name, {
        readRoot: root,
        cacheDir,
        readCache,
        name: `plugins/${zipName}`,
        version: manifest.version,
      });
      const size = fileSize(zipPath);
      const checksum = sha256File(zipPath);
      const skills = countSkills(pluginDir);
      const commands = countCommands(pluginDir);
      const agents = countAgents(pluginDir);

      manifest.plugins.push({
        name,
        category: dirCategory,
        fileName: zipName,
        path: `/downloads/plugins/${zipName}`,
        size,
        sizeFormatted: formatBytes(size),
        checksum,
        sbom,
        skills,
        commands,
        agents,
      });

      // Track for category bundles
      if (!byCategory.has(dirCategory)) {
        byCategory.set(dirCategory, []);
      }
      byCategory.get(dirCategory).push({ sourceDir: pluginDir, archiveName: name });
      allEntries.push({ sourceDir: pluginDir, archiveName: name });

      builtCount++;
      if (builtCount % 50 === 0) {
        console.log(`  Progress: ${builtCount}/${plugins.length} plugins built...`);
      }
    } catch (err) {
      console.error(`  ERROR: ${name} - ${err.message}`);
      failedBuilds.push({ name, error: err.message });
    }
  }

  console.log(`  Built ${builtCount} plugin zips, skipped ${skippedCount}\n`);

  // Phase 2: Category bundle zips
  console.log('Phase 2: Building category bundle zips...');

  for (const [category, entries] of byCategory.entries()) {
    const bundleName = `${category}.zip`;
    const bundlePath = join(OUTPUT_DIR, 'bundles', bundleName);

    try {
      const sbom = await zipMultipleDirs(entries, bundlePath, {
        readRoot: root,
        cacheDir,
        readCache,
        name: `bundles/${bundleName}`,
        version: manifest.version,
      });
      const size = fileSize(bundlePath);
      const checksum = sha256File(bundlePath);

      const totalSkills = entries.reduce((sum, e) => {
        return sum + countSkills(e.sourceDir);
      }, 0);

      manifest.bundles.push({
        category,
        label: labelFor(category),
        fileName: bundleName,
        path: `/downloads/bundles/${bundleName}`,
        size,
        sizeFormatted: formatBytes(size),
        checksum,
        sbom,
        pluginCount: entries.length,
        totalSkills,
      });

      console.log(`  ${category}: ${entries.length} plugins (${formatBytes(size)})`);
    } catch (err) {
      console.error(`  ERROR: ${category} bundle - ${err.message}`);
      failedBuilds.push({ name: `bundle:${category}`, error: err.message });
    }
  }

  // Sort bundles by plugin count desc
  manifest.bundles.sort((a, b) => b.pluginCount - a.pluginCount);

  console.log(`  Built ${manifest.bundles.length} category bundles\n`);

  // Phase 3: Mega-zip
  console.log('Phase 3: Building mega-zip...');

  const megaPath = join(OUTPUT_DIR, 'claude-code-plugins-all.zip');
  try {
    const sbom = await zipMultipleDirs(allEntries, megaPath, {
      readRoot: root,
      cacheDir,
      readCache,
      name: 'claude-code-plugins-all.zip',
      version: manifest.version,
    });
    const size = fileSize(megaPath);
    const checksum = sha256File(megaPath);
    const totalSkills = manifest.plugins.reduce((sum, p) => sum + p.skills, 0);

    manifest.megaZip = {
      fileName: 'claude-code-plugins-all.zip',
      path: '/downloads/claude-code-plugins-all.zip',
      size,
      sizeFormatted: formatBytes(size),
      checksum,
      sbom,
      pluginCount: allEntries.length,
      totalSkills,
    };

    console.log(`  Mega-zip: ${allEntries.length} plugins (${formatBytes(size)})\n`);
  } catch (err) {
    console.error(`  ERROR: mega-zip - ${err.message}`);
    failedBuilds.push({ name: 'mega-zip', error: err.message });
  }

  // Write manifest
  writeFileSync(join(OUTPUT_DIR, 'manifest.json'), JSON.stringify(manifest, null, 2));
  console.log(`Manifest written to downloads/manifest.json`);

  // Also write enriched cowork manifest for the Astro pages
  const coworkManifest = {
    generated: manifest.generated,
    version: manifest.version,
    totalPlugins: manifest.plugins.length,
    totalSkills: manifest.plugins.reduce((sum, p) => sum + p.skills, 0),
    totalCommands: manifest.plugins.reduce((sum, p) => sum + p.commands, 0),
    totalAgents: manifest.plugins.reduce((sum, p) => sum + p.agents, 0),
    megaZip: manifest.megaZip,
    bundles: manifest.bundles,
    plugins: manifest.plugins,
  };

  const coworkManifestPath = join(root, 'marketplace', 'src', 'data', 'cowork-manifest.json');
  mkdirSync(dirname(coworkManifestPath), { recursive: true });
  writeFileSync(coworkManifestPath, JSON.stringify(coworkManifest, null, 2));
  console.log(`Cowork manifest written to marketplace/src/data/cowork-manifest.json`);

  const pruned = pruneZipCache(cacheDir);
  readCache.clear();

  // Summary
  console.log('\n=== Cowork Zips Complete ===');
  console.log(
    `  Archive cache: ${zipCacheStats.hits} reused, ${zipCacheStats.misses} compressed, ${pruned} stale removed${zipCacheEnabled() ? '' : ' (disabled)'}`,
  );
  console.log(`  Individual zips: ${manifest.plugins.length}`);
  console.log(`  Category bundles: ${manifest.bundles.length}`);
  console.log(`  Mega-zip: ${manifest.megaZip?.sizeFormatted || 'N/A'}`);
  console.log(`  Total skills: ${coworkManifest.totalSkills}`);

  if (failedBuilds.length > 0) {
    console.error(`\n  ${failedBuilds.length} build(s) FAILED:`);
    for (const f of failedBuilds) {
      console.error(`    - ${f.name}: ${f.error}`);
    }
    throw new Error('Cowork archive build incomplete');
  }
  return coworkManifest;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  buildCoworkDownloads().catch((err) => {
    console.error('Fatal error:', err);
    process.exit(1);
  });
}
