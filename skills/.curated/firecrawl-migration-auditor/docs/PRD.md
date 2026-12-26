# PRD: firecrawl-migration-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.2

## Problem

Firecrawl shut down API v1 and every `/extract` route in December 2026. Code that calls them gets HTTP 410. Old SDK versions call v1 without saying so, a fallback to v1 now always fails, and some v2 changes raise no error at all.

## Pain evidence

The strongest and most current demand found on GitHub: about a dozen projects opened issues or pull requests about v1 or its 410 between 24 November and 24 December 2026.

| Source | What it shows |
| --- | --- |
| [rpiv-mono #398](https://github.com/juicesharp/rpiv-mono/issues/398) | Quotes the `ENDPOINT_REMOVED` response |
| [bike4mind #10405](https://github.com/Bike4Mind/bike4mind/issues/10405) | Calls failed on and off before the shutdown finished |
| [primer #1162](https://github.com/primerhq/primer/issues/1162) | Changing the path was not enough: results had moved to `data.web` |
| [onyx #20219](https://github.com/onyx-dot-app/onyx/pull/20219) | A pull request to move off v1 |
| [Audicle #264](https://github.com/ttlequals0/Audicle/issues/264) | A report of failing v1 calls |
| [yoshi-saddle #132](https://github.com/smalljiny/yoshi-saddle/issues/132) | Four v1 calls with a valid key all returned 410 |
| 201 public repositories, read by this script | 111 correct dead findings, 12 missed calls and 11 false ones. The misses and false findings are now fixed |

**What this evidence does not show:** lasting demand. Once projects have moved, this skill has little left to do, so review it in December 2027.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer with a broken integration | Calls return 410 | Every dead line, and the fix |
| Reviewer | An SDK upgrade is planned | What changes without an error |

## What the user keeps

The approved edits, and `firecrawl-after.md`: findings before and after, when each was measured, and what is left. It goes into the pull request.

## Success criteria

1. All 11 planted findings are reported and nothing else is.
2. Comments and other libraries' methods are not reported.
3. A file that cannot be read is never reported as clean.
4. A second run shows what was fixed even when lines have moved.

## Functional requirements

- **FR-1:** Check URLs, methods, options and SDK versions against a dated rule table.
- **FR-2:** Give each finding a file, line, replacement and source.
- **FR-3:** Tell a hosted call from a self-hosted one when the address and path are written apart.
- **FR-4:** List silent changes that apply to what was found.
- **FR-5:** Edit only after approval, then compare with the first run.
- **FR-6:** Mark rules stale after 90 days.

## Out of scope

- Editing without approval.
- Checking which version a self-hosted server runs.
- Confirming anything against the live API.
