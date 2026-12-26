# PRD: firecrawl-spend-reconciler

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.3

## Problem

One credit per page is only the start. JSON output adds 4 credits to each page, PDFs are charged by the page, a crawl with no limit can take 10,000 pages, and an agent run with no cap can use 2,500 credits. People find out when the credits are gone.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Whoever owns the bill | Credits ran out early | Which key and which job used them |
| Engineer planning a crawl | A large job is coming | The most it can cost, and a safe limit |

## Success criteria

1. Totals match the known answers exactly.
2. A price that is not known is refused, never guessed.
3. The most, expected and reported figures are never merged.

## Functional requirements

- **FR-1:** Price a planned job from a dated table.
- **FR-2:** Compare a finished job with what it should have cost.
- **FR-3:** List credits by key and month.
- **FR-4:** Mark prices stale after 90 days.

## Out of scope

- Changing plans, keys or limits.
- Invoices and taxes.
- Sites with their own price, such as LinkedIn.
