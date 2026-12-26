---
name: firecrawl-spend-reconciler
description: |
  Work out what a planned Firecrawl job can cost, whether a finished job was charged as expected, and which
  API key used the credits. Prices each job from a dated copy of Firecrawl's billing page and refuses to guess
  unknown prices. Never starts a job. Use when credits run out early, before a large crawl, or when setting a
  limit. Trigger with "why are our Firecrawl credits gone", "what will this crawl cost" or "which key is
  using the credits".
allowed-tools: Read, Glob, Bash(python3:*)
version: 2.0.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code
tags: [firecrawl, cost, credits, billing, forecasting]
argument-hint: '[estimate plan.json | jobs file ... | usage]'
---

# Firecrawl Spend Reconciler

Answers three money questions about Firecrawl. A script does all the arithmetic; Claude explains it and
suggests limits.

## Overview

| Mode | Question | Reads |
| --- | --- | --- |
| `estimate` | What can this planned work cost? | A plan file |
| `jobs` | Was this finished job charged as expected? | Saved crawl or batch results |
| `usage` | Which key used the credits, by month? | The account, or a saved response |

Three figures stay apart: the **most** a plan can cost, what a job was **expected** to cost, and what
Firecrawl **reported**. The big surprises are a crawl with no limit (up to 10,000 pages), an agent run with no
cap (2,500 credits), and extras such as JSON output that add 4 credits to every page.

## Prerequisites

- Python 3.10+. Nothing to install.
- Authentication: `FIRECRAWL_API_KEY` in the environment, only for `usage` without `--saved`. Reading usage costs
  no credits. Never ask the user to paste a key into the chat.

## Instructions

### Step 1: Choose the mode

For a plan, write a JSON list of requests from the user's code or description:

```json
[{ "name": "docs", "endpoint": "crawl", "limit": 500, "scrapeOptions": { "formats": ["markdown", "json"] } }]
```

`endpoint` is `scrape`, `batch`, `crawl`, `map`, `search`, `agent` or `interact`. Add `runs` for repeats,
`pages` for a batch, `expected_pages` when known, and `pdf_pages` when PDFs are involved.

### Step 2: Run it

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/reconcile_spend.py" estimate plan.json --rate hobby
python3 "${CLAUDE_SKILL_DIR}/scripts/reconcile_spend.py" jobs crawl.json --request request.json
python3 "${CLAUDE_SKILL_DIR}/scripts/reconcile_spend.py" usage
```

`--rate` shows dollars at a plan's top-up price. Ask which plan the user is on; do not assume one. `--request`
is the request the job was started with. Without it, every page is priced as plain Markdown.

| Exit | Meaning |
| --- | --- |
| 0 | Done, nothing unusual |
| 1 | Done, with something to look at: a missing cap, a mismatch, credits spent on error pages, or old prices |
| 2 | Refused, or a file could not be read |

### Step 3: Explain

1. Lead with the largest line and what makes it large. Use Read to show the line of code that sets it.
2. For a plan with no cap, propose a `limit` or `maxCredits`, then run the estimate again.
3. Call a mismatch a question, not an overcharge. Crawls are billed in the background, sometimes hours later.
4. If prices are STALE, say so before quoting any figure.

Never start a job to find out what it costs. Propose changes; do not make them.

## Output

A Markdown report for one mode, with the date the prices were read. An agent run shows its cap and
"unknown" as the expected cost. See the [worked example](references/worked-example.md).

## Examples

- **"What will this crawl cost?"** With no limit, JSON output and redaction, the fixture can reach 90,000
  credits: 10,000 pages at 9 each.
- **"Which key is using them?"** `usage` lists each key by month, largest first.
- **"Why was I charged for 404s?"** Firecrawl charges for them. Only 401, 403 and 429 answers are free.

## Error Handling

| Error | Cause | Solution |
| --- | --- | --- |
| `refused: no known price for the format` | A new or misspelled format | Check the billing page; do not guess |
| `refused: pages is required` | A batch without a page count | Ask how many URLs it has |
| `refused: FIRECRAWL_API_KEY is not set` | `usage` needs a key | The user sets it, or saves the response from the dashboard |
| `not comparable` | The result is partial, or a site has its own price | Capture the whole job, or check the dashboard |
| `higher than expected` | Extras not in the request file, or a new price | Pass `--request`, then check the billing page |

## Tests and evidence

- **Offline tests:** [`test_firecrawl_spend_reconciler.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_firecrawl_spend_reconciler.py) (10 tests) covers 14 price cases, unknown prices, mismatches, usage by key and old prices. Expected answers: [`ground-truth.json`](fixtures/ground-truth.json).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 8 cases (6 should trigger, 2 should not). No recorded run.
- **Live proof:** not proven live. No real bill or usage response has been compared.
- **Behavioural evals:** none recorded.

## Resources

- [`${CLAUDE_SKILL_DIR}/references/prices.json`](references/prices.json): prices, with source and date.
- [`${CLAUDE_SKILL_DIR}/references/output-contract.md`](references/output-contract.md): plan and report fields.
- [`${CLAUDE_SKILL_DIR}/references/worked-example.md`](references/worked-example.md): a run on the synthetic fixtures.
- [Firecrawl billing](https://docs.firecrawl.dev/billing.md) and [usage history](https://docs.firecrawl.dev/api-reference/endpoint/credit-usage-historical.md).
