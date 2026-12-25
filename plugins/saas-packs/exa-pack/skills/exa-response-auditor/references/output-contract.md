# Output contract

Labels: **spec** is documented by Exa; **doc-only** has not been seen in a live response; **ours** is defined
by this skill.

## Input: one saved call per JSON file

| Field | Required | Source |
| --- | --- | --- |
| `endpoint` | yes | ours: `/search`, `/contents` or `/mcp` |
| `http_status` | yes | the HTTP status, a whole number |
| `request` | yes for `/contents` | the body sent; `urls` decides what is missing |
| `response` | unless `body_text` | spec: `results`, `statuses`, `warnings`, `tag` |
| `body_text` | unless `response` | ours: the body when it was not JSON |

`statuses[].source` (`cached` or `crawled`) and the `/mcp` throttle text are doc-only.

## Receipts from `capture_calls.py`

Each call is saved in the shape above, mode 0600, and never overwritten. Page text and the search query
become a length and a hash. `capture.json` holds `planned_calls`, `saved_calls`, `complete`, `ceiling_usd`
and `stopped`. When `complete` is false, the verdict cannot be `usable`.

## Report (`--json`)

| Field | Values |
| --- | --- |
| `verdict` | `usable`, `attention`, `nothing-to-audit` |
| `calls[].outcome` | `ok`, `no-results`, `failed`, `false-success`, `unreadable` |
| `calls[].retry` | true, false, or null when not known |
| `calls[].rows[].state` | `usable`, `failed`, `empty`, `missing` |
| `calls[].rows[].freshness` | `live`, `cached, any age`, `unconfirmed`, `not reported`, `not applicable` |
| `incomplete_captures` | one line per capture that stopped early |
| `outcomes`, `states`, `freshness`, `urls` | counts |
