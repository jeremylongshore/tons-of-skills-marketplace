# Firecrawl Migration Auditor

**Finds the Firecrawl code that stopped working in December 2026, and proves the fix.**

## Problem

Firecrawl shut down API v1 and every `/extract` route in December 2026. Code that calls them gets HTTP 410. Old SDK versions call v1 without saying so, a fallback to v1 now always fails, and some v2 changes raise no error at all.

## Solution

A script checks code, manifests and configs against 38 rules. Claude makes the approved edits. The script runs again and shows the difference.

## W5

| | |
| --- | --- |
| **Who** | Engineers with Firecrawl code |
| **What** | Dead and changed calls, fixed |
| **When** | When calls return 410, or before an upgrade |
| **Where** | Claude Code, on local files |
| **Why** | The old API is off, and some changes are silent |

## Stack

| Layer | Choice |
| --- | --- |
| Rules | `references/migration-rules.json`, dated |
| Analysis | `scripts/audit_migration.py` |
| Edits | Claude, after approval |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Finds SDK versions**, not only URLs.
2. **Lists silent changes**, which no error will reveal.
3. **Shows before and after**, ready for a pull request.
4. **Status:** offline-tested; not proven on a live account.
