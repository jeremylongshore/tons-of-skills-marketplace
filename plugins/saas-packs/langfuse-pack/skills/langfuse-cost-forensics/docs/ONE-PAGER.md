# Langfuse Cost Forensics

**Pulls one window of Langfuse observations read-only and tells you how much recorded cost
they support, what is unknown, and whether a total can be stated at all.**

## Problem

Langfuse cost numbers get quoted without their gaps: generations with no model price show
a null cost that reads as zero, the default API fields omit cost, a single page is passed
off as the month, and usage components get added together.

## Solution

Three steps. An access probe that stops with the exact failure. A read-only capture of
Observations API v2 pages for an explicit closed window. An offline analyzer that reports
coverage, the known-row subtotal, and the complete-set subtotal only when nothing is missing.

## W5

| | |
| --- | --- |
| **Who** | LLM platform engineers and the finance owners who ask them about spend |
| **What** | A receipt of native observation pages and a JSON cost-coverage report with finding codes |
| **When** | Cost looks wrong, before a model-switch decision, or before comparing against an invoice |
| **Where** | Claude Code, against Langfuse Cloud (EU, US, JP, HIPAA) or self-hosted with Observations API v2 |
| **Why** | Unknown stays unknown, partial stays partial, and every figure traces to a captured receipt |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture-costs.py` over the pack's shared GET-only client |
| Arithmetic | `scripts/inspect-costs.py`, Python standard library, Decimal sums |
| Knowledge | `references/receipt-contract.md`, `references/worked-example.md` |
| Tests | `tests/test_langfuse_cost_capture.py`, `tests/test_langfuse_cost_forensics.py` (offline) |

## Differentiators

1. **Null is not zero.** Unknown and explicit-zero costs are counted separately.
2. **Totals are withheld, not guessed.** Any gap nulls the complete-set subtotal.
3. **Read-only by construction.** The client sends GET requests to `/api/public/` paths only.
