# Firecrawl Cost Estimator

**Says what a Firecrawl job can cost, and which limit fits the budget.**

## Problem

Firecrawl's most expensive settings are the ones people do not set. A crawl without a limit can take 10,000 pages, JSON output makes each page cost five credits, and a PDF is charged by the page. The bill is the first time anyone sees it.

## Solution

A script prices the request from a dated table, and works back from a budget to a limit.

## W5

| | |
| --- | --- |
| **Who** | Anyone who pays for Firecrawl |
| **What** | The most it can cost, and the limit that fits |
| **When** | Before the job starts |
| **Where** | Claude Code, on the request itself |
| **Why** | Expensive defaults show only on the bill |

## Stack

| Layer | Choice |
| --- | --- |
| Prices | `references/prices.json`, dated |
| Analysis | `scripts/estimate_cost.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Works from a budget to a limit.**
2. **Prices the real request**, and names any field it cannot price.
3. **Counts PDF pages**, which are easily missed.
4. **Status:** offline-tested; not proven on a live account.
