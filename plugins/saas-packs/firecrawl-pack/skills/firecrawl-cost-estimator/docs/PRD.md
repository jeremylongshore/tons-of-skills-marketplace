# PRD: firecrawl-cost-estimator

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.4

## Problem

Firecrawl's most expensive settings are the ones people do not set. A crawl without a limit can take 10,000 pages, JSON output makes each page cost five credits, and a PDF is charged by the page. The bill is the first time anyone sees it.

## Pain evidence

Credits going faster than expected is the most common complaint in the community sample, and several people ask for a figure before the run.

| Source | What it shows |
| --- | --- |
| [AWS Marketplace reviews](https://aws.amazon.com/marketplace/reviews/reviews-list/prodview-7k4jqczw7ayo4) | A reviewer on 2026-12-22 asks for a cost figure before running. Short, same-day reviews, possibly solicited |
| [techstackups comparison](https://techstackups.com/comparisons/firecrawl-vs-tavily-vs-exa-vs-deepseek/) | 194 credits for one 194-page PDF |
| [firecrawl #5759](https://github.com/firecrawl/firecrawl/issues/5759) | 46 credits for one 46-page PDF |
| [n8n community](https://community.n8n.io/t/x/222052) | A user spent almost a month of credits on testing |
| [codex #59538](https://github.com/openai/codex/issues/59538) | An agent spent 343 credits to keep 17 pages; 326 were off the site |

**What this evidence does not show:** that people are overcharged. None of the 18 Firecrawl issues about credits was a confirmed billing error. One reviewer of this plan would have dropped the skill as arithmetic; it stays because the defaults, not the arithmetic, are what people miss.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer about to start a crawl | A budget, or a fixed credit plan | The limit that fits |
| Whoever owns the bill | Credits ran out early | Which setting makes it expensive |

## What the user keeps

`estimate.md`: the request priced line by line, the most it can cost, the limit that fits the budget, and the date. Kept next to the job, it can be compared with the bill later.

## Success criteria

1. 21 price cases match the billing rules.
2. An unknown price or field never gives a clean result.
3. The suggested limit, put back into the request, fits the budget.

## Functional requirements

- **FR-1:** Price the real request body, in API or Python names.
- **FR-2:** Give the most it can cost and the expected cost as separate figures.
- **FR-3:** Turn a budget into a limit.
- **FR-4:** Say when PDF pages are not capped.
- **FR-5:** Refuse unknown formats and sites with their own price.
- **FR-6:** Mark prices stale after 90 days.

## Out of scope

- Reading the account's usage: Firecrawl's dashboard and CLI do that.
- Checking a finished bill.
- Starting a job, even a small one.
