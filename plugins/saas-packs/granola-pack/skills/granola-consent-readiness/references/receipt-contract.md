# Consent-readiness receipt contract

`scripts/capture_consent.py` writes the receipt; `analyse_consent.py` and `render_report.py` read it
and make no network calls. The receipt is our own evidence format, not a Granola object. It is mode
0600 and never overwritten without `--force`. It holds user and attendee addresses, so keep it
outside the repository and out of tickets; the report is the shareable form.

## Inputs

| Input | Flag | Required | Shape | Live status |
| --- | --- | --- | --- | --- |
| Rollout profile | `--profile` | yes | `plan` (`basic`, `business`, `enterprise`), `workspace_domain`, optional `internal_domains`, `team`, `regions` (list), `claimed_external_call_share` (0 to 1), `users` (`email`, `training_opt_out` true/false), `phone_call_note_ids` (list) | user-supplied by design |
| Attendee data | `--attendees` | with `--source mcp` or `csv` | `{"meetings": [{"note_id", "title", "started_at", "attendees": [{"email"}]}]}`; for `mcp` and `csv` it is also the meeting list | stand-in for Get Note attendees: unconfirmed (research question 2) |
| Notice log | `--notice-log` | no | `{"entries": [{"note_id", "notice"}]}`; only note IDs with non-empty notice text are kept, never the text | user-supplied by design: Granola does not hold it |
| Settings checklist | `--settings` | no | `{"settings": [{"key", "scope", "value"}]}`; keys read: `heads_up`, `retention_days` | user-supplied: there is no settings API |
| Notes list | API, Business and Enterprise | for `--source api` on Business | `GET /v1/notes` items with `id`, `title`, `created_at` | documented; fields shaped from the research record |
| Audit events | API, Enterprise | for `--source api` on Enterprise | `GET /v1/audit` events of type `transcription.started` with `id`, `collected_at`, `target.note_id` | Enterprise-only; offline-only until an Enterprise capture exists (event schema: research question 6) |
| Get Note attendees | `--read-attendees` | no | `attendees` list on `GET /v1/notes/{id}`; absent means unknown | unconfirmed (research question 2) |

Plan routing: Business reads the notes list; Enterprise reads audit events; Basic has no REST API and
must use `--source mcp` or `--source csv`. The plan comes from the profile (the API does not report
it). On Basic and Business, audit events and Heads Up are reported as unavailable on the plan and are
never counted, even when a file holding them is present.

## Window

`--window-start` and `--window-end` take a date (whole days; the end date is included) or an
ISO-8601 time with a timezone. The window must have closed (end not after now) and be at most 366
days (the Audit API keeps one year). The window filter is applied client-side to `created_at`,
`collected_at` or `started_at`; items outside are counted, never kept.

## Receipt fields

```json
{
  "schema_version": 1,
  "receipt_kind": "granola-consent-readiness",
  "source": "api | mcp | csv",
  "capture": {"tool": "capture_consent.py", "captured_at": "...", "offline_replay": false, "base_host": "public-api.granola.ai"},
  "window": {"start": "2026-12-01T00:00:00Z", "end": "2026-12-17T00:00:00Z", "end_exclusive": true},
  "filters": {"meeting_list": "notes_api | audit | supplied", "window_filter": "...", "audit_event_type": null, "read_attendees_from_get_note": false},
  "probe": {"ok": true, "key_type": "...", "scopes": {}, "missing": []},
  "plan": {"stated_by": "profile (user-supplied)", "plan": "business", "audit_events": "read | unavailable-on-plan | not-read"},
  "profile": {"plan": "business", "workspace_domain": "example.com", "internal_domains": [], "regions": [], "users": [], "phone_call_note_ids": null},
  "settings": {"supplied": false, "rows": []},
  "notice_log": {"supplied": true, "note_ids": [], "entries_without_text": 0},
  "attendee_file": {"supplied": true, "meetings": 9},
  "meetings": [{"note_id": "...", "title": "...", "started_at": "...", "list_source": "notes_api", "event_ids": [], "attendees": [{"email": "...", "domain": "..."}], "attendee_source": "supplied | api | null"}],
  "meetings_outside_window": 1,
  "requests": [{"seq": 1, "method": "GET", "path": "/notes", "params": {}, "status": 200}],
  "client_stats": {},
  "coverage_gaps": [],
  "collection_complete": true
}
```

Titles are untrusted text: control and bidirectional characters are removed, key-shaped strings are
redacted and length is capped at 160 characters. Notice text is never stored.

## Report fields

Headed "Evidence for your counsel". Sections: notice tools (Heads Up: on, off, mixed per scope, not
recorded, or unavailable on this plan; the notice log); meetings with external participants (counts,
share against the profile's claimed share, a table of external meetings with no recorded notice step
with note ID, date, title, external domains, basis, phone call and audit event IDs); phone calls;
plan-level facts (training, users recorded as not opted out, retention); Granola's statement that the
user is responsible for consent, as a quote with its source URL; the open litigation, named as
context only; what was not read or proven; finding codes.

External participation has a basis on every row: `stated: attendee data` (an attendee's domain is not
in `internal_domains`), `inferred: a phone-call note always has an external party` (research section
3a), or `unknown: no attendee data`.

## Finding codes

| Code | Meaning |
| --- | --- |
| `EXTERNAL_NO_RECORDED_NOTICE` | A meeting with an external participant has no recorded notice step |
| `TRAINING_OPT_OUT_MISSING` | A Basic or Business user is recorded as not opted out of training |
| `TRAINING_OPT_OUT_NOT_RECORDED` | The profile does not say whether a user opted out |
| `HEADS_UP_OFF` | Heads Up is recorded as off for at least one scope (Enterprise) |
| `ATTENDEES_UNKNOWN` | A captured meeting has no attendee data |
| `INSTRUCTION_IN_DATA` | A title holds instruction-shaped text; it is withheld in the report and changes nothing |

## Coverage gap codes

`audit_unavailable_on_plan`, `audit_not_read`, `heads_up_unavailable_on_plan`,
`notice_log_not_supplied`, `attendees_unknown`, `phone_calls_not_identifiable`,
`retention_not_recorded`, `capture_incomplete`, `mcp_source`, `basic_30_day_cap`.

## Exit codes and error codes

Capture: 0 written or probe ok; 2 with one of `missing_argument`, `invalid_window`, `open_window`,
`window_too_long`, `invalid_profile`, `invalid_attendees`, `invalid_notice_log`, `invalid_settings`,
`plan_has_no_api`, `probe_failed`, `output_exists`, `output_unwritable`, or a shared-client code
(`unauthorized`, `forbidden`, `plan-required`, `not-found`, `rate-limited`, `missing-api-key`).
Analyse and render: 0 no findings, 1 findings, 2 `invalid_receipt` or `receipt_not_found` (render
also `output_exists`).

## Unconfirmed live

Attendees on Get Note (question 2), the audit event schema (question 6), whether a phone-call note is
marked (question 11), the notes list fields, and the pagination field names. All are optional in the
analyser: a missing field is reported as a gap, never guessed.
