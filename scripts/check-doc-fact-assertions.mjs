#!/usr/bin/env node
/**
 * check-doc-fact-assertions.mjs — keep the two most rot-prone documented facts
 * mechanically equal to the code (blueprint 727, Epic 2 beads 2.7 and 2.8).
 *
 * WHY THIS EXISTS
 * ---------------
 * E2.6 corrected a governing-doc corpus in which GOVERNANCE.md stated the
 * merge gate as two required contexts (actual: three), the reviewer guide
 * told triagers 19 gate jobs (actual: 21), and three surfaces disagreed about
 * the validator schema version. Corrections rot without assertions; these two
 * facts have rotted before and are cheap to pin.
 *
 * ASSERTION 1 (E2.7) — the ci-required contract:
 *   - CLAUDE.md's enumerated gate-job list ("needs: all N gate jobs (a, b,
 *     ...)") must equal the actual `needs:` block of the ci-required job in
 *     .github/workflows/validate-plugins.yml — same count, same names.
 *   - CLAUDE.md and GOVERNANCE.md must each name all three required
 *     branch-protection contexts (ci-required, gitleaks, skill-conform)
 *     — the regression guard for the two-contexts understatement.
 *
 * ASSERTION 2 (E2.8) — the schema version:
 *   - scripts/validate-skills-schema.py's SCHEMA_VERSION is the authority.
 *   - CLAUDE.md's "(schema X.Y.Z" reference, 6767-b's "CURRENT SCHEMA: X.Y.Z"
 *     banner, and SCHEMA_CHANGELOG.md's newest "## [X.Y.Z]" entry must all
 *     equal it.
 *
 * ASSERTION 3 — workflow files the live guides cite exist:
 *   - Every workflow file a live guide names in backticks, either as
 *     `.github/workflows/<name>` or as a bare `<name>.yml`, must be a tracked
 *     workflow.
 *   - Why: on 2026-12-10 a workflow file was deleted and CLAUDE.md went on
 *     citing it, twice, until an independent read found it. To mention a file
 *     that is gone, name it without backticks.
 *
 * ASSERTION 4 — the curated (frozen) source list:
 *   - The sources CLAUDE.md names as carrying `curated: true` must equal the
 *     sources.yaml entries with `curated: true`. The data is the authority.
 *   - Why: the prose named three while the data had four.
 *
 * Historical version strings inside dated changelog entries or record-class
 * docs are deliberately NOT scanned — only the live claim surfaces above.
 */

import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import yaml from 'js-yaml';

const __dirname = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = join(__dirname, '..');

const read = (p) => readFileSync(join(REPO_ROOT, p), 'utf8');

/** The actual gate list: ci-required's needs in the workflow. */
export function actualCiRequiredNeeds(workflowText) {
  const wf = yaml.load(workflowText);
  const needs = wf?.jobs?.['ci-required']?.needs;
  if (!Array.isArray(needs) || needs.length === 0) {
    throw new Error('validate-plugins.yml: ci-required job has no needs array');
  }
  return needs.map(String);
}

/** CLAUDE.md's enumerated claim: "`needs:` all N gate jobs (a, b, c...)". */
export function documentedCiRequiredClaim(claudeText) {
  const m = claudeText.match(/`needs:`\s+all\s+(\d+)\s+gate jobs\s*\(([^)]+)\)/);
  if (!m) {
    throw new Error(
      'CLAUDE.md: could not find the "`needs:` all N gate jobs (…)" enumeration — the assertion anchor moved',
    );
  }
  return {
    count: Number(m[1]),
    names: m[2]
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  };
}

export function compareCiRequired(claim, actual) {
  const problems = [];
  if (claim.count !== actual.length) {
    problems.push(`documented count ${claim.count} != actual needs length ${actual.length}`);
  }
  const claimSet = new Set(claim.names);
  const actualSet = new Set(actual);
  for (const n of actual) if (!claimSet.has(n)) problems.push(`missing from prose: ${n}`);
  for (const n of claim.names)
    if (!actualSet.has(n)) problems.push(`prose names unknown job: ${n}`);
  return problems;
}

const REQUIRED_CONTEXTS = ['ci-required', 'gitleaks', 'skill-conform'];

export function missingContexts(text) {
  return REQUIRED_CONTEXTS.filter((c) => !text.includes(c));
}

/** The authority: SCHEMA_VERSION in the validator. */
export function validatorSchemaVersion(pyText) {
  const m = pyText.match(/^SCHEMA_VERSION\s*=\s*"(\d+\.\d+\.\d+)"/m);
  if (!m) throw new Error('validate-skills-schema.py: SCHEMA_VERSION literal not found');
  return m[1];
}

export function schemaClaims({ claudeText, specText, changelogText }) {
  const claims = [];
  const claude = claudeText.match(/\(schema (\d+\.\d+\.\d+)/);
  if (claude) claims.push({ surface: 'CLAUDE.md "(schema …)"', version: claude[1] });
  else claims.push({ surface: 'CLAUDE.md "(schema …)"', version: null });
  const spec = specText.match(/CURRENT SCHEMA:\s*(\d+\.\d+\.\d+)/);
  claims.push({ surface: '6767-b banner "CURRENT SCHEMA"', version: spec ? spec[1] : null });
  const changelog = changelogText.match(/^## \[(\d+\.\d+\.\d+)\]/m);
  claims.push({
    surface: 'SCHEMA_CHANGELOG newest entry',
    version: changelog ? changelog[1] : null,
  });
  return claims;
}

/**
 * The spec baseline (scripts/spec-baseline.json) is the dated record of the Anthropic
 * documentation the validator's tables were last checked against. The guide states the
 * date and three counts; each must equal the baseline or the validator's own table.
 */
/** The baseline records each fact as the list of names; a bare count is accepted too. */
const size = (fact) => (Array.isArray(fact) ? fact.length : fact);

export function baselineFacts(baselineText) {
  const baseline = JSON.parse(baselineText);
  const dates = baseline.surfaces.map((surface) => surface.captured).sort();
  if (dates.length === 0) throw new Error('spec-baseline.json lists no surfaces');
  return {
    oldestCapture: dates[0],
    hookEvents: size(baseline.facts.hookEvents),
    pluginAgentIgnoredFields: size(baseline.facts.pluginAgentIgnoredFields),
  };
}

/** Members of a `NAME = frozenset({...})` or `NAME = {...}` literal in the validator. */
export function validatorSetSize(pyText, name) {
  const m = pyText.match(
    new RegExp(`^${name}(?::[^=\\n]+)?\\s*=\\s*(?:frozenset\\(\\s*)?\\{([^}]*)\\}`, 'm'),
  );
  if (!m) throw new Error(`validate-skills-schema.py: ${name} literal not found`);
  return [...m[1].matchAll(/"([^"]+)"/g)].length;
}

export function documentedSpecClaims(claudeText) {
  const date = claudeText.match(/spec baseline captured (\d{4}-\d{2}-\d{2})/);
  const events = claudeText.match(/(\d+) documented hook events/);
  const ignored = claudeText.match(/ignores (\w+) fields on plugin agents/);
  const words = { three: 3, four: 4, five: 5, six: 6 };
  return {
    oldestCapture: date ? date[1] : null,
    hookEvents: events ? Number(events[1]) : null,
    pluginAgentIgnoredFields: ignored ? (words[ignored[1]] ?? Number(ignored[1])) : null,
  };
}

export function compareSpecClaims(claims, baseline, validator) {
  const problems = [];
  for (const key of ['oldestCapture', 'hookEvents', 'pluginAgentIgnoredFields']) {
    if (claims[key] === null || Number.isNaN(claims[key])) {
      problems.push(`CLAUDE.md spec claim "${key}": claim surface not found — anchor moved`);
    } else if (claims[key] !== baseline[key]) {
      problems.push(
        `CLAUDE.md states ${key} = ${claims[key]}, spec-baseline.json says ${baseline[key]}`,
      );
    }
  }
  if (baseline.hookEvents !== validator.hookEvents)
    problems.push(
      `spec-baseline.json records ${baseline.hookEvents} hook events, the validator's HOOK_EVENTS has ${validator.hookEvents}`,
    );
  if (baseline.pluginAgentIgnoredFields !== validator.pluginAgentIgnoredFields)
    problems.push(
      `spec-baseline.json records ${baseline.pluginAgentIgnoredFields} ignored plugin-agent fields, the validator's AGENT_PLUGIN_RESTRICTED has ${validator.pluginAgentIgnoredFields}`,
    );
  return problems;
}

/** Floors for the two citation forms (8 and 19 when written, 2026-12-10). */
export const MIN_PREFIXED_CITATIONS = 3;
export const MIN_BARE_CITATIONS = 8;

/** Guides that describe the repository as it is now. Dated records are not scanned. */
export const LIVE_GUIDES = [
  'CLAUDE.md',
  'AGENTS.md',
  'GOVERNANCE.md',
  'RELEASING.md',
  'STANDARDS.md',
  '.github/CONTRIBUTING.md',
  '.github/CI_ROUTING.md',
];

/**
 * Workflow files a guide cites in backticks: `.github/workflows/<name>` and
 * bare `<name>.yml`. A bare `.yaml` name is not treated as a workflow (those
 * are data and config files here).
 */
export function citedWorkflowFiles(text) {
  const prefixed = new Set();
  const bare = new Set();
  for (const m of text.matchAll(/`\.github\/workflows\/([\w.-]+\.ya?ml)`/g)) prefixed.add(m[1]);
  for (const m of text.matchAll(/`([\w-]+\.yml)`/g)) bare.add(m[1]);
  return { prefixed: [...prefixed].sort(), bare: [...bare].sort() };
}

/**
 * Names a guide cites that are not tracked workflows. A bare name is resolved
 * against .github/workflows/ only: other files called ci.yml or
 * docker-compose.yml exist under plugins/ and must not vouch for a deleted
 * workflow. A guide that needs to cite a non-workflow .yml cites it by path.
 */
export function unknownWorkflowCitations(cited, trackedFiles) {
  const workflows = new Set();
  for (const file of trackedFiles) {
    if (file.startsWith('.github/workflows/')) workflows.add(file.slice(file.lastIndexOf('/') + 1));
  }
  return [...new Set([...cited.prefixed, ...cited.bare])]
    .filter((name) => !workflows.has(name))
    .sort();
}

/** CLAUDE.md's claim: "`a`, `b`, and `c` carry `curated: true` today". */
export function documentedCuratedSources(claudeText) {
  const anchor = claudeText.indexOf('carry `curated: true` today');
  if (anchor === -1) return null;
  // Only the names directly before the anchor, read from a bounded window.
  const window = claudeText.slice(Math.max(0, anchor - 600), anchor);
  const run = window.match(/(?:`[\w.-]+`(?:,\s*(?:and\s+)?|\s+and\s+|\s*))+$/);
  if (!run) return null;
  const names = [...run[0].matchAll(/`([\w.-]+)`/g)].map((x) => x[1]).sort();
  return names.length > 0 ? names : null;
}

/** The authority: sources.yaml entries with `curated: true`. */
export function actualCuratedSources(sourcesText) {
  const parsed = yaml.load(sourcesText);
  const sources = Array.isArray(parsed) ? parsed : parsed?.sources;
  if (!Array.isArray(sources) || sources.length === 0) {
    throw new Error('sources.yaml: no sources array');
  }
  return sources
    .filter((source) => source?.curated === true)
    .map((source) => String(source.name))
    .sort();
}

export function compareCurated(claim, actual) {
  if (claim === null) {
    return [
      'CLAUDE.md: could not find the "… carry `curated: true` today" sentence — the assertion anchor moved',
    ];
  }
  const problems = [];
  for (const name of actual)
    if (!claim.includes(name)) problems.push(`curated source missing from CLAUDE.md: ${name}`);
  for (const name of claim)
    if (!actual.includes(name))
      problems.push(`CLAUDE.md names a source that is not curated in sources.yaml: ${name}`);
  return problems;
}

function trackedFiles() {
  return execFileSync('git', ['ls-files', '-z'], {
    cwd: REPO_ROOT,
    encoding: 'utf8',
    maxBuffer: 256 * 1024 * 1024,
  })
    .split('\0')
    .filter(Boolean);
}

const isMain = process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href;
if (isMain) {
  const violations = [];

  // E2.7 — ci-required contract
  try {
    const actual = actualCiRequiredNeeds(read('.github/workflows/validate-plugins.yml'));
    const claudeText = read('CLAUDE.md');
    const claim = documentedCiRequiredClaim(claudeText);
    for (const p of compareCiRequired(claim, actual)) violations.push(`ci-required prose: ${p}`);
    for (const c of missingContexts(claudeText))
      violations.push(`CLAUDE.md never names required context "${c}"`);
    for (const c of missingContexts(read('GOVERNANCE.md')))
      violations.push(`GOVERNANCE.md never names required context "${c}"`);
  } catch (err) {
    violations.push(err.message);
  }

  // E2.8 — schema version
  try {
    const authority = validatorSchemaVersion(read('scripts/validate-skills-schema.py'));
    const claims = schemaClaims({
      claudeText: read('CLAUDE.md'),
      specText: read('000-docs/6767-b-SPEC-DR-STND-claude-skills-standard.md'),
      changelogText: read('000-docs/SCHEMA_CHANGELOG.md'),
    });
    for (const { surface, version } of claims) {
      if (version === null) violations.push(`${surface}: claim surface not found — anchor moved`);
      else if (version !== authority)
        violations.push(`${surface}: states ${version}, validator SCHEMA_VERSION is ${authority}`);
    }
  } catch (err) {
    violations.push(err.message);
  }

  // Spec baseline: date and counts
  try {
    const pyText = read('scripts/validate-skills-schema.py');
    const problems = compareSpecClaims(
      documentedSpecClaims(read('CLAUDE.md')),
      baselineFacts(read('scripts/spec-baseline.json')),
      {
        hookEvents: validatorSetSize(pyText, 'HOOK_EVENTS'),
        pluginAgentIgnoredFields: validatorSetSize(pyText, 'AGENT_PLUGIN_RESTRICTED'),
      },
    );
    for (const p of problems) violations.push(p);
  } catch (err) {
    violations.push(err.message);
  }

  // Workflow files cited by the live guides
  let workflowCitations = 0;
  try {
    const tracked = trackedFiles();
    let prefixed = 0;
    let bare = 0;
    for (const guide of LIVE_GUIDES) {
      const cited = citedWorkflowFiles(read(guide));
      prefixed += cited.prefixed.length;
      bare += cited.bare.length;
      for (const name of unknownWorkflowCitations(cited, tracked)) {
        violations.push(
          `${guide} cites \`${name}\`, which is not a tracked workflow. Correct the name, or if the file was removed on purpose, say so without backticks.`,
        );
      }
    }
    workflowCitations = prefixed + bare;
    // A check that finds nothing to check must not pass quietly. Each citation
    // form has its own floor, so one broken pattern cannot hide behind the other.
    if (prefixed < MIN_PREFIXED_CITATIONS || bare < MIN_BARE_CITATIONS) {
      violations.push(
        `found ${prefixed} path and ${bare} bare workflow citations across the live guides (expected at least ${MIN_PREFIXED_CITATIONS} and ${MIN_BARE_CITATIONS}) — a citation pattern no longer matches`,
      );
    }
  } catch (err) {
    violations.push(err.message);
  }

  // Curated (frozen) sources
  try {
    const problems = compareCurated(
      documentedCuratedSources(read('CLAUDE.md')),
      actualCuratedSources(read('sources.yaml')),
    );
    for (const p of problems) violations.push(p);
  } catch (err) {
    violations.push(err.message);
  }

  for (const v of violations) console.error(`doc-fact-assertions: VIOLATION — ${v}`);
  if (violations.length > 0) {
    console.error(`doc-fact-assertions: FAIL — ${violations.length} violation(s).`);
    process.exit(1);
  }
  console.log(
    `doc-fact-assertions: OK (ci-required prose == workflow; schema claims == SCHEMA_VERSION; spec-baseline date and counts == guide and validator; ${workflowCitations} cited workflow files exist; curated list == sources.yaml)`,
  );
}
