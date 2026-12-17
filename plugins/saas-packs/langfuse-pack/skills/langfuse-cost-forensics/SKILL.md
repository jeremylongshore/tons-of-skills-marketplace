---
name: langfuse-cost-forensics
description: |
  Capture and audit Langfuse recorded-cost observations for missing usage,
  unavailable cost, cursor gaps and scope mismatches. Separate explicit zero from
  unknown and partial subtotals from complete retrieved sets. Use when reviewing
  Langfuse cost evidence for a time window. Trigger with "Langfuse spend looks
  wrong", "missing generation cost" or "does this first page prove our total?".
allowed-tools: Read, Bash(python3:*), Bash(date:*)
version: 2.3.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
tags: [langfuse, cost, usage, coverage, forensics]
compatibility: Python 3.10+ standard library. Live capture needs a Langfuse project API key pair with read access; analysis runs offline.
argument-hint: '[--from ISO --to ISO | cost-receipt.json]'
---

# Langfuse Cost Forensics

Pulls the Langfuse observations for one closed time window and reports how much
recorded cost they actually support: which rows have cost, which are unknown, and
whether a complete-set subtotal can be stated at all.

## Overview

Three scripts do the work: `capture-costs.py` probes access and fetches
Observations API v2 pages read-only, `inspect-costs.py` does the arithmetic, and
this file tells you how to read the result. Two rules hold throughout, stated once:

- **Unknown is not zero.** A null `totalCost` stays unavailable; an explicit `0` is a known value.
- **Recorded cost is not an invoice.** Langfuse cost is ingested or inferred from model
  prices. It never proves a provider bill, a project-wide total or a saving.

## Prerequisites

- Python 3.10+; no packages to install.
- A Langfuse project API key pair (Project Settings → API Keys). Any project key can read
  observations; nothing here writes to Langfuse.
- Environment variables, the same names the Langfuse SDKs use:
  - `LANGFUSE_BASE_URL`: `https://cloud.langfuse.com` (EU), `https://us.cloud.langfuse.com`,
    `https://jp.cloud.langfuse.com`, `https://hipaa.cloud.langfuse.com`, or your self-hosted origin.
    `LANGFUSE_HOST` is accepted as a fallback.
  - `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`.
  - Optional `LANGFUSE_PROJECT_ID` (required if the key sees more than one project) and
    `LANGFUSE_AUTH` (`auto`, `basic` or `bearer`).
- The disputed claim and the exact window it covers. See the [receipt contract](references/receipt-contract.md).

## Instructions

### Step 1: Probe access (stop on failure)

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-costs.py" --probe-only
```

It calls `GET /api/public/projects` and prints `{"probe": "ok", "auth": ..., "project_id": ...}`.
On failure it prints one error code and exits 2. Stop and report it:

| Code | Meaning | Fix |
| --- | --- | --- |
| `missing-configuration` | A variable above is unset (named in `hint`) | Export it |
| `unauthorized` (401) | Wrong key pair, or right keys against the wrong region | Check `LANGFUSE_BASE_URL` matches the key's region |
| `forbidden` (403) | The key cannot read this resource | Use a key from the project being audited |
| `not-found` (404) | Endpoint absent, usually an old self-hosted version | Upgrade to a release with Observations API v2 |
| `ambiguous-project` / `project-not-visible` | The key sees several projects, or not the one named | Set `LANGFUSE_PROJECT_ID` to a project the key can read |

### Step 2: Capture the window

```bash
# Last seven full UTC days: --to is today at midnight, so the window is closed and past.
RECEIPT="$PWD/langfuse-cost-receipt.json"  # private evidence; delete after the review
TO=$(date -u +%Y-%m-%dT00:00:00Z)
FROM=$(date -u -d '7 days ago' +%Y-%m-%dT00:00:00Z)
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-costs.py" \
  --from "$FROM" --to "$TO" \
  --type GENERATION --environment production \
  --out "$RECEIPT"
```

`--from` is inclusive, `--to` exclusive; both need a timezone, `--to` may not be in the
future, and the span is at most 366 days. Optional scope: `--environment`, `--name`,
`--type`, `--user-id`, `--session-id`. The script walks `GET /api/public/v2/observations`
with field groups `core,basic,model,usage` (never `io` or `metadata`), follows
`meta.cursor`, records real collection start and finish times, and writes the receipt with
mode 0600. It refuses to overwrite an existing file unless you pass `--force`.

Paging defaults to `--limit 100 --max-pages 20`. If the page budget runs out the receipt
says `collection_complete: false` and the summary says `captured-incomplete`: narrow the
window or raise `--max-pages` (limit × pages may not exceed 10,000 rows, the analyzer's
cap). Rate limits are per organization (Hobby 30, Core 100, Pro 1,000 requests per minute);
the client honours `Retry-After` on HTTP 429. Do not use the retired v1 `/api/public/traces`
or `/api/public/observations` reads; Langfuse Cloud has removed them.

The receipt holds model names, IDs and costs. Keep it in controlled storage and delete it
when the review ends.

### Step 3: Analyse

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-costs.py" "$RECEIPT" > cost-report.json
```

Offline and deterministic. Use `Read` on `cost-report.json` and, when a finding code needs
explaining, on the [receipt contract](references/receipt-contract.md). The report never echoes raw IDs, cursors, model names, prompts
or filter values; models appear as SHA-256 hashes.

### Step 4: Interpret

- `known_rows_recorded_cost_usd` is the sum of rows whose cost was recorded. Always partial.
- `retrieved_set_recorded_cost_usd` is filled only when status is `reviewable-retrieved-set`;
  otherwise it is `null`: say "withheld" and list the finding codes that withheld it.
- `unavailable_cost_rows` versus `explicit_zero_cost_rows` answers "is this free or unknown?".
- Usage components (`input`, `output`, `total`) overlap and are never added together.
- For a project-wide total, cross-check by hand with the Metrics API v2
  (`GET /api/public/v2/metrics`, view `observations`, sum of `totalCost`, same window).
  It is not run by default: Hobby allows 100 metrics queries a day.

## Output

`cost-report.json`: coverage counts, the known-row subtotal, the complete-set subtotal
or `null`, model groups (hashed, first 50), finding codes with counts, fixed limits, and
the receipt's SHA-256. Hand it on with the finding codes, the window and the capture time.
A full synthetic run is in the [worked example](references/worked-example.md).

## Examples

- **"Our Langfuse cost for last week looks low."** Probe, capture the week, analyse. If
  `unavailable_cost_rows` is 40 of 400, report the known subtotal, say the total is
  withheld, and point at missing model prices for those rows.
- **"Does this first page prove our total?"** No: a page with `meta.cursor` yields
  `next-page-not-retained`. Re-capture the whole window instead of extrapolating.
- **"One generation shows $0."** Check `explicit_zero_cost_rows`: a recorded zero is known,
  a null is unknown. Do not invent a price for the null.
- **"Langfuse disagrees with the OpenAI invoice."** Different populations and accounting
  events. Report scope, unavailable rows and pricing provenance; do not reconcile by guessing.

## Error Handling

| Exit | Script | Meaning |
| --- | --- | --- |
| 0 | capture | Receipt written (check `collection_complete`) or probe passed |
| 2 | capture | Fixed error code on stdout: access, window (`open-window`, `invalid-window`, `future-window`), `output-exists`, `rate-limited`, `response-too-large` |
| 0 | inspect | `reviewable-retrieved-set`: complete chain, no gaps found |
| 1 | inspect | `needs-investigation`: read the finding codes |
| 2 | inspect | Receipt invalid, oversized (>2 MiB) or unreadable; nothing reported |

If a receipt exceeds 2 MiB (`fits_analyzer_input_limit: false`), split the window and
analyse each part. Neither script changes Langfuse data, model prices or routing.

## Tests and evidence

- **Offline tests:** [`test_langfuse_cost_forensics.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_cost_forensics.py) (22 tests, recorded cost and coverage); [`test_langfuse_cost_capture.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_cost_capture.py) (12 tests, capture, fake transport).
  Shared client: [`test_langfuse_api_client.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_api_client.py) (16 tests, read-only transport, refusals). No network or key. Synthetic data is built inside the tests; a full synthetic run is in [`references/worked-example.md`](references/worked-example.md).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 9 cases (8 should trigger, 1 should not). No recorded run.
- **Live proof:** not proven live. Planned: a self-hosted Langfuse seeded with SDK-generated traces, prompts and one experiment ([seed plan](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/000-docs/844-DR-buildplan/848-DR-STND-seed-data.md)).
- **Behavioural evals:** none recorded. Runs are stored in Freshie `forge_proofs` ([DoltHub `jeremylongshore/freshie-inventory`](https://www.dolthub.com/repositories/jeremylongshore/freshie-inventory)); method: Intent Eval Platform lab doc 136, the operator skill evaluation profile.

## Resources

- [`${CLAUDE_SKILL_DIR}/references/receipt-contract.md`](references/receipt-contract.md): receipt shape, numeric rules, findings.
- [`${CLAUDE_SKILL_DIR}/references/worked-example.md`](references/worked-example.md): commands, receipt and report from synthetic data.
- [Observations API v2 and Public API](https://langfuse.com/docs/api-and-data-platform/features/public-api)
- [Token and cost tracking](https://langfuse.com/docs/observability/features/token-and-cost-tracking)
- [Metrics API](https://langfuse.com/docs/metrics/features/metrics-api)
- [Evaluation specification](eval-spec.yaml): behavioural cases; no recorded run is claimed.
