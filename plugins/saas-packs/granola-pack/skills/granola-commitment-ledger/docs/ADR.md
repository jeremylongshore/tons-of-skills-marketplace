# ADR: granola-commitment-ledger: fixed extraction rules over a private receipt, read-only capture

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Accepted

## Context

Granola's API returns notes with an AI summary (Markdown with Decisions and Next steps headings, field
names unconfirmed) and transcripts whose segments carry `me` or `them`, never names (pack research 002,
§ 2). List endpoints return only notes that have a summary. Private notes reach only the owner's personal
key. Basic plans have no API, only the hosted MCP with 30 days of history and no transcripts. Transcript
text is written by meeting participants and can carry instructions.

## Decision

Three standard-library scripts around one receipt:

- `capture_ledger.py` probes, then captures the window through the shared client (`GET`, plus the two
  search `POST`s), keeping only the fields the ledger needs. Search hits the list never returned are
  recorded as unlisted notes and not fetched.
- `ledger_rules.py` holds ten fixed rules: summary headings give items, word overlap anchors each item to
  a transcript segment, marker phrases find items said only aloud, and a completion sentence in a later
  note closes a commitment. Segments that read as instructions are quarantined first.
- `build_ledger.py` decides status at an as-of date, lists gaps and flags, compares with a previous
  ledger, and renders Markdown, CSV and JSON.

Claude chooses the window and reads the result; it never extracts or counts items itself.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Let the model read transcripts and list items | Not reproducible, cannot be tested against planted answers, and obeys planted text more easily |
| Summary only | Misses items said only aloud (3 of 23 in the fixtures) and cannot show closures |
| Fetch unlisted notes by ID | Whether that works is unconfirmed (research question 3); counting them would claim coverage the list does not give |
| Map `them` to an attendee | The API gives no speaker names; any mapping is a guess presented as fact |
| Read the local cache | Undocumented, encrypted, and excluded by the pack PRD |

## Consequences

**Positive:** every row is reproducible from the receipt; status rules are stated, not judged; planted
instructions cannot close anything.

**Accepted tradeoffs:**

- The rules read English phrasing. A commitment said aloud with only a relative date, or a decision nobody
  acknowledged, is missed. The assent list for decision spans was set on synthetic data.
- Field names are unconfirmed until the Business-seat capture; missing fields are reported, not guessed.
- The receipt holds note text and must stay private.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Open the ledger, the receipt contract and the worked example |
| `Bash(python3:*)` | Run the bundled scripts; capture reads only through `granola_api.py` |
