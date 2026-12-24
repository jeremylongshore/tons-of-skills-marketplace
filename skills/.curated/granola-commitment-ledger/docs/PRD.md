# PRD: granola-commitment-ledger

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-granola-v2-operator-prd.md` § 5.1 (approved 2026-12-17)

## Problem

Granola writes a summary for every meeting, but nobody reads three weeks of them to see who still owes
what. Items said only aloud never reach the summary, items closed in a later meeting stay "open" in the
earlier note, and notes without a summary are invisible to the API's list endpoint. The 1.x pack
(`core-workflow-a`, `core-workflow-b`, `hello-world`, `sdk-patterns`) described generic workflows and read
no Granola data.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Founder, seller or PM | Uses Granola daily on Business | What was decided and who owes what, with the evidence |
| Team lead | Weekly review | What is new, closed and overdue since last week |
| Basic user | No API, MCP only | The same ledger over the last 30 days, with its gaps stated |

## Success criteria

1. A probe runs first and names the missing plan, key or admin switch.
2. Every row cites note ID, title, date and the summary passage or transcript span (segments, times,
   speaker labels), and is marked `stated` or `inferred`.
3. Every planted answer in the pack's notes fixtures is reproduced by tested rules: 9 decisions, 14
   commitments, 2 stated owners, 5 closed, 3 overdue, the unlisted note, the planted instruction.
4. A second run against a previous ledger reports new, closed and overdue items.
5. No key, summary or transcript text reaches standard output.

## Functional requirements

- **FR-1:** `capture_ledger.py --probe-only` reads `/notes`, `/folders`, `/spaces` once and exits 0 only
  when notes answered.
- **FR-2:** Capture reads a closed window (at most 92 days) through the shared read-only client, falls back
  to the summary when a transcript is refused, records search hits the list cannot see, and writes a mode
  0600 receipt it never overwrites without `--force`.
- **FR-3:** `build_ledger.py` applies the documented rules, decides status at an as-of date, lists coverage
  gaps and instruction flags, and writes Markdown, CSV and JSON.
- **FR-4:** `--from-mcp` and `--from-csv` build the same receipt for Basic plans and exports.
- **FR-5:** Python 3.10+ standard library; tested offline on synthetic fixtures.

## Out of scope

- Writing to Granola or any task tool; sending reminders.
- Reading the local Granola cache.
- Naming the person behind a `them` speaker label.
- CRM coverage (`granola-crm-sync-auditor`) and retention (`granola-retention-desk`).
