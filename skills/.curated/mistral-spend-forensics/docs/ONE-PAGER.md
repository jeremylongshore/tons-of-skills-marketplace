# Mistral Spend Forensics

**Prices one month of your Mistral usage logs at a dated price table and shows how far the result
sits from the invoice or, on Enterprise, from Admin API usage. Every figure is labelled; none is
called confirmed.**

## Problem

Below Enterprise, Mistral spend is visible only in the Admin Panel UI. Teams sum their own logs at a
remembered price, call it the total, and miss the Workspace that does not log, the audio and Vibe
Code usage their app never sees, and the Large price conflict between Mistral's own pages.

## Solution

A probe that names the missing piece. An optional read-only capture of the Enterprise Admin API.
Offline scripts that price the logs, compare them with each provider-side figure, rank the drivers
and label savings as hypotheses.

## W5

| | |
| --- | --- |
| **Who** | Engineers running Mistral in production and the finance owners who ask them about the bill |
| **What** | A JSON and Markdown spend report: estimate, gaps by category and Workspace, drivers, hypotheses, findings |
| **When** | An unexpected bill, the 80% credit email, a 402 code 2308, a budget review |
| **Where** | Claude Code, against supplied logs; optionally `api.mistral.ai`, `api.eu.mistral.ai` or `api.us.mistral.ai` with an Enterprise admin key |
| **Why** | The gap is measured, not guessed, and nothing is called confirmed that is not |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture_spend.py` over the pack's shared GET-only client |
| Arithmetic | `load_usage.py`, `price_usage.py`, `reconcile.py`, `rank_drivers.py`, `render_report.py`; Python standard library, Decimal |
| Knowledge | `references/price-table.json`, `references/receipt-contract.md`, `references/worked-example.md` |
| Tests | `tests/test_mistral_spend_forensics.py`, `tests/test_mistral_spend_forensics_capture.py` (offline, synthetic fixtures) |

## Differentiators

1. **No false "confirmed".** Estimate, invoice, export and Admin API figures keep their labels.
2. **The gap has an address.** On Enterprise it is traced to the Workspace and category it sits in.
3. **Read-only by construction.** The client sends GET to allowlisted paths only; limits and credits are never touched.

Proof status: offline-tested on synthetic fixtures. The Enterprise Admin API path is not proven live.
