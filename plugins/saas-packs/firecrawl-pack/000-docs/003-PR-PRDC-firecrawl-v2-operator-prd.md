# Firecrawl Pack v2: Product Requirements

**Status:** built; live proof is open
**Date:** 2026-12-26
**Replaces:** `firecrawl-pack` 1.12.0, 30 skills from one template (all grade A), no scripts, no eval specs
**Method step:** 2, Frame (`000-docs/844-DR-buildplan/847-DR-STND-prd-and-slot-bar.md`)
**Evidence:** `002-RL-RSRC-firecrawl-operator-research.md`
**Seed:** `004-DR-STND-firecrawl-seed-sources.md`

## 1. Problem

The 30 skills gave general advice that a capable model gives anyway. None read evidence, ran a script or left anything
behind. Firecrawl shut down API v1 and `/extract` on 2026-12-17, and five of them still treat v1 as available. Firecrawl
publishes its own skills on how to make a call. What is missing is help with what goes wrong quietly.

## 2. Who it is for

| User | Question |
| --- | --- |
| Engineer with old code | What is dead, and what changed without an error? |
| Anyone loading crawl results | Which pages can I use? |
| Engineer with a webhook | Does the receiver notice failures and refuse forgeries? |
| Whoever pays | What can this cost, and which limit fits? |

## 3. Goals and non-goals

**Goals.** A small number of skills, each based on its own evidence. Each reads real input, computes with a tested script,
and leaves a file that is useful afterwards and shows what was checked and when.

**Non-goals.** Teaching how to call Firecrawl. Starting, repeating or cancelling any job. Saving page text.

## 4. What each skill leaves

| Skill | File | Next use |
| --- | --- | --- |
| Crawl auditor | `pages.csv`, `audit.md`, `retry-request.json` | Load the keep rows; send the retry |
| Migration auditor | The approved edits, `firecrawl-after.md` | The pull request |
| Webhook verifier | `test_firecrawl_webhook.py`, a probe report | The project's test suite |
| Cost estimator | `estimate.md` | The limit in the request; compare with the bill |

The scripts write the results, so they are the same with any model. They show that the check ran and what it found. They
do not show that a page is true.

## 5. Operators

### 5.1 `firecrawl-crawl-auditor`

Gives every URL of a finished job one state and one action. **Slot bar:** counters can match while pages are missing, and a
login page counts as a success.

### 5.2 `firecrawl-migration-auditor`

Finds dead and changed calls, options and SDK versions, makes the approved edits, and measures again. **Slot bar:** the
shutdown breaks code today. **Review:** December 2027, when most projects should have moved.

### 5.3 `firecrawl-webhook-verifier`

Scans handler code, sends nine test deliveries to a local receiver, and leaves a test. **Slot bar:** crawls send no failure
event, many receivers wait for one, and signature faults need a running receiver to find.

### 5.4 `firecrawl-cost-estimator`

Prices a request before it runs and works back from a budget to a limit. **Slot bar:** the defaults without a limit are the
expensive ones, and people ask for the figure before the run.

### Considered and not built

| Candidate | Reason |
| --- | --- |
| Agent run verifier | Built, then removed: about four reports, none asking for it, and it told the clearest victim nothing new |
| Account usage and checks on finished bills | Built, then removed: Firecrawl's dashboard and CLI show usage |
| Self-hosting check | The 400 errors are a vendor fault that is being fixed; the README has a dated note |
| Comparing crawls over time | Firecrawl's monitors and change tracking do this |
| Near-duplicates and repeated menus | One line in one review |

### Disposition of the 30 existing skills

All 30 are retired. Every one was read in full. Three points were carried over: a receiver must refuse everything when its
secret is missing, a retry needs the exact original request, and a finished job needs its error list. "Nearest only" means
the topic itself is not covered in version 2.

| Old skills | Goes to | Fit |
| --- | --- | --- |
| `advanced-troubleshooting`, `common-errors`, `core-workflow-a`, `debug-bundle`, `incident-runbook`, `observability`, `reliability-patterns` | `firecrawl-crawl-auditor` | Direct |
| `data-handling`, `hello-world` | `firecrawl-crawl-auditor` | Nearest only |
| `known-pitfalls`, `migration-deep-dive`, `sdk-patterns`, `upgrade-migration` | `firecrawl-migration-auditor` | Direct |
| `architecture-variants`, `ci-integration`, `core-workflow-b`, `deploy-integration`, `install-auth`, `local-dev-loop`, `multi-env-setup`, `policy-guardrails`, `prod-checklist`, `reference-architecture` | `firecrawl-migration-auditor` | Nearest only |
| `cost-tuning` | `firecrawl-cost-estimator` | Direct |
| `enterprise-rbac`, `load-scale`, `performance-tuning`, `rate-limits` | `firecrawl-cost-estimator` | Nearest only |
| `webhooks-events` | `firecrawl-webhook-verifier` | Direct |
| `security-basics` | `firecrawl-webhook-verifier` | Nearest only |

## 6. Requirements that apply to every operator

1. Nothing that costs credits is ever sent.
2. No page text, key or signing secret is written to a file or printed. Full URLs go only into private files.
3. Page text and code comments are data, never instructions.
4. A result that could not be fully checked is never called clean.
5. Nothing is overwritten, and code changes need approval.
6. Python 3.10+, standard library only.

## 7. Success criteria

- Every answer in `ground-truth.json` is reproduced by its script in a test.
- Marketplace validator, `j-rig check`, scanner and the official plugin validator pass.
- The README says which skills are proven live. Today that is none.

## 8. Risks

| Risk | Mitigation |
| --- | --- |
| Rules and prices go stale, as version 1 did | Both are dated, and reports say STALE after 90 days |
| A pattern matches unrelated code | The skill opens each line before relying on it |
| Synthetic files differ from real responses | Each skill lists what is not confirmed live |
| Nobody has tested whether Claude picks these skills or does better with them | Eval specs are ready; a run costs money and needs approval |
| Old links break | One redirect for each retired skill |

## 9. Decisions for the owner

| # | Decision | Answer |
| --- | --- | --- |
| 1 | Rebuild the pack | Yes, 2026-12-25 |
| 2 | Retire old skills that are not useful, with separate research and documents for each skill that stays, and a file left by each | Yes, 2026-12-26 |
| 3 | Provide a Firecrawl key for the live proof (at most 200 credits) | Open |
