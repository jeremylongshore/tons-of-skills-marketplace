# Firecrawl Spend Reconciler

**Says what Firecrawl work can cost before it runs, and where the credits went after.**

## Problem

One credit per page is only the start. JSON output adds 4 credits to each page, PDFs are charged by the page, a crawl with no limit can take 10,000 pages, and an agent run with no cap can use 2,500 credits. People find out when the credits are gone.

## Solution

One script with three modes: estimate a plan, check finished jobs, and list usage by key.

## W5

| | |
| --- | --- |
| **Who** | Whoever pays for Firecrawl |
| **What** | Credits planned, expected and reported |
| **When** | Before a large job, or when credits run out |
| **Where** | Claude Code, on a plan, saved jobs or the account |
| **Why** | Defaults with no limit are the expensive ones |

## Stack

| Layer | Choice |
| --- | --- |
| Prices | `references/prices.json`, dated |
| Analysis | `scripts/reconcile_spend.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Shows the most a plan can cost**, and names the missing cap.
2. **Refuses to guess** a price.
3. **Never starts a job.**
4. **Status:** offline-tested on synthetic files; not proven on a live account.
