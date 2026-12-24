# Worked example: a 429 storm during a status incident

All data here is synthetic: the fixtures in `fixtures/triage/` (see `fixtures/README.md`). The
commands below are the ones that ran, with no `MISTRAL_API_KEY` set: `--offline-captures` answers
the key probe and both status reads from the saved files, so no request leaves the machine. The
capture clock was fixed at 2026-12-16T12:00:00Z (the `now` argument the tests pass to
`capture_triage.main`); run from a shell, the `Captured` line shows the wall-clock time instead and
nothing else changes. The outputs are the scripts' real output for that receipt.
`tests/test_mistral_failure_triage.py` asserts every number against `fixtures/ground_truth.json`
and checks that the packet below is byte-for-byte what `render_packet.py` produces.

## Situation

An application calling Mistral saw a wave of errors between 14:00 and 15:00 UTC on 2026-12-15.
The on-call engineer saw a "degraded performance" incident on status.mistral.ai and assumed
Mistral was the cause. The application exported its Mistral responses for that hour as JSON lines.

## 1. Probe

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_triage.py" --probe-only \
  --offline-captures "${CLAUDE_SKILL_DIR}/fixtures/triage/captures"
```

```json
{"key_state": "ok", "offline": true, "rate_limit_headers": "no_rate_limit_headers_observed", "status": "probe-ok"}
```

The saved `GET /v1/models` capture answered and carried no `x-ratelimit-*` headers; that is
recorded as a named state, not treated as "no limit". `offline: true` marks the replay. Without
`--offline-captures` and without a key, the same command stops with `key_state:
missing_api_key` and exit code 2.

## 2. Capture

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_triage.py" \
  --log "${CLAUDE_SKILL_DIR}/fixtures/triage/app-log-window.jsonl" \
  --window-start 2026-12-15T14:00:00Z --window-end 2026-12-15T15:00:00Z \
  --offline-captures "${CLAUDE_SKILL_DIR}/fixtures/triage/captures" \
  --out receipt.json
```

```json
{"collection_complete": true, "incidents_overlapping": 1, "key_state": "ok", "lines_malformed": 0, "out": "receipt.json", "records_in_window": 500, "records_outside_window": 0, "status": "captured", "status_read": "ok"}
```

Three reads, all answered from the saved captures: the probe and the two status reads. The
receipt is mode 0600. Because the status files were replayed, the receipt's `status.read_at` is
null and the snapshot time is the page's own `page_updated_at`; `synthetic` is true because the
log and status files carry the `_synthetic` marker (`synthetic_sources` names them), not because
the run was offline.

## 3. Analyse and report

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render_packet.py" receipt.json
```

The packet, verbatim:

````markdown
# Mistral failure triage packet

> SYNTHETIC data: built from fixtures, not from a real account.

Window 2026-12-15T14:00:00Z to 2026-12-15T15:00:00Z (60 minutes). Captured 2026-12-16T12:00:00Z (offline-captures).

## Verdict

Primary cause: `rate_limited_own_limit` (owner: **ours**), 212 of 266 errors (79.7%). 5.7% of it falls inside a status incident, but the class is our own, so the incident does not explain it: the overlap is coincident, not the cause.

## Evidence read

| Source | State | Detail |
| ------ | ----- | ------ |
| Key probe `GET /v1/models` | ok | rate-limit headers: no_rate_limit_headers_observed |
| Status JSON (status.mistral.ai) | ok | page updated 2026-12-15T15:04:00.000Z; read replayed from a saved capture (snapshot time is the page update time); 1 incident(s) overlap; feed covers window: yes |
| Application log | 500 records in window | 0 outside, 0 malformed; collection complete: yes |
| Error table (https://docs.mistral.ai/resources/error-glossary) | retrieved 2026-12-16 | age 0 days at capture; stale: no |

Totals: 500 responses, 234 successful, 266 errors (53.2%).

## Error classes

| Class | Owner | HTTP/code | Count | First seen | In incident | Basis | Next action |
| ----- | ----- | --------- | ----- | ---------- | ----------- | ----- | ----------- |
| `rate_limited_own_limit` | ours | 429/1300 x212 | 212 | 2026-12-15T14:07:02Z | 12 | documented_code | Our Organization's per-model rate limit (shared by every Workspace and key). Lower concurrency and honour Retry-After; an Organization admin reviews the limit in the Admin Panel. |
| `backend_out_of_capacity` | mistral | 503/3505 x41 | 41 | 2026-12-15T14:30:03Z | 41 | documented_code | Mistral-side capacity for this model, not our limit. Back off, retry later or fall back to another model; check the status page. |
| `spend_limit_api_key` (scope: api_key) | ours | 402/2313 x9 | 9 | 2026-12-15T14:50:40Z | 0 | documented_code | API-key spending limit reached: the error message names the limit and when it resets; a person with the right role raises it or waits. |
| `invalid_model` | ours | 400/1500 x3 | 3 | 2026-12-15T14:03:10Z | 0 | documented_code | Unknown, misspelled or retired model ID. Run the drift auditor; switch to the documented replacement. |
| `invalid_api_key` | ours | 401/- x1 | 1 | 2026-12-15T14:01:05Z | 0 | status_only | Key missing, wrong, expired or revoked. The key owner checks it in the console. |

Confirmed (documented status and code): 4 classes, 265 errors. Inferred (status only, or an undocumented code): 1 classes, 1 errors.

## By model

| Model | Errors by class |
| ----- | --------------- |
| `codestral-2508` | `invalid_model` 3 |
| `mistral-large-latest` | `backend_out_of_capacity` 41 |
| `mistral-small-latest` | `invalid_api_key` 1, `rate_limited_own_limit` 212, `spend_limit_api_key` 9 |

## Status incidents overlapping the window

53 of 266 errors (19.9%) fall inside an incident (time overlap only; components not matched to the failing endpoint).

| Incident ID | Impact | Started | Resolved | Components | Affected status |
| ----------- | ------ | ------- | -------- | ---------- | --------------- |
| SYNTHETIC-inc-0002 | minor | 2026-12-15T14:30:00Z | 2026-12-15T14:45:00Z | Completion API | degraded_performance |

## Rate and latency

Busiest error minute: 2026-12-15T14:20Z with 12 errors; average 4.43 errors per minute.
Successful-response latency (n=234): p50 722 ms, p95 1151 ms, max 1190 ms.

## Not read or not proven

- `no_rate_limit_headers_observed`: GET /v1/models returned no x-ratelimit-* headers (whether it ever does is an open question); the Free-mode check relies on headers in the supplied log.

This packet changes nothing: no limit was raised, no credit added, no key rotated and no application traffic retried. Every next action is for a person to take.
````

## 4. Support bundle

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/redact_bundle.py" receipt.json --samples 1 --out support-bundle.json
```

One sample from the bundle (allowlisted fields only; `redactions_applied: 0` for this log):

```json
{
  "code": "1300",
  "model": "mistral-small-latest",
  "rate_limit_headers": {"retry-after": "1", "x-ratelimit-limit-req-minute": "120", "x-ratelimit-remaining-req-minute": "0"},
  "request_id": "SYNTHETIC-req-0033",
  "status": 429,
  "ts": "2026-12-15T14:07:02Z",
  "type": "rate_limited"
}
```

## Reading it

- The incident was real but small in effect: all 41 capacity errors (503/3505) fall inside it,
  yet 212 of the 266 errors are 429/1300, our own Organization limit, and only 12 of those fall
  inside the incident. The answer for the on-call lead is "ours, not Mistral's".
- The nine 402/2313 errors are a separate problem: the API key's own spending limit. A person
  with the right role raises it or waits for the reset named in the original log message.
- The three 400/1500 errors name `codestral-2508`; the drift auditor is the next tool for them.
- The single 401 has no `code`, by design of that response; it is classified from status only and
  counted under "inferred".
- Nothing was changed: no limit raised, no credit added, no key rotated, no traffic retried.

## Variation: the Free-mode trap

`fixtures/triage/free-mode-headers.json` holds three 429/1300 responses with
`x-ratelimit-limit-req-minute: 0`. The classifier returns `free_mode_no_api_budget` (owner: ours,
confirmed) and its next action says raising the limit cannot help: a billing admin enables
pay-as-you-go or a plan.
