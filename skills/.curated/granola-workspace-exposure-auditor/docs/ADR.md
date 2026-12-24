# ADR: granola-workspace-exposure-auditor: read the audit log, compare recorded settings, change nothing

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-18
**Status:** Accepted

## Context

Exposure evidence in Granola lives in the Enterprise Audit API (`GET /v1/audit`, ordered by
`collected_at`, one year, never backfilled). Its key type cannot read notes, and a notes key cannot
read it. Only the event names and `collected_at` are documented; the rest of the schema, the cursor
convention and any time-filter parameters are unconfirmed (research question 6). The Analytics API
path is unconfirmed. There is no settings API. No Enterprise workspace is available for live proof
(PRD § 10).

## Decision

Four standard-library scripts around one receipt, using the pack's shared read-only client:

- `capture_exposure.py` probes `/audit`, pages it fully and filters the window client-side (no
  guessed filter parameter), reduces every event to allowlisted, pattern-checked fields, tries
  `/analytics` as a non-fatal read, and copies the admin's settings checklist and policy.
- `exposure_findings.py` applies fixed rules per event type, labels each basis, counts field coverage
  and supports a `--subject` offboarding view.
- `settings_drift.py` compares settings with policy; a `team:*` rule makes Heads Up off for one team a
  single difference.
- `render_report.py` lays the numbers out and states what was not read.

Every audit field except `type` and `collected_at` is optional: a missing field makes an event
unclassified or lowers a coverage count, never produces a guessed finding.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Pass a time filter to `/audit` | Parameter names are unconfirmed; a wrong name would silently return everything or nothing |
| Report MCP use by key | MCP uses OAuth and has no key; grouping by actor is the only honest view |
| Treat every grant to a non-actor domain as external | Kept, but labelled inferred; the event's own `grantee_external` flag wins when present |
| Keep free-text metadata for context | Audit fields can carry planted instructions or keys; nothing downstream needs them |
| Use the MCP as the main path | No documented MCP tool returns audit events; MCP is a documented, completeness-unknown fallback |

## Consequences

**Positive:** one receipt reproduces every number; findings are tied to event IDs; the offboarding view
is the same rules on fewer events.

**Accepted tradeoffs:**

- Full paging of a year of events can be slow; `--max-pages` bounds it and marks the capture incomplete.
- Domain inference treats every actor domain as a workspace domain; `--workspace-domain` overrides it.
- Enterprise-only and offline-only until an Enterprise capture is recorded.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Load references, the receipt and the report |
| `Bash(python3:*)` | Run the bundled scripts; the capture makes GET requests only through `granola_api.py` |
