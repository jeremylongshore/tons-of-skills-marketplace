# ADR: granola-crm-sync-auditor: reconcile a capture with a supplied export, write nothing

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Accepted

## Context

Granola's REST API lists notes by folder, but only notes with a summary (pack research 002, § 2);
unsummarised notes are reachable, if at all, by ID or transcript search (open question 3). Whether Get
Note returns folder membership is open (question 2). The CRM side has no Granola API: the user owns
the CRM export, and its column names are guesses until a live export confirms them (question 8).
Attio overwrites manual edits on resync; HubSpot associations are additive and deletions propagate.

## Decision

Four standard-library scripts around one receipt:

- `capture_crm_sync.py` probes, lists each synced folder over a closed window, reads each in-window
  note for summary presence and folder membership, and reaches unlisted notes through
  `--transcript-query` and `--note-id`. It keeps IDs, titles, dates and flags only. `--mcp-notes`
  builds the same receipt from the hosted MCP on Basic.
- `reconcile.py` reads the CSV export with fixed HubSpot-style and Attio-style column profiles (or an
  explicit column map), matches by external ID then by title plus date (fuzzy, flagged), and classes
  each note and row with a stated fact and an inferred reason.
- `render_report.py` lays out the Markdown and CSV report; `sync_common.py` holds shared helpers.

Edits after sync are detected by last-modified date, not by comparing text: the receipt holds no
summary text, and a CRM body rarely equals a summary.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Guess CSV columns by similarity | Column names are unconfirmed; a wrong guess silently mis-classes rows. Refuse and ask for a column map |
| Call the HubSpot or Attio API directly | Needs a second credential and scope; the PRD reads CRM state from a supplied export |
| Push missing notes to the CRM | The PRD forbids CRM writes; resharing is a person's decision |
| Compare CRM body with the summary | Needs summary text in the receipt and gives false positives on every reworded row |
| Match on attendees | Attendees on Get Note are unconfirmed live (question 2) |

## Future: a continuous version

Granola webhooks emit `note.generated` (a summary now exists, so the note can sync) and `note.edited`
(the note changed after sync). A receiver for those two events, checking the CRM a short time later,
is the path to a continuous auditor. It is not built now: webhook payloads carry no note content,
whether they fire for private notes is open (question 9), and no live account has been seeded.

## Consequences

**Positive:** every number is reproducible from one receipt and one export; nothing can change either
system; unlisted notes are named with how they were found.

**Accepted tradeoffs:** a renamed export column stops the run until a column map is supplied; fuzzy
matches need a person to confirm; a Granola edit after sync is not detected (dates are compared at day
granularity and the note's body is not stored).

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Load references, the receipt, the reconciliation and the report |
| `Bash(python3:*)` | Run the bundled scripts; capture makes GET and transcript-search requests only through `granola_api.py` |
