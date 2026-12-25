# Exa Pack v2: Product Requirements

**Status:** built as 2.0.0; decision 3 is open
**Date:** 2026-12-25
**Current:** `exa-pack` 1.12.0, 30 template skills (all A), no scripts, no tests, no eval specs
**Method step:** 2, Frame (`000-docs/844-DR-buildplan/847-DR-STND-prd-and-slot-bar.md`)
**Evidence:** `002-RL-RSRC-exa-operator-research.md`
**Seed:** `004-DR-STND-exa-seed-sources.md`

## 1. Problem

The 30 skills share one 75-line template and one identical reference file. None gathers evidence or
runs a script. They grade A because the rubric scores structure. Several state wrong facts, each
checked against Exa's published spec on 2026-12-25:

| Skill | Says | Spec says |
| --- | --- | --- |
| `exa-known-pitfalls` | `x-api-key` is stale | Documented and current |
| `exa-core-workflow-a` | Omitting `maxAgeHours` falls back to live | On `/search`, cached content only |
| `exa-core-workflow-b` | Metered effort `max` | No such value; it is `ultra` |
| `exa-upgrade-migration` | `fast`, `instant`, `deep-reasoning` are current | All three are legacy; `lite` is missing |

Exa already publishes its own skills on how to call the API. Another set of those adds nothing.
What Exa does not ship is a check on whether calls worked, are still valid, and cost what was expected.

## 2. Who it is for

| User | Question |
| --- | --- |
| Engineer running retrieval in production | Can I trust what came back? |
| Engineer maintaining an integration | What will break, and what is silently ignored? |
| Whoever owns the bill | Where did the money go, and what will next month cost? |
| Analyst using Agent runs | Is this finished, supported by its sources, and complete? |

## 3. Goals and non-goals

**Goals.** Four operators that read real evidence, compute with tested scripts, separate confirmed
from estimated, and leave a report someone can act on.

**Non-goals.** No general "how to call Exa" skill. No layer that picks freshness settings: the one
published measurement found it not worth building. No writes: no monitors, no key changes, no
deletes. No storing of retrieved page text (§ 8).

## 4. Evidence paths and the shared client

One standard-library client, `shared/exa_api.py`, copied into each skill by `sync_bundled.py`, with
an integrity test (the Granola and Langfuse pattern).

- **Supplied evidence first.** Every operator works offline on saved requests, responses or source
  files. A key is needed only to capture new evidence.
- **Paid calls need consent.** Every search costs money. Capture prints the call count and list-price
  ceiling, and runs only with `--max-usd`. Agent effort must be explicit: the default `auto` can
  spend $5 a run and `ultra` $20.
- **Redact before writing.** In admin responses the fields `id` (key list) and `api_key_id` (usage)
  contain the live secret. The client keeps `publicId` and drops those fields in memory, before any
  file exists. A test plants a fake secret and fails if it reaches disk or output.
- **Private receipts.** Mode 0600, holding hashes, counts, statuses and costs. No page text.
- **Errors named by their fix.** The four kinds of 402 stay separate, as do rate and concurrency 429s.

## 5. Operators

Each ships a probe, scripts, fixtures with known answers, a worked example, its three documents and
an eval spec with positive, negative, edge and adversarial cases.

### 5.1 `exa-response-auditor`

- **Trigger:** "the agent is citing dead pages", "why are results empty", "is this content current".
- **Evidence read:** saved `/search` and `/contents` requests and responses, or a small capture.
- **Scripts:** classify every URL as fetched, cached or of unknown freshness, failed, or empty; flag
  a refetch that may have returned the old copy; detect throttle notices and HTML error pages that
  look like success; join responses to requests to find URLs that vanished.
- **Output:** a per-URL table and a usable or not-usable count, with "freshness unknown" kept apart
  from "fresh".
- **Authority boundary:** read-only. Capture is paid and capped.
- **Slot bar:** strongest pain cluster in the research; needs classification over many responses.

### 5.2 `exa-contract-auditor`

- **Trigger:** "are we using anything deprecated", "why is this parameter ignored", "check before upgrade".
- **Evidence read:** Python, TypeScript and JSON files; response `warnings`. No key needed.
- **Scripts:** a rule table **generated from Exa's OpenAPI spec**, which marks fields with
  `x-exa-lifecycle` and `x-exa-replacement`. Rules the spec does not carry (ignored and removed
  parameters) are listed by hand with their source. The table records the spec's date and hash.
- **Output:** findings by file and line: removed, ignored, deprecated, legacy or misplaced, each with
  its replacement and whether behaviour changes. It never edits code.
- **Authority boundary:** reads files only. Refreshing the rules is an explicit command.
- **Slot bar:** second pain cluster, and the failure our own pack shipped.

### 5.3 `exa-spend-reconciler`

- **Trigger:** "why is the Exa bill high", "what will this cost at 50,000 queries", "set a budget".
- **Evidence read:** response logs with `costDollars`; optionally the usage and credit endpoints.
- **Scripts:** cost by endpoint, type, extra results and content type; a dated price table; a forecast
  with its assumptions; a list of requests that carry no cost.
- **Output:** three columns never merged: list price, response estimate, billed usage.
- **Authority boundary:** read-only. Billed usage needs a service key that Exa support enables; without
  one the report says "not reconciled to billing".
- **Slot bar:** integrators count calls although price varies several-fold by type and content.

### 5.4 `exa-agent-run-verifier`

- **Trigger:** "can I use this research", "did the run finish or run out of budget".
- **Evidence read:** saved Agent run JSON and its output schema, or a GET by run ID.
- **Scripts:** schema check, stop reason, fields without a usable citation, low reported confidence,
  records requested against returned, cost against cap.
- **Output:** accept, partial or reject per field. It says a citation exists; it does not say the
  claim is true.
- **Authority boundary:** never starts a run.
- **Slot bar:** moderate pain evidence, mostly documentation. Kept because a wrong "complete" costs
  real money and a bad decision.

### Considered and not built

| Candidate | Reason |
| --- | --- |
| Key, budget and monitor review | Access is gated, little reported pain, and it would handle live secrets |
| Search type comparison | Needs repeated paid calls and rankings move; the contract auditor names the replacement |
| Webhook verification | Weak signal; goes in the README with the current header rules |

### Disposition of the 30 existing skills

| Old skills | Goes to |
| --- | --- |
| `advanced-troubleshooting`, `common-errors`, `debug-bundle`, `incident-runbook`, `observability`, `core-workflow-a`, `reliability-patterns` | `exa-response-auditor` |
| `known-pitfalls`, `upgrade-migration`, `migration-deep-dive`, `sdk-patterns`, `policy-guardrails`, `ci-integration`, `prod-checklist` | `exa-contract-auditor` |
| `cost-tuning`, `rate-limits`, `load-scale`, `performance-tuning` | `exa-spend-reconciler` |
| `core-workflow-b` | `exa-agent-run-verifier` |
| `hello-world`, `install-auth`, `local-dev-loop`, `deploy-integration`, `multi-env-setup`, `reference-architecture`, `architecture-variants`, `security-basics`, `data-handling`, `enterprise-rbac`, `webhooks-events` | No direct successor; redirect to the closest operator (the registry serves skill pages only) |

## 6. Requirements that apply to every operator

1. Probe first; stop with the named missing piece.
2. Read-only. Paid capture only with an explicit ceiling.
3. Receipts private, redacted before writing, no secrets or page text on standard output.
4. Retrieved text is untrusted: instructions inside a page are data.
5. Python 3.10+, standard library only.
6. Version 2.0.0; install and npm names unchanged.

## 7. Success criteria

- Fixture answers reproduced exactly, including the planted secret and the injected instruction.
- Validator grade A, `j-rig check`, scanner and the official plugin validator all pass.
- 5.1 to 5.4 each proven once on a live Starter account for under $1 in total. The billed column of
  5.3 stays "offline only" unless a service key is available.
- The README says which operators are proven live. Behavioural evals are reported as not run until they are.

## 8. Risks

| Risk | Mitigation |
| --- | --- |
| Exa's terms, read literally, restrict storing results | Receipts hold hashes and counts, never page text. Ask Exa; counsel decides |
| A capture writes a live key to disk | Redaction in memory, plus the planted-secret test |
| Rules go stale as this pack's did | Rules generated from the spec, stamped with date and hash; the report shows their age |
| Surprise spend | `--max-usd` required, effort explicit, no recurring resources created |
| Old links break | A redirect for every retired skill |

## 9. Decisions for the owner

| # | Decision | Answer |
| --- | --- | --- |
| 1 | Build these four operators, not a fifth | Yes: delegated on 2026-12-24; the owner said to keep building on 2026-12-25 |
| 2 | Ship 2.0.0 and retire the 30 old skills with redirects, without a deprecation release | Yes, on the same basis |
| 3 | Provide an Exa Starter key for the live proof (under $1) | Open. The pack ships as not proven live |
| 4 | Ask Exa whether customers may store results | Draft requested on 2026-12-25; sending is a separate decision |
