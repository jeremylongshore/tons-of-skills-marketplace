# Langfuse v2 Operator Portfolio Decision

**Decision:** accepted; shipped as 2.0.0 in #1764 (2026-10-24), extended by 2.1.0
**Owner:** marketplace CTO
**Standard:** [`000-docs/843-DR-STND-operator-skill-standard.md`](../../../../000-docs/843-DR-STND-operator-skill-standard.md)

This record moves the value decision and restoration boundary out of the README, where they
crowded out usage. The text below is the 2.0.0 decision as shipped, unchanged except for headings.

## Value decision and validation status

The baseline reviewed all 24 entrypoints and all 11 supporting implementation references at Git `280c69f94a7a06f3247c74f6f93daf5cd68644ac`, pack tree `6d23ee7fffa6c6bd845b1e03a4930e59082fa8aa`. Immutable Freshie run 139 graded that historical 24-skill portfolio at mean 86.7, with 14 below A. That result is historical and does not grade or certify this replacement.

Keep the Langfuse capability and consolidate around distinct operator decisions. The old slots repeated setup/tutorial/checklist material and contained unsupported current SDK calls, incomplete exports presented as complete, a business-callback retry fallback, partial secret redaction, unsafe cost totals and an incorrect webhook envelope/signature recipe. No adoption or market-demand study is claimed. Five follows the different evidence/decision contracts; it is not a target to be padded back to 24.

Static schema/rubric validation, deterministic fixture tests, SDK contract checks and Freshie inventory grading are different evidence planes. Evaluation specs describe proposed behavioral cases; their presence does not mean paid/live evaluation ran. No helper result certifies live service health, model quality, billing, anonymization, deletion, security or DoD compliance. The source-stable replacement needs its own immutable Freshie cohort before release review; never overwrite run 139 or hand-edit grade exports.

## Exact restoration and distribution boundary

The full pre-rebuild source remains recoverable from Git `280c69f94a7a06f3247c74f6f93daf5cd68644ac`, path `plugins/saas-packs/langfuse-pack/`. For offline inspection:

```sh
git archive --format=tar --output=langfuse-pre-v2.tar 280c69f94a7a06f3247c74f6f93daf5cd68644ac plugins/saas-packs/langfuse-pack
```

A rollback is a normal reviewed restoration of that exact source, reversal of only this migration's 24 redirect entries, restoration of pack metadata, and canonical regeneration of catalog/package/curated/evaluation projections. Preserve unrelated work and history; do not force-push or restore old grade claims as if they applied to new source.

At assessment, Git plugin/catalog version was 1.17.0, tracked generated npm manifest was 1.0.6, and the registry's latest published `@intentsolutionsio/langfuse-pack` artifact was 1.0.1 (24 skills, published 2026-06-08). Its registry SHA-512 was verified independently; archive SHA-256 was `9e49929e39113d0bfacf451ec030b1f18c4b64eaf43822033df3d872b2773b04`. Do not imply 1.17.0 was published. Version 2.0.0 here is the prepared source migration; publication is a separate release state, with no manual npm publish or unpublish performed by this rebuild.

## 2.1.0 amendment (2026-12-15)

A review against the operator skill standard found every operator failed rule 2a: each analysed a
hand-built receipt without showing how to collect the evidence. 2.1.0 adds a read-only capture step
to each operator, built on one shared client (`shared/langfuse_api.py`, bundled into each skill as
`scripts/langfuse_api.py`), and rewrites the instructions as concrete steps. The five-operator
portfolio, its boundaries and its outputs are unchanged. The replacement cohort that 2.0.0 said it
still needed was graded when #1764 merged (A92 to A94 per skill, `freshie/grades.csv`). See
[`003-RA-REVW-operator-standard-conformance.md`](003-RA-REVW-operator-standard-conformance.md).
