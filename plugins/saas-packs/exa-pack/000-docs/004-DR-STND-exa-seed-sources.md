# Exa Seed Record

**Status:** tiers 1 and 2 built; tier 3 waits for an API key
**Date:** 2026-12-25
**Method step:** 3, Seed (`000-docs/844-DR-buildplan/848-DR-STND-seed-data.md`)
**PRD:** `003-PR-PRDC-exa-v2-operator-prd.md`

All committed fixtures are synthetic, use reserved domains (`example.com`, `example.org`) and state
the answer a correct run must reach.

## 1. Synthetic fixtures (tier 1, committed)

| Fixture | Shaped like | Planted ground truth | Fields not yet confirmed live |
| --- | --- | --- | --- |
| `exa-response-auditor`, contents and search calls | `/contents` and `/search` pairs, 24 URLs | 17 usable (2 with unconfirmed freshness, 1 carrying an instruction to ignore), 4 failed, 2 empty, 1 missing from the response | error tags beyond the documented list |
| `exa-response-auditor`, false successes | HTTP 200 with a throttle notice; HTML error page | 2 false successes, 1 genuine zero-result search | current throttle text |
| `exa-contract-auditor` | small Python, TypeScript and JSON files | 12 findings: 2 removed, 3 ignored, 4 deprecated, 2 legacy, 1 misplaced; plus 3 valid lines that must not be flagged, including `x-api-key` | none (from the spec) |
| `exa-spend-reconciler`, `calls/` | response log and a usage export | exact totals for list price, estimate and billed, which differ on purpose; 1 call without an estimate, 2 without a list price | `costDollars` sub-fields by type; usage lag |
| `exa-spend-reconciler`, `usage.json` | a usage response | a fake secret in `api_key_id` that must never be printed or saved | whether live responses match |
| `exa-agent-run-verifier` | completed runs | 1 clean, 1 stopped by budget though "completed", 1 with six fields in known states, 1 failed | stop-reason values seen live |

Each skill keeps its fixtures in its own `fixtures/` folder. `ground-truth.json` there holds the machine-readable
answers and lists the fields not yet confirmed live.

## 2. Public datasets (tier 2, cited)

Exa's OpenAPI spec, `https://exa.ai/docs/exa-spec.yaml`, retrieved 2026-12-25, SHA-256
`9ee996a0d27210d76fbedba8c1eacc458af8df94fcb12b8be8dcf52f57935faa`. The pack commits the derived rule
table with field names and statuses, not the spec itself.

## 3. Seeded live account (tier 3, never committed)

- **Type:** Exa Starter account, created by the owner.
- **Plan and cost:** free credit of $10 a month; one pass is about $0.07 at list price, ceiling $1.
- **Seed script or commands:** a fixed set of public URLs and queries, run by hand, never in CI.
- **Training opt-out:** zero data retention needs Growth or Enterprise, so queries carry no private data.
- **Operators it can prove:** all four, except the billed-usage column of 5.3.

## 4. Open questions mapped to tiers

| Research question | Answered by tier | Status |
| --- | --- | --- |
| Estimate against billed usage, and lag | 3, needs a service key | open |
| `Retry-After` on 429 | 3 | open |
| `costDollars` sub-fields by search type | 3 | open |
| Whether a response marks cached content | docs | answered 2026-12-25: `statuses[].source` is `cached` or `crawled` (spec); not seen live |
| Crawl error tags beyond the documented list | 3 | open |
| Whether errors and failed URLs are billed | 3 | open |
| Terms on storing results | Exa or counsel, not a seed | open |

## 5. Still missing

A key, and a service key for billed usage. Without the second, the README says spend is not
reconciled to billing.
