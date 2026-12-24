# Triage receipt contract

`scripts/capture_triage.py` writes the receipt; `classify_errors.py`, `window_stats.py`,
`redact_bundle.py` and `render_packet.py` read it and make no network calls. The receipt is our
own evidence format, not a Mistral API object. It is written with mode 0600 and never overwritten
without `--force`. Keep it outside the repository and out of tickets: it holds model IDs, request
IDs and times. The support bundle is the shareable form.

## Log export recipe (what to give the capture)

Export one record per Mistral response for the window, from the application's own logs or
response middleware. JSON lines, a JSON array, or one JSON object are accepted (64 MiB, 200,000
records at most).

| Field        | Required | Content                                                                    |
| ------------ | -------- | -------------------------------------------------------------------------- |
| `ts`         | yes      | Response time, ISO-8601 with a timezone (`timestamp` is also accepted)     |
| `status`     | yes      | HTTP status as an integer (`http_status` is also accepted)                 |
| `model`      | no       | The model ID the request named                                             |
| `headers`    | no       | Response headers; only `x-ratelimit-*` and `Retry-After` are kept          |
| `body`       | errors   | The error body as returned (object or JSON string); `code`/`type` at top level also work |
| `latency_ms` | no       | Request latency in milliseconds                                            |
| `request_id` | no       | The application's or Mistral's request ID                                  |

Do not add prompts, completions or keys. If they are present they are dropped; the message text of
an error body is read once to pull the model ID out of "Invalid model: <id>" and then discarded.

Each kept value must match a strict pattern (model and request IDs `[A-Za-z0-9._:-]`, `type`
`[a-z0-9_]`, `code` digits). A value that does not match becomes `[unrecognised]`; a value the
redactor would alter (a key, a Bearer token, a long random string) becomes `[redacted]`. This is
how planted instructions and key-shaped strings are kept out of every output.

## Receipt fields

```json
{
  "schema_version": 1,
  "receipt_kind": "mistral-failure-triage",
  "synthetic": false,
  "synthetic_sources": [],
  "capture": {"tool": "capture_triage.py", "mode": "live", "offline_replay": false,
              "started_at": "...", "finished_at": "...",
              "base_host": "api.mistral.ai", "plan": {"probe": true, "status": true, "log": true},
              "http_attempts": 3},
  "window": {"start": "2026-12-15T14:00:00Z", "end": "2026-12-15T15:00:00Z"},
  "probe": {"ok": true, "offline": false, "standard": {"state": "ok", "model_count": 3,
            "rate_limit": {"state": "no_rate_limit_headers_observed", "headers": {}}}, "admin": null},
  "status": {"read": true, "state": "ok", "read_at": "...", "page_updated_at": "...",
             "indicator": "none", "components": [], "incidents_in_feed": 2,
             "feed_covers_window": true, "incidents": []},
  "requests": [{"read": "GET /v1/models", "state": "ok", "rate_limit": {}}],
  "log": {"sha256": "...", "bytes": 0, "entries_read": 0, "records_in_window": 0,
          "records_outside_window": 0, "lines_malformed": 0, "record_cap_hit": false},
  "records": [{"ts": "...", "status": 429, "code": "1300", "type": "rate_limited",
               "model": "mistral-small-latest", "rate_limit_headers": {"retry-after": "1"},
               "latency_ms": 40, "request_id": "..."}],
  "collection_complete": true
}
```

- The window is `[start, end)`, closed by capture time, at most 31 days.
- `collection_complete` is false when the status read was planned and failed, or the record cap
  cut the log. A missing key never makes it false: the probe records the key state instead.
- Incidents are kept when they overlap the window. An incident's span is `[started_at,
  resolved_at]`; an unresolved one runs to the window end. `incidents.json` holds only the latest
  50 incidents, so `feed_covers_window` is false when the feed is full and its oldest incident
  starts after the window start.
- `synthetic` is true only when a supplied document carries the fixture marker
  `"_synthetic": true`; `synthetic_sources` names which (`log`, `status`, `incidents`). Replaying
  real saved files with `--offline-captures` sets `capture.offline_replay`, not `synthetic`.
- `status.read_at` is the wall-clock time of a live status read. For a replayed capture it is
  null: the snapshot time is the page's own `page_updated_at`, not the replay clock.
- When the status JSON was not read, every incident figure the analyzers report (per-class and
  total overlap, `incident_explains_primary`) is null, meaning unknown, never a measured zero.
- Overlap is by time only; incident components are not matched to the failing endpoint or model.
  A class owned by `ours` is never explained by an incident: the verdict marks the overlap
  `coincident_own_class`.
- No message, prompt, completion, status-page update text or key is stored.

## Classes

The classifier keys on (HTTP status, `code`) from Mistral's
[error glossary](https://docs.mistral.ai/resources/error-glossary) (retrieved 2026-12-16; the
scripts flag the table stale when a capture is more than 30 days after that date).

| HTTP / code                 | Class                                  | Owner   |
| --------------------------- | -------------------------------------- | ------- |
| 429/1300                    | `rate_limited_own_limit`               | ours    |
| 429/1300 + limit header `0` | `free_mode_no_api_budget`              | ours    |
| 429 or 503 / 3505, 3801     | `backend_out_of_capacity`              | mistral |
| 500 or 503/1000, 503/3800   | `service_unavailable`                  | mistral |
| 402/2314                    | `no_api_budget`                        | ours    |
| 402/2308                    | `wallet_depleted`                      | ours    |
| 402/2300, 2302, 2303, 2304, 2306 | overage cap, payment failure, budget, Vibe budget, no plan | ours |
| 402/2309 to 2313            | `spend_limit_*` (Organization, Workspace, user group, user, API key) | ours |
| 403/2305, 2306, 2307        | Organization inactive, tier pending, spend check denied | ours |
| 400/1500                    | `invalid_model`                        | ours    |
| 400/3730                    | `ocr_too_many_pages`                   | ours    |
| 400/3740                    | `ocr_document_rejected_undocumented` (issue-reported only) | unknown |
| 401 (no code)               | `invalid_api_key`, status only         | ours    |
| other 429, 5xx, 402 without a documented code | `rate_limited_unclassified`, `server_error`, `payment_required` | unknown, mistral, ours |

`basis` is `documented_code`, `status_only` or `issue_reported_undocumented`; only the first is
`confirmed`. `type` is a cross-check: a mismatch is counted, never used to reclassify.

Rate limits are set per Organization and per model and are shared across every Workspace and key;
Workspace Quota rules can only make one Workspace stricter; Vibe and Mistral Code keys are limited
per user ([Workspace usage limits](https://docs.mistral.ai/admin/workspaces/usage-limits)).
Spending limits can be set per Organization, Workspace, user group, user or API key
([limits](https://docs.mistral.ai/admin/billing-usage/limits)).

## Gap codes in the packet

`key_absent`, `key_state_<state>`, `no_rate_limit_headers_observed`, `status_not_read`,
`status_feed_may_miss_window`, `log_record_cap_hit`, `log_lines_malformed`, `type_mismatch`,
`reference_table_stale`, `no_errors_in_window`. Each says what was not read and what that means
for the verdict.

## Exit codes

Capture: 0 captured (or probe ok), 2 a fixed error code on stdout. Analyzers: 0 ok, 2 malformed or
foreign receipt (code on stderr) or an existing output path.
