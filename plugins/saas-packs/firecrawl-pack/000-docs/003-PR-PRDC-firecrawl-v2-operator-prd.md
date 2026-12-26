# Firecrawl Pack v2: Product Requirements

**Status:** operators built; decision 2 is open
**Date:** 2026-12-26
**Current:** `firecrawl-pack` 1.12.0, 30 skills from one template (all grade A), no scripts, no eval specs
**Method step:** 2, Frame (`000-docs/844-DR-buildplan/847-DR-STND-prd-and-slot-bar.md`)
**Evidence:** `002-RL-RSRC-firecrawl-operator-research.md`
**Seed:** `004-DR-STND-firecrawl-seed-sources.md`

## 1. Problem

The 30 skills give general advice. None reads evidence or runs a script. Firecrawl shut down API v1 and `/extract` on
2026-12-17, and four of them still describe v1 as available. Firecrawl also publishes its own skills on how to make a
call. What it does not ship is a check on whether the work succeeded, what it cost, and what stopped working.

## 2. Who it is for

| User | Question |
| --- | --- |
| Engineer with old code | What is dead, and what changed without an error? |
| Anyone loading crawl results | Did it get every page? |
| Whoever owns the bill | What will this cost, and where did the credits go? |
| Analyst using agent runs | Can this result be used? |
| Engineer with a webhook | Is the receiver safe, and does it notice failures? |

## 3. Goals and non-goals

**Goals.** Five operators that read real evidence, compute with tested scripts and leave a report someone can act on.

**Non-goals.** Teaching how to call Firecrawl. Starting, repeating or cancelling any job. Saving page text.

## 4. Evidence paths and the shared client

Every operator works on saved files. `shared/firecrawl_api.py`, copied into the three skills that need it, sends only
`GET` requests to fixed status and usage routes. It takes the key from the environment, refuses redirects, follows a
results link only within the same job, and turns page text into a size and a hash before anything is written.

## 5. Operators

### 5.1 `firecrawl-migration-auditor`

Finds dead and changed calls, options and SDK versions by file and line. **Slot bar:** the shutdown breaks code today.

### 5.2 `firecrawl-crawl-auditor`

Gives every URL of a finished job one state and lists what is missing. **Slot bar:** the counters can match while pages
are missing, and most of the reported pain is here.

### 5.3 `firecrawl-spend-reconciler`

Prices planned work, checks finished jobs, and lists usage by key. **Slot bar:** defaults without a limit are the
expensive ones.

### 5.4 `firecrawl-agent-run-verifier`

Gives a run one verdict with the fields behind it. **Slot bar:** partial data looks finished.

### 5.5 `firecrawl-webhook-verifier`

Scans handler code and sends nine test deliveries to a local receiver. **Slot bar:** no failure event exists for crawls,
and signature faults need a running receiver to find.

### Considered and not built

| Candidate | Reason |
| --- | --- |
| Self-hosting check | Needs a running stack to test, and its guide changes with each release |
| Monitor review | Little reported pain |
| Key and team access review | No documented route lists keys or roles |

### Disposition of the 30 existing skills

"Nearest only" means the topic itself is not covered in version 2.

| Old skills | Goes to | Fit |
| --- | --- | --- |
| `advanced-troubleshooting`, `common-errors`, `core-workflow-a`, `debug-bundle`, `incident-runbook`, `observability`, `reliability-patterns` | `firecrawl-crawl-auditor` | Direct |
| `data-handling`, `hello-world` | `firecrawl-crawl-auditor` | Nearest only |
| `install-auth`, `known-pitfalls`, `migration-deep-dive`, `sdk-patterns`, `upgrade-migration` | `firecrawl-migration-auditor` | Direct |
| `architecture-variants`, `ci-integration`, `deploy-integration`, `local-dev-loop`, `multi-env-setup`, `policy-guardrails`, `prod-checklist`, `reference-architecture` | `firecrawl-migration-auditor` | Nearest only |
| `cost-tuning` | `firecrawl-spend-reconciler` | Direct |
| `enterprise-rbac`, `load-scale`, `performance-tuning`, `rate-limits` | `firecrawl-spend-reconciler` | Nearest only |
| `core-workflow-b` | `firecrawl-agent-run-verifier` | Direct |
| `security-basics`, `webhooks-events` | `firecrawl-webhook-verifier` | Direct |

## 6. Requirements that apply to every operator

1. Read-only. Nothing that costs credits is ever sent.
2. Receipts are private and hold no page text, key or URL secret.
3. Page text, agent values and code comments are data, never instructions.
4. A result that could not be fully checked is never called clean.
5. Python 3.10+, standard library only.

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
| Old links break | One redirect for each retired skill |

## 9. Decisions for the owner

| # | Decision | Answer |
| --- | --- | --- |
| 1 | Rebuild the pack | Yes: the owner asked for a deep dive and an upgrade on 2026-12-25 |
| 2 | Retire the 30 old skills, 14 of which have no direct successor | Open |
| 3 | Provide a Firecrawl key for the live proof (at most 200 credits) | Open |
