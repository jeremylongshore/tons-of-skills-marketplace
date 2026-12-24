# PRD: granola-crm-sync-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-granola-v2-operator-prd.md` § 5.2 (approved 2026-12-17)

## Problem

Granola's CRM sync (HubSpot, Attio and others) works per note and loses meetings quietly. Folder
auto-share covers only notes added after it was switched on, nothing syncs until a note has a summary,
Attio overwrites manual edits when a note resyncs, and HubSpot associations are additive. No view shows
which customer meetings never reached the CRM. The 1.x pack covered integrations with three template
skills (`deploy-integration`, `ci-integration`, `webhooks-events`) that read no data.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| RevOps or CRM owner | HubSpot or Attio fed by Granola | Which customer meetings are missing, stale or edited |
| Founder or seller | Business plan, own pipeline | Did my calls reach the CRM, and why not |
| Basic user | Hosted MCP only | The same check over 30 days, gaps stated |

## Success criteria

1. A probe runs first and names the missing plan, key or admin switch.
2. Matching is explicit: external ID first, then title plus date within a tolerance, flagged fuzzy.
3. Every planted answer in the seed record's CRM row is reproduced by the tests on both CSV styles.
4. Unsummarised notes, private notes, unconfirmed columns and the Basic cap are reported as gaps.
5. Nothing is written to Granola or any CRM; no key, transcript or summary text reaches any output.

## Functional requirements

- **FR-1:** `capture_crm_sync.py --probe-only` reads `/notes` and `/folders` and exits 0 only when notes answer.
- **FR-2:** Capture lists each synced folder over a closed window, reads each note for summary presence
  and folder membership, and reaches unlisted notes by transcript search or ID. Receipt mode 0600.
- **FR-3:** `reconcile.py` refuses an export whose columns it does not recognise, then classes every
  note and row with stated facts and an inferred reason.
- **FR-4:** `render_report.py` writes the Markdown report and CSV table.
- **FR-5:** Python 3.10+ standard library; tested offline on synthetic fixtures.

## Out of scope

- Writing to a CRM or resharing a note; the report hands each action to a person.
- A continuous monitor (see the ADR: webhooks are the future path).
- Reading CRM body text or comparing it with the summary.
