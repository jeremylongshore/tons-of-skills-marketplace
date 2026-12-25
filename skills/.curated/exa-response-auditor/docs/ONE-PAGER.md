# Exa Response Auditor

**Says which pages Exa really returned, and whether they are current.**

## Problem

Exa can answer 200 while some pages failed, came back empty or are missing. A throttle notice or a
proxy page can also arrive as success. A program that checks only the status passes this on as evidence.

## Solution

A script compares each request with its response and gives every URL a state and a freshness.

## W5

| | |
| --- | --- |
| **Who** | Engineers whose product relies on Exa results |
| **What** | A per-URL report of usable, failed, empty and missing |
| **When** | When answers look wrong, or before trusting a batch |
| **Where** | Claude Code, on saved calls |
| **Why** | A success status hides missing pages |

## Stack

| Layer | Choice |
| --- | --- |
| Analysis | `scripts/audit_responses.py`, offline |
| Capture | `scripts/capture_calls.py`, paid and capped |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Finds what is absent**, not only what failed.
2. **Honest about freshness**: unconfirmed is its own answer.
3. **Safe to keep**: receipts hold no page text.
4. **Status:** offline-tested on synthetic files; not proven on a live account.
