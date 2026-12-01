<!-- doc-class: canonical -->

---

filing_code: DR-GUID-SKILL-SUBMISSION-STANDARD-2026-07-07
date: 2026-07-07
status: active
scope: The tiered submission-documents standard + issue-before-PR intake for every plugin/source submission — external and Intent Solutions' own
related:

- templates/skill-docs/ (the four fill-in templates + tier matrix)
- 000-docs/698-TQ-SECU-external-sync-threat-model.md (threat model for synced sources)
- 000-docs/699-DR-GUID-external-source-vetting-playbook.md (source vetting procedure)
- STANDARDS.md (8-field marketplace frontmatter rubric)
- "GitHub issue #984 — marketplace quality pipeline umbrella"

---

# Skill Submission Standard (tiered documents + issue-before-PR)

## Purpose

The marketplace already gates _validity_ (validators, security scan, 8-field frontmatter).
This standard gates _value_: every submission arrives with just enough written proof that
the problem is real, the design was deliberate, and the claim matches the tier. The
documents are a filter that helps contributors sharpen a submission — not a wall that
rejects them.

## 1. Issue-before-PR (required)

Every plugin/source submission **starts as a GitHub issue** using the
[plugin-submission template](../.github/ISSUE_TEMPLATE/plugin-submission.yml), which
captures the PRD-level answers (problem, target users, success criteria, top functional
requirements) up front. The PR must link that issue (`Closes #N` / `Refs #N`).

A PR that arrives without a linked submission issue is not rejected — it gets a comment
asking for one, and review pauses until it exists. (Decision: Jeremy, 2026-07-07.)

## 2. Tier → required documents

Templates: [`templates/skill-docs/`](../templates/skill-docs/). Docs live in the plugin
directory as `docs/PRD.md`, `docs/ADR.md`, etc. The same matrix applies to Intent
Solutions' own skills.

| Tier                                       | What it covers                                   | Required docs                                                                        |
| ------------------------------------------ | ------------------------------------------------ | ------------------------------------------------------------------------------------ |
| **Micro-skill**                            | a single command or skill, no scripts            | `PRD.md` (short form OK)                                                             |
| **Standard plugin**                        | skills plus scripts/commands                     | `PRD.md` + `ADR.md`                                                                  |
| **Pack / flagship / featured / paid-tier** | multi-skill packs, featured picks, anything sold | `PRD.md` + `ADR.md` + `ONE-PAGER.md` (+ `CFO-ONE-PAGER.md` where money is the pitch) |

Enforced in CI: the `check-submission-docs` gate (`scripts/check-submission-docs.mjs`,
blocking via `ci-required`) fails a PR that adds a new plugin directory without its
tier's documents; external mirrors (`.source.json`) are exempt — their docs live
upstream. `CFO-ONE-PAGER.md` stays review-enforced (the gate cannot judge "money is
the pitch" deterministically).

## 3. Eligibility: listing vs featuring

- **Listing** (in the catalog): a valid plugin, an honestly declared tier with the
  matching docs, and — for synced sources — the source vetted per the
  [external-source vetting playbook (699)](699-DR-GUID-external-source-vetting-playbook.md).
- **Featuring** (spotlight, homepage, Hall of Fame): A-grade at marketplace tier
  (8-field frontmatter per [STANDARDS.md](../STANDARDS.md)) **plus** the full doc set
  for the pack/flagship tier **plus** an editorial pick. Featuring is earned, and we
  help authors earn it (see the rubric below).

## 4. Sync-model rubric (case-by-case, the curation doctrine)

How an external plugin's quality improvements flow is decided per source, not by one
global policy:

| Situation                                                                    | Model                                                                                |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| Responsive maintainer + thin consumer                                        | **Upstream PR** they own and merge; mirror stays SHA-pinned via `sources.lock.json`  |
| We're featuring it / our name is on its quality / maintainer slow-or-unknown | **Mirror + `curated: true`** — we harden our copy, frozen from sync, author credited |
| Full adoption (we take over maintenance)                                     | **Vendor** into this repo                                                            |

The upstream PR is **always a courtesy, never a blocker** — a stalled or silent upstream
never delays listing or featuring. Curated copies are **frozen by design** — the sync engine
writes no files to a `curated:` source, so an upstream security fix reaches a frozen copy only
through a deliberate, human-reviewed re-baseline (`--relock` after review), never automatically.
(Corrected 2026-08-19, E4.1: the earlier "periodic reconcile" wording promised an automatic
backport job that does not exist and would contradict the freeze.)

## 5. Canonical sources (cited, not restated)

- [698 — external-sync threat model](698-TQ-SECU-external-sync-threat-model.md): what the
  machine layers can and cannot prove about synced content.
- [699 — external-source vetting playbook](699-DR-GUID-external-source-vetting-playbook.md):
  the human procedure for listing, reviewing, and suspending sources.
- [STANDARDS.md](../STANDARDS.md): the 8-field marketplace frontmatter rubric and where
  the machine-readable source of truth lives.

## 6. Operator / forge documentation extension

For Intent Solutions operator/forge packs, use the conditional extension in the
existing PRD and ADR templates. Every user story and functional requirement keeps
its pain-catalog source ID, acceptance result, exact eval-spec criterion and supporting fixture or manual
check. Missing historical sources or unimplemented criteria remain unknown
with an owner; a plausible story is not a recovered research record. Record actual
evidence separately for static validation, offline contracts, model behavior and
live operation. See the certification authority in [STANDARDS.md](../STANDARDS.md).

The architecture record maps requirements to components and trust boundaries,
justifies scoped tools, defines L1/L2/L3 disclosure and evaluation hooks, and keeps
safety limits at every supported detail level. Surfaces require primary sources;
`[UNVERIFIED - needs doc cite]` marks unresolved endpoints or platform behavior and
holds them out of executable examples. This extension does not authorize account
access, billable operations, behavioral evaluation or release.

The canonical home remains `templates/skill-docs/` in this repository. Skill
Creator scaffolds from self-contained generated copies of those templates, checked
by the existing submission-documents CI job. Existing skill `ARD.md` records may
retain their filename; new submission files follow the tier table's `ADR.md` path.
This extension does not change the tier matrix or turn the document-presence gate
into substantive, behavioral or production certification. CoreWeave's historical
PRD/ARD and pain/eval reconciliation remains per-skill work, not completed by
shipping these templates.
