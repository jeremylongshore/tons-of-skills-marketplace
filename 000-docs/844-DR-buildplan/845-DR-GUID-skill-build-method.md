<!-- doc-class: canonical -->

# 845-DR-GUID — How We Build a Skill Pack

**Status:** CANONICAL — the skill build method, linked from `STANDARDS.md § Canonical documents`
**Date:** 2026-12-15
**Applies to:** every skill or skill pack in the Tons of Skills marketplace: first-party plugins,
vendor packs under `plugins/saas-packs/`, and rebuilds of older template packs. Outside
contributors are held to the intake gate (700), not to this method.

This page is the method on one page. Each step has its own document in this folder with the rules,
the exit criteria and the template to fill in. Read the step document before doing the step.

## The steps

|   # | Step                          | Document                                                           | You are done when                                                                                                              |
| --: | ----------------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
|   1 | **Frame:** research           | [846-DR-STND-frame-research.md](846-DR-STND-frame-research.md)     | A dated research record cites primary sources, names the pain clusters and lists what only a live account can answer           |
|   2 | **Frame:** PRD and slot bar   | [847-DR-STND-prd-and-slot-bar.md](847-DR-STND-prd-and-slot-bar.md) | Every proposed skill passes the eight-point slot bar, every old skill has a disposition, and the owner has made the open calls |
|   3 | **Seed:** test and proof data | [848-DR-STND-seed-data.md](848-DR-STND-seed-data.md)               | A seed record says where fixture, eval and live-proof data comes from, and what the right answers are                          |
|   4 | **Build**                     | [849-DR-STND-build.md](849-DR-STND-build.md)                       | Every skill probes first, captures read-only to a private receipt, and hands every number to a tested script                   |
|   5 | **Prove**                     | [850-DR-STND-prove.md](850-DR-STND-prove.md)                       | The E1 checks pass, the live proof is recorded as a dated design record, and any E2 claim has a `forge_proofs` row             |
|   6 | **Release**                   | [851-DR-STND-release.md](851-DR-STND-release.md)                   | One pull request merged with `safe-merge`, projections regenerated, a Freshie run graded the new skills                        |
|   7 | **Operate**                   | [852-DR-STND-operate.md](852-DR-STND-operate.md)                   | A drift watch and a re-proof date exist, and retired skills redirect                                                           |

The packs built so far, measured against these steps:
[853-RA-REVW-reference-builds.md](853-RA-REVW-reference-builds.md).

Steps 1–2 are Frame, 3–5 are Build and Prove, 6–7 are Operate. That maps one to one onto the
Intent Solutions method (Frame, Build, Prove, Operate); the mapping is deliberate.

## Who owns what

This folder owns the order of work and the exit criteria. It cites the owners below and never
restates their rules; where this folder and an owner disagree, the owner wins and this folder is
corrected.

| Fact                                                                  | Owner                                                                             |
| --------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Required frontmatter, tier model, error versus warning                | [`SCHEMA_CHANGELOG.md`](../SCHEMA_CHANGELOG.md) § NON-NEGOTIABLES                 |
| Submission documents (PRD, ADR, one-pager) for a new plugin directory | [700](../700-DR-GUID-skill-submission-standard.md)                                |
| Evidence classes E0–E3 and what each may claim                        | [807](../807-DR-STND-evaluation-evidence.md)                                      |
| Certification gates G1–G10, E1–E6, tiers                              | [808](../808-DR-STND-certification-standard.md)                                   |
| CI gates and the release lane                                         | [727](../727-AT-ARCH-master-modernization-blueprint.md), `RELEASING.md`           |
| Evaluation semantics (adherence, correctness, detector quality)       | `intent-eval-lab` `000-docs/` (lab doc 123, the skill compliance pilot)           |
| Signed evaluation walkthrough                                         | `intent-eval-lab` `000-docs/` (lab doc 126)                                       |
| Document filing                                                       | [000-DR-STND-document-filing-system.md](../000-DR-STND-document-filing-system.md) |

## Templates

| Step                         | Template                                                                                            |
| ---------------------------- | --------------------------------------------------------------------------------------------------- |
| 1 Frame: research            | [`templates/operator-pack/research.md`](../../templates/operator-pack/research.md)                  |
| 2 Frame: PRD                 | [`templates/operator-pack/prd.md`](../../templates/operator-pack/prd.md)                            |
| 3 Seed                       | [`templates/operator-pack/seed-sources.md`](../../templates/operator-pack/seed-sources.md)          |
| 4 Build: per-skill documents | [`templates/skill-docs/`](../../templates/skill-docs/README.md) (PRD, ADR, one-pager), owned by 700 |

## Three rules that apply at every step

1. **Deterministic code holds every number.** A model may choose which script to run and explain
   its result; it never writes a count, a dollar amount or a percentage itself.
2. **Say what was read and when.** Every output names its evidence source, its window and whether
   the capture was complete. Missing evidence is reported as missing, never as zero.
3. **Claim only what the evidence class allows** (807). A grade is structural evidence. A live
   capture against a seeded account is a dated design record and stays E1. Only a recorded,
   hash-matched j-rig run is E2.

## Changing this method

Change a step document by pull request. When a build exposes a gap, fix the step document in the
same pull request as the build ("formulate while we build"). A new evidence class, a change to the
required fields or a change to the CI gates is not made here; it goes to its owner above.

## History

Doc 843 (the operator skill standard, 2026-12-15) was the first collection of these rules. Its
content moved into steps 2, 4 and 6 and into 853; 843 is now a pointer to this page.
