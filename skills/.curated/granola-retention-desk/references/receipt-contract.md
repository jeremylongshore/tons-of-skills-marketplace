# Retention desk: receipt, plan and execute contract

Three files, all our own formats (not Granola API objects), all written with mode 0600 and never
overwritten without `--force`. Keep them outside the repository: the capture receipt and the plan
hold note titles and short quotes. Stdout from every script carries codes and counts only.

| File | Written by | Read by |
| --- | --- | --- |
| Capture receipt | `capture_retention.py` | `plan_retention.py` |
| Plan (`{"plan": {...}, "plan_sha256": "..."}`) and optional Markdown | `plan_retention.py` | a person, then `execute_plan.py` |
| Execute receipt | `execute_plan.py --execute` | a person, an auditor |

## Inputs

- **Subject** (`--subject` or the context's `subject`): the person or company named in the request,
  1 to 120 characters. It is sent as the `query` of both search POSTs.
- **Context JSON** (`--context`, optional, user-supplied because Granola has no settings API):

| Field | Type | Meaning |
| --- | --- | --- |
| `subject` | string | Used when `--subject` is not given |
| `workspace_retention_days` | integer | The workspace retention setting as the admin reads it; reported, never inferred |
| `key_may_delete` | `true`, `false` or absent | Whether an admin enabled API deletion. Absent means unknown. `false` makes execute unavailable |
| `plan` | string | The plan the user says they are on (`basic`, `business`, `enterprise`) |

- **Window** (optional): `--window-start` and `--window-end`, ISO-8601 with a timezone, closed (end
  not after now). Notes created outside `[start, end)` are dropped and counted.
- **MCP capture** (`--mcp-capture`, Basic plan): `{"plan", "tools_listed": [...], "hits": [{"note_id",
  "title", "created_at", "quote"}]}`. `tools_listed` must be the names `tools/list` returned; an empty
  or missing list is refused with `mcp-tools-not-listed`.

## Capture receipt fields

```json
{
  "schema_version": 1, "receipt_kind": "granola-retention-desk/capture", "source": "api",
  "capture": {"tool": "capture_retention.py", "offline_replay": false, "fixture_dirs": [],
              "started_at": "...", "base_host": "public-api.granola.ai"},
  "window": null, "filters": {"subject": "...", "notes_outside_window": 0},
  "plan": {"stated": "enterprise", "probe_key_type": "..."},
  "probe": {"status": "probe-ok", "notes": "ok", "legal_holds": "ok", "deletion_permission": "unknown: ..."},
  "context": {"workspace_retention_days": 365, "key_may_delete": false, "source": "user-supplied"},
  "notes_search": {"state": "ok", "complete": true, "invalid_ids": 0,
                   "hits": [{"note_id": "...", "title": "...", "created_at": "...", "folders": [],
                             "snippet": "<=160 chars", "instruction_like": false}]},
  "transcript_search": {"state": "ok", "complete": true, "invalid_ids": 0,
                        "hits": [{"note_id": "...", "segment": {"id": "...", "speaker": "them",
                                  "start_time": "...", "end_time": "...", "quote": "<=160 chars",
                                  "instruction_like": false}}]},
  "notes": {"<note_id>": {"read": "ok", "sha256": "...", "updated_at": "...", "created_at": "...",
                          "owner_email": "...", "folders": [], "has_summary": true}},
  "legal_holds": {"state": "read", "complete": true,
                  "holds": [{"id": "...", "name": "...", "status": "active", "note_ids": [], "custodian_emails": []}]},
  "requests": [{"seq": 1, "method": "GET", "path": "/notes", "params": {}, "status": 200}],
  "stats": {"requests": 10, "rate_limited_responses": 0, "attachment_urls_seen": 0},
  "completeness": {"complete": true, "reasons": []}
}
```

- `requests` is the shared client's `request_log`: every request, including search bodies.
- Quotes are whitespace-collapsed, redacted with the shared client's `redact` (key-shaped strings
  become `[REDACTED]`) and cut to 160 characters. The full note or transcript is never stored.
- `notes.<id>.sha256` is SHA-256 over the canonical JSON of the Get Note response (attachment URLs
  already replaced by the client's "seen" marker). It is the fingerprint the drift check compares.
- `legal_holds.state` is `read`, `not-checked` (no Enterprise key) or the client's error code.
- `completeness.reasons`: `notes-search-<state|incomplete>`, `transcript-search-<state|incomplete>`,
  `note-cap-hit` (more than 200 notes), `note-read-failed`, `mcp-source-no-transcripts-or-holds`.

## Plan fields

The plan's SHA-256 is over the canonical JSON of the `plan` object: keys sorted, separators `,` and
`:`, UTF-8, no ASCII escaping. The same receipt always yields the same hash.

| Field | Meaning |
| --- | --- |
| `mode` | `delete`, or `hold-proposal` (`--propose-hold`: every action is `none`) |
| `requested_action` | `trash` (default), `permanent-delete` (`--permanent`), `transcript-delete` (`--transcript-only`) |
| `permanent_flag`, `irreversible`, `notices` | Set when an irreversible action is proposed; the notice says permanent deletion is irreversible |
| `hold_state_source` | `read` or `unknown` |
| `deletion_permission` | `{"state": "disabled" / "enabled" / "unknown", "basis": "..."}`; enabled and disabled are user-stated |
| `execute_available`, `execute_blocked_by` | False with reasons for: hold proposal, MCP source, deletion stated disabled, no actionable item |
| `workspace_retention` | `{"days", "source"}` as supplied |
| `items[]` | `note_id`, `title`, `created_at`, `folders`, `matched_by`, `basis`, `evidence[]`, `hold_state`, `blocking_holds`, `released_holds`, `hold_note`, `action`, `action_reason`, `note_read`, `note_sha256`, `updated_at` |
| `evidence[]` | `kind` (`notes-search-snippet` or `transcript-segment`), segment ID, speaker (`me`/`them`), times, `quote`, `basis`, `instruction_like` |
| `hold_proposals`, `admin_actions` | Work for a person in Granola; the skill does none of it |
| `totals` | `notes_in_scope`, `found_by_notes_search`, `found_by_transcript_search`, `transcript_hits`, `trash`, `permanent_delete`, `transcript_delete`, `blocked_by_hold`, `hold_unknown`, `no_action`, `stated`, `inferred`, `instruction_like_flagged` |
| `coverage_gaps` | Codes below |
| `execute_rules` | The rules execute enforces, copied into every plan |

**Stated and inferred.** A citation is `stated` when the subject's full name appears in it, and
`inferred` when search returned it but the quote lacks the full name (for example a first name).
An item is `stated` when any of its citations is.

**Hold rules.** A hold covers the notes in its `note_ids`. `active` blocks: the item gets `none`
(whether trash is allowed on a held note is unconfirmed, research question 10). `released` does not
block. Any other status, and a note owned by an active hold's custodian but not listed, is
`unknown`. When holds were not read, every item is `unknown`.

**Action rules.** `none` for a held note, an unreadable note (no fingerprint), or a hold proposal.
With hold state `unknown`, `trash` is allowed, `--permanent` falls back to `trash` with the reason
stated, and `--transcript-only` gets `none`. Transcript deletion is treated as irreversible because
Granola documents no trash for transcripts.

## Coverage gap codes

`private-notes-not-visible`, `deletion-propagation-unconfirmed` and `folder-membership-unconfirmed`
(always); `hold-state-unknown`, `hold-custodian-scope-unconfirmed`, `notes-search-missed-some`,
`notes-outside-window`, `mcp-no-transcripts`, `mcp-30-day-cap`, and every capture completeness
reason.

## Execute rules and receipt

1. `--plan-sha256` must be 64 lowercase hex characters, equal the recomputed hash and the hash
   stored in the file, or the run refuses with `plan-hash-mismatch` before any request.
2. Refused before any request: `nothing-to-execute` (hold proposal), `source-not-api`,
   `deletion-disabled-stated`, `permanent-flag-missing` (plan not made with `--permanent`),
   `permanent-flag-required` (execute command lacks `--permanent`), `hold-state-unknown` (a
   permanent or transcript deletion on an item whose hold state is unknown; **trash stays allowed**),
   `invalid-plan` (an action on a held item, or no fingerprint), `missing-api-key`,
   `execute-offline-refused` (fixture replay only verifies).
3. Confirmation: on a TTY, type the first 12 characters of the hash; otherwise `--yes`. Without
   either: `confirmation-required`.
4. Drift check, immediately before acting: every actionable note is re-read. `note-gone` (404),
   `note-unreadable:<code>`, `note-changed` (fingerprint differs), `newly-held:<hold>`, and
   `hold-state-unknown` (holds were read for the plan but cannot be re-read now) each stop the run
   with no action taken (`stopped-drift`, exit 1).
5. Held items are skipped. Only the listed actions are sent, through `write_transport.py`, in plan
   order. The first failure stops the run; later items are `not-attempted`. No retries.
6. A 403 is reported as `deletion-disabled`: "deletion disabled by an admin (off by default)". A
   403 whose message names a hold, or 409 or 423, is `blocked-by-hold` (status codes unconfirmed).

```json
{
  "schema_version": 1, "receipt_kind": "granola-retention-desk/execute",
  "plan_sha256": "...", "plan_file": "plan.json", "subject": "...", "confirmation": "--yes",
  "started_at": "...", "finished_at": "...", "status": "completed",
  "drift": [], "results": [{"note_id": "...", "action": "trash", "outcome": "done", "http_status": 204}],
  "deletion_permission_observed": "enabled (a deletion succeeded)",
  "totals": {"done": 4, "failed": 0, "not-attempted": 0, "skipped-held": 1, "skipped-no-action": 0},
  "requests": {"read": [], "write": [{"method": "DELETE", "path": "/notes/...", "params": {}, "status": 204}]},
  "rules": ["..."]
}
```

`status` is `completed`, `stopped-drift` or `stopped-error`. Outcomes: `done`, `failed`,
`not-attempted`, `skipped-held`, `skipped-no-action`.

## The write transport

`write_transport.py` permits exactly `DELETE /notes/{id}` (optionally `permanent=true`) and
`DELETE /notes/{id}/transcript` to `https://public-api.granola.ai/v1`. It checks the method, path
and query before building a request and again in the transport, refuses redirects, sends only
`GRANOLA_API_KEY` (an Enterprise key never deletes), and redacts error text with the shared client.
The shared `granola_api.py` client still refuses every DELETE.

## Fields not confirmed live

Search request and response bodies (`query`, `results`, `snippet`, `segment`), `folder_membership`
on hits and Get Note, `updated_at`, the legal-hold object (`legal_holds`, `status`, `note_ids`,
`custodians`; Enterprise only), the DELETE responses and their status codes, whether trash is
allowed on a held note, and how a deletion propagates (research question 10). Each is optional in
the scripts: a missing field is a gap, never a guessed value.

## Exit codes

| Script | 0 | 1 | 2 |
| --- | --- | --- | --- |
| `capture_retention.py` | probe ok, or captured with nothing in scope | captured with notes in scope | a fixed error code |
| `plan_retention.py` | nothing in scope | notes in scope | invalid receipt or output |
| `execute_plan.py` | completed, or verified with no drift | stopped (drift or a failed action) | refused or invalid input |
