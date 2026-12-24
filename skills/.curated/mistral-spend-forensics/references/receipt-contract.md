# Spend inputs, receipt and report contract

`mistral-spend-forensics` reads three kinds of evidence and writes one report. This page fixes the
shapes, the numeric rules and every finding code. Labels: **Existing** (documented by Mistral),
**doc-only** (shaped from documentation, not yet confirmed by a live capture), **Unknown**.

## 1. Application usage log (JSON Lines)

The application's own record of Mistral responses, one JSON object per line. A line may be one call
or a rollup of many calls (`requests` > 1). Fields the loader reads:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `timestamp` | ISO-8601 with timezone | yes | Records outside the month are excluded and counted (`out_of_window_records`) |
| `model` | string | yes | The `model` ID sent or returned. Must match `[A-Za-z0-9._:-]{1,80}` and not look like a key, else `[invalid-model-id]` (unpriced) |
| `endpoint` | `chat`, `fim`, `embeddings`, `ocr` | no, default `chat` | Maps to Admin API categories: `chat` to `chat`, `fim` to `completion`, `ocr` to `ocr`; `embeddings` has no documented category and is reported as `unmapped` |
| `workspace` | string | no | The Workspace ID when the run has an Enterprise receipt with Workspace bodies: the per-Workspace comparison matches it exactly against the captured IDs (`workspace_labels_unmatched` when none match). A key label is acceptable only on log-only and invoice runs. Same pattern rule; else `[invalid-label]`; absent is `[unlabelled]` |
| `batch` | boolean | no, default false | Sent through the Batch API: priced at the 50% batch rate |
| `requests` | integer ≥ 1 | no, default 1 | Calls this line covers |
| `usage.prompt_tokens`, `usage.completion_tokens` | integers | yes for token endpoints | From the response `usage` object (Existing). Streaming needs `stream_options.include_usage` or the counts are absent |
| `usage.cached_tokens` | integer ≤ prompt tokens | no | **doc-only field name**: map your SDK's cached-token count here |
| `usage_info.pages_processed` | integer | yes for `ocr` | The OCR billing unit (Existing) |
| `deferrable` | boolean | no | The application's own label: this traffic could wait for batch. Absent means unknown |

Every other field is ignored and never copied into output. Lines that fail these rules are counted
by line number (`invalid_log_records`), never echoed. Limits: 32 MiB, 500,000 lines.

**Capture recipe.** Log, per response: time, model, endpoint, Workspace or key label, batch flag,
and the `usage` (or `usage_info`) object. Never log prompts, completions or keys. Export one month
to JSON Lines with the fields above; a daily rollup per Workspace, model, endpoint and batch flag is
enough.

## 2. Provider-side figures

| Source | How it enters | Label in the report | Status |
| --- | --- | --- | --- |
| Enterprise Admin API `GET /v1/admin/usage?month=&year=[&workspace_id=]` | `capture_spend.py` receipt | `provider_reported_admin_api` | Existing endpoint (Enterprise, Preview); response shape **doc-only** (research question 11). Fixture-tested, not proven live |
| Admin Panel usage export | `--export FILE` | `export_stated_unverified_format` | **Format Unknown** (research question 11). Accepted shape below is a guess |
| Invoice total | `--invoice-total N [--invoice-currency USD]` | `user_supplied_invoice_total` | Typed in by the user; not verified |

None of these is reported as a confirmed total. The report's `confirmed_total` is always `null`.

**Admin usage body (doc-only).** A JSON object with `currency` (three letters) and one amount per
documented category: `chat`, `completion`, `ocr`, `audio`, `audio_characters`, `audio_agents`,
`connectors`, `libraries_api`, `vibe_code`. Usage made with a Vibe API key is reported under
`vibe_code` and is never moved into `chat` or `completion`. `fine_tuning` (documented as always empty) and
`vibe_usage` (documented as always 0) are compatibility fields: their amounts enter no figure, and a
non-empty or non-zero value raises `admin_compat_field_nonzero` so the spend is not missed silently. Period fields (`start_date`,
`end_date`) are accepted. Any other key is listed as `admin_unrecognised_fields`.

**Accepted export shape.** CSV with exactly the header `month,category,amount,currency`; `month` is
`YYYY-MM`, `category` one of the documented categories, `currency` three letters. Any other column
is refused with `export_unknown_column` (exit 2) and its name in the hint; an unknown category with
`export_unknown_category`; an export with no row for the month under review with
`export_no_rows_for_period` (never a provider figure of 0.00). Rows for other months are skipped and
counted (`export_rows_other_months`). Map a real export by hand into this shape and say you did.

## 3. Capture receipt (`capture_spend.py`)

Written with mode 0600; never overwrites without `--force`; no key values.

| Field | Meaning |
| --- | --- |
| `schema_version` | `1` |
| `receipt_kind` | `mistral-spend-capture` |
| `context.host` | API host read (`api.mistral.ai`, `api.eu.mistral.ai` or `api.us.mistral.ai`) |
| `context.year`, `context.month`, `context.window` | The closed calendar month; the capture refuses a month that has not ended |
| `context.path` | `enterprise_admin` or `non_enterprise` |
| `context.proven_live` | Always `false` in this release |
| `context.capture_plan` | The GETs planned, in order |
| `context.collection_started_at`, `collection_finished_at` | Real capture times |
| `context.collection_complete` | `false` if any planned read failed |
| `probe` | Result of `Client.probe`: state of the standard key and of the admin path |
| `requests[]` | Path, query, outcome and any `x-ratelimit-*` headers (or `no_rate_limit_headers_observed`) |
| `admin_usage.organization`, `admin_usage.workspaces` | Native Admin API bodies |
| `admin_spend_limit` | Native `/v1/admin/spend-limit` body: recorded, not interpreted (shape Unknown) |
| `not_read` | Sources deliberately not read (beta billing reads: research question 2) |

## 4. Numeric rules

- Amounts are Python `Decimal`; rounding to cents (half up) happens only when the report is written.
- Token prices are per million tokens; OCR is per 1,000 pages. Batch records get the 50% batch
  discount. Cached tokens use a listed cached rate (Large 4 only) or else the full input rate, which
  makes the estimate an upper bound for those rows (`cached_rate_unlisted`).
- Mistral Large is priced twice: at the docs price (`*_docs`) and at the marketing price
  (`*_alt`, `https://mistral.ai/pricing`, research question 9). Every other model has one price, so
  `alt` equals `docs` for it.
- A gap is provider figure minus estimate. `gap_docs` and `gap_alt` are both reported.
- Unpriced records add nothing to the estimate and are counted. Unknown is never zero.
- The batch hypothesis is `eligible cost × (1 − batch discount)` over non-batch chat records labelled
  `deferrable: true`; its share is by request count.
- The cache hypothesis covers token records on models with a listed `cached_input` rate (Large 4 only
  in the current table): `uncached_input_estimate_docs` is their uncached input tokens at the input
  rate, and `ceiling_saving_docs` is `uncached tokens × (input − cached rate)` at an
  `assumed_cached_share` of 1, a ceiling; any smaller share scales it linearly. Batch records keep
  the batch discount.
- The price table is checked against the period as well as the as-of date: a retrieval date more
  than `stale_after_days` after the month's last day raises `price_table_after_period`.

## 5. Report fields (`render_report.py`)

`period`, `currency`, `evidence` (path, read, not read, SHA-256 of the log and receipt,
`collection_complete`, probe states, records read), `confirmed_total` (always `null`),
`estimate` (price table source and age, per category at both prices, totals, counts),
`comparisons[]` (`source`, `label`, `by_category[]`, `by_workspace[]` on Enterprise, `total`),
`drivers` (by model, Workspace and endpoint with share of the estimate; unpriced models),
`hypotheses[]` (each `label: "hypothesis"`; kinds `batch_eligible`, `cache`, `smaller_model`), `findings[]` (`code`, `severity`, details).

## 6. Finding codes

| Code | Severity | Meaning |
| --- | --- | --- |
| `unexplained_gap` | attention | A provider-side total differs from the estimate by at least $0.01 |
| `category_gap` | attention | A category the logs cover still differs from the provider side |
| `provider_category_not_in_logs` | attention | Provider spend in a category the logs never record (audio, `vibe_code`, connectors) |
| `workspace_without_logs` | attention | Admin API shows spend for a Workspace with no log records |
| `unpriced_model_records` | attention | Records whose model is not in the price table; the estimate is a lower bound |
| `retired_model_id_in_logs` | attention | A retired ID: the call failed or was rerouted and billed at the replacement's price |
| `cached_rate_unlisted` | attention | Cached tokens priced at the full input rate |
| `invalid_log_records` | attention | Lines that are not valid records (line numbers only) |
| `price_table_stale` | attention | Price table older than 30 days on the as-of date |
| `price_table_after_period` | attention | Price table retrieved more than 30 days after the month ended; its prices may not be the ones billed for that month |
| `workspace_labels_unmatched` | attention | Admin Workspace bodies exist but no log `workspace` label equals a captured Workspace ID; replaces `workspace_without_logs` for that run |
| `admin_compat_field_nonzero` | attention | `fine_tuning` non-empty or `vibe_usage` non-zero (scope named); that spend is in no figure |
| `period_not_closed` | attention | The month had not ended on the as-of date |
| `capture_incomplete` | attention | A planned capture read failed |
| `standard_key_state` | attention | The standard key's probe did not return `ok` (state named) |
| `admin_unrecognised_fields` | attention | Admin usage keys this contract does not know |
| `no_provider_figure` | attention | Only an estimate exists; supply an invoice total |
| `large_price_conflict` | info | Large priced at both prices; see the range |
| `alias_priced_at_current_target` | info | A `-latest` alias was priced at the table's current target |
| `enterprise_not_proven_live` | info | Admin API figures are fixture-tested only |
| `export_format_unverified` | info | Export figures come from a guessed format |
| `out_of_window_records` | info | Records outside the month were excluded |
| `export_rows_other_months` | info | Export rows for other months were skipped (count) |

## 7. Refusals (exit 2, nothing written)

`input_missing`, `input_too_large`, `receipt_invalid`, `period_missing`, `period_mismatch`,
`invalid_period`, `export_empty`, `export_unknown_column`, `export_missing_column`,
`export_unknown_category`, `export_malformed_row`, `export_no_rows_for_period`, `currency_mismatch`,
`invalid_invoice_total`, `admin_usage_unreadable`, `workspace_label_collision`, `price_table_unreadable`,
`output_exists`, `output_not_regular_file`, `output_not_writable`, `output_paths_identical`,
`invalid_as_of`. Every output path is checked before any file is written.
