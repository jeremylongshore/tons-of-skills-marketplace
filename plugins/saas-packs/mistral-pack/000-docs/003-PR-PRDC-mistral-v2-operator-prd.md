# Mistral Pack v2: Product Requirements

**Status:** APPROVED 2026-12-16 (owner answers in § 11)
**Date:** 2026-12-16
**Current:** `mistral-pack` 1.14.0, 24 skills (Freshie grades A94 to A100, catalog score 97 grade A
dated 2026-09-12), 0 scripts, 2 root test files that pin the template
(`tests/test_mistral_pack_contract.py`, `tests/test_mistral_skill_security.py`), 0 eval specs
**Method step:** 2, Frame: PRD and slot bar (`000-docs/844-DR-buildplan/847-DR-STND-prd-and-slot-bar.md`)
**Evidence:** [`002-RL-RSRC-mistral-operator-research.md`](002-RL-RSRC-mistral-operator-research.md)
**Seed:** [`004-DR-STND-mistral-seed-sources.md`](004-DR-STND-mistral-seed-sources.md)

Labels: **Existing** (true in the repository or the vendor's docs today), **Proposed** (this PRD's
plan, not built), **Unknown** (not settled by any source read).

## 1. Problem

**Existing (measured 2026-12-16 in this worktree):**

- All 24 `SKILL.md` files are exactly 74 lines with the same 12-section skeleton. The "Tool
  Discipline" and "Resources" sections are byte-identical across all 24.
- There are 0 fenced code blocks, 0 scripts, 0 `eval-spec.yaml` files, 0 worked examples and 0
  per-skill `docs/` files. Each skill has one reference, `references/official-docs.md`, a link list
  stamped "Reviewed: 2026-09-12". The pack had no `000-docs/`, `CHANGELOG.md` or `LICENSE` before
  this record set.
- Every skill allows only `Read, Glob, Grep, Write, Edit`. With no `Bash`, no skill can run a probe
  or a capture, so none can meet slot-bar rule 2a.
- Facts are stale in places: four skills (`rate-limits`, `common-errors`, `multi-env-setup`,
  `incident-runbook`) say rate limits are Workspace-shared; Mistral's docs now put rate limits at
  the Organization level and only spending limits per Workspace (research § 4). The ZDR exclusion
  list in `data-handling` and `security-basics` lacks Vibe Work, Chat and Studio Observability
  traces and ignores `/v1/responses` (research § 4).
- The A grades measure structural completeness. Against the slot bar, no skill meets rules 2a, 3,
  6 or 8; 21 meet rule 5 on paper and 3 (`data-handling`, `debug-bundle`, `local-dev-loop`) are
  partial because they never state rollback; rules 1, 2, 4 and 7 are partial at best (§ 5.6).
- The legacy generator can bring the template back: `plugins/saas-packs/skill-databases/mistral/`
  still exists and `plugins/saas-packs/scripts/generate-skill-db.py` has no `mistral` retirement
  entry (it has one for `langfuse`).

**Why that is not enough:** a person facing a real Mistral decision (a 402 in production, Codestral
retiring in two weeks, an unexplained bill, orphaned batch files, a ZDR question from security) gets
policy prose and no way to collect or compute the answer.

## 2. Who it is for

- **Runs the skills:** the engineer or platform owner responsible for an application that calls the
  Mistral API (directly, through the SDKs, or through an OpenAI-compatible client pointed at
  Mistral), with read access to the codebase and, optionally, a Mistral API key.
- **Receives the output:** the on-call lead (triage packet), the engineering manager planning a
  migration (drift report), finance or the budget owner (spend report), and the security or privacy
  reviewer (data-boundary report).

## 3. Goals and non-goals

**Goals (Proposed):**

1. Five operator skills, each built around one decision, each with a probe, a read-only capture
   recipe, deterministic tested scripts, a reviewed artifact with a worked example, and eval cases.
2. Every number in a report is computed by a script from captured or supplied evidence, never
   estimated by the model.
3. Every operator works offline on supplied evidence (code, logs, exports) and states plainly which
   parts needed a key that was absent.
4. Every one of the 24 current skills has a disposition and a redirect.

**Non-goals:**

- No call that costs money or changes state: no completions, embeddings, OCR, moderation, audio,
  batch submission or cancellation, file upload or deletion, model update or archive, key creation
  or revocation (`POST /v1/api-keys/self-revoke` is named as forbidden).
- No fine-tuning operator: the API is deprecated with no replacement (research § 2).
- No SDK wrapper, hello-world, checklist, architecture essay or static limit table.
- No fixes for SDK or model bugs (research clusters 3, 4, 5, 15); the operators classify symptoms
  and flag affected versions.
- No custom MCP server.

## 4. Evidence paths and the shared client

**Proposed:** one shared client, `shared/mistral_api.py`, bundled byte-identical into each skill as
`scripts/mistral_api.py` by `shared/sync_bundled.py`, following the Langfuse 2.1.0 pattern
(`plugins/saas-packs/langfuse-pack/shared/langfuse_api.py`).

- **Standard mode:** GET only; HTTPS only; host allowlist `api.mistral.ai`, `api.eu.mistral.ai`,
  `api.us.mistral.ai`; path allowlist `/v1/models`, `/v1/models/{id}`, `/v1/batch/jobs`,
  `/v1/batch/jobs/{id}`, `/v1/files`, `/v1/files/{id}`, `/v1/billing/subscription`,
  `/v1/billing/budget`, `/v1/billing/spending-limits/me`, and the beta read paths for agents,
  conversations and libraries listed in research § 2. Bearer key from `MISTRAL_API_KEY`, never from
  an argument.
- **Admin mode:** a separate entry with `x-api-key` from `MISTRAL_ADMIN_API_KEY`, path allowlist
  `/v1/admin/usage`, `/v1/admin/spend-limit`, `/v1/admin/rate-limit`, `/v1/admin/users`,
  `/v1/admin/roles`. When the variable is absent it reports `enterprise_admin_key_absent` and the
  operator continues on its non-Enterprise path.
- **Public mode:** unauthenticated GET of `https://status.mistral.ai/api/v2/summary.json` and
  `/api/v2/incidents.json`.
- **Common behaviour:** bounded retries honouring `Retry-After`; records whatever `x-ratelimit-*`
  headers a response carries, and records "no rate-limit headers observed" as a named state when
  none come back (which headers appear on a 200, per endpoint, is Unknown: research Q3); fixed, secret-free error codes that map Mistral's documented HTTP status and
  `code` values (research § 3) to a named missing piece (for example `402/2314 → no API budget:
  enable pay-as-you-go or Pro`).
- **Probe (Step 1 of every operator):** `--probe-only` calls `GET /v1/models` with the standard key
  and, if an admin key is set, the one admin endpoint that operator actually reads (spend forensics:
  `GET /v1/admin/usage` for the current month; data-boundary Enterprise section:
  `GET /v1/admin/users`), then stops with exactly what is missing: no key, invalid key (401), no
  API budget (402/2314), org inactive (403/2305), no admin key, or admin key without access to that
  endpoint. Whether `GET /v1/models` answers on a Free-mode key is open question 1.

| Operator | Primary access path | Works without a key? |
| -------- | ------------------- | -------------------- |
| drift auditor | Code scan + `GET /v1/models` | Yes, against the dated deprecation reference table |
| failure triage | Supplied logs + status JSON + `GET /v1/models` headers | Yes (status JSON is public) |
| spend forensics | Admin API usage (Enterprise) or Admin Panel export + application usage logs | Yes, on supplied logs (estimates only); confirmed totals need an admin key, or an export whose format is Unknown (Q11) |
| batch and file reconciler | `GET /v1/batch/jobs`, `GET /v1/files`, beta list reads | Only on supplied captures |
| data-boundary auditor | Code scan + `GET /v1/files` + `GET /v1/models` | Yes for the code scan |

## 5. Operators

### 5.1 `mistral-model-sdk-drift-auditor`

- **Trigger:** a model retirement notice (Codestral 25.08 retires 2026-12-31), an SDK major
  (Python 3.0.0, TS 4.0.0), a supply-chain advisory (MAI-2026-002), or a "what breaks if we upgrade"
  question.
- **Evidence read:** the application repository (read-only `rg` over source and lockfiles: model
  ID strings, `-latest` aliases, `mistralai` and `@mistralai/mistralai` pins and hashes, import
  style `from mistralai import` vs `from mistralai.client import`, legacy `MistralClient`,
  removed chat tools `code_interpreter`/`web_search`, pending-deprecation `client.beta.agents` and
  `client.beta.conversations` (announced as about to be deprecated, no date; research § 2), `safe_prompt`, `mistral-moderation-2411`, fine-tuning calls, OpenAI
  clients with a Mistral base URL); `GET /v1/models` for live `deprecation` and
  `deprecation_replacement_model`; a dated reference table of retirement dates and SDK breaking
  changes built from research § 2 and § 4.
- **Scripts:** `scan_repo.py` (finds and classifies each usage), `classify_drift.py` (joins usages
  to the reference table and live model list; computes days to retirement from a supplied
  as-of date; flags every MAI-2026-002 compromised version: PyPI `mistralai` 2.4.6; npm
  `@mistralai/mistralai` 2.2.2–2.2.4, `@mistralai/mistralai-azure` and `@mistralai/mistralai-gcp`
  1.7.1–1.7.3; research § 5), `render_report.py`.
- **Output:** a drift report: one row per finding with file and line, current value, status
  (retired, retiring with date, deprecated, pending deprecation, alias-at-risk, breaking-SDK-change,
  compromised version), the documented replacement or the explicit value "no documented
  replacement" (Codestral 25.08 has none listed; research § 4), and the source (live `/v1/models` or reference table with
  its date). Confirmed (live API or lockfile fact) is separated from at-risk (alias that may move).
  An edge eval case covers a retiring model with no documented replacement.
- **Time-bound example:** Codestral 25.08 retires 2026-12-31, 15 days after this PRD. If the pack
  ships after that date the trigger example is stale: the example and its fixture must be re-dated
  (retired, not retiring) before release.
- **Authority boundary:** reads code and GETs models. No edits, no dependency changes, no calls to
  the retired models to "test" them. Rollback: nothing to roll back.
- **Slot bar:** 1 retirement or SDK upgrade trigger. 2 reads code and live models, marks the
  reference table's date and flags it stale after 30 days. 2a gives the `rg` patterns, the probe and
  `GET /v1/models`. 3 three tested scripts. 4 live or lockfile facts versus alias risk. 5 read-only,
  stated. 6 drift report with a worked example. 7 references: lifecycle policy, deprecation table,
  SDK migration notes, advisories. 8 eval cases in the seed record.

### 5.2 `mistral-failure-triage`

- **Trigger:** errors or 429s from Mistral in production, a latency spike, or an incident page.
- **Evidence read:** supplied application logs or captured responses (status, `code`, headers,
  timestamps, model); `status.mistral.ai/api/v2/summary.json` and `incidents.json`; one
  `GET /v1/models` to confirm the key's state and record any `x-ratelimit-*` headers it returns
  (Unknown whether `/v1/models` carries them: research Q1, Q3; the probe reports "no rate-limit
  headers observed" as a named state).
- **Scripts:** `classify_errors.py` (maps each response to the documented cause: 401 invalid key,
  402/2314 no budget, 402/2308 credits depleted, 402/2300 overage cap, 402/2309–2313 named spending
  limit, 402/2302 payment failure, 402/2304 Vibe budget, 402/2306 no plan, 403/2305–2307, 429/1300 own
  limit vs 429/3505 or 3801 (`backend_out_of_capacity`) and 503/3505 or 3801
  (`internal_server_error`) provider capacity, 400/1500 (`invalid_model`) unknown or retired model,
  400/3730 OCR page limit; 400/3740 is classed as "issue-reported, undocumented"); `window_stats.py` (counts per class
  and model over the window, peak rate, share of errors overlapping a status incident);
  `redact_bundle.py` (allowlist-only support bundle, no prompts, completions or keys);
  `render_packet.py`.
- **Output:** a triage packet: error classes with counts, the first occurrence, whether each class
  is ours (limit, budget, key, retired model) or Mistral's (capacity, incident), the next action
  per class, and a redacted support bundle. Confirmed classifications (documented code present) are
  separated from inferred ones (status only, no code).
- **Authority boundary:** read-only. Does not raise limits, top up credits, rotate keys or retry
  traffic. Rollback: none needed.
- **Slot bar:** 1 incident trigger. 2 supplied logs plus live status, with the status snapshot time.
  2a gives the probe, the status JSON URL and a log-extraction recipe (fields to export). 3 tested
  classifier and statistics. 4 coded versus inferred causes. 5 stated. 6 packet with worked example.
  7 error glossary, rate-limit and billing references. 8 eval cases including the Free-mode
  `x-ratelimit-limit-req-minute: 0` trap, which is detectable only from supplied chat-completion
  response logs (the docs show it on main chat models), not from the probe.

### 5.3 `mistral-spend-forensics`

- **Trigger:** an unexpected bill, the 80% credit email, a 402/2308, or a budget review.
- **Evidence read:** Enterprise: `GET /v1/admin/usage?month=&year=&workspace_id=` and
  `/v1/admin/spend-limit`. Non-Enterprise: the beta billing reads (if open question 2 confirms they
  work) and a supplied Admin Panel usage export (format Unknown, Q11; no documented export steps). Always: application-side usage logs (`usage` token
  counts, `usage_info.pages_processed`, model, batch flag, cached tokens, workspace or key label).
  A dated price table from the docs pricing page.
- **Scripts:** `load_usage.py` (normalises admin, export and log inputs), `price_usage.py` (prices
  application logs at the dated table, applying batch 50% and cached-input rates), `reconcile.py`
  (compares priced logs with the provider total per category and month; reports the unexplained
  gap), `rank_drivers.py`, `render_report.py`.
- **Output:** a spend report: provider-confirmed totals (from the admin API; from an export only
  once Q11 documents its format; from a supplied invoice total otherwise), estimated
  totals (from logs times list prices, labelled with the price page and date, and the Large price
  conflict noted), the gap, ranked drivers (model, workspace, endpoint, retired-model reroutes), and
  savings hypotheses (batch eligibility, cache, smaller model) labelled as hypotheses.
- **Authority boundary:** read-only. Does not change spending limits, overage caps, plans or
  credits. Rollback: none needed.
- **Slot bar:** 1 bill or budget trigger. 2 provider and application evidence, says which is absent.
  **2a Partial:** it gives the admin calls (Enterprise), the probe on `GET /v1/admin/usage` and the
  log fields, but the non-Enterprise confirmed-total path has no known capture recipe: the export
  format and steps are Unknown (Q11) and the beta billing reads are Unknown (Q2). Without an admin
  key the operator yields log-priced estimates plus the gap to a supplied invoice total, labelled
  as such. This fails 847's "all eight points" exit criterion until Q11 or Q2 resolves, or owner
  decision 1 narrows the operator (option b2). 3 tested pricing and reconciliation. 4 confirmed totals
  versus estimates versus hypotheses. 5 stated. 6 report with worked example. 7 pricing, usage-limit
  and billing references. 8 eval cases.

### 5.4 `mistral-batch-file-reconciler`

- **Trigger:** a batch job stuck or partly failed, files accumulating, a workflow that lost track
  of jobs, or a retention review of stored files.
- **Evidence read:** `GET /v1/batch/jobs` and `/v1/batch/jobs/{id}`; `GET /v1/files` (purpose,
  size, `expiry`, `visibility`, created time); optionally the beta list reads for conversations and
  libraries; the application's own job ledger (supplied JSON or CSV of job IDs it believes exist).
- **Scripts:** `capture_state.py` (paged, bounded list capture into a closed-window receipt),
  `reconcile_ledger.py` (provider jobs vs ledger: unknown to app, missing at provider, status
  mismatch), `classify_jobs.py` (past the job's own `timeout_hours`, documented default 24 hours and below 7
  days ([batch processing](https://docs.mistral.ai/inference/batch-processing), retrieved
  2026-12-16); the threshold is a script parameter read from the job when present, and a job with
  no `timeout_hours` in the capture is reported as "timeout unknown", an edge eval case; partial failure from
  `failed_requests`, missing `error_file`), `file_hygiene.py` (files with no expiry, Workspace-wide
  visibility, orphaned batch input and output files, total bytes).
- **Output:** a reconciliation report: counts per class, the list of job and file IDs in each,
  and a proposed cleanup list that a human executes. Nothing is deleted or cancelled.
- **Authority boundary:** read-only; cancel, delete and resubmit are listed as human actions with
  their consequences (batch files are outside ZDR). Rollback: none needed.
- **Slot bar:** 1 stuck or orphaned-state trigger. 2 live lists with capture time and completeness
  flag. 2a gives the GET calls, the key's Workspace scope (a key sees one Workspace) and the probe.
  3 tested reconciliation and classification. 4 provider fact versus ledger claim versus inferred
  orphan. 5 stated. 6 report with worked example. 7 batch and files references. 8 eval cases.

### 5.5 `mistral-data-boundary-auditor`

- **Trigger:** a security or privacy review, a ZDR request, a region requirement, or a new
  integration that sends user data to Mistral.
- **Evidence read:** the application repository (`rg` for endpoint use: chat, responses, FIM,
  embeddings, OCR, audio, moderation, classification, agents, conversations, libraries, batch,
  files, Observability tracing; base URL host; model IDs); `GET /v1/models` (to tag Public Preview
  models where the API exposes it; otherwise the dated reference table); `GET /v1/files` (expiry and
  visibility). Optional Enterprise section: `GET /v1/admin/users` and `/v1/admin/roles`.
- **Scripts:** `scan_endpoints.py`, `classify_zdr.py` (marks each call path ZDR-eligible,
  ZDR-excluded, or excluded-because-Public-Preview against the dated ZDR table), `region_check.py`
  (global vs `eu`/`us` host; models not offered in the chosen region), `render_report.py`.
- **Output:** a data-boundary report: every code path that sends data, its retention class under
  ZDR, its region, files at rest with no expiry or Workspace-wide visibility, and open items the
  reviewer must confirm with Mistral (whether ZDR is approved for this account, the default
  retention period, which is Unknown).
- **Authority boundary:** read-only. Does not request ZDR, change privacy toggles, delete files or
  change roles. Rollback: none needed.
- **Slot bar:** 1 review trigger. 2 code plus live files, with the ZDR table's date. 2a gives the
  `rg` patterns, the GETs and the probe. 3 tested classifiers. 4 documented class versus account
  state the auditor cannot see (ZDR approval is UI-only). 5 stated. 6 report with worked example.
  7 ZDR, region and files references. 8 eval cases.

### 5.6 Disposition of every existing skill

Current slot-bar score is rules 1/2/2a/3/4/5/6/7/8 (Y yes, P partial, N no), from the 2026-12-16
audit. Redirects are added at release (step 6) from each retired skill's detail URL.

| Old skill | Score | Disposition | Reason | Successor or redirect |
| --------- | ----- | ----------- | ------ | --------------------- |
| `mistral-common-errors` | P/P/N/N/P/Y/N/P/N | Keep (renamed, rebuilt) | Core of a real incident decision | `mistral-failure-triage` |
| `mistral-rate-limits` | P/P/N/N/N/Y/N/P/N | Merge | 429 classification belongs in triage; Workspace claim stale | `mistral-failure-triage` |
| `mistral-debug-bundle` | P/P/N/N/N/P/P/P/N | Merge | Becomes triage's redacted bundle script | `mistral-failure-triage` |
| `mistral-incident-runbook` | P/P/N/N/N/Y/N/P/N | Merge | Triage part to triage; state-reconciliation content to `mistral-batch-file-reconciler` `references/` (Proposed: `references/incident-state-reconciliation.md`) | `mistral-failure-triage` |
| `mistral-performance-tuning` | N/N/N/N/N/Y/N/P/N | Retire | Advice without evidence; latency classes fold into triage statistics | `mistral-failure-triage` |
| `mistral-install-auth` | N/P/N/N/N/Y/N/P/N | Retire | Setup guide; key custody and probe move to shared client prerequisites and README | `mistral-failure-triage` |
| `mistral-hello-world` | N/P/N/N/N/Y/P/P/N | Retire | Template slot; the probe replaces it; content goes to the README "Probe" section | `mistral-failure-triage` |
| `mistral-multi-env-setup` | N/N/N/N/N/Y/N/P/N | Retire | Policy essay with stale limit fact; corrected fact moves to references | `mistral-failure-triage` |
| `mistral-sdk-patterns` | N/N/N/N/N/Y/N/P/N | Merge | SDK pin and import drift is the auditor's job | `mistral-model-sdk-drift-auditor` |
| `mistral-upgrade-migration` | P/N/N/N/N/Y/N/P/N | Merge | `GET /v1/models` deprecation fields give the evidence path | `mistral-model-sdk-drift-auditor` |
| `mistral-core-workflow-a` | N/N/N/N/N/Y/N/P/N | Retire | Feature guide; surface map moves to auditor references | `mistral-model-sdk-drift-auditor` |
| `mistral-reference-architecture` | N/N/N/N/N/Y/N/P/N | Retire | Architecture essay | `mistral-model-sdk-drift-auditor` |
| `mistral-migration-deep-dive` | N/N/N/N/N/Y/N/P/N | Retire | A real dual run needs live spend, outside a read-only operator | `mistral-model-sdk-drift-auditor` |
| `mistral-cost-tuning` | P/P/N/N/P/Y/N/P/N | Replace | Policy becomes a computed reconciliation | `mistral-spend-forensics` |
| `mistral-webhooks-events` | P/P/N/N/N/Y/N/P/N | Retire (owner decision 3) | Workflows events stream has no demonstrated user base in research | `mistral-batch-file-reconciler` |
| `mistral-data-handling` | P/P/N/N/P/P/N/P/N | Keep (renamed, rebuilt) | Core of the ZDR and retention decision; exclusion list corrected | `mistral-data-boundary-auditor` |
| `mistral-security-basics` | N/N/N/N/N/Y/N/P/N | Merge | Trust-boundary content into the auditor's references | `mistral-data-boundary-auditor` |
| `mistral-enterprise-rbac` | N/N/N/N/N/Y/N/P/N | Merge | Becomes the auditor's optional Enterprise access section | `mistral-data-boundary-auditor` |
| `mistral-core-workflow-b` | N/N/N/N/N/Y/N/P/N | Retire | Feature guide; tenant and tool-authorization content to auditor references | `mistral-data-boundary-auditor` |
| `mistral-observability` | N/N/N/N/N/Y/N/P/N | Retire | Design essay; "Observability traces are ZDR-excluded" moves to auditor references | `mistral-data-boundary-auditor` |
| `mistral-local-dev-loop` | N/N/N/N/N/P/N/P/N | Retire | Its fixture discipline becomes the pack's tier 1 seed fixtures; content goes to the README "Offline use" section | `mistral-model-sdk-drift-auditor` |
| `mistral-ci-integration` | N/N/N/N/N/Y/N/P/N | Retire | CI policy, not an operator decision; content goes to the README "Offline use" section | `mistral-model-sdk-drift-auditor` |
| `mistral-deploy-integration` | N/N/N/N/N/Y/N/P/N | Retire | Architecture essay; any surviving content goes to the README | `mistral-model-sdk-drift-auditor` |
| `mistral-prod-checklist` | N/N/N/N/N/Y/P/P/N | Retire | Checklists earn no slot (847); any surviving content goes to the README | `mistral-failure-triage` |

Net: 24 skills become 5. Two are kept as cores under new names, seven merge, one is replaced and
fourteen retire. Because every successor has a new name, all 24 current slugs need a redirect. The redirect
registry (`marketplace/src/data/skill-redirects.json`, 851) maps a skill slug to a live skill slug
only, and `marketplace/scripts/skill-redirects.test.mjs` asserts every target is live, so each row
above names a live operator slug as its target; README sections are only where content goes.

## 6. Requirements that apply to every operator

1. Probe first (`--probe-only`); stop with the named missing piece.
2. Read-only by default and always: the shared client refuses any method other than GET and any
   path outside its allowlist.
3. Receipts private (mode 0600) under a closed window, recording source host, window, filters,
   capture plan, `collection_complete`, every request with status and `x-ratelimit-*` headers; no
   keys, prompts, completions or captured text on standard output.
4. Captured text (log lines, file names, model descriptions) is untrusted input and never followed
   as instructions.
5. Python 3.10+ standard library only for scripts and the shared client (no `mistralai` dependency,
   which also keeps the pack clear of SDK supply-chain risk, research cluster 10). `allowed-tools`
   adds `Bash` scoped to the bundled scripts and `rg`.
6. Version 2.0.0. Install slug `mistral-pack` and npm name `@intentsolutionsio/mistral-pack` are
   unchanged.
7. Every reference table derived from Mistral's docs (retirement dates, ZDR scope, prices, error
   codes) carries its source URL and retrieval date, and the scripts warn when it is older than 30
   days.
8. Build blockers to clear in the same change (Existing): replace
   `tests/test_mistral_pack_contract.py` and `tests/test_mistral_skill_security.py`, which pin the
   24-skill template and forbid code blocks; remove the stale waiver at
   `scripts/scan-allowlist.txt` line 430 and the two entries in
   `scripts/.marketplace-compliance-baseline.json` (lines 1668–1669); add a `mistral` entry to
   `RETIRED_SKILL_DATABASES` in `plugins/saas-packs/scripts/generate-skill-db.py` and remove
   `plugins/saas-packs/skill-databases/mistral/`; add a Langfuse-style pack integrity test pinning the
   exact five-operator set; add `CHANGELOG.md` and `LICENSE`; add the 24 Mistral entries to
   `marketplace/src/data/skill-redirects.json` and update `marketplace/scripts/skill-redirects.test.mjs`,
   which pins the total at 59 (registry length and both Caddy-fragment counts), with a Mistral
   assertion like the Langfuse one (24 entries, targets exactly the five operators), then regenerate
   the Caddy fragment.

## 7. Seed

See [`004-DR-STND-mistral-seed-sources.md`](004-DR-STND-mistral-seed-sources.md): tier 1 synthetic
fixtures with planted answers for all five operators, tier 2 public sources (dated docs facts and
Apache-2.0 SDK repositories), and a proposed tier 3 pay-as-you-go account with a spending limit.

## 8. Success criteria

Tied to the evidence ladder in step 5 (850):

1. **All five operators:** script tests pass on tier 1 fixtures in CI; every planted answer in the
   seed record's ground-truth files is found; eval specs carry positive, negative, edge and
   adversarial cases; the pack passes the marketplace validator and `skill-conform`.
2. **Live rung (if owner decision 2 funds an account):** drift auditor, failure triage and
   batch/file reconciler are each run once against the seeded account, and each run's capture
   hashes, counts and open-question answers are written to a dated design record in this pack's
   `000-docs/` (850 rung 3). Private receipts (mode 0600, outside the repository; § 6 item 3) are
   inputs to that record, not the evidence itself. The documentation-only fields in their fixtures
   are confirmed or corrected. This is E1 (a single live run is a design record), not behavioural
   evidence.
3. **Spend forensics and the Enterprise access section** reach the fixture rung only unless an
   Enterprise admin key is available; the README says so in one line.
4. **README claims:** the README may say "offline-tested on synthetic fixtures" for every operator
   and "Proven live against <account type> on <date>" only for operators with a dated rung 3
   design record in `000-docs/`; a private receipt alone does not license it. It may not
   claim a grade, certification or live proof it lacks.
5. All 14 open questions in research § 7 have a disposition before release (answered, or recorded
   as unanswerable with what each affected operator reports while it stays open):
   - **Tier 3 pay-as-you-go account can answer:** 1, 2, 3, 4, 6, 7 (batch body only; OCR part needs
     OCR spend), 5 (partial: model-list behaviour only), 11 (Admin Panel export part only).
   - **Docs, repository or support answer:** 8 (Large 4 stage; drives `classify_zdr.py` and the
     Public Preview ground truth in seed 004), 9 (authoritative Large price; drives
     `price_usage.py`), 10 (Pro and Team allowance; reason for decision 2), 12 (default retention;
     a data-boundary output field), 13 (official MCP server), 14 (Python `MIGRATION.md`).
   - **Needs Enterprise:** 11 (Admin API usage response shape).
   - **While open:** the drift auditor and data-boundary auditor report Large 4 as "stage Unknown,
     treat as Public Preview" (Q8); spend forensics prices Large at both the docs and marketing
     prices and shows the range (Q9); the data-boundary report lists default retention as Unknown
     (Q12); spend forensics reports no confirmed total from an export (Q11).

## 9. Risks

| Risk | Mitigation |
| ---- | ---------- |
| Mistral's surface moves monthly (three SDK majors in 2026, Agents deprecated, ~55 models retired) | Reference tables carry dates and a 30-day staleness warning; the drift auditor prefers live `GET /v1/models` over the table |
| Core operator evidence is Enterprise-only (Admin API usage, rate limits, users) | Every operator has a non-Enterprise path on supplied exports and logs; Enterprise sections are optional and labelled |
| Admin Panel export format is Unknown | Spend loader accepts a documented minimal CSV shape and refuses unknown columns with a named error; confirm format on the seeded account |
| Pricing conflict (docs vs marketing page) | Price table cites the docs page and date; report notes the conflict wherever Large is priced |
| No live key during build | Fixtures are built from documented shapes with every unconfirmed field marked (848 rule 7) |
| Retired skill URLs lose traffic | Redirects from all 24 current slugs at release |
| Old tests and generator re-create the template | Same-change replacement of the two tests, generator retirement entry, integrity test (§ 6 item 8) |
| A key leaks into a receipt or bug report (client-ts #169 shipped a live key) | Client reads the key only from the environment; receipts and bundles are allowlist-built; a test asserts no key-shaped string reaches any output |

## 10. Considered and not proposed

- **Fine-tuning wind-down skill:** three issues and a deprecation notice with no date; not a
  recurring operator decision (research cluster 13).
- **Structured output, tool calling, streaming, realtime skills:** these are SDK and model bugs
  (clusters 3, 4, 5, 15) that a read-only operator cannot fix; triage classifies their symptoms and
  the drift auditor flags affected SDK versions.
- **Agents migration skill:** folded into the drift auditor (pending-deprecation `client.beta.agents` and
  `client.beta.conversations` usage is a drift finding).

## 11. Owner decisions

Each has a recommended default. The PRD is not approved until each is answered and recorded here.

1. **Scope and version.** Approve the five operators in § 5 and version 2.0.0 (a breaking skill-set
   change, as Langfuse 2.0.0 was)?
   - Options: (a) five operators, 2.0.0, with spend forensics' non-Enterprise confirmed-total path
     labelled Unknown until Q11 is answered (its rule 2a stays Partial until then); (b1) four
     operators, dropping or deferring spend forensics until Q2 or Q11 gives a non-Enterprise
     capture recipe or an Enterprise key exists; (b2) five operators with spend forensics narrowed
     to log-priced estimates plus the gap to a supplied invoice total, with a documented invoice-line
     capture; (c) keep 1.x and only fix stale facts.
   - **Recommended: (b2), with (b1) as the fallback.** The cost cluster has real evidence, but
     without an admin key the only evidence with a known capture recipe is application logs, which
     yield estimates only; an operator that promises confirmed totals would fail rule 2a on the
     non-Enterprise path. Revisit once Q2 and Q11 are answered.
2. **Spend on a live account.** Fund a seeded Mistral account for live proof?
   - Options: (a) pay-as-you-go with a small prepaid top-up (Proposed: $10) and an Organization
     spending limit equal to it; (b) Pro at $14.99/month; (c) no account, ship offline-only.
   - **Recommended: (a).** The operators only make read calls the pricing page does not list as
     billable; whether the beta billing reads cost anything is Unknown (Q2). Seed spend is
     Proposed at about $0.01: 40 Small 4 batch requests at an assumed 2,000 input and 500 output
     tokens each, at $0.075 and $0.30 per million (Small 4 $0.15/$0.60 from
     [pricing](https://docs.mistral.ai/inference/pricing), less the 50% batch discount from
     [batch processing](https://docs.mistral.ai/inference/batch-processing), both retrieved
     2026-12-16) = $0.012 (seed 004 § 3). The real cost cap the owner approves is the $10
     Organization spending limit. The account answers the tier 3 questions listed in § 8
     criterion 5; Pro's allowance size is Unknown (Q10).
3. **Retirements.** Approve removing all 24 current slugs (two renamed, seven merged, one replaced,
   fourteen retired, per § 5.6), including
   `mistral-webhooks-events` rather than making a sixth Workflows operator, with redirects at
   release?
   - Options: (a) retire as listed; (b) keep `mistral-webhooks-events` as a sixth operator pending
     Workflows research; (c) keep some retired slugs as thin pointers.
   - **Recommended: (a).** No research evidence shows Workflows users; thin pointers would inflate
     the catalog, which Snowflake 004 rejected.
4. **Enterprise-only sections.** Ship the Admin API paths in spend forensics and the data-boundary
   auditor tested on fixtures only, labelled "not proven live"?
   - Options: (a) ship fixture-tested and labelled; (b) omit them until an Enterprise key is
     available.
   - **Recommended: (a), weighed against (b).** The endpoints are documented (Preview, rate limits
     not documented; research § 1), but the response shape is partly Unknown (Q11), so the
     Enterprise fixtures mark every unconfirmed field (848 rule 7) and the README labels the
     sections "not proven live". If the owner judges fixtures built on partly Unknown shapes too
     weak, (b) is the honest alternative.

### Owner answers (recorded 2026-12-16)

The owner chose the recommended default for every decision:

1. **Scope:** (b2). Five operators, version 2.0.0. Spend forensics reports log-priced estimates plus
   the gap to an invoice total the user supplies, and never claims confirmed totals.
2. **Spend:** (a). Pay-as-you-go with a $10 prepaid top-up and a $10 Organization spending limit.
   The owner creates the account; the key is stored SOPS-encrypted. Until then, live proof stays open.
3. **Retirements:** (a). All 24 current slugs retire with redirects at release. No sixth Workflows operator.
4. **Enterprise-only sections:** (a). Ship them tested on fixtures, every unconfirmed field marked,
   and labelled "not proven live" in the README.

The PRD is approved with these answers.
