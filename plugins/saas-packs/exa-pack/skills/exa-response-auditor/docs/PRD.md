# PRD: exa-response-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-exa-v2-operator-prd.md` § 5.1

## Problem

Exa can answer 200 while some pages failed, came back empty or are missing. A throttle notice or a
proxy page can also arrive as success. A program that checks only the status passes this on as evidence.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer running retrieval | Answers cite dead or empty pages | Which URLs are usable |
| Engineer who needs current data | Prices or availability | Whether content is live |

## Success criteria

1. Every planted URL gets its known state.
2. A cached page is never called current when fresh content was requested.
3. Page text, search terms and URL secrets never reach the report or a receipt.
4. No paid call is sent without a ceiling.

## Functional requirements

- **FR-1:** Classify each requested URL as usable, failed, empty or missing.
- **FR-2:** Report freshness as live, cached, unconfirmed or not reported.
- **FR-3:** Detect throttle notices and non-JSON bodies behind a success status.
- **FR-4:** Say for each failed call whether a retry can help.
- **FR-5:** Capture new calls only under `--max-usd`, and save lengths and hashes instead of text.

## Out of scope

- Judging whether a page is true or relevant.
- Agent runs, monitors and Websets.
- Choosing freshness settings.
