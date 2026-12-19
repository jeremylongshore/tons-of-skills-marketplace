# Workspace exposure receipt contract

`scripts/capture_exposure.py` writes the receipt. `exposure_findings.py`, `settings_drift.py` and
`render_report.py` read it and make no network calls. The receipt is our own evidence format, not a
Granola object. It is mode 0600 and never overwritten without `--force`. It holds member email
addresses: keep it outside the repository.

## Inputs

| Input | Required | Content |
| --- | --- | --- |
| `GRANOLA_ENTERPRISE_API_KEY` | live runs | An Enterprise Audit key. Sent only to `/audit`, `/analytics`, `/legal-holds` |
| `GRANOLA_API_KEY` | no | A notes key. It cannot read audit; with no Enterprise key it is what the probe reports |
| `--window-start`, `--window-end` | yes | ISO-8601 with a timezone; `[start, end)`; the end not after the capture time |
| `--settings` | no | Admin-recorded checklist: `settings` list of `key`, `scope` (default `workspace`), `value`, `screenshot`; plus `recorded_on`, `recorded_by`, `plan` |
| `--policy` | no | `rules` list of `key`, `scope` (a trailing `*` matches a prefix, e.g. `team:*`), `expected` |
| `--fixtures DIR` | no | Offline replay of saved captures (`audit.json`, `audit@cursor=<c>.json`, ...) |
| `--events-file FILE` | no | Audit events saved from an MCP tool result; sets `source: "mcp"` |
| `--max-pages`, `--page-size` | no | Paging bounds (defaults 200 and 100; `page_size` is an unconfirmed parameter name) |

## Receipt fields

```json
{
  "schema_version": 1,
  "receipt_kind": "granola-workspace-exposure",
  "source": "api",
  "synthetic_fixture_replay": false,
  "capture": {"tool": "capture_exposure.py", "mode": "live", "captured_at": "...", "base_host": "public-api.granola.ai"},
  "window": {"start": "...", "end": "...", "bounds": "[start, end)"},
  "filters": {"applied_at_capture": "window only; --subject narrows at analysis"},
  "probe": {"status": "probe-ok", "audit_state": "ok", "analytics_state": "ok", "key_type": "...",
            "plan": "enterprise (the Audit API answered)", "enterprise_key_present": true, "missing": []},
  "audit_retention": {"days": 365, "recoverable_from": "...", "statement": "...",
                      "window_partially_unrecoverable": false, "unrecoverable_span": null},
  "audit": {"read": true, "state": "ok", "path": "/audit", "pages": 2, "complete": true,
            "server_window_filter": false, "events_read": 37, "events_in_window": 37,
            "events_outside_window": 0, "events_malformed": 0, "events_duplicate": 0,
            "order_observed": "ascending"},
  "events": [{"id": "evt_...", "id_reported": true, "type": "transcript.viewed", "collected_at": "...",
              "actor": {"id": "...", "email": "..."}, "target": {"note_id": "...", "note_owner_email": "..."},
              "metadata": {}}],
  "analytics": {"read": false, "state": "not-found"},
  "settings": {"supplied": true, "source": "user-supplied", "sha256": "...", "rows": []},
  "policy": {"supplied": true, "source": "user-supplied", "sha256": "...", "rules": []},
  "requests": [{"seq": 1, "method": "GET", "path": "/audit", "params": {}, "status": 200}],
  "stats": {"requests": 4, "rate_limited_responses": 0},
  "gaps": ["analytics_not_read"],
  "collection_complete": true
}
```

- The window is filtered client-side: the audit query parameters for a time range are unconfirmed,
  so `server_window_filter` is false and every page is read.
- Each event keeps only allowlisted fields, each checked against a strict pattern (IDs, emails, short
  tokens). A value that does not match becomes `[unrecognised]`; a value the client's redactor would
  alter (a key, a long random string) becomes `[redacted]`. Unknown metadata keys are dropped and
  their names listed. This is how planted instructions and key-shaped strings stay out of outputs.
- An event without a usable `type` or `collected_at` is malformed: counted, never kept. Duplicates
  (same `id`) are counted once.
- `collection_complete` is true only for an API capture whose paging finished. An MCP-file capture
  is never complete: the receipt cannot tell what the tool left out.
- Analytics keeps numeric values only, keyed by their field path.

## Findings (exposure_findings.py)

| Code | Risk | Rule | Basis |
| --- | --- | --- | --- |
| `external_access_grant` | high | `document.access_granted` to a grantee outside the workspace | stated with `grantee_external`; otherwise inferred from the grantee's domain |
| `notes_transfer_out` | high | `notes.transfer_out`; linked to a `data_export.requested` by the same actor within 72 h | stated; the link is inferred |
| `data_export` | high | `data_export.requested` | stated |
| `transcript_view_non_owner` | medium | `transcript.viewed` where the viewer is not among the note's owners | stated |
| `failed_login` | medium | `auth.login_failed` | stated |
| `api_key_use` | review | `workspace.public_api_key_used`, grouped by `metadata.api_key_id` | stated |
| `mcp_use` | review | `mcp.tool_used`, grouped by actor (MCP is OAuth, no key) | stated |

Workspace domains come from `--workspace-domain` (stated) or the domains of audit actors (inferred).
Internal grants and owner views are counted as `noise`. An event missing a field its rule needs is
listed as `unclassified`, never counted as a finding. `--subject` keeps events where the subject is
the actor, a note owner, the grantee, the added member or the attempted login: matched by member ID,
email, or a SHA-256 hex prefix (16 or more characters) of the lower-cased email.

## Settings (settings_drift.py)

A rule matches a recorded setting by `key` and `scope` (exact first, then a `*` prefix). Values compare
as lower-cased text. Output: `differences` (each citing scope, policy, recorded value, screenshot and
`recorded_on`), `matching`, `recorded_without_rule`, `rules_without_recorded_setting`.

## Gap codes

`analytics_not_read`, `audit_pages_incomplete`, `audit_events_malformed`, `audit_order_not_ascending`,
`events_unclassified`, `mcp_source_completeness_unknown`, `policy_not_supplied`,
`settings_not_supplied`, `subject_view_excludes_workspace_settings`, `unknown_event_types`,
`window_partially_unrecoverable`.

## Error codes (exit 2)

`window_required`, `invalid_window`, `open_window`, `out_required`, `output_exists`, `invalid_arguments`,
`input_missing`, `invalid_input`, `input_too_large`, `audit_read_failed`, `receipt_missing`,
`invalid_receipt`, `invalid_subject`, `settings_not_supplied`, plus the client's named errors.

## Unconfirmed live

Granola's audit schema beyond `type` and `collected_at` (research question 6, Enterprise only):
`id`, `actor`, `target`, `note_owner_email`, every `metadata` key, the list key `events`, the cursor
convention, the event order, the time-filter parameters and `page_size`. The Analytics path and shape
are not captured at all. Nothing here has run against a live Enterprise workspace.
