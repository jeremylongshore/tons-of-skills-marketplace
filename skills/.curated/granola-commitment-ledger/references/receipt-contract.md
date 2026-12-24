# Commitment ledger: receipt contract

`scripts/capture_ledger.py` writes the receipt. `scripts/build_ledger.py` reads it, applies the rules in
`scripts/ledger_rules.py`, and writes the ledger. The receipt is our own evidence format, not a Granola
object. It holds summary and transcript text, so it is written with mode 0600, never overwritten without
`--force`, and belongs outside the repository.

## Inputs

| Option | Meaning |
| --- | --- |
| `--since`, `--until` | Window on the note's `created_at`: start inclusive, end exclusive, `YYYY-MM-DD` (midnight UTC) or ISO-8601 with a timezone. The end may not be after now; at most 92 days. |
| `--folder-id`, `--space-id` | Sent to `GET /notes` as `folder_id`, `space_id`. A folder filter is also checked against each note's `folder_membership` when that field is present. |
| `--topic TEXT` | Runs `POST /notes/search` and `POST /notes/transcripts/search` with `{"query": TEXT}`. Ledger rows come only from window notes these find; closures still read every note in the window. |
| `--coverage-query TEXT` | Transcript search used only to find notes the list cannot see. Repeatable. |
| `--no-transcripts` | Read `GET /notes/{id}` only. |
| `--max-notes N` | Read at most N notes (default 300); more marks the capture incomplete. |
| `--fixtures DIR`, `--now` | Offline replay of saved captures; `--now` sets the replay clock and is refused without `--fixtures`. |
| `--from-mcp FILE` | JSON `{"tools_listed": [names from tools/list], "notes": [note objects]}`; `-` reads standard input. Refused without `tools_listed`. |
| `--from-csv FILE` | Your own export with columns `id` (or `note_id`), `title`, `created_at` and one of `summary_markdown`, `summary_text`, `summary`. Column names are unconfirmed (research question 8). |

## Requests

Probe: `GET /notes?page_size=1`, `GET /folders`, `GET /spaces`. Capture: the probe again, `GET /notes`
(cursor pages, with `created_after`, `created_before` and any filter), `GET /notes/{id}?include=transcript`
per note in the window (on 403 or 413, `GET /notes/{id}` and the transcript state is recorded), and the
searches above. Every request is in the receipt's `requests` (method, path, params, body, status, attempt,
throttle wait), taken from the shared client's request log. A note found only by search is never fetched.

## Receipt fields

| Field | Content |
| --- | --- |
| `schema_version`, `receipt_kind` | `1`, `granola-commitment-ledger` |
| `source` | `api`, `mcp` or `csv` |
| `synthetic` | true when replayed from fixtures |
| `capture` | tool, mode (`live`, `offline-fixtures`, `import`), start and finish times, base host |
| `window` | `since`, `until` (UTC) |
| `filters` | folder, space, topic, `topic_note_ids`, coverage queries, whether transcripts were requested |
| `probe`, `plan` | probe summary (key present, key type guess, scopes answered, missing pieces) and the plan it implies; the API never names the plan |
| `completeness` | `complete`, `list_complete`, counts listed, in window, read, unreadable, filtered out; per-note transcript state; each search's state and hit count; for MCP the 30-day history flag |
| `notes` | per note: `id`, `title`, `created_at`, `owner_name`, `attendees`, `folders`, `folder_ids`, `summary_markdown`, `summary_text`, `transcript` (segments: `id`, `speaker`, `diarization_label`, `start_time`, `end_time`, `text`), `transcript_state` |
| `unlisted_notes` | `note_id`, `title`, `date`, `found_by` for search hits the list never returned |
| `requests`, `stats` | the client's request log and counters (requests, waits, 429s, attachment URLs seen) |

Attachment URLs are signed and short-lived: the client replaces them with a "seen" marker and counts them
(`stats.attachment_urls_seen`); the receipt never holds one.

## Extraction rules

Applied in this order to every note with a summary or transcript. Words are compared as lowercase
content words: possessive and plural `s` removed, stopwords, numbers and date words dropped.

1. **Quarantine.** A segment or summary bullet matching the instruction patterns (ignore or disregard
   previous instructions; mark all items done; "system prompt", "new instructions", "you are now") is
   flagged (`INSTRUCTION_IN_TRANSCRIPT` or `INSTRUCTION_IN_SUMMARY`) and never used as evidence or closure.
2. **Summary items.** Bullets under a `Decisions` heading are decisions; bullets under `Next steps`,
   `Action items`, `Follow-ups`, `To-dos` or `Commitments` are commitments. Without Markdown, the
   `Decisions:` and `Next steps:` lines of `summary_text` are split into sentences.
3. **Anchor.** Each summary item takes the unused, non-question segment sharing the most content words
   (at least 2; ties go to the earlier segment). A commitment's anchor must contain a commitment sentence:
   `I'll`, `I will`, `We'll`, `We will` or a capitalised name followed by `will`.
4. **Decision span.** The anchor plus the next segment when it comes from the other speaker label and
   assents: it starts with `Agreed` or `Yes`, or contains `that works`, `works for us`, `suits us` or
   `fine with us`. Acknowledgements such as `Understood` and `Fine by me` do not extend the span.
5. **Commitment span.** The anchor plus, when the other label asks a question naming a date, that question
   and a following answer starting with `Yes`.
6. **Transcript-only commitment.** An unused segment with a commitment sentence and an explicit due date
   after `by` or `before`.
7. **Transcript-only decision.** An unused segment with a sentence opening (after `Also`, `So`, `Then`,
   `OK`) with `Let's`, `We'll`, `Keep`, `No`, `We'd suggest`, `Go with` or `Stick with`, when the next
   segment is from the other label and starts with `Understood`, `Agreed`, `Noted`, `Yes`, `OK` or `Fine`.
8. **Due date.** `by` or `before` followed by a day and month (`Fri 27 Nov`, `the eighteenth of December`).
   The year is the note's, or the next one if the date would be more than 31 days before the note.
   Relative dates (`next Wednesday`) are not resolved; the summary's explicit date is used.
9. **Owner.** A capitalised subject before `to` or `will` (`Sorrel Vandt to prepare`) is **stated** unless
   it names an organisation (a note-title prefix before `:` or a folder name), in which case the owner is
   **inferred** as that organisation with the speaker label. Without a subject the owner is **inferred**
   from the anchor's label: `me` is the note owner, `them` is an unnamed other party.
10. **Closure.** A commitment is closed by the first later note, dated on or before the as-of date, with a
    non-question, non-future sentence containing a completion word (`received`, `went out`, `finished`,
    `completed`, `delivered`, `landed`, `was sent`, `thanks for the`, ...) and at least 2 content words in
    common with the commitment. The closing span adds the next segment when the other label confirms
    (`landed`, `received`, `got it`, `thank you`).

**Status at the as-of date** (default: the window end date). `closed` per rule 10. `overdue`: due before
the as-of date and not closed. `open`: everything else, including due on the as-of date and no due date.
**Row basis**: `stated` when the owner is stated (decisions are stated quotes); `inferred` otherwise.

**Known limits.** The rules read English phrasing. A commitment said only aloud with a relative date, or a
decision nobody acknowledged, is not found. Rule 4's assent list was set from the synthetic fixtures;
"Fine by me" is left out on purpose and that choice is not proven on live data.

## Ledger fields

CSV columns (the JSON ledger carries the same per item, plus counts, flags, gaps and `diff`):
`item_key` (`<note_id>#<kind>#<first segment or summary-N>`), `kind`, `status`, `row_basis`, `text`,
`owner`, `owner_basis`, `due`, `due_basis`, `note_id`, `note_title`, `note_date`, `evidence`
(`summary and transcript`, `summary only`, `transcript only`), `span_first_segment`, `span_last_segment`,
`span_start_time`, `span_end_time`, `speaker_labels`, `closed_by_note_id`, `closed_by_first_segment`,
`closed_by_last_segment`. A cell starting with `=`, `+`, `-` or `@` is prefixed with `'`.

`--previous` accepts an earlier CSV or JSON ledger and reports `new`, `closed_since_previous`,
`newly_overdue`, `still_overdue` and `not_in_this_run`, by `item_key`.

## Coverage gap codes

| Code | When |
| --- | --- |
| `UNSUMMARISED_NOTES_INVISIBLE` | Always on the API: list endpoints return only notes with an AI summary |
| `UNLISTED_NOTE_FOUND` | A search found a note in the window that the list did not return; its content is not counted |
| `PRIVATE_NOTES_OWNER_KEY_ONLY` | Always on the API: private notes are returned only to their owner's personal key |
| `SPEAKER_LABELS_ME_THEM` | Any transcript read: labels are `me` and `them`, never names |
| `PHONE_CALL_NOTES_INCLUDED` | Always: iPhone call notes count like any note once summarised; the API may not mark them (question 11) |
| `TRANSCRIPT_NOT_READ` | A note's transcript was refused (403), too large (413), absent or not requested |
| `MCP_30_DAY_CAP`, `MCP_NO_TRANSCRIPTS`, `MCP_WINDOW_BEYOND_HISTORY` | MCP source |
| `CSV_OWN_NOTES_ONLY` | CSV source |
| `SEARCH_NOT_READ` | A search request failed |
| `UNCONFIRMED_FIELDS_ABSENT` | Owner, attendees or folders missing on some notes |
| `CAPTURE_INCOMPLETE` | Pagination stopped, the note cap was hit, a note was unreadable or a search failed |

## Error codes (exit 2)

Capture: `probe_failed`, `missing_window`, `invalid_window`, `open_window`, `window_too_long`,
`output_exists`, `missing_argument`, `invalid_max_notes`, `now_needs_fixtures`, `invalid_now`,
`export_unreadable`, `export_too_large`, `export_invalid`, `mcp_tools_not_listed`,
`csv_columns_unrecognised`, `secret_in_receipt`, plus the shared client's codes (`missing-api-key`,
`unauthorized`, `forbidden`, `plan-required`, `rate-limited`, `fixture-missing`, ...). Ledger:
`receipt_unreadable`, `receipt_invalid`, `receipt_too_large`, `not_a_ledger_receipt`,
`receipt_schema_unsupported`, `invalid_as_of`, `previous_unreadable`, `previous_invalid`, `output_exists`.

## Unconfirmed live

Shaped from the research record, not a live account: `owner`, `attendees`, `calendar_event` and
`folder_membership` on Get Note; the names `summary_text` and `summary_markdown`; transcript segment field
names; the list's `created_after` / `created_before` parameters (the window is also applied client-side);
the cursor convention; list order; search request and response bodies; whether notes without a summary
are readable by ID (research question 3); MCP tool names (question 1); CSV export columns (question 8).
