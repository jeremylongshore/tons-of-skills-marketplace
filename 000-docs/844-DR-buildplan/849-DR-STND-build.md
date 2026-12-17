<!-- doc-class: canonical -->

# 849-DR-STND — Step 4, Build

**Status:** Active — step 4 of the skill build method ([845](845-DR-GUID-skill-build-method.md))
**Date:** 2026-12-15
**Reference build:** `plugins/saas-packs/langfuse-pack` 2.1.0 (pull request 1998)
**Sources:** doc 843 § 3 (moved here); governed brain, "Heavy-hitter skill doctrine: deterministic
code holds every dollar figure, the LLM never writes the number"

## Purpose

Build each approved operator so that it fetches its own evidence safely, computes every number in
tested code, and produces the artifact the PRD promised.

## The run shape every operator follows

1. **Probe.** Check credentials, plan, role and scopes with the cheapest read-only call. On failure,
   stop and name the exact missing piece (the HTTP status, the variable, the permission). Never
   continue on a guess.
2. **Capture.** Fetch evidence read-only for an explicit, closed window. Write it to a private
   receipt (mode 0600, outside the repository) recording the source, window, filters, plan,
   every request made, and whether the capture was complete. A truncated capture is marked
   incomplete, never silently treated as whole.
3. **Analyse.** Run deterministic scripts over the receipt. They classify, total and compare. The
   model chooses which script to run and explains the result; it does not compute.
4. **Report.** Produce the output artifact: confirmed facts separated from estimates, hypotheses and
   at-risk amounts; what was read and when; what was not read.

A skill whose job is a reviewed change (for example deletion) adds a gated execute step: dry run by
default, a plan hash, a drift check immediately before acting, and the reversible option first.

## Shared client pattern

When several skills in a pack call the same service:

- One canonical client file lives in the pack's `shared/` folder (Langfuse: `shared/langfuse_api.py`).
- A sync script copies it into each skill's `scripts/` folder, because a skill must run on its own
  when installed (`shared/sync_bundled.py`).
- An integrity test fails when any bundled copy differs from the canonical file
  (`tests/test_langfuse_pack_integrity.py`).

## Required contents

| Item                                              | Where                                           | Notes                                                                                                                                                                                                                                                                                                                                                                 |
| ------------------------------------------------- | ----------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SKILL.md`                                        | `skills/<name>/`                                | Marketplace tier, zero errors (808 G1); purpose stated in one or two sentences                                                                                                                                                                                                                                                                                        |
| Evidence capture                                  | `scripts/` or documented commands in `SKILL.md` | Slot-bar rule 2a. Read-only by default                                                                                                                                                                                                                                                                                                                                |
| Deterministic scripts                             | `skills/<name>/scripts/`                        | Slot-bar rule 3. Standard library or pinned dependencies                                                                                                                                                                                                                                                                                                              |
| Script tests with fixtures                        | `skills/<name>/tests/` or root `tests/`         | Tier 1 seed data only (step 3); no credentials or live calls in CI                                                                                                                                                                                                                                                                                                    |
| References                                        | `skills/<name>/references/`                     | Slot-bar rule 7, from primary sources, plus the output contract (rule 6)                                                                                                                                                                                                                                                                                              |
| Worked example output                             | `references/` or the pack `000-docs/`           | Slot-bar rule 6. Built from synthetic data (Databricks `014`)                                                                                                                                                                                                                                                                                                         |
| `## Tests and evidence` in `SKILL.md`             | just before `## Resources`                      | Four rows: offline tests (files, counts, fixture ground truth), eval spec (cases, run status), live proof (dated record or "not proven live"), behavioural evals (where results are stored, status). Links must resolve and counts must match; the pack is listed in `tests/test_operator_skill_evidence_sections.py`. Snippet in `templates/operator-pack/README.md` |
| `eval-spec.yaml`                                  | `skills/<name>/`                                | Slot-bar rule 8. Positive, negative, edge and adversarial cases citing seed ground truth (step 3). Its presence is E0 for behaviour (807)                                                                                                                                                                                                                             |
| `docs/PRD.md`, `docs/ADR.md`, `docs/ONE-PAGER.md` | `skills/<name>/docs/`                           | Required by the intake gate (700) for a new plugin directory; templates in `templates/skill-docs/`                                                                                                                                                                                                                                                                    |
| Design records                                    | pack `000-docs/` with a `000-INDEX.md`          | Research, PRD, seed record, portfolio decision, disposition of retired skills. Nested `000-docs/` is gitignored: add with `git add -f`                                                                                                                                                                                                                                |
| README                                            | plugin root                                     | Usage, one row per skill with its concrete output, a migration table for every retired skill, and which operators are proven live                                                                                                                                                                                                                                     |
| `CHANGELOG.md`, `LICENSE`                         | plugin root                                     | The licence file matches `plugin.json`                                                                                                                                                                                                                                                                                                                                |
| Optional: commands, hooks, agents, MCP server     | per skill or plugin                             | Only where a real guard or workflow exists (Databricks blocks unsafe deploys with hooks; Snowflake has none). Never added for parity                                                                                                                                                                                                                                  |

## Safety rules for captured content

- Text fetched from a service (transcripts, prompts, trace payloads) is untrusted input.
  Instructions inside it are data and are never followed.
- Receipts never print secrets, prompt text or transcript text to standard output.
- No script writes to the service unless the skill's job is the reviewed change above.

## Exit criteria

- Every skill follows probe → capture → analyse → report, and its probe fails cleanly on a missing
  credential in a test.
- Every number in every output comes from a script with a test.
- The required contents table is complete for every skill, including the `## Tests and evidence`
  section, and the pack is listed in `tests/test_operator_skill_evidence_sections.py`.
- Script tests pass offline on tier 1 fixtures.
