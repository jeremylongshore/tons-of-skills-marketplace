# Firecrawl Migration Auditor

**Finds the Firecrawl code that stopped working on 17 December 2026.**

## Problem

Firecrawl shut down API v1 and every `/extract` route on 2026-12-17. Code that calls them gets HTTP 410. Old SDK versions call v1 without saying so, and some v2 changes raise no error at all.

## Solution

A script checks code, manifests and configs against 36 rules and lists each match by line.

## W5

| | |
| --- | --- |
| **Who** | Engineers with Firecrawl code |
| **What** | A list of dead and changed calls |
| **When** | When calls return 410, or before an upgrade |
| **Where** | Claude Code, on local files |
| **Why** | The old API is off, and some changes are silent |

## Stack

| Layer | Choice |
| --- | --- |
| Rules | `references/migration-rules.json`, dated |
| Analysis | `scripts/audit_migration.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Finds SDK versions**, not only URLs.
2. **Lists silent changes**, which no error will reveal.
3. **Needs no key and no network.**
4. **Status:** offline-tested on synthetic files; not proven on a live account.
