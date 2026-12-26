# PRD: firecrawl-migration-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.1

## Problem

Firecrawl shut down API v1 and every `/extract` route on 2026-12-17. Code that calls them gets HTTP 410. Old SDK versions call v1 without saying so, and some v2 changes raise no error at all.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer with a broken integration | Calls return 410 | Every dead line, with its replacement |
| Reviewer | An SDK upgrade is planned | What changes without an error |

## Success criteria

1. All 13 planted findings are reported and nothing else is.
2. Comments and other libraries' methods are not reported.
3. A file that cannot be read is never reported as clean.

## Functional requirements

- **FR-1:** Check URLs, methods, options and SDK versions against a dated rule table.
- **FR-2:** Give each finding a file, line, replacement and source.
- **FR-3:** List silent changes that apply to what was found.
- **FR-4:** Mark rules stale after 90 days.

## Out of scope

- Editing code.
- Checking which version a self-hosted server runs.
- Confirming anything against the live API.
