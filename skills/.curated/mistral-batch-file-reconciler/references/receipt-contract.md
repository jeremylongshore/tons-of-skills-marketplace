# Receipt and report contract: mistral-batch-file-reconciler

The capture receipt is the only input the analysis scripts trust. It is built field by field from
an allowlist, so captured text (file names, job metadata, ledger notes) cannot reach it or the
report. Reference facts below were retrieved 2026-12-16; `render_report.py` warns when they are
more than 30 days old.

## Receipt (`capture_state.py --out`, mode 0600, never overwritten without `--force`)

| Field | Meaning |
| --- | --- |
| `kind`, `receipt_version` | `mistral-batch-file-state`, `1`. Anything else is refused (`invalid_receipt`). |
| `source.host`, `source.offline` | API host (`api.mistral.ai`, `api.eu.mistral.ai` or `api.us.mistral.ai`); `true` for a fixture replay. |
| `scope_note` | A Studio key sees one Workspace; other Workspaces are not in the receipt. |
| `window.collection_started_at`, `collection_finished_at` | Real clock times around the capture: the closed window the snapshot covers. |
| `window.as_of`, `as_of_source` | The time job ages are measured to: `collection_finished_at` live, or the pinned `--as-of` for fixtures. |
| `filters.created_after` | The `created_after` sent to `GET /v1/batch/jobs`, or `null`. |
| `capture_plan` | `max_pages`, `page_size`, whether detail and beta reads ran. |
| `probe.standard` | The probe's state (`ok` or the named missing piece) and its rate-limit observation. |
| `requests[]` | Every list and detail GET: `path`, `params`, `status`, `rate_limit` (`observed` headers or `no_rate_limit_headers_observed`), and `error` when one failed. |
| `collection_complete` | `true` only when both the job list and the file list ended on a last page and neither list read fewer items than its reported `total`. |
| `sections.batch_jobs` | `items`, `complete`, `pages`, `dropped` (entries without a usable ID). |
| `sections.files` | Same shape as `batch_jobs`. |
| `sections.job_details` | `items`: `{job_id: {timeout_hours, status}}` from `GET /v1/batch/jobs/{id}` for active jobs whose list entry had no `timeout_hours`; `errors`: `{job_id: error code}`. |
| `sections.beta` | With `--include-beta`: `conversations` and `libraries` with `state`, `count`, `ids`, `complete`. Counted, never reconciled. |

**Job item fields kept:** `id`, `status`, `model`, `endpoint`, `created_at`, `started_at`,
`completed_at` (Unix seconds), `total_requests`, `succeeded_requests`, `failed_requests`,
`completed_requests`, `input_files`, `output_file`, `error_file`, `timeout_hours`,
`metadata_present` (a boolean; the metadata itself is dropped).

**File item fields kept:** `id`, `purpose`, `source`, `bytes` (or `size_bytes`), `created_at`,
`expiry_hours`, `expires_at`, `expiry_observed` (`absent`, `null` or `set`), `visibility`,
`filename_sha256_16` (the first 16 hex digits of the name's SHA-256; the name itself is dropped).

A value that does not match its expected shape (an ID with spaces, a status that is not upper-case
letters, an endpoint outside `/v1/...`) is stored as `null`, never as the raw text.

## Report (`render_report.py`)

| Field | Meaning |
| --- | --- |
| `status` | `needs_review` (exit 1) when any cleanup item exists, else `nothing_to_act_on` (exit 0). Exit 2: invalid receipt or ledger, nothing reported. |
| `jobs.classes`, `jobs.counts`, `jobs.jobs[]` | One class per job (below), with `elapsed_hours` (two decimals, from `created_at` to `as_of`), `timeout_hours` and `timeout_source` (`list`, `detail` or `null`). |
| `ledger` | `unknown_to_app`, `missing_at_provider`, `missing_at_provider_unconfirmed`, `outside_capture_filter`, `status_mismatch`, with counts; or `{"state": "not_supplied"}`. |
| `files` | Totals and the ID lists below, with byte sums. |
| `beta_counts` | Counts of beta conversations and libraries, when captured. |
| `proposed_cleanup[]` | `finding`, `ids`, `proposed_action`, `consequence`, `executed_by: "human"`. |
| `not_read`, `warnings`, `reference` | What the skill did not read, staleness, incompleteness and `capture_filtered` warnings, the dated sources. |

## Job classes (`classify_jobs.py`)

| Class | Rule | Basis |
| --- | --- | --- |
| `past_own_timeout` | QUEUED, RUNNING or CANCELLATION_REQUESTED, and age > the job's own `timeout_hours` | Provider fact |
| `active_within_timeout` | Active and age ≤ its own `timeout_hours` | Provider fact |
| `timeout_unknown` | Active and no `timeout_hours` in the list or the detail read. Never "stuck". `older_than_documented_default` is an inference flag only | Provider fact; timeout absent |
| `partial_failure` | SUCCESS with `failed_requests` > 0 and an `error_file`; `failure_rate_pct` = failed / total × 100, two decimals | Provider fact |
| `partial_failure_error_file_missing` | As above with no `error_file` | Provider fact |
| `failed`, `timeout_exceeded`, `cancelled` | The terminal status | Provider fact |
| `clean_success` | SUCCESS with no failed requests | Provider fact |
| `status_unrecognised` | A status outside the seven documented ones | Provider fact |

Documented facts used: statuses QUEUED, RUNNING, SUCCESS, FAILED, TIMEOUT_EXCEEDED,
CANCELLATION_REQUESTED, CANCELLED; `timeout_hours` default 24, below 7 days
([batch processing](https://docs.mistral.ai/inference/batch-processing),
[batch endpoint](https://docs.mistral.ai/api/endpoint/batch), retrieved 2026-12-16). Whether the
list response returns `timeout_hours` is not confirmed live, which is why the detail read exists.

## Ledger classes (`reconcile_ledger.py`)

The ledger is CSV with a `job_id` column, or JSON (a list or `{"jobs": [...]}`) with `job_id` or
`id`. Only `job_id`, `status` and `created_at` are read. Rows whose ID is not ID-shaped are
counted in `ledger_invalid_rows`; repeated IDs are listed in `ledger_duplicate_ids`.

| Class | Rule |
| --- | --- |
| `unknown_to_app` | Captured at the provider, absent from the ledger. The job exists (fact); that the app lost it is an inference. |
| `missing_at_provider` | In the ledger, absent from a complete capture. Check the Workspace first. |
| `missing_at_provider_unconfirmed` | Same, but the job list was truncated, or the capture used `created_after` and the ledger row has no `created_at` (it cannot be placed inside the window). |
| `outside_capture_filter` | The ledger row was created before `created_after`. |
| `status_mismatch` | Both sides have the job and the ledger's upper-cased status differs. |

## File findings (`file_hygiene.py`)

| Finding | Rule | Basis |
| --- | --- | --- |
| `no_expiry` | No `expiry` and no `expires_at`: kept until deleted (expiry is 1–336 hours at upload) | Provider fact, field names doc-only |
| `workspace_visibility` | `visibility` is `workspace` (the documented default; `user` restricts) | Provider fact, doc-only |
| `visibility_unknown` | No visibility field | Provider fact |
| `orphaned_batch_inputs` / `_outputs` | `purpose` `batch`, referenced by no captured job; `source` `mistral` means output | Inferred |
| `orphaned_batch_files_unconfirmed` | Orphan candidates while the job list is incomplete or was captured with `created_after` (an older, unread job may reference the file; `orphans_confirmed` is then `false` and the report warns `capture_filtered`) | Inferred, unconfirmed |

Facts: [known limitations](https://docs.mistral.ai/resources/known-limitations) (expiry,
visibility, 512 MB cap), [zero data retention](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention)
(batch files and `/v1/files` are outside ZDR), retrieved 2026-12-16.

## Error codes

| Code | Script | Meaning |
| --- | --- | --- |
| Probe states (`missing_api_key`, `invalid_api_key`, `no_api_budget`, `organization_inactive`, `free_mode_no_api_budget`, ...) | capture | From the shared client; printed as `{"status": "probe_failed", "probe": ...}`, exit 2 |
| `missing_argument`, `invalid_paging`, `invalid_time`, `as_of_needs_fixtures`, `output_exists`, `output_unwritable` | capture | Local input refused before any request, exit 2 |
| Any shared-client code (for example `rate_limited_own_limit`, `forbidden`) | capture | A job or file list read failed; no receipt is written, exit 2 |
| `invalid_receipt`, `invalid_ledger`, `usage` | analysis | Input refused, exit 2 |
