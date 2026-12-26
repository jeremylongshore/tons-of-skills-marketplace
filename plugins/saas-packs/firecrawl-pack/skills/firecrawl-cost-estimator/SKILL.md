---
name: firecrawl-cost-estimator
description: |
  Work out what a planned Firecrawl crawl, batch, search or agent run can cost before it starts, and which limit
  keeps it inside a credit budget. Prices the real request from a dated copy of Firecrawl's billing rules and
  refuses to guess unknown prices. Never starts a job. Use when planning a large crawl, when credits run out early,
  or when choosing a limit. Trigger with "what will this crawl cost", "keep this under 2,000 credits" or "why is
  Firecrawl so expensive".
allowed-tools: Read, Glob, Bash(python3:*)
version: 2.0.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code
tags: [firecrawl, cost, credits, budget, forecasting]
argument-hint: '[request or plan JSON] [--budget credits]'
---

# Firecrawl Cost Estimator

Prices Firecrawl work before you run it, and gives you the limit that fits your budget.

## Overview

The expensive mistakes are defaults and extras, and they show only on the bill:

| Surprise | Cost |
| --- | --- |
| A crawl with no `limit` | Up to 10,000 pages |
| JSON output on a crawl | 4 more credits on every page |
| PDFs | One credit for every PDF page, not one for each file |
| An agent run with no `maxCredits` | Up to 2,500 credits |
| Error pages | A 404 is charged. Only 401, 403 and 429 answers are free |

A script does all the arithmetic. Claude explains it and proposes limits.

## Prerequisites

- Python 3.10+. Nothing to install.
- Authentication: none. Nothing is sent, and no job is started.
- The request the user plans to send, or a description of it.

## Instructions

### Step 1: Write down the request

Find the call in the user's code with Glob, copy the request with Read, and add `endpoint`. Python names (`scrape_options`) are accepted.

```json
{ "endpoint": "crawl", "limit": 500, "scrapeOptions": { "formats": ["markdown", "json"] } }
```

`endpoint` is `scrape`, `batch`, `crawl`, `map`, `search`, `agent` or `interact`. Several requests go in a list. Add
`runs` for repeats, `pages` for a batch without URLs, `expected_pages` if known, and `pdf_pages` for PDFs.

### Step 2: Estimate it

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/estimate_cost.py" request.json --budget 2000 --rate hobby --out estimate.md
```

`--budget` works for one crawl, batch or agent run. `--rate` shows dollars at a plan's top-up price: ask which plan
the user is on, do not assume one. `--out` keeps the estimate next to the job it was made for.

| Exit | Meaning |
| --- | --- |
| 0 | Done, nothing unusual |
| 1 | Over budget, a missing cap, a field with no known price, or old prices |
| 2 | Refused, or the file could not be read |

### Step 3: Make it fit

1. Lead with the largest line and what makes it large. Show the line of code that sets it.
2. Put the suggested limit in the request and estimate again.
3. For a crawl, check its boundaries before its price: `includePaths`, and no external links unless wanted. A crawl
   that wanders off the site is cheap per page and still wasted.
4. If PDFs are possible, set `maxPages` on the `pdf` parser, or say that their cost is open.
5. Suggest a first run with a limit of about 20, then check those pages before paying for the rest.

If prices are STALE, say so before quoting any figure. Never start a job to find out what it costs.

## Output

A Markdown estimate with the date: the most it can cost, the expected cost, the limit that fits the budget, and what
each figure is made of. An agent run shows its cap, and "unknown" as the expected cost. See the
[worked example](references/worked-example.md).

## Examples

- **"What will this crawl cost?"** With no limit, JSON output and redaction, the fixture can reach 90,000 credits:
  10,000 pages at 9 each.
- **"Keep it under 2,000 credits."** With JSON output, `limit: 400`.
- **"Why did one PDF cost 46 credits?"** It has 46 pages.
- **"Does caching make it cheaper?"** No. A cached page costs the same.

## Error Handling

| Error | Cause | Solution |
| --- | --- | --- |
| `refused: no known price for the format` | A new or misspelled format | Check the billing page; do not guess |
| `refused: pages is required` | A batch without URLs or a page count | Ask how many URLs it has |
| `refused: ... has its own price` | LinkedIn, Instagram, TikTok or X | Read that site's price on the billing page |
| `NOT PRICED` in the notes | A field this skill does not know | Check its spelling, then the billing page |

For credits already spent, use Firecrawl's dashboard or its CLI (`firecrawl credit-usage`). To stop overspending for
good, set a spend limit on the API key in the dashboard. For credits lost on bad pages, use
`firecrawl-crawl-auditor`.

## Known gaps

- Two public reports match the PDF rule: [46 pages for 46 credits](https://github.com/firecrawl/firecrawl/issues/5759) and [194 for 194](https://techstackups.com/comparisons/firecrawl-vs-tavily-vs-exa-vs-deepseek/).

## Tests and evidence

- **Offline tests:** [`test_firecrawl_cost_estimator.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_firecrawl_cost_estimator.py) (11 tests) (11 tests) covers 21 price cases, unknown prices and fields, budgets, saved estimates and old prices. Expected answers: [`ground-truth.json`](fixtures/ground-truth.json).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 8 cases (6 should trigger, 2 should not). No recorded run.
- **Live proof:** not proven live. No real bill has been compared.
- **Behavioural evals:** none recorded.

## Resources

- [`${CLAUDE_SKILL_DIR}/references/prices.json`](references/prices.json): prices, with source and date.
- [`${CLAUDE_SKILL_DIR}/references/output-contract.md`](references/output-contract.md): plan and report fields.
- [`${CLAUDE_SKILL_DIR}/references/worked-example.md`](references/worked-example.md): two runs on synthetic requests.
- [Firecrawl billing](https://docs.firecrawl.dev/billing.md).
