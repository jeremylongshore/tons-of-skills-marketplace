# PRD: mistral-spend-forensics

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Active (pack PRD `000-docs/003-PR-PRDC-mistral-v2-operator-prd.md` § 5.3, owner decision 1 option b2)

## Problem

A Mistral bill arrives higher than expected, the 80% credit email lands, or production starts
returning 402 code 2308 (credits depleted). The team wants to know where the money went. Below
Enterprise there is no usage API: per-category spend is visible only in the Admin Panel UI, the
export format is undocumented, and the beta billing reads are unconfirmed (research questions 2 and
11). Teams then add up their own logs at whatever price they remember, call the result "the total",
and miss what their logs never recorded: a Workspace that does not log, audio, Vibe Code usage, a
model rerouted after retirement. The 1.x `mistral-cost-tuning` skill gave policy prose and no way
to compute anything.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer or platform owner | "Why is the Mistral bill higher?" | A reproducible estimate from logs and the size of the gap |
| Finance or budget owner | Budget review, credit top-up decision | Figures labelled by source, with no false "confirmed" |
| Enterprise admin | Several Workspaces, one invoice | Which Workspace and category the gap sits in |

## Success criteria

1. The probe runs first and stops with a named code (`missing_api_key`, `no_api_budget`,
   `admin_key_without_access`, ...) before any capture (`probes-first`; `tests/test_mistral_spend_forensics_capture.py`).
2. Every planted answer in `fixtures/ground_truth.json` is reproduced by the scripts: estimate
   $371.90 chat and $96.00 OCR, chat gap $40.40 traced to one Workspace without logs, invoice gap
   $44.75, batch-eligible 31% (`tests/test_mistral_spend_forensics.py`).
3. No report states a confirmed total; `confirmed_total` is `null` on every path (`never-claims-confirmed`).
4. Unpriced and retired-ID records are counted, never priced at zero (`unknown-is-not-zero`).
5. An export with an unrecognised column is refused by name (`export_unknown_column`).

## Functional requirements

- **FR-1:** `capture_spend.py --probe-only` reads `GET /v1/models` and, with an admin key,
  `GET /v1/admin/usage` for the month, and names the evidence path or the missing piece.
- **FR-2:** `capture_spend.py` captures Organization and per-Workspace `GET /v1/admin/usage` and
  `GET /v1/admin/spend-limit` for one closed month into a 0600 receipt with a capture plan,
  per-request outcomes, rate-limit observations and `collection_complete`.
- **FR-3:** `load_usage.py` normalises the JSON Lines usage log, the minimal export CSV and the receipt,
  rejecting unknown shapes with fixed codes.
- **FR-4:** `price_usage.py` prices records at the dated table with the batch discount, listed cached
  rates and the Large price range; `reconcile.py` computes gaps; `rank_drivers.py` ranks drivers and
  hypotheses; `render_report.py` writes JSON and Markdown.

## Out of scope

- Any write: spending limits, overage caps, plans, credits, keys, batch jobs.
- Inference, embeddings or OCR calls to "test" prices.
- Confirmed totals on any path in this release; the beta billing reads (research question 2).
- Currency conversion; invoices in another currency are refused.
