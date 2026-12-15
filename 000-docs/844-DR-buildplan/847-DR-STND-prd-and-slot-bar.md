<!-- doc-class: canonical -->

# 847-DR-STND — Step 2, Frame: PRD and the Slot Bar

**Status:** Active — step 2 of the skill build method ([845](845-DR-GUID-skill-build-method.md))
**Date:** 2026-12-15
**Template:** [`templates/operator-pack/prd.md`](../../templates/operator-pack/prd.md)
**Sources:** `plugins/saas-packs/snowflake-pack/000-docs/`, record
`003-RA-REVW-databricks-benchmark.md` (the
slot bar); `plugins/saas-packs/databricks-pack/000-docs/`, record
`007-AT-ADEC-databricks-v2-cto-decision.md`
("a few strong skills, no filler"); doc 843 §§ 1–2 (moved here)

## Purpose

Turn the research into a pack the owner can approve: which skills exist, what each one decides,
what each one produces, and what happens to every skill that already exists.

## Template skills versus operator skills

A **template** pack follows a fixed taxonomy (`hello-world`, `install-auth`, `core-workflow-a/b`,
`rate-limits`, `sdk-patterns`, `prod-checklist`, …). A high grade on such a pack measures structural
completeness, not whether a skill does a distinct job (Snowflake 003, "Finding").

An **operator** skill is built around one decision a person actually has to make and produces
something they can act on. A pack of operators is usually three to ten skills; the count follows
the distinct jobs research found and is never padded toward a slot count.

## The slot bar

A skill earns a live slot only when it:

1. Has a distinct symptom, incident or decision trigger.
2. Reads live or supplied evidence, and says when evidence is unavailable or stale.
   - **2a. It shows how to get that evidence.** When the evidence lives in a service, the skill
     gives the read-only commands or API calls that fetch it, the credentials and permissions they
     need, and an access probe that runs first and stops with the exact missing permission
     (Databricks `cost-leak-hunter`, Step 1). "Supply a capture" with no capture recipe fails this
     rule.
3. Moves deterministic classification and arithmetic into tested scripts.
4. Separates confirmed facts from estimates, hypotheses and at-risk amounts.
5. Declares privileges, side effects, authority boundaries and rollback.
6. Emits a measurable artifact that a person can review or hand off, with a worked example of it.
7. Loads detailed product knowledge from primary-source references on demand.
8. Carries positive, negative, edge and adversarial evaluation cases.

Generic setup guides, SDK wrappers, architecture essays, static limit tables and checklists do not
earn independent slots. Useful content from them moves into a surviving skill's references, its
prerequisites or the README.

**Write for the person running it.** Instructions are concrete steps with real commands. Caveats
belong where they change an action, stated once; a skill whose every paragraph is a disclaimer
fails rule 6 in practice even when its scripts are sound.

## What the PRD contains

1. **Problem** — what the current pack does and why that is not enough, with its measured state
   (skills, grades, scripts, tests, eval specs).
2. **Who it is for** — the people who run the skill and the people who receive its output.
3. **Goals and non-goals.**
4. **Evidence paths and the shared client** — which access path each skill uses, the probe, and
   whether skills share one client file (step 4).
5. **Operators** — one subsection per skill: trigger, evidence read, scripts, output artifact,
   authority boundary, which slot-bar points it meets and how.
6. **Disposition of every existing skill** — keep, merge, replace or delete, each with a reason and
   its successor. Retired skills get redirects at release (step 6).
7. **Requirements for every operator** — probe first, read-only default, receipt rules, untrusted
   input handling, runtime and dependency limits, version.
8. **Seed** — a pointer to the seed record (step 3); the PRD does not ship without one.
9. **Success criteria** — measurable, tied to step 5's evidence ladder.
10. **Risks and mitigations.**
11. **Decisions for the owner** — numbered, each answerable yes or no or by picking an option.

## Where it is filed

As the next numbered `PR-PRDC` record in the pack's `000-docs/` (with `git add -f`), after the
research record it cites. The per-skill `docs/PRD.md` files that the intake gate requires (700) are
written in step 4 and point back to this pack PRD.

## Exit criteria

- Every proposed skill meets all eight slot-bar points on paper, including 2a.
- Every existing skill has a disposition.
- The seed record exists (step 3).
- The owner has answered every numbered decision; the answers are recorded in the PRD.
