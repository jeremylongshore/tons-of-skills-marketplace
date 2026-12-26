# Firecrawl Crawl Auditor

**Shows which pages a finished crawl really got.**

## Problem

A finished crawl can say "14 of 14" while pages are missing. Firecrawl leaves failed pages out of the total and counts a page the site answered with 404 as a success. Bad pages then reach a search index and show up later as bad answers.

## Solution

One script saves a private receipt of the job. Another gives every page a state and lists what is missing.

## W5

| | |
| --- | --- |
| **Who** | Anyone who uses crawl results |
| **What** | A state for every page |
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

1. **Page by page**, not by the job's counters.
2. **Follows every results page** and stops safely when the link never ends.
3. **Private receipts** with no page text.
4. **Status:** offline-tested on synthetic files; not proven on a live account.
