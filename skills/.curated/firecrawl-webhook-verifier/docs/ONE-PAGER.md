# Firecrawl Webhook Verifier

**Shows whether a webhook receiver notices failures and refuses forgeries.**

## Problem

Firecrawl's documentation says there is no `crawl.failed` event: a failed crawl still sends `completed` with `success: true`. Its old v1 docs taught people to handle `crawl.failed`, so receivers wait for something that never comes. A signature check over rewritten JSON, or one that runs only when a secret is set, looks right in review and fails in use.

## Solution

One script reads the code and sends test deliveries to a local receiver. A bundled test file then stays in the project.

## W5

| | |
| --- | --- |
| **Who** | Engineers with a Firecrawl webhook |
| **What** | Faults found, and a test that stays |
| **When** | While building or reviewing it, or after a missed failure |
| **Where** | Claude Code and a local receiver |
| **Why** | No failure event exists, and signature faults are hard to see |

## Stack

| Layer | Choice |
| --- | --- |
| Scan and probe | `scripts/verify_webhook.py` |
| Regression test | `assets/firecrawl_webhook_template.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Finds the event that never comes**, also in filters and workflow exports.
2. **Tests the running receiver**, not only its code.
3. **Leaves a test behind.**
4. **Status:** offline-tested; not proven on a live account.
