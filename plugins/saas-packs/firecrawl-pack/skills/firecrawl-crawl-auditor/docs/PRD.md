# PRD: firecrawl-crawl-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.2

## Problem

A finished crawl can say "14 of 14" while pages are missing. Firecrawl leaves failed pages out of the total and counts a page the site answered with 404 as a success. Bad pages then reach a search index and show up later as bad answers.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer loading a search index | The crawl is finished | Which pages to keep, and which to fetch again |
| Anyone with a short crawl | Pages seem to be missing | Where they went |

## Success criteria

1. Every planted page gets its planted state.
2. A partial or incomplete result is never called usable.
3. No page text, key or URL secret reaches a receipt or report.

## Functional requirements

- **FR-1:** Give each URL one state.
- **FR-2:** Join results with the job's error list.
- **FR-3:** Warn about pages that are not in the file at all.
- **FR-4:** Capture a job by ID without spending credits.

## Out of scope

- Starting or repeating a crawl.
- Judging whether a page's text is correct.
- Finding pages that neither the results nor the error list mention.
