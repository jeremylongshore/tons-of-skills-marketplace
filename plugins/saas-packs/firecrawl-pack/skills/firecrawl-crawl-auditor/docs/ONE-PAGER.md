# Firecrawl Crawl Auditor

**Says which crawled pages to keep, drop, retry or check.**

## Problem

A finished crawl can say "14 of 14" while pages are missing. Firecrawl leaves failed pages out of the total, counts a 404 page as a success, and returns a login screen as an ordinary page. Bad pages then reach a search index and show up later as bad answers.

## Solution

One script saves a private receipt of the job. Another gives every page a state and an action, and writes the list.

## W5

| | |
| --- | --- |
| **Who** | Anyone who uses crawl results |
| **What** | An action for every page |
| **When** | After a crawl, before the pages are used |
| **Where** | Claude Code, on a saved result or job ID |
| **Why** | The counters can match while pages are missing |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture_job.py`, read-only |
| Analysis | `scripts/audit_crawl.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **A file to load**, not only a report.
2. **Catches one login page returned for every URL.**
3. **Works without a key** on saved results.
4. **Status:** offline-tested; not proven on a live account.
