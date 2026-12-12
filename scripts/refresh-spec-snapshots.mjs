#!/usr/bin/env node
// Spec baseline: which upstream documentation pages the validators were last
// checked against, when, and the field and event lists read from them.
//
//   node scripts/refresh-spec-snapshots.mjs            offline freshness check
//   node scripts/refresh-spec-snapshots.mjs --refresh  fetch every page, update the baseline
//   node scripts/refresh-spec-snapshots.mjs --verify   fetch every page, report drift, write nothing
//
// The tracked record is scripts/spec-baseline.json: one row per page (URL,
// capture date, SHA-256, size) plus the facts extracted from those pages. Page
// bodies are written to .cache/spec-snapshots/, which is not tracked: the pages
// belong to their publishers, and a hash and date are enough to reproduce a
// capture or prove it has moved.
//
// Exit codes for the offline check: 0 every page is within the failure limit,
// 1 at least one page is older than the failure limit, 2 the baseline is
// unreadable. A page past the warning limit is reported and does not fail.

import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
export const BASELINE_PATH = join(ROOT, 'scripts', 'spec-baseline.json');
export const CACHE_DIR = join(ROOT, '.cache', 'spec-snapshots');
export const WARN_DAYS = 90;
export const FAIL_DAYS = 120;

const DAY_MS = 86_400_000;

export function sha256(text) {
  return createHash('sha256').update(text).digest('hex');
}

export function ageInDays(captured, today) {
  const then = Date.parse(`${captured}T00:00:00Z`);
  const now = Date.parse(`${today}T00:00:00Z`);
  if (Number.isNaN(then) || Number.isNaN(now)) return null;
  return Math.floor((now - then) / DAY_MS);
}

/** Classify every surface in a baseline against the two age limits. */
export function checkFreshness(
  baseline,
  today,
  { warnDays = WARN_DAYS, failDays = FAIL_DAYS } = {},
) {
  const rows = baseline.surfaces.map((surface) => {
    const age = surface.captured ? ageInDays(surface.captured, today) : null;
    let status = 'fresh';
    if (age === null) status = 'never-captured';
    else if (age > failDays) status = 'expired';
    else if (age > warnDays) status = 'ageing';
    return { id: surface.id, url: surface.url, captured: surface.captured ?? null, age, status };
  });
  const failing = rows.filter((row) => row.status === 'expired' || row.status === 'never-captured');
  const warning = rows.filter((row) => row.status === 'ageing');
  return { rows, failing, warning, ok: failing.length === 0 };
}

// --- Markdown extraction -----------------------------------------------------

function headingLevel(line) {
  const match = /^(#{1,6})\s/.exec(line);
  return match ? match[1].length : 0;
}

/**
 * Lines of the section that starts at the first heading matching `pattern`,
 * up to the next heading of the same or a higher level. Empty when not found.
 */
export function section(markdown, pattern) {
  const lines = markdown.split('\n');
  let inFence = false;
  let start = -1;
  let level = 0;
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    if (/^\s*```/.test(line)) inFence = !inFence;
    if (inFence) continue;
    const found = headingLevel(line);
    if (!found) continue;
    if (start === -1) {
      if (pattern.test(line)) {
        start = index;
        level = found;
      }
    } else if (found <= level) {
      return lines.slice(start + 1, index);
    }
  }
  return start === -1 ? [] : lines.slice(start + 1);
}

/** Backticked names in the first cell of each row of the first table in `lines`. */
export function firstTableNames(lines) {
  const names = [];
  let inTable = false;
  for (const line of lines) {
    if (line.startsWith('|')) {
      inTable = true;
      const cell = line.split('|')[1] ?? '';
      for (const match of cell.matchAll(/`([^`]+)`/g)) names.push(match[1]);
    } else if (inTable) {
      break;
    }
  }
  return names;
}

function subHeadings(lines, level) {
  const prefix = `${'#'.repeat(level)} `;
  let inFence = false;
  const found = [];
  for (const line of lines) {
    if (/^\s*```/.test(line)) inFence = !inFence;
    if (!inFence && line.startsWith(prefix)) found.push(line.slice(prefix.length).trim());
  }
  return found;
}

function bulletNames(lines, label) {
  const line = lines.find((candidate) => candidate.includes(`**${label}**`));
  if (!line) return [];
  const sentence = line.slice(line.indexOf(`**${label}**`)).split('. ')[0];
  return [...sentence.matchAll(/`([^`]+)`/g)].map((match) => match[1]);
}

function unique(values) {
  return [...new Set(values)];
}

/**
 * Each fact names the surface it is read from and how. A fact whose page
 * layout has moved extracts as an empty list, which `--refresh` refuses to
 * write over a non-empty one.
 */
export const FACT_EXTRACTORS = {
  hookEvents: {
    surface: 'hooks',
    read: (md) => subHeadings(section(md, /^## Hook events\s*$/), 3),
  },
  hookHandlerFields: {
    surface: 'hooks',
    read: (md) => {
      const body = section(md, /^### Hook handler fields\s*$/);
      const text = body.join('\n');
      const groups = subHeadings(body, 4).filter((title) => / fields$/.test(title));
      return unique(
        groups.flatMap((title) =>
          firstTableNames(
            section(text, new RegExp(`^#### ${title.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*$`)),
          ),
        ),
      );
    },
  },
  pluginManifestFields: {
    surface: 'plugins-manifest-reference',
    read: (md) => firstTableNames(section(md, /^## Fields\s*$/)),
  },
  marketplaceTopLevelFields: {
    surface: 'plugins-marketplace-reference',
    read: (md) => firstTableNames(section(md, /^## Top-level fields\s*$/)),
  },
  marketplaceEntryFields: {
    surface: 'plugins-marketplace-reference',
    read: (md) => firstTableNames(section(md, /^## Plugin entries\s*$/)),
  },
  agentFrontmatterFields: {
    surface: 'sub-agents',
    read: (md) => firstTableNames(section(md, /^### Frontmatter reference\s*$/)),
  },
  pluginAgentSupportedFields: {
    surface: 'plugins-components',
    read: (md) =>
      bulletNames(section(md, /^#### Frontmatter fields in plugin agents\s*$/), 'Supported fields'),
  },
  pluginAgentIgnoredFields: {
    surface: 'plugins-components',
    read: (md) =>
      bulletNames(section(md, /^#### Frontmatter fields in plugin agents\s*$/), 'Ignored fields'),
  },
  builtInTools: {
    surface: 'tools-reference',
    read: (md) => firstTableNames(section(md, /^# Tools reference\s*$/)),
  },
  skillFrontmatterFields: {
    surface: 'skills',
    read: (md) => firstTableNames(section(md, /^### Frontmatter reference\s*$/)),
  },
};

export function extractFacts(bodies) {
  const facts = {};
  for (const [name, extractor] of Object.entries(FACT_EXTRACTORS)) {
    const body = bodies[extractor.surface];
    if (typeof body === 'string') facts[name] = extractor.read(body);
  }
  return facts;
}

export function diffFacts(before = {}, after = {}) {
  const changes = [];
  for (const name of unique([...Object.keys(before), ...Object.keys(after)])) {
    const old = new Set(before[name] ?? []);
    const next = new Set(after[name] ?? []);
    const added = [...next].filter((value) => !old.has(value));
    const removed = [...old].filter((value) => !next.has(value));
    if (added.length || removed.length) changes.push({ fact: name, added, removed });
  }
  return changes;
}

// --- Refresh -----------------------------------------------------------------

async function fetchText(url) {
  const response = await fetch(url, {
    redirect: 'follow',
    headers: { accept: 'text/markdown, text/plain, */*' },
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return { text: await response.text(), finalUrl: response.url };
}

/**
 * Fetch every surface and return the next baseline, the fetched bodies and a
 * report. Pure apart from `fetcher`: nothing is written here.
 */
export async function refresh(baseline, today, fetcher = fetchText, only = null) {
  const bodies = {};
  const report = { changed: [], unchanged: [], failed: [], emptied: [] };
  const surfaces = [];
  for (const surface of baseline.surfaces) {
    if (only && !only.includes(surface.id)) {
      surfaces.push(surface);
      continue;
    }
    try {
      const { text, finalUrl } = await fetcher(surface.url);
      if (!text.trim()) throw new Error('empty body');
      const digest = sha256(text);
      const moved = digest !== surface.sha256;
      bodies[surface.id] = text;
      (moved ? report.changed : report.unchanged).push(surface.id);
      surfaces.push({
        ...surface,
        resolvedUrl: finalUrl && finalUrl !== surface.url ? finalUrl : undefined,
        captured: today,
        contentChanged: moved ? today : (surface.contentChanged ?? today),
        sha256: digest,
        bytes: Buffer.byteLength(text),
      });
    } catch (error) {
      // A failed fetch never moves a capture date: the last good record stands.
      report.failed.push({ id: surface.id, reason: error.message });
      surfaces.push(surface);
    }
  }
  const extracted = extractFacts(bodies);
  const facts = { ...baseline.facts };
  for (const [name, values] of Object.entries(extracted)) {
    if (values.length === 0 && (facts[name]?.length ?? 0) > 0) report.emptied.push(name);
    else facts[name] = values;
  }
  report.factChanges = diffFacts(baseline.facts, facts);
  return { baseline: { ...baseline, surfaces, facts }, bodies, report };
}

function snapshotHeader(surface) {
  return [
    `<!-- Source: ${surface.url}`,
    `     Captured: ${surface.captured}`,
    `     SHA-256 of the body below: ${surface.sha256}`,
    '     Local cache written by scripts/refresh-spec-snapshots.mjs. Not tracked. -->',
    '',
    '',
  ].join('\n');
}

async function formatJson(value) {
  const raw = `${JSON.stringify(value, null, 2)}\n`;
  try {
    const prettier = await import('prettier');
    const options = (await prettier.resolveConfig(BASELINE_PATH)) ?? {};
    return await prettier.format(raw, { ...options, parser: 'json' });
  } catch {
    return raw;
  }
}

function loadBaseline(path = BASELINE_PATH) {
  const baseline = JSON.parse(readFileSync(path, 'utf8'));
  if (!Array.isArray(baseline.surfaces)) throw new Error('baseline has no surfaces list');
  return baseline;
}

function todayUtc() {
  return new Date().toISOString().slice(0, 10);
}

function printFreshness(result, limits) {
  console.log(
    `Spec baseline freshness (warn after ${limits.warnDays} days, fail after ${limits.failDays})`,
  );
  for (const row of result.rows) {
    const age = row.age === null ? '   ?' : String(row.age).padStart(4);
    console.log(`  ${row.status.padEnd(14)} ${age}d  ${row.captured ?? '-'.repeat(10)}  ${row.id}`);
  }
  const fresh = result.rows.length - result.failing.length - result.warning.length;
  console.log(
    `${result.rows.length} pages: ${fresh} fresh, ${result.warning.length} ageing, ${result.failing.length} expired`,
  );
  if (result.warning.length || result.failing.length) {
    console.log('Refresh with: node scripts/refresh-spec-snapshots.mjs --refresh');
  }
}

async function main(argv) {
  const flag = (name) => argv.includes(name);
  const value = (name) => (argv.includes(name) ? argv[argv.indexOf(name) + 1] : undefined);
  const today = value('--today') ?? todayUtc();
  const limits = {
    warnDays: Number(value('--warn-days') ?? WARN_DAYS),
    failDays: Number(value('--fail-days') ?? FAIL_DAYS),
  };

  let baseline;
  try {
    baseline = loadBaseline();
  } catch (error) {
    console.error(`Cannot read ${BASELINE_PATH}: ${error.message}`);
    return 2;
  }

  if (flag('--refresh') || flag('--verify')) {
    const only = value('--only')?.split(',') ?? null;
    const result = await refresh(baseline, today, fetchText, only);
    const { report } = result;
    console.log(
      `Fetched ${report.changed.length + report.unchanged.length} pages: ${report.changed.length} changed, ${report.unchanged.length} unchanged, ${report.failed.length} failed`,
    );
    for (const id of report.changed) console.log(`  changed  ${id}`);
    for (const failure of report.failed) console.log(`  FAILED   ${failure.id}: ${failure.reason}`);
    for (const change of report.factChanges) {
      console.log(
        `  fact ${change.fact}: +[${change.added.join(', ')}] -[${change.removed.join(', ')}]`,
      );
    }
    for (const name of report.emptied) {
      console.log(
        `  REFUSED  ${name}: extracted nothing, so the page layout has moved. Kept the recorded list; fix the extractor.`,
      );
    }
    if (flag('--verify')) {
      return report.changed.length || report.failed.length || report.emptied.length ? 1 : 0;
    }
    mkdirSync(CACHE_DIR, { recursive: true });
    for (const surface of result.baseline.surfaces) {
      const body = result.bodies[surface.id];
      if (body !== undefined)
        writeFileSync(join(CACHE_DIR, `${surface.id}.md`), snapshotHeader(surface) + body);
    }
    writeFileSync(BASELINE_PATH, await formatJson(result.baseline));
    console.log(
      `Wrote ${BASELINE_PATH} and ${Object.keys(result.bodies).length} bodies under ${CACHE_DIR}`,
    );
    return report.failed.length || report.emptied.length ? 1 : 0;
  }

  const result = checkFreshness(baseline, today, limits);
  if (flag('--json')) console.log(JSON.stringify({ today, ...limits, ...result }, null, 2));
  else printFreshness(result, limits);
  return result.ok ? 0 : 1;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  process.exitCode = await main(process.argv.slice(2));
}
