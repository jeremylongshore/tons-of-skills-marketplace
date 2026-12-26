# Firecrawl Seed Record

**Status:** tiers 1 and 2 built; tier 3 waits for an API key
**Date:** 2026-12-26
**Method step:** 3, Seed (`000-docs/844-DR-buildplan/848-DR-STND-seed-data.md`)

All committed fixtures are synthetic, use reserved domains and state the answer a correct run must reach.
`fixtures/ground-truth.json` in each skill holds those answers. A test runs the script and compares.

## 1. Synthetic fixtures (tier 1, committed)

| Skill | Planted answers |
| --- | --- |
| Migration auditor | 11 findings in 6 files, 2 comments and 1 unrelated library that must not be reported |
| Crawl auditor | 17 URLs in 9 states behind "14 of 14", one login page on 12 URLs, a clean job, a first page of 900, a failed job; 1 URL secret; 1 injected instruction |
| Cost estimator | A plan of at most 92,516 credits with 2 missing caps; a crawl of 10,000 credits that fits 2,000 with a limit of 400 |
| Webhook verifier | 1 faulty and 1 correct handler; 5 local receivers in the tests |

## 2. Public sources (tier 2, cited)

Firecrawl's docs at commit `eb0b0da0c1ec7d1dea2a397eac1b6fb64e060259`. The pack commits rules and prices taken from
them, with the date, and not the pages.

Public repositories were read to test the migration and webhook scripts. No third-party code is committed: the shapes that
mattered were rewritten as short synthetic tests.

## 3. Live account (tier 3, never committed)

- **Type:** a Firecrawl account created by the owner. The free plan has 1,000 credits a month.
- **Seed:** one small crawl, one PDF, one page that returns 404, and one webhook.
- **Ceiling:** 200 credits.
- **Proves:** the crawl auditor, the cost estimator against a real charge, and the shape of a real webhook delivery.

## 4. Still missing

A key. Until then no skill is proven live.
