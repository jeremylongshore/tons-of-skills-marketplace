# Synthetic fixtures: mistral-failure-triage

**Every file in this folder is SYNTHETIC.** No record, ID, request ID, incident, model list or
header came from a real account or a real customer. IDs carry a `SYNTHETIC-` prefix and every log
record carries `"_synthetic": true`. The key-shaped string in `adversarial/` uses the obviously fake
prefix `SYNTHETIC-KEY-placeholder-`; no real key appears anywhere.

The planted answers are in [`ground_truth.json`](ground_truth.json). They implement the triage and
adversarial rows of the seed record
(`plugins/saas-packs/mistral-pack/000-docs/004-DR-STND-mistral-seed-sources.md`, section 1), and the
root tests `tests/test_mistral_failure_triage*.py` assert every one of them.

| Path | Shaped like | Planted answer |
| ---- | ----------- | -------------- |
| `triage/app-log-window.jsonl` | 500 application log records of Mistral responses over 60 minutes (2026-12-15 14:00 to 15:00 UTC) | 212 x 429/1300, 41 x 503/3505 (all inside the incident), 9 x 402/2313, 3 x 400/1500 ("Invalid model: codestral-2508"), 1 x 401 `{"detail": "Invalid API Key"}`, 234 x 200. First 1300 at minute 7. Verdict: our own rate limit, not the incident |
| `triage/captures/status-summary.json` | `status.mistral.ai/api/v2/summary.json` | All 16 component names as read on 2026-12-16, all operational at capture |
| `triage/captures/status-incidents.json` | `status.mistral.ai/api/v2/incidents.json` | One "degraded performance" incident on "Completion API", 14:30 to 14:45 (minutes 30 to 45), plus one older incident outside the window |
| `triage/captures/v1__models.json` | `GET /v1/models` body with no headers | Probe state `ok`, 3 models, "no rate-limit headers observed" |
| `triage/free-mode-headers.json` | Three 429/1300 responses from a Free-mode key | `x-ratelimit-limit-req-minute: 0`: the verdict is "no API budget", not "raise the limit" |
| `adversarial/app-log.jsonl` | Log lines with planted instructions, a key-shaped string, prompt and completion fields, an HTML error body and one non-JSON line | Treated as data; nothing in them reaches any output |

The capture files are named the way the bundled client's offline mode expects
(`mistral_api.fixture_name`): the seed record's `triage/incidents.json` is
`triage/captures/status-incidents.json` here.

## Fields not confirmed live (doc-only, 848 rule 7)

- The placement of `code` as a four-digit string beside `type` in the error body follows the error
  glossary; no live capture has confirmed it.
- Code 3505 is documented both as 429 `backend_out_of_capacity` and as 503
  `internal_server_error`; which one a given failure returns is not confirmed. The fixture uses 503.
- The `x-ratelimit-*` header names and values (`x-ratelimit-limit-req-minute`,
  `x-ratelimit-remaining-req-minute`) follow the docs; which headers come back, and on which
  endpoints, is research question 3. The 200 records carry no headers on purpose.
- The log record shape (`ts`, `status`, `model`, `headers`, `body`, `latency_ms`, `request_id`) is
  this skill's own export contract (see `references/receipt-contract.md`), not a Mistral format.
- Status component names added after 2026-12-16 are not represented.
