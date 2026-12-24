<!-- doc-class: record -->

# 853-RA-REVW — Reference Builds Measured Against the Build Method

**Status:** Dated review (2026-12-15); re-measure before quoting
**Date:** 2026-12-15
**Method:** [845](845-DR-GUID-skill-build-method.md). Replaces doc 843 § 6.

Counts were taken from the working tree on `origin/main` at `2d7515080` (skills = `SKILL.md`
files; evals = `eval-spec.yaml` files; design records = tracked files in the pack's `000-docs/`).
"Yes", "no" and "n/a" judge the step's exit criteria, not the pack's quality in general.

## Steps reached

| Pack                                      | Version |                 Skills | 1 Research                      | 2 PRD + slot bar                                    | 3 Seed record                                                    | 4 Build (probe, capture, scripts)                                     | 5 Prove (highest rung)                                                           | 6 Release lane          | 7 Operate        |
| ----------------------------------------- | ------- | ---------------------: | ------------------------------- | --------------------------------------------------- | ---------------------------------------------------------------- | --------------------------------------------------------------------- | -------------------------------------------------------------------------------- | ----------------------- | ---------------- |
| `databricks-pack`                         | 2.28.0  |                      5 | yes (002–006)                   | yes (007)                                           | no record; fixtures exist                                        | yes (CLI and MCP probe)                                               | 2, script tests                                                                  | yes                     | no re-proof date |
| `snowflake-pack`                          | 3.16.0  |                     10 | yes (002, 005)                  | yes (003, 004, 006)                                 | no record; fixtures exist                                        | rule 2a to check per skill                                            | 2, script tests                                                                  | yes                     | no re-proof date |
| `langfuse-pack`                           | 2.1.0   |                      5 | in the portfolio decision (002) | yes (002, 003)                                      | no record; synthetic receipts exist                              | yes (probe, read-only capture, shared client)                         | 2, 15 root test suites                                                           | yes (pull request 1998) | no re-proof date |
| `excel-analyst-pro` / `excel-lbo-modeler` | 1.23.0  | 1 (of 4 in the plugin) | in the skill's `docs/PRD.md`    | per-skill PRD, ADR, one-pager                       | no record; `assets/example-inputs.json` is synthetic and sourced | yes (no service; builds and verifies a workbook; 2 scripts, 33 tests) | 2; one manual read-back through Microsoft's parser recorded in pull request 1999 | yes (pull request 1999) | n/a              |
| `granola-pack`                            | 1.13.0  |                     24 | yes (002, uncommitted)          | draft (003, uncommitted; four owner decisions open) | no                                                               | no (template pack: 0 scripts, 0 eval specs)                           | 1 only                                                                           | —                       | —                |
| `hubspot-pack`                            | 2.9.0   |                     10 | no                              | no                                                  | no                                                               | no (fails slot-bar rules 3 and 8)                                     | 1 only                                                                           | —                       | —                |

## What the table shows

- **No pack has a seed record.** Step 3 is new; every built pack has fixtures, but none writes down
  ground-truth answers or a live-proof account. This is the first gap Granola closes.
- **No pack has rung 4 or 5 evidence.** Doc 843 recorded that Freshie `forge_proofs` held no rows on
  2026-12-15, so no skill in the marketplace has E2 evidence. Eval specs are E0 for behaviour until a
  run meets 807.
- **No pack has a re-proof date.** Step 7 is new.

## Next measurements

Granola is the first pack built through every step; its row is updated at each step. Langfuse and
Excel LBO move to rung 4 once the owner approves the behavioural-eval spend.
