# Receipt contract: granola-crm-sync-auditor

Three files pass between the scripts: the **receipt** (capture), the **reconciliation** (reconcile) and
the **report** (Markdown and CSV). All are written mode 0600 and never overwritten without `--force`.
"Unconfirmed" means shaped from Granola's documentation or the seed record, not from a live account.

## Inputs

| Input | Where from | Notes |
| --- | --- | --- |
| `GRANOLA_API_KEY` | environment | Personal or workspace key (Business or Enterprise). Never an argument, never printed. |
| Synced folder ID(s) | `--folder`, or `synced_folders[].id` in `--profile` | Checked against `GET /folders`. |
| Window | `--from` / `--to` (YYYY-MM-DD), or `window` in `--profile` | Required, inclusive, ends before today, at most 366 days. Applied to each note's `created_at` UTC day. |
| Folder auto-share date | `--automation-enabled-on`, or `folder_automation_enabled_on` in `--profile` | Optional; without it no note is blamed on automation (gap `automation-date-not-supplied`). |
| Match tolerance | `title_date_match.date_tolerance_days` in `--profile`, or `--tolerance-days` on reconcile | Default 1 day; 0 to 14. |
| Unlisted-note search | `--transcript-query TEXT`, `--note-id ID` (repeatable) | Only way to reach notes with no summary. |
| CRM export | `--crm FILE.csv` on reconcile | HubSpot-style or Attio-style, UTF-8 CSV, at most 32 MiB and 100,000 rows. |
| Column map | `--column-map FILE.json` | `{"row_id", "title", "date", "last_modified", "external_id" (or null), "vendor"}` naming CSV columns. |
| MCP notes (Basic) | `--mcp-notes FILE` or `-` | `{"tools_list": [names from tools/list], "plan": "basic", "notes": [{"id", "title", "created_at", "updated_at"?, "summary_present"?, "folder_ids"?}]}` |

### CRM columns (all unconfirmed live, research question 8 and GROUND-TRUTH.md section 2)

| Field | HubSpot-style | Attio-style |
| --- | --- | --- |
| `row_id` | `Activity ID` | `Note ID` |
| `title` | `Title` | `Title` |
| `date` | `Activity date` | `Created at` |
| `last_modified` | `Last modified date` | `Updated at` |
| `external_id` (Granola note ID) | `Granola note ID` | `External ID` |

`--vendor auto` picks the one profile whose columns are all present. If neither (or both) fits, the
run stops with `crm-columns-unrecognised`. Body and content columns are never read.

## Receipt (`kind: granola-crm-sync-receipt`, `schema_version: 1`)

| Field | Meaning |
| --- | --- |
| `source` | `api` or `mcp` (the CRM side is always `csv`, recorded in the reconciliation) |
| `window` | `from`, `to`, `closed: true`, `applied_to` |
| `filters` | `folders` (ID and name), `transcript_queries`, `note_ids` |
| `probe`, `plan`, `key_type` | From the probe: scopes answered, missing pieces, plan guess |
| `folder_automation_enabled_on`, `match_tolerance_days` | From flags or profile; null when not supplied |
| `notes[]` | `id`, `title`, `created_at`, `updated_at`, `summary_present` (true, false or null), `folder_ids` (null when not returned), `listed`, `found_by` (`list`, `transcript-search:<query>`, `note-id`, `mcp`) |
| `excluded` | Counts: `outside_window`, `not_in_synced_folder`, `folder_unconfirmed`, `undated` |
| `completeness` | `list_complete`, `get_errors`, `search_errors`, `unresolved` (found but not readable) |
| `gaps[]` | `code` and `detail` (table below) |
| `requests`, `stats`, `offline_replay` | Every request from the client's `request_log`, counters, replay flag |

No summary, transcript, attendee or attachment content is kept. Unconfirmed live: `folder_membership`,
`summary_text` / `summary_markdown`, the `folder_id` list filter, the cursor convention, the transcript
search request and response bodies.

## Reconciliation (`kind: granola-crm-sync-reconciliation`)

`receipt` (sha256, source, window, plan, folders), `crm` (sha256, vendor, columns, rows), `rules`,
`counts`, `rows[]`, `crm_rows_outside_window`, `unresolved_notes`, `gaps[]`, `open_questions[]`.

Each row: `class`, `method` (`external_id`, `fuzzy_title_date` or null), `fuzzy`, note fields
(`note_id`, `note_title`, `note_day`, `note_listed`, `note_found_by`), CRM fields (`crm_row_id`,
`crm_title`, `crm_day`, `crm_last_modified`), `reason_code`, `stated` (facts read from the evidence)
and `inferred` (the likely explanation, for a person to confirm).

### Rules

1. External ID first: a row whose note-ID column equals a captured note ID matches it, whatever its date.
2. Fuzzy: a row with no external ID, dated inside the window, matches an unmatched note when their days
   are at most the tolerance apart and their titles share at least 0.50 of their words (Jaccard on
   lower-case letters and digits). Best score wins, then the smaller gap; a tie is left unmatched.
3. `edited_after_sync`: matched, and CRM last-modified is more than the tolerance after the later of the
   row date and the note's last update.
4. CRM rows dated outside the window and not matched by ID are counted, never classed.

### Classes and reason codes

| Class | `reason_code` | Meaning |
| --- | --- | --- |
| `in_both` | `matched` | Clean match (fuzzy ones flagged) |
| `edited_after_sync` | `crm-edited-after-sync` | Attio overwrites manual edits on resync; HubSpot associations are additive and deletions propagate |
| `granola_only` | `no-summary` | The note has no summary; nothing syncs until one exists |
| `granola_only` | `before-folder-automation` | Created before folder auto-share was enabled |
| `granola_only` | `never-shared` | Neither of the above: manual share not done, or automation did not fire |
| `crm_only` | `no-matching-note` | No note fits the rules; the closest title is named when it passes the title bar |
| `crm_only` | `external-id-not-captured` | The row names a note outside the captured set |
| `crm_only` | `ambiguous-fuzzy` | Two notes fit equally well |

### Gap codes

`unsummarised-notes-not-listed`, `unsummarised-notes-not-searched`, `private-notes`,
`folder-filter-not-applied`, `folder-membership-unconfirmed`, `summary-field-unconfirmed`,
`folders-not-listed`, `list-incomplete`, `transcript-search-failed`, `automation-date-not-supplied`,
`mcp-no-transcripts`, `mcp-tool-names-from-tools-list`, `mcp-note-ids-unconfirmed`, `basic-30-day-cap`,
`crm-columns-unconfirmed`, `crm-body-not-compared`, `no-external-ids`.

## Exit codes and fixed errors

0 nothing to act on, 1 findings (any class other than clean `in_both`, or a fuzzy match), 2 invalid
input. Capture: `window-required`, `invalid-window`, `window-not-closed`, `window-too-long`,
`folder-required`, `folder-not-found`, `invalid-query`, `invalid-note-id`, `profile-invalid`,
`out-required`, `output-exists`, `probe-failed`, `mcp-input-invalid`, `mcp-tools-list-missing`, plus the
client's `unauthorized`, `forbidden`, `plan-required`, `not-found`, `rate-limited`, `missing-api-key`.
Reconcile: `receipt-invalid`, `crm-columns-unrecognised`, `crm-row-invalid`, `crm-not-utf8`, `crm-empty`,
`crm-not-csv`, `crm-too-large`, `column-map-invalid`, `invalid-tolerance`, `invalid-threshold`. Render:
`result-invalid`, `output-exists`, `output-paths-equal`.
