# PRD: firecrawl-webhook-verifier

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.5

## Problem

Firecrawl never sends `crawl.failed`: a failed job sends `completed` with `success: true`. Code that waits for the failure event waits for ever. Signature checks also fail in two ways: they accept forged events, or refuse real ones because the JSON was rewritten before checking.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer building a receiver | Before release | Proof that it accepts and refuses the right things |
| Reviewer | A job failed and nobody noticed | The line that missed it |

## Success criteria

1. The correct test receiver passes all nine deliveries.
2. Each faulty receiver fails only the deliveries its fault affects.
3. No address other than this computer is ever contacted.

## Functional requirements

- **FR-1:** Find events that do not exist, retired events and missing checks in code.
- **FR-2:** Send signed, forged, changed and repeated deliveries.
- **FR-3:** Refuse any address that is not local.

## Out of scope

- Testing a public address.
- Setting up webhooks in Firecrawl.
- Seeing whether repeated work ran twice inside the receiver.
