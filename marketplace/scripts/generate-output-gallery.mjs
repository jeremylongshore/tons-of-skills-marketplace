#!/usr/bin/env node
/**
 * Generate marketplace/src/data/output-gallery.json, the homepage section
 * "See what the skills produce".
 *
 * Each example is a real run of a skill's own scripts on the made-up data the
 * skill ships with (its fixtures). Nothing on the page is typed by hand: every
 * count, row and number below is read from the files the scripts write, in a
 * throwaway folder. Before an example is accepted, its result is compared with
 * the skill's answer key (ground_truth.json), the same file the skill's own
 * tests check; a mismatch stops the generator.
 *
 * Usage:
 *   node marketplace/scripts/generate-output-gallery.mjs           # write the JSON
 *   node marketplace/scripts/generate-output-gallery.mjs --check   # rerun, compare, write nothing
 *
 * --check exits 1 when a fresh run no longer produces what the page shows (the
 * skill's output changed), so the homepage can never show a stale result. It
 * runs in CI as a step of the required marketplace-validation job
 * (.github/workflows/validate-plugins.yml). Fix it by regenerating
 * (and reading the diff), or by removing the example.
 *
 * Needs python3 (3.10+, standard library only). No network: every script runs
 * on fixtures, and none of these skills' scripts makes a request in that mode.
 */
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync, cpSync, mkdirSync, readdirSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
export const REPO = resolve(HERE, '../..');
export const OUT = join(REPO, 'marketplace/src/data/output-gallery.json');
const SCHEMA = 'output-gallery/v1';

const sha256 = (data) => createHash('sha256').update(data).digest('hex');
const readJson = (p) => JSON.parse(readFileSync(p, 'utf8'));

/** JSON with object keys sorted, so a hash does not depend on key order. */
function canonical(value) {
    if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
    if (value && typeof value === 'object') {
        return `{${Object.keys(value)
            .sort()
            .map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`)
            .join(',')}}`;
    }
    return JSON.stringify(value);
}

/** Run a script; return its exit code. Exit codes other than `ok` throw. */
function py(args, { cwd, ok = [0] }) {
    try {
        execFileSync('python3', args, { cwd, stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
        return 0;
    } catch (err) {
        if (typeof err.status === 'number' && ok.includes(err.status)) return err.status;
        const detail = err.stderr ? String(err.stderr).slice(0, 2000) : err.message;
        throw new Error(`python3 ${args.join(' ')} failed (exit ${err.status}): ${detail}`);
    }
}

function assert(cond, message) {
    if (!cond) throw new Error(`output-gallery: ${message}`);
}

/** Copy every `*.fixture` file under `src` to `dst` without the suffix (Mistral's fixture rule). */
function stripFixtures(src, dst) {
    for (const name of readdirSync(src)) {
        const from = join(src, name);
        if (statSync(from).isDirectory()) {
            stripFixtures(from, join(dst, name));
        } else if (name.endsWith('.fixture')) {
            mkdirSync(dst, { recursive: true });
            cpSync(from, join(dst, name.slice(0, -'.fixture'.length)));
        }
    }
}

/** One command as a reader would type it; arguments with shell-special characters are quoted. */
const shellLine = (args) => `python3 ${args.map((a) => (/^[\w./:=@+-]+$/.test(a) ? a : `'${a}'`)).join(' ')}`;

const money = (n) => (Math.round(n * 10) / 10).toFixed(1);
const pct = (n) => `${(Math.round(n * 1000) / 10).toFixed(1)}%`;
const times = (n) => `${(Math.round(n * 100) / 100).toFixed(2)}×`;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const shortDate = (iso) => {
    const [y, m, d] = iso.split('-').map(Number);
    return `${d}\u00a0${MONTHS[m - 1]}\u00a0${y}`;
};
const dayMonth = (iso) => {
    const [y, m, d] = iso.split('-').map(Number);
    return `${d} ${['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][m - 1]} ${y}`;
};

// ── 1. Granola CRM sync auditor ────────────────────────────────────────────
function crmSync(work) {
    const pack = 'plugins/saas-packs/granola-pack';
    const skill = `${pack}/skills/granola-crm-sync-auditor`;
    const scripts = join(REPO, skill, 'scripts');
    const fx = join(REPO, pack, 'fixtures');
    const commands = [
        ['capture_crm_sync.py', '--fixtures', 'fixtures/notes', '--profile', 'fixtures/crm/profile.json', '--transcript-query', 'warehouse', '--as-of', '2026-12-17', '--out', 'receipt.json'],
        ['reconcile.py', 'receipt.json', '--crm', 'fixtures/crm/hubspot-activities.csv', '--out', 'result.json'],
        ['render_report.py', 'result.json', '--md', 'report.md', '--csv', 'report.csv'],
    ];
    const abs = (a) => (a.startsWith('fixtures/') ? join(fx, a.slice('fixtures/'.length)) : a);
    py([join(scripts, commands[0][0]), ...commands[0].slice(1).map(abs)], { cwd: work });
    py([join(scripts, commands[1][0]), ...commands[1].slice(1).map(abs)], { cwd: work, ok: [1] }); // 1 = gaps found, by design
    py([join(scripts, commands[2][0]), ...commands[2].slice(1).map(abs)], { cwd: work });

    const result = readJson(join(work, 'result.json'));
    const truth = readJson(join(fx, 'ground-truth.json')).crm;
    const c = result.counts;
    for (const k of Object.keys(truth.classes)) assert(c[k] === truth.classes[k], `CRM ${k}: got ${c[k]}, answer key says ${truth.classes[k]}`);
    assert(c.granola_notes === truth.granola_external_notes, 'CRM note count differs from the answer key');
    assert(c.crm_rows === truth.crm_rows, 'CRM row count differs from the answer key');

    const csvBytes = readFileSync(join(work, 'report.csv'));
    // The two limits named on the page must still be ones the report itself declares.
    for (const code of ['crm-columns-unconfirmed', 'crm-body-not-compared']) {
        assert(result.gaps.some((g) => g.code === code), `the reconciliation no longer reports the ${code} gap`);
    }

    const rowsFromCsv = parseCsv(csvBytes.toString('utf8'));
    const plain = { granola_only: 'Not in the CRM', edited_after_sync: 'Changed in the CRM after it synced', crm_only: 'In the CRM, no meeting found' };
    // Plain wording per reason code; the CSV's own `inferred` text is written for operators.
    const reason = (r) => {
        if (r.reason_code === 'before-folder-automation') return 'Created before automatic sharing to the CRM was switched on';
        if (r.reason_code === 'no-summary') return 'Has no summary yet, and nothing reaches the CRM until it does';
        if (r.reason_code === 'no-matching-note') return 'Typed into the CRM by hand, or its meeting is outside the shared folder';
        if (r.reason_code === 'crm-edited-after-sync') {
            const days = /(\d+) days? after/.exec(r.stated);
            assert(days, 'edited-after-sync row no longer states how many days later');
            return `Someone edited the CRM entry ${days[1]} days after it arrived`;
        }
        throw new Error(`output-gallery: no plain wording for CRM reason ${r.reason_code}`);
    };
    const rows = rowsFromCsv
        .filter((r) => plain[r.class])
        .map((r) => [r.note_title || r.crm_title, shortDate(r.note_day || r.crm_day), plain[r.class], reason(r)]);
    assert(rows.length === c.granola_only + c.edited_after_sync + c.crm_only, 'CRM problem rows do not add up');

    return {
        id: 'crm-sync',
        title: 'Which customer meetings never made it into the CRM',
        summary:
            `Checked ${c.granola_notes} customer meetings against a ${c.crm_rows}-row HubSpot export. ` +
            `${c.in_both} matched. ${c.granola_only} never reached the CRM, ${c.edited_after_sync} was changed in the CRM after it synced, ` +
            `and ${c.crm_only} CRM entry has no meeting behind it.`,
        plugin: 'granola-pack',
        skill: 'granola-crm-sync-auditor',
        skillPath: skill,
        data: 'Made-up meeting notes from the Granola pack’s test data, and a made-up HubSpot export.',
        table: { head: ['Meeting', 'Day', 'Result', 'Likely reason'], rows },
        facts: [
            { label: 'Changes', value: 'Nothing. It reads Granola and the CSV export; it writes to neither.' },
            { label: 'Needs', value: 'A Granola Business or Enterprise plan and API key, and a CSV export from your CRM.' },
            { label: 'Checked', value: `Every class count matches the answer key the skill’s tests use (${relative(REPO, join(fx, 'ground-truth.json'))}).` },
            { label: 'Not checked', value: 'The column names of a real HubSpot export are a best guess until one is read. The text of CRM entries is never compared; edits are found by their last-changed date.' },
        ],
        run: {
            folder: `${skill}/scripts`,
            fixtures: `${pack}/fixtures`,
            commands: commands.map(shellLine),
            output: 'report.csv',
            sha256: sha256(csvBytes),
        },
    };
}

/** Minimal RFC 4180 reader for the report CSV (quoted fields, commas, no embedded newlines needed). */
function parseCsv(text) {
    const lines = [];
    let row = [];
    let field = '';
    let quoted = false;
    for (let i = 0; i < text.length; i++) {
        const ch = text[i];
        if (quoted) {
            if (ch === '"' && text[i + 1] === '"') {
                field += '"';
                i++;
            } else if (ch === '"') quoted = false;
            else field += ch;
        } else if (ch === '"') quoted = true;
        else if (ch === ',') {
            row.push(field);
            field = '';
        } else if (ch === '\n' || ch === '\r') {
            if (ch === '\r' && text[i + 1] === '\n') i++;
            row.push(field);
            lines.push(row);
            row = [];
            field = '';
        } else field += ch;
    }
    if (field || row.length) {
        row.push(field);
        lines.push(row);
    }
    const [head, ...body] = lines.filter((r) => r.length > 1 || r[0]);
    return body.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ''])));
}

// ── 2. Excel LBO modeler ───────────────────────────────────────────────────
function excelModel(work) {
    const skill = 'plugins/business-tools/excel-analyst-pro/skills/excel-lbo-modeler';
    const scripts = join(REPO, skill, 'scripts');
    const inputs = join(REPO, skill, 'assets/example-inputs.json');
    const commands = [
        ['build_lbo.py', 'assets/example-inputs.json', '--output', 'model.xlsx', '--json'],
        ['verify_lbo.py', 'model.xlsx', '--perturb', 'Assumptions!E14=+1', '--output', 'verify.json'],
    ];
    const buildOut = execFileSync('python3', [join(scripts, 'build_lbo.py'), inputs, '--output', 'model.xlsx', '--json'], { cwd: work, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
    const build = JSON.parse(String(buildOut));
    py([join(scripts, 'verify_lbo.py'), 'model.xlsx', '--perturb', 'Assumptions!E14=+1', '--output', 'verify.json'], { cwd: work });
    const verify = readJson(join(work, 'verify.json'));

    assert(build.status === 'BUILT' && build.synthetic === true, 'the example workbook was not built from synthetic inputs');
    assert(verify.status === 'LINKED' && verify.summary.findings === 0, `verifier reports ${verify.summary.findings} findings`);
    const rc = verify.recalculation;
    assert(rc.status === 'MATCH' && rc.mismatches === 0 && rc.evaluated === verify.summary.formula_cells, 'recalculation does not match the cached values');

    const out = Object.fromEntries(verify.perturbation.changed_outputs.map((o) => [o.cell, o]));
    const need = (cell) => {
        assert(out[cell], `perturbation no longer reports ${cell}`);
        return out[cell];
    };
    const exit = need('Returns!B4');
    const equity = need('Returns!B10');
    const moic = need('Returns!B12');
    const irr = need('Returns!B14');
    assert(Math.abs(moic.before - build.moic) < 1e-12 && Math.abs(irr.before - build.irr) < 1e-12, 'builder and verifier disagree on the returns');

    // What the hash covers: both reports, without the throwaway paths and without the
    // workbook's own SHA-256 (zip bytes depend on the zlib build, the formulas do not).
    const { output: _o, ...buildFacts } = build;
    const { workbook: _w, sha256: _s, ...verifyFacts } = verify;
    const hashed = canonical({ build: buildFacts, verify: verifyFacts });

    return {
        id: 'deal-model',
        title: 'A buyout model where every number is a live formula',
        summary:
            `Built a ${build.sheets.length}-sheet buyout model for a made-up company from ${build.inputs.sourced} sourced inputs and ${build.inputs.assumptions} labelled assumptions. ` +
            `The checker recalculated all ${rc.evaluated} formulas on its own and got the numbers the file shows, then raised the sale price to see what moves.`,
        plugin: 'excel-analyst-pro',
        skill: 'excel-lbo-modeler',
        skillPath: skill,
        data: `${build.company.replace(/ \(synthetic example\)$/, '')}, a made-up company in the skill’s example inputs. Amounts in ${build.units.replace('USD', 'US$')}.`,
        table: {
            head: ['What the buyer gets', `Sell at ${exit.before}× earnings`, `Sell at ${exit.after}× earnings`],
            rows: [
                ['Money back, as a multiple of what was put in', times(moic.before), times(moic.after)],
                ['Return per year', pct(irr.before), pct(irr.after)],
                ['Owners’ share at sale ($ millions)', money(equity.before), money(equity.after)],
            ],
        },
        facts: [
            { label: 'Changes', value: 'Writes one new .xlsx file. Nothing else.' },
            { label: 'Needs', value: 'Python 3.10 or later. Excel, LibreOffice or Google Sheets to open the file.' },
            {
                label: 'Checked',
                value: `${verify.summary.findings} numbers typed over formulas on the calculation sheets; ${rc.compared_with_cache} of ${rc.evaluated} formulas recalculated to the same value; raising the sale multiple by one changed ${verify.perturbation.changed_cells} cells.`,
            },
            { label: 'Not checked', value: 'The file was not opened in Excel for this example; the checker uses its own formula engine. The inputs are made up, so the returns say nothing about a real company.' },
        ],
        run: {
            folder: `${skill}/scripts`,
            fixtures: `${skill}/assets/example-inputs.json`,
            commands: commands.map(shellLine),
            output: 'build summary + verify.json',
            sha256: sha256(hashed),
        },
    };
}

// ── 3. Mistral model and SDK drift auditor ─────────────────────────────────
function mistralDrift(work) {
    const skill = 'plugins/saas-packs/mistral-pack/skills/mistral-model-sdk-drift-auditor';
    const scripts = join(REPO, skill, 'scripts');
    const fx = join(REPO, skill, 'fixtures/drift');
    const truth = readJson(join(fx, 'ground_truth.json'));
    stripFixtures(join(fx, 'repo-mixed'), join(work, 'repo'));
    const commands = [
        ['scan_repo.py', '--repo', 'repo', '--out', 'usages.json'],
        ['classify_drift.py', '--usages', 'usages.json', '--models', 'fixtures/drift/captures/v1__models.json', '--as-of', truth.as_of, '--out', 'drift.json'],
    ];
    py([join(scripts, 'scan_repo.py'), '--repo', 'repo', '--out', 'usages.json'], { cwd: work });
    py([join(scripts, 'classify_drift.py'), '--usages', 'usages.json', '--models', join(fx, 'captures/v1__models.json'), '--as-of', truth.as_of, '--out', 'drift.json'], { cwd: work, ok: [1] }); // 1 = findings, by design
    const drift = readJson(join(work, 'drift.json'));
    const usages = readJson(join(work, 'usages.json'));
    const findings = drift.findings;

    assert(findings.length === truth['repo-mixed'].finding_count, `drift findings: got ${findings.length}, answer key says ${truth['repo-mixed'].finding_count}`);
    for (const t of truth['repo-mixed'].findings) {
        assert(
            findings.some((f) => f.file === t.file && f.line === t.line && f.value === t.value && f.status === t.status),
            `planted finding ${t.file}:${t.line} ${t.value} not reproduced`,
        );
    }

    const order = ['compromised', 'retiring', 'retired', 'breaking-SDK-change', 'pending-deprecation', 'deprecated', 'alias-at-risk'];
    const plain = {
        compromised: 'Package version listed as compromised',
        retiring: 'Model is being switched off',
        retired: 'Model already switched off',
        'breaking-SDK-change': 'Code breaks on the installed library',
        'pending-deprecation': 'Feature about to be withdrawn',
        deprecated: 'Feature withdrawn',
        'alias-at-risk': 'Model name may start pointing at a different model',
    };
    const sorted = [...findings].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status) || a.id.localeCompare(b.id));
    for (const f of sorted) assert(plain[f.status], `no plain wording for status ${f.status}`);
    const rows = sorted.map((f) => [
        `${f.file}:${f.line}`,
        f.kind === 'model_id' || f.kind === 'sdk_pin' || f.status === 'compromised' ? f.value : f.value.trim(),
        plain[f.status],
        f.retirement_date ? `${shortDate(f.retirement_date)} (in ${f.days_to_retirement} days)` : '',
    ]);
    const compromised = findings.filter((f) => f.status === 'compromised').length;
    const soonest = findings.filter((f) => f.status === 'retiring').sort((a, b) => a.days_to_retirement - b.days_to_retirement)[0];
    assert(soonest, 'no retiring model in the drift example');

    const hashed = canonical({ counts: drift.counts, findings });

    return {
        id: 'ai-vendor-drift',
        title: 'Changes at your AI vendor that will break your app',
        summary:
            `Scanned a ${usages.context.files_scanned}-file sample app against Mistral’s model list and the skill’s dated reference table, as of ${dayMonth(truth.as_of)}. ` +
            `It found ${findings.length} problems: ${compromised} package versions listed as compromised, a model switched off in ${soonest.days_to_retirement} days, and code that breaks on the library version installed.`,
        plugin: 'mistral-pack',
        skill: 'mistral-model-sdk-drift-auditor',
        skillPath: skill,
        data: 'A made-up sample app from the skill’s test data, and a saved copy of a model list shaped like Mistral’s.',
        table: { head: ['Where', 'Found', 'Problem', 'Switch-off date'], rows },
        facts: [
            { label: 'Changes', value: 'Nothing. It reads your code and Mistral’s model list, and only ever asks Mistral for data.' },
            { label: 'Needs', value: 'Read access to the code. A Mistral API key is optional; without one the audit uses the reference table and says so.' },
            { label: 'Checked', value: `All ${findings.length} findings are the planted answers in the skill’s answer key (${relative(REPO, join(fx, 'ground_truth.json'))}).` },
            { label: 'Not checked', value: 'Model names built while the app runs (from settings or joined strings) are invisible to a scan of the code. This run used a saved model list, not a live one.' },
        ],
        run: {
            folder: `${skill}/scripts`,
            fixtures: `${skill}/fixtures/drift`,
            commands: commands.map(shellLine),
            output: 'drift.json (counts and findings)',
            sha256: sha256(hashed),
        },
    };
}

export function generate() {
    const examples = [];
    for (const build of [crmSync, excelModel, mistralDrift]) {
        const work = mkdtempSync(join(tmpdir(), 'output-gallery-'));
        try {
            examples.push(build(work));
        } finally {
            rmSync(work, { recursive: true, force: true });
        }
    }
    return {
        schema: SCHEMA,
        _note: 'Generated by marketplace/scripts/generate-output-gallery.mjs from real runs on each skill’s made-up test data. Do not edit by hand; rerun the generator. CI runs it with --check and fails when a fresh run differs.',
        examples,
    };
}

export const serialise = (data) => `${JSON.stringify(data, null, 2)}\n`;

const isMain = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
    const fresh = serialise(generate());
    if (process.argv.includes('--check')) {
        let current = '';
        try {
            current = readFileSync(OUT, 'utf8');
        } catch {
            /* missing counts as stale */
        }
        if (current !== fresh) {
            console.error(
                `output-gallery: ${relative(REPO, OUT)} no longer matches a fresh run of the skills. ` +
                    'Run `node marketplace/scripts/generate-output-gallery.mjs`, read the diff, and commit it (or remove the example).',
            );
            process.exit(1);
        }
        console.log(`output-gallery: ${relative(REPO, OUT)} matches a fresh run.`);
    } else {
        writeFileSync(OUT, fresh);
        console.log(`output-gallery: wrote ${relative(REPO, OUT)}`);
    }
}
