# PRD: firecrawl-crawl-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.1

## Problem

A finished crawl can say "14 of 14" while pages are missing. Firecrawl leaves failed pages out of the total, counts a 404 page as a success, and returns a login screen as an ordinary page. Bad pages then reach a search index and show up later as bad answers.

## Pain evidence

Success that holds no usable content is one of the two loudest complaints found outside GitHub, and recurs in Firecrawl's own issues from 2024 to now.

| Source | What it shows |
| --- | --- |
| [firecrawl #5759](https://github.com/firecrawl/firecrawl/issues/5759) | A 46-page PDF came back as page headers only, and cost 46 credits |
| [firecrawl #2413](https://github.com/firecrawl/firecrawl/issues/2413) | A site's error page was returned as content |
| [firecrawl #3968](https://github.com/firecrawl/firecrawl/issues/3968) | A PDF scrape returned another document's text under the right URL. This skill would not notice that |
| [Hacker News, December 2025](https://news.ycombinator.com/item?id=46149717) | Pages returned as only a header and menu. The author promotes a competing crawler |
| [Gologin review](https://gologin.com/blog/firecrawl-review/) | 5 of 7 pages from the cache differed from the live page |
| [Make community](https://community.make.com/t/80952) | May 2025: the step succeeds with an empty response |

**What this evidence does not show:** how often this happens. Each source is one report that nobody here reproduced.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer loading a search index | The crawl is finished | A list to filter before loading |
| Anyone with a short crawl | Pages seem to be missing | Where they went, and which are worth a second try |

## What the user keeps

`pages.csv`: every URL with keep, drop, retry or check, and the reason. `audit.md` records which file was checked, its hash, when, and the result. `retry-request.json` is written when the original request is supplied. The script writes all three, not the model.

## Success criteria

1. Every planted page gets its planted state.
2. A login page returned for every URL is never called usable.
3. A partial result is never called complete.
4. No page text or key reaches any file, and no URL query reaches the printed report.

## Functional requirements

- **FR-1:** Give each URL one state and one action.
- **FR-2:** Join results with the job's error list, and with a list of expected URLs when there is one.
- **FR-3:** Read API and Python SDK results, single scrapes and bare lists.
- **FR-4:** Warn about pages that are not in the file at all.
- **FR-5:** Capture a job by ID without spending credits.
- **FR-6:** Write a retry request that keeps the original settings, and only for pages a retry can help.

## Out of scope

- Starting or repeating a crawl.
- Judging whether the text is correct, or removing repeated menus.
- Finding near-duplicates.
