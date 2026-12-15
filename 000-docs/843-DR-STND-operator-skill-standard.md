<!-- doc-class: canonical -->

# 843-DR-STND — Operator Skill Standard

**Status:** Active build-out standard (not yet in the canonical index) for any skill or skill pack in the Tons of Skills
marketplace: first-party plugins, vendor packs under `plugins/saas-packs/`, and rebuilds of
older template packs.

**Date:** 2026-12-15

**Why this exists:** the bar that the Databricks, Snowflake and Langfuse rebuilds aimed at was
written down only inside those packs' own design records, so every rebuild re-derived it. This
page collects it in one place and fills the gap the Langfuse review exposed (section 3, rule 2a).
Where it and a source below disagree on a fact, the source wins and this page is corrected.

| Source                                                                                                                        | What it owns                                                      |
| ----------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `plugins/saas-packs/snowflake-pack/000-docs/`, record `003-RA-REVW-databricks-benchmark.md`                                   | The eight-point slot bar and the per-skill disposition method     |
| `plugins/saas-packs/databricks-pack/000-docs/`, record `007-AT-ADEC-databricks-v2-cto-decision.md`                            | "A few strong skills, no filler", and the release lane            |
| [807-DR-STND-evaluation-evidence.md](807-DR-STND-evaluation-evidence.md)                                                      | Evidence classes E0–E3 and what each may claim                    |
| [808-DR-STND-certification-standard.md](808-DR-STND-certification-standard.md)                                                | The only definition of a certified artifact (gates G1–G10, E1–E6) |
| [700-DR-GUID-skill-submission-standard.md](700-DR-GUID-skill-submission-standard.md)                                          | PRD / ADR / one-pager documents for a new plugin directory        |
| Governed brain: "Skill packs deliver policy-shaped outputs with bounded outputs + evidence provenance, not API encyclopedias" | The underlying convention                                         |

A marketplace-tier grade (808 G1) is the floor, not the goal. A skill can grade A and still be
a tutorial; this standard is about whether it does a job.

## 1. Template skills versus operator skills

A **template** skill or pack follows a fixed taxonomy: `hello-world`, `install-auth`,
`core-workflow-a/b`, `rate-limits`, `sdk-patterns`, `prod-checklist` and so on. High numeric
grades on such a pack measure structural completeness, not whether a skill solves a distinct
job (Snowflake 003, "Finding").

An **operator** skill is built around one decision a person actually has to make, and it
produces something they can act on. A pack of operators is usually three to ten skills. The
count follows the distinct jobs research finds; it is never padded toward a slot count.

## 2. The slot bar

A skill earns a live slot only when it:

1. Has a distinct symptom, incident or decision trigger.
2. Reads live or supplied evidence, and says when evidence is unavailable or stale.
   - **2a. It shows how to get that evidence.** When the evidence lives in a service, the skill
     gives the read-only commands or API calls that fetch it, the credentials and permissions they
     need, and an access probe that runs first and stops with the exact missing permission
     (Databricks cost-leak-hunter, Step 1). "Supply a capture" with no capture recipe fails this rule.
3. Moves deterministic classification and arithmetic into tested scripts.
4. Separates confirmed facts from estimates, hypotheses and at-risk amounts.
5. Declares privileges, side effects, authority boundaries and rollback.
6. Emits a measurable artifact that a person can review or hand off, with a worked example of it.
7. Loads detailed product knowledge from primary-source references on demand.
8. Carries positive, negative, edge and adversarial evaluation cases.

Generic setup guides, SDK wrappers, architecture essays, static limit tables and checklists
do not earn independent slots. Useful content from them moves into a surviving skill's
references, its prerequisites or the README.

**Write for the person running it.** Instructions are concrete steps with real commands. Caveats
belong where they change an action, stated once; a skill whose every paragraph is a disclaimer
fails rule 6 in practice even when its scripts are sound.

## 3. Required contents

| Item                                              | Where                                            | Notes                                                                                                                                  |
| ------------------------------------------------- | ------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| `SKILL.md`                                        | `skills/<name>/`                                 | Marketplace tier, zero errors (808 G1); purpose stated in one or two sentences.                                                        |
| Evidence capture                                  | `scripts/` or documented commands in `SKILL.md`  | Rule 2a. Read-only by default; never mutates the service unless the skill's job is a reviewed change.                                  |
| Deterministic scripts                             | `skills/<name>/scripts/`                         | Rule 3. Standard library or pinned dependencies.                                                                                       |
| Script tests with fixtures                        | `skills/<name>/tests/` or root `tests/`          | Synthetic fixtures only; no credentials or live calls in CI.                                                                           |
| References                                        | `skills/<name>/references/`                      | Rule 7, from primary sources, plus the output contract (rule 6).                                                                       |
| Worked example output                             | `references/` or `000-docs/`                     | Rule 6. A sample report from synthetic data (Databricks `014`).                                                                        |
| `eval-spec.yaml`                                  | `skills/<name>/`                                 | Rule 8. Its presence is E0 for behaviour; only a recorded j-rig run is E2 (807).                                                       |
| `docs/PRD.md`, `docs/ADR.md`, `docs/ONE-PAGER.md` | `skills/<name>/docs/`                            | Required by the intake gate (700) for a new plugin directory; the Databricks operators carry them per skill.                           |
| Design records                                    | pack or plugin `000-docs/` with a `000-INDEX.md` | Research, the portfolio decision, and the disposition of every retired skill. Nested `000-docs/` is gitignored: add with `git add -f`. |
| README                                            | plugin root                                      | Usage, one row per skill with its concrete output, and a migration table for every retired skill.                                      |
| `CHANGELOG.md`, `LICENSE`                         | plugin root                                      | The license file matches `plugin.json`.                                                                                                |
| Optional: commands, hooks, agents, MCP server     | per skill or plugin                              | Only where a real guard or workflow exists (Databricks blocks unsafe deploys with hooks; Snowflake has none). Never added for parity.  |

## 4. Release lane for a rebuild

1. Research and disposition first: record every old skill as keep, merge, replace or delete.
2. Major version bump, set by hand (the auto-bumper only does patches).
3. Retired skill names get redirects in the canonical redirect registry. A deprecation release
   first is the Databricks choice (007 Decision 1); Snowflake and Langfuse went straight to redirects.
4. Catalog description rewritten; `pnpm run sync-marketplace`.
5. A Freshie run that grades the new skills, then `regenerate-after-bump.mjs --stage-written` so
   the curated mirror drops the retired ones.
6. One pull request, merged with `safe-merge`.

## 5. What no skill may claim

- A grade is structural evidence (E1). It does not certify behaviour.
- An eval spec without a recorded, hash-matched j-rig run is not behavioural evidence. On this
  date `forge_proofs` holds no rows, so no skill in the marketplace has E2 evidence yet.
- No script result certifies live service health, billing, security or compliance unless the
  skill states exactly what was read and when.

## 6. Reference implementations measured against this page (2026-12-15)

| Plugin                   | Skills |            Scripts | Tests          | Eval specs | Per-skill docs | Design records | Rule 2a                             |
| ------------------------ | -----: | -----------------: | -------------- | ---------: | -------------- | -------------: | ----------------------------------- |
| `databricks-pack` 2.28.0 |      5 |                 12 | 2              |          5 | yes            |             15 | yes (CLI + MCP)                     |
| `snowflake-pack` 3.16.0  |     10 |           69 files | per-skill      |         10 | no             |              6 | check per skill                     |
| `langfuse-pack` 2.0.0    |      5 |                  7 | 6 root suites  |          5 | no             |              0 | **no**                              |
| `langfuse-pack` 2.1.0    |      5 | 12 + shared client | 15 root suites |          5 | yes            |              2 | yes (probe, then read-only capture) |
| `hubspot-pack` 2.9.0     |     10 |                  0 | 0              |          1 | no             |              0 | n/a (fails rules 3, 8)              |
