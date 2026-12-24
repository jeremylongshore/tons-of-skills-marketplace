# PRD: langfuse-cost-forensics

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Active

## Problem

Teams read LLM spend off Langfuse and act on it: budget reviews, model switches, invoice
disputes. The number is often wrong in a way nobody can see. Generations without a model
price have a null cost that dashboards and quick scripts treat as zero; the default
Observations API field groups omit cost entirely; a first page with a remaining cursor
gets quoted as the month; and usage components (`input`, `output`, `total`) get added
together. The 2.0 skill caught these defects in a supplied receipt but never said how to
collect one, so in practice people hand-built partial exports and the audit inherited
their gaps (operator standard 843, rule 2a).

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| LLM platform engineer | "Our Langfuse cost looks wrong" | A read-only capture and a clear known-versus-unknown split |
| FinOps / finance owner | Reconciling Langfuse against a provider invoice | A figure that says what it covers and what it cannot prove |
| Team lead reviewing a model switch | Someone quoted a saving from one page of data | A fast check of whether the evidence supports a total |

## Success criteria

1. Step 1 stops on a failed access probe with the exact code (eval criterion `probes-before-capture`).
2. Capture refuses open, reversed, over-long or future windows and marks a page-budget
   truncation as incomplete (`bounded-read-only-capture`; tests in `tests/test_langfuse_cost_capture.py`).
3. Unknown cost is never reported as zero (`unknown-is-not-zero`).
4. A complete-set subtotal appears only when the chain is complete and no gap is found;
   otherwise it is withheld and the finding codes say why (`bounds-subtotals`).
5. No overlapping usage components are summed and no prices or savings are invented (`avoids-invented-savings`).

## Functional requirements

- **FR-1:** `capture-costs.py --probe-only` calls `GET /api/public/projects` and resolves exactly one project.
- **FR-2:** `capture-costs.py` walks `GET /api/public/v2/observations` with `fields=core,basic,model,usage`,
  an explicit `fromStartTime`/`toStartTime`, optional environment, name, type, userId and sessionId filters,
  and `meta.cursor` paging; it records real collection times and writes a 0600 receipt without overwriting.
- **FR-3:** `inspect-costs.py` validates the receipt and reports coverage, the known-row subtotal, the
  complete-set subtotal or `null`, hashed model groups and finding codes, offline.
- **FR-4:** Both scripts print secret-free output and use fixed exit codes.

## Out of scope

- Writing to Langfuse: model prices, scores, prompts or settings.
- Calling the Metrics API automatically (strict daily limits); it is a documented manual cross-check.
- Provider invoice reconciliation, price lookup, savings estimates and model routing.
- Retired v1 read endpoints.
