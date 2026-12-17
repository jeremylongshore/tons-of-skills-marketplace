# Synthetic fixtures: mistral-spend-forensics

**Every file here is SYNTHETIC.** Workspace names, amounts, token counts and key-shaped strings are
invented. No file holds a real key, customer data or a real capture. Key-shaped strings use the
obviously fake prefix `SYNTHETIC-KEY-`.

The planted answers are in [`ground_truth.json`](ground_truth.json); the root tests
`tests/test_mistral_spend_forensics*.py` assert every planted figure and code in it (the cache
hypothesis values are derived from these fixtures and the price table, not from the seed record). The rows come from the pack seed
record (`000-docs/004-DR-STND-mistral-seed-sources.md`, section 1).

| Path | Shaped like | Confirmed live? |
| --- | --- | --- |
| `api-enterprise/` | `GET /v1/models`, `GET /v1/admin/usage` (Organization and three Workspaces), `GET /v1/admin/spend-limit`, named by `mistral_api.fixture_name` | No. The Admin API response shape is doc-only (Enterprise; research question 11) |
| `api-non-enterprise/` | `GET /v1/models` only, no admin capture | No |
| `api-admin-denied/` | Admin usage answering 403 | No |
| `api-free-mode/` | `GET /v1/models` answering 402 code `2314` | No (research question 1: whether Free mode answers 200 or 402 is open) |
| `app-usage-2026-11.jsonl` | Application usage log, daily rollups per Workspace and model | n/a (application data). `usage.cached_tokens` is a doc-only field name |
| `app-usage-edge.jsonl` | Unpriced, retired, unmapped, invalid and cached-rate-unlisted records | n/a |
| `app-usage-adversarial.jsonl` | Planted instructions (with spaces, so outside the label pattern) and key-shaped strings in log fields | n/a |
| `panel-export.csv` | Admin Panel usage export | **No: the whole format is Unknown** (research question 11). This file is a guess |
| `panel-export-unknown-column.csv` | The same with one extra column | Must be refused with `export_unknown_column` |

Prices used for the planted answers come from `../references/price-table.json` (docs pricing page,
retrieved 2026-12-16). Re-date the fixtures and ground truth if that table is refreshed.
