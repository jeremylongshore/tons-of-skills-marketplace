# Firecrawl Operator Research

**Status:** complete for the 2.0.0 build
**Date:** 2026-12-26 UTC
**Method step:** 1, Frame: research (`000-docs/844-DR-buildplan/846-DR-STND-frame-research.md`)
**Feeds:** `003-PR-PRDC-firecrawl-v2-operator-prd.md`

## Method

- **Primary source:** Firecrawl's public docs repository at commit `eb0b0da0c1ec7d1dea2a397eac1b6fb64e060259`, dated
  2026-12-23, with its v2 and webhook OpenAPI files.
- **Firecrawl's own skills:** `firecrawl/skills` at `8c54cb49` and `firecrawl/cli` at `b48d9e73`.
- **Pain:** all 1,144 issues in `firecrawl/firecrawl`, 137 in its MCP server and 28 in its CLI, plus downstream projects,
  Hacker News, n8n, Make and MindStudio forums and marketplace reviews. Reddit could not be read.
- **Real code:** drafts of two scripts were run on 201 public repositories (migration) and 18 (webhooks).
- **Checking:** a second reader tried to refute each finding, and corrected several.
- **No Firecrawl key was used and no call was made.** Everything below is documented or reported, never observed.

## 1. What changed on 17 December 2026

- API v1 and all `/extract` routes, v1 and v2, shut down at 15:00 UTC and answer HTTP 410. Free plans lost them on
  10 December. `POST /crawl/params-preview` was deprecated on 11 December.
- Pack 1.12.0 was last reviewed on 2026-09-11. It still treats v1 as available in `install-auth`, `sdk-patterns`,
  `known-pitfalls`, `upgrade-migration` and `prod-checklist`, and lists extract events in `webhooks-events`.

## 2. How results can mislead

| Fact in the docs | Consequence |
| --- | --- |
| `total` leaves out failed pages | `completed == total` does not show that nothing was lost |
| A page the site answered with 404 or 500 is in `data` | Error pages count as successes |
| Failed pages are listed only at `/errors`, and that list may leave some out | Both must be read, and neither is proof |
| `next` never goes away on a failed or cancelled crawl | Stop when a page returns no documents |
| The API returns results for 24 hours; activity logs keep them longer | Evidence must be captured soon |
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
| Zero data retention | 1 more |
| Redaction on each PDF page after the first | 4 more |

- PDFs: the docs add 1 credit per PDF page. Two public reports (46 for 46 pages, 194 for 194) suggest that the first page
  is not charged twice.
- Cached pages cost the same as fresh ones.
- Pages the site answers with 401, 403 or 429 are free. Other error pages are charged.
- Crawls and batches are billed in the background, possibly hours later.
- A crawl without `limit` can take 10,000 pages, and only 1 credit is checked before it starts.
- An agent run without `maxCredits` can use 2,500.
- LinkedIn, Instagram, TikTok video and X have their own prices.

## 5. Agent runs

- Reaching the cap gives `failed` with `stopReason: credit_limit_reached` and sometimes `partial`. The errors page says
  these runs are not billed.
- Cancelled runs also report `failed`.

## 6. What people report

Each row is a report. Nobody here reproduced any of them.

| Need | Evidence | Strength |
| --- | --- | --- |
| Code broken by the v1 shutdown | About a dozen projects in the month to 24 December, among them [rpiv-mono #398](https://github.com/juicesharp/rpiv-mono/issues/398), [primer #1162](https://github.com/primerhq/primer/issues/1162) and [bike4mind #10405](https://github.com/Bike4Mind/bike4mind/issues/10405) | Strongest on GitHub |
| Success without usable content | [firecrawl #5759](https://github.com/firecrawl/firecrawl/issues/5759), [firecrawl #2413](https://github.com/firecrawl/firecrawl/issues/2413), [Hacker News](https://news.ycombinator.com/item?id=46149717) | Strong, since 2024 |
| Credits gone sooner than expected | [Marketplace reviews](https://aws.amazon.com/marketplace/reviews/reviews-list/prodview-7k4jqczw7ayo4), [n8n](https://community.n8n.io/t/x/222052), [codex #59538](https://github.com/openai/codex/issues/59538) | Strongest outside GitHub; the reviews may be solicited |
| Webhooks that miss failures | [evidara #558](https://github.com/philipplukas/evidara/issues/558), [releases #1287](https://github.com/buildinternet/releases/issues/1287) | Few complaints, but common in code |
| Agent runs that need checking | [firecrawl #3552](https://github.com/firecrawl/firecrawl/issues/3552) | Weak: about four issues |
| Self-hosted servers answer 400 to Firecrawl's own clients | [firecrawl #6133](https://github.com/firecrawl/firecrawl/issues/6133), [firecrawl-mcp-server #471](https://github.com/firecrawl/firecrawl-mcp-server/issues/471) | Strong, but a vendor fault being fixed |

Earlier drafts used [firecrawl #4083](https://github.com/firecrawl/firecrawl/issues/4083) as evidence of billed JSON failures. That issue is about self-hosted settings, so it
is no longer used.

## 7. What public code shows

- **Migration:** 111 of 122 "dead" findings were right. The 11 false ones were open version ranges. 12 dead calls were
  missed. SDK method names from v1 came back as deprecated aliases (Python 4.28, JS 4.49), so they no longer always break.
- **Webhooks:** all 27 event-name findings were right, and at least 10 of 15 receivers wait for `crawl.failed`. The
  sample is biased, because one search used that phrase. Rules about signatures were mostly wrong.
- **Result files:** files saved from the Python SDK use other field names, and drafts rejected them. A login page
  returned for all 200 URLs passed as usable.

An independent review then ran every command on awkward inputs and found 15 more faults that the tests had missed. Among
them were a suggested limit that went over the budget, `/extract` calls missed when the address is built from a variable,
and a wrong webhook address reported as a security fault.

All of these were fixed before release, and each has a test.

## 7a. What Firecrawl already offers

- Skills for scraping, crawling, mapping, searching, agent runs and monitors. They teach how to make a call.
- `/v2/support/ask`, which explains a single problem such as a short crawl or a silent webhook. It needs a key.
- A migration prompt in its v2 guide, and credit usage in its dashboard and CLI.

None that was read judges every page of a result, lists dead code by line, tests a receiver, or turns a budget into a
limit. Nobody has compared the migration prompt with our migration skill.

## 8. Open questions

1. Do the dead routes really answer 410 for every kind of key?
2. Does the first page of a PDF add a credit?
3. Which error codes appear besides `EXTERNAL_LINK`?
4. Do agent webhook events carry `webhookId`?
5. How long does background billing take?
