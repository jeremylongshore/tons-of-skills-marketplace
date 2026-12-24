<!-- doc-class: canonical -->

# 848-DR-STND — Step 3, Seed: Test and Proof Data

**Status:** Active — step 3 of the skill build method ([845](845-DR-GUID-skill-build-method.md))
**Date:** 2026-12-15
**Template:** [`templates/operator-pack/seed-sources.md`](../../templates/operator-pack/seed-sources.md)

## Purpose

A skill can only be shown to be right if someone knows the right answer in advance. This step
decides, before any code is written, where every pack gets the data its tests, its evaluations and
its live proof run against, and what the correct answers on that data are.

No pack ships without a seed record.

## The three tiers

| Tier                        | What it is                                                                                                                                   | Committed?                                             | Used by                                                    |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ | ---------------------------------------------------------- |
| **1. Synthetic fixtures**   | Data we write, shaped exactly like the documented API responses or files, with answers planted on purpose                                    | Yes, labelled synthetic                                | Script tests (CI), eval-spec cases                         |
| **2. Public datasets**      | Data published by someone else under terms that allow our use (for example SEC EDGAR filings)                                                | Cited, not copied unless the licence allows it         | Worked examples, eval cases, live proof                    |
| **3. Seeded live accounts** | A real account, trial, sandbox or self-hosted instance that we load with tier 1 or tier 2 data through the product's own import or SDK paths | Never; only the seed script and the receipt hashes are | Live proof (step 5), answering the research open questions |

## Rules

1. **The seed is chosen so the evals know the right answer.** Every fixture and every seeded
   account has a ground-truth file listing what a correct run must find: the planted decision, the
   cost total, the misconfigured permission, the circular reference. Eval cases cite those answers.
2. **Committed fixtures are synthetic and say so.** Each fixture file, or the folder's README,
   states that it is synthetic. Values that would look real (names, companies, amounts) are
   obviously invented or marked `SYNTHETIC`.
3. **No real customer data, ever.** Not in fixtures, not in eval specs, not in receipts, not in a
   design record. A live proof that touched a customer system records only hashes and counts.
4. **Public data is cited with its source and terms.** The seed record names the dataset, the URL,
   the retrieval date and the licence or terms that allow the use. If the terms are unclear, the
   data is not used.
5. **Seeded accounts are ours and are loaded only with tier 1 or tier 2 data.** Prefer, in order: a
   self-hosted instance (free, fully controlled), a vendor sandbox or trial, then a paid seat. Record
   the plan, its cost and who pays for it. Turn off any vendor setting that would let seeded data be
   used for training when the plan allows it.
6. **Seeding is a script, not a session.** The seed record names the script (or the exact commands)
   that loads the account, so the proof can be repeated. Seed scripts that write to a vendor account
   are never run in CI.
7. **Fields not yet confirmed live are marked.** Fixtures built from documentation carry a note on
   every field a live account has not yet confirmed. Step 5 removes the note once a capture confirms
   it.
8. **The seed answers the research open questions.** Each open question from step 1 maps to a seed
   tier that can answer it, or is recorded as unanswerable before release.

## The seed record

One per pack, filed as the next numbered record in the pack's `000-docs/` (`DR-REFF`, with
`git add -f`). It contains: the tier 1 fixture inventory with ground-truth answers; any tier 2
dataset with source, date and terms; the tier 3 account (type, plan, cost, owner, seed script,
training opt-out); the mapping from research open questions to tiers; and what is still missing.

## Seed records for current packs (2026-12-15)

Labels follow the company convention: **Existing** (in the repository today), **Proposed** (planned,
not started).

| Pack                  | Fixtures and evals                                                                                           | Live proof                                                                                                                                                                                                          |
| --------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Granola               | **Proposed:** synthetic meeting transcripts with planted decisions, owners and due dates as ground truth     | **Proposed:** one Business seat ($14 per user per month, Granola research § 4); load the same transcripts through `POST /v1/transcript-imports` (personal keys only, research § 2) so live evals have known answers |
| Langfuse              | **Existing:** synthetic receipts under the pack's root test suites                                           | **Proposed:** a self-hosted Langfuse instance seeded with SDK-generated traces, prompts and one experiment; no vendor account                                                                                       |
| Excel LBO             | **Existing:** `assets/example-inputs.json`, every value marked `SYNTHETIC` or an assumption with a rationale | **Proposed:** SEC EDGAR filings for one public company as sourced inputs (public data, cited)                                                                                                                       |
| Databricks, Snowflake | **Existing:** pack fixtures                                                                                  | Trial access researched; no seeded account recorded yet                                                                                                                                                             |

## Exit criteria

- The seed record exists and the PRD points to it.
- Every eval case planned for step 5 has a ground-truth answer in tier 1 or tier 2 data.
- The live-proof account is identified with its cost, or the PRD records which operators ship
  offline-only and says so in the README.
