# Firecrawl Operator Research

**Status:** complete for the 2.0.0 build
**Date:** 2026-12-26 UTC
**Method step:** 1, Frame: research (`000-docs/844-DR-buildplan/846-DR-STND-frame-research.md`)
**Feeds:** `003-PR-PRDC-firecrawl-v2-operator-prd.md`

## Method

- **Primary source:** Firecrawl's public docs repository at commit `eb0b0da0c1ec7d1dea2a397eac1b6fb64e060259`, dated
  2026-12-23, with its v2 and webhook OpenAPI files.
- **Firecrawl's own skills:** `firecrawl/skills` at `8c54cb49` and `firecrawl/cli` at `b48d9e73`.
- **Pain:** issues in `firecrawl/firecrawl`. Each is one report; nobody here reproduced any of them.
- **No Firecrawl key was used and no call was made.** Everything below is documented or reported, never observed.

## 1. What changed on 17 December 2026

- API v1 and all `/extract` routes, v1 and v2, shut down at 15:00 UTC and answer HTTP 410. Free plans lost them on
  10 December. `POST /crawl/params-preview` was deprecated on 11 December.
- Pack 1.12.0 was last reviewed on 2026-09-11. It still calls v1 "feature-frozen" in `install-auth`, `sdk-patterns`,
  `known-pitfalls` and `upgrade-migration`, and lists extract events in `webhooks-events`.

## 2. How results can mislead

| Fact in the docs | Consequence |
| --- | --- |
| `total` leaves out failed pages | `completed == total` does not show that nothing was lost |
| A page the site answered with 404 or 500 is in `data` | Error pages count as successes |
| Failed pages are listed only at `/errors`, and that list may leave some out | Both must be read, and neither is proof |
| `next` never goes away on a failed or cancelled crawl | Stop when a page returns no documents |
| Results are deleted after 24 hours | Evidence must be captured soon |
| `totalPages` above `numPages` | The PDF was cut short |

## 3. Webhooks

- There is no `crawl.failed` or `batch_scrape.failed`. `completed` always has `success: true`, also after a cancel.
- `X-Firecrawl-Signature: sha256=<hex>` is an HMAC-SHA256 of the raw body. The docs ask for 401 on a mismatch and a
  timing-safe comparison.
- A 2xx answer is needed within 10 seconds. Retries follow after 1, 5 and 15 minutes, then stop.
- `webhookId` is documented for crawl, batch, extract and monitor events. Agent events are not listed.

## 4. Credits

| Work | Credits |
| --- | --- |
| Scrape or crawl | 1 per page |
| Map | 1 per call |
| Search | 2 per 10 results, rounded up |
| Interact | 2 per minute, 7 with a prompt, 2 more with zero data retention |
| JSON, question, query, highlights, audio, video, injection check, redaction, lockdown hit | 4 more per page, and they add up |
| Zero data retention; each PDF page | 1 more |
| Redaction on each PDF page after the first | 4 more |

- Pages the site answers with 401, 403 or 429 are free. Other error pages are charged.
- Crawls and batches are billed in the background, possibly hours later.
- A crawl without `limit` can take 10,000 pages, and only 1 credit is checked before it starts.
- An agent run without `maxCredits` can use 2,500.
- LinkedIn, Instagram, TikTok video and X have their own prices.

## 5. Agent runs

- Reaching the cap gives `failed` with `stopReason: credit_limit_reached` and sometimes `partial`. The errors page says
  these runs are not billed.
- Cancelled runs also report `failed`.

## 6. Reported pain (single reports)

| Issue | Report | Used by |
| --- | --- | --- |
| #4212 | The Python SDK returns failed jobs without an error | crawl auditor |
| #4223 | The watcher reports a new crawl completed with 0 pages | crawl auditor |
| #5759 | A PDF returned only page headers and cost 46 credits | crawl auditor, spend reconciler |
| #5856 | A login wall returns success with empty Markdown | crawl auditor |
| #4083 | JSON output fails without an error, and is billed | crawl auditor, spend reconciler |
| #3552 | An agent run uses all its credits on careers pages | agent run verifier |
| #5468 | `creditsUsed` missing from the first finished response | agent run verifier |

## 7. What Firecrawl already publishes

Skills for scraping, crawling, mapping, searching, agent runs and monitors. They teach how to make a call. None that
was read checks a finished result, compares cost, finds dead code or tests a webhook receiver.

## 8. Open questions

1. Do the dead routes really answer 410 for every kind of key?
2. Does the first page of a PDF add a credit?
3. Which error codes appear besides `EXTERNAL_LINK`?
4. Do agent webhook events carry `webhookId`?
5. How long does background billing take?
