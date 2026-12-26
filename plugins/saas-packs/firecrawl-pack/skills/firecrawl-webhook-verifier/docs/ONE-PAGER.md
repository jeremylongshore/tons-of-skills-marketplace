# Firecrawl Webhook Verifier

**Tests a webhook receiver before real events depend on it.**

## Problem

Firecrawl never sends `crawl.failed`: a failed job sends `completed` with `success: true`. Code that waits for the failure event waits for ever. Signature checks also fail in two ways: they accept forged events, or refuse real ones because the JSON was rewritten before checking.

## Solution

A scan finds wrong event names and missing checks. A probe sends nine deliveries and reports each answer.

## W5

| | |
| --- | --- |
| **Who** | Engineers with a Firecrawl webhook |
| **What** | Pass or fail for nine deliveries |
| **When** | Before release, or after a missed failure |
| **Where** | Claude Code, on local code and a local receiver |
| **Why** | Failed jobs look successful |

## Stack

| Layer | Choice |
| --- | --- |
| Scan and probe | `scripts/verify_webhook.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Tests refusals as well as acceptance.**
2. **Catches the rewritten-JSON fault** with one delivery made for it.
3. **Local only**, by design.
4. **Status:** offline-tested on synthetic files; not proven on a live account.
