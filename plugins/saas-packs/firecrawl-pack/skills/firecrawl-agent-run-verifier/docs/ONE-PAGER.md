# Firecrawl Agent Run Verifier

**Says which parts of an agent run are ready to use.**

## Problem

A Firecrawl agent returns neat JSON whether or not it found everything. A run stopped by its credit cap can leave partial rows. A finished run can hold text where a number belongs, or rows with no source.

## Solution

A script reads the run and its schema and gives one verdict, with the fields behind it.

## W5

| | |
| --- | --- |
| **Who** | Anyone who uses agent results |
| **What** | Accept, review, partial or reject |
| **When** | Before the data is used |
| **Where** | Claude Code, on a saved run or job ID |
| **Why** | Neat JSON can hide gaps |

## Stack

| Layer | Choice |
| --- | --- |
| Analysis | `scripts/verify_run.py` |
| Fetch | `scripts/firecrawl_api.py`, read-only |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Partial is not complete**, and is never shown as such.
2. **Names what it did not check.**
3. **Shows positions, not values**, so page text stays out of the report.
4. **Status:** offline-tested on synthetic files; not proven on a live account.
