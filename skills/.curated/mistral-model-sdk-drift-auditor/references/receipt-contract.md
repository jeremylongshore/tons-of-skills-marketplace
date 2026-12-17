# Receipt and output contract

Three JSON files and one Markdown report. Every JSON file is written with mode 0600 and is never
overwritten without `--force`. None holds a key, a source line, a prompt or a completion.

## 1. Models receipt (`capture_models.py --out`)

| Field | Meaning |
| ----- | ------- |
| `schema_version` | `1` |
| `receipt_kind` | `"mistral-models"` |
| `context.source_host` | `api.mistral.ai`, `api.eu.mistral.ai`, `api.us.mistral.ai`, or `fixtures (offline)` |
| `context.offline` | `true` when read from `--fixtures` |
| `context.capture_started_at`, `context.captured_at` | UTC capture times; `captured_at` is the window's close |
| `context.collection_complete` | `true` when the response decoded as a list body (`/v1/models` is not paged) |
| `context.requests[]` | `method` (always `GET`), `path`, `purpose` (`probe` or `capture`), `status`, `rate_limit` |
| `context.request_count` | Requests the client sent, including any retries |
| `response` | The native `GET /v1/models` body, unchanged |

`rate_limit.state` is `observed` (with the `x-ratelimit-*` and `Retry-After` headers) or
`no_rate_limit_headers_observed`. Which headers `/v1/models` returns is Unknown (research question 3).

Model `description` strings in `response` are untrusted text. They are kept in the private receipt
and never printed.

## 2. Usage scan (`scan_repo.py --out`)

| Field | Meaning |
| ----- | ------- |
| `receipt_kind` | `"mistral-drift-usages"` |
| `context.collection_complete` | `false` if a file was unreadable, over 2 MiB, or the 20,000-file cap was hit |
| `context.env_files_read` | Always `false`: `.env*` files are skipped |
| `usages[]` | `file`, `line`, `kind`, `value` (the matched token only, at most 60 characters), optional `via` |
| `sdk_pins[]` | `file`, `line`, `package`, `operator` (`==`, `>=`, `range`, `unpinned` ...), `version`, `source_kind` (`lockfile` or `manifest`), `hash_locked` |
| `openai_compatible_files[]` | Files that create an OpenAI client and point it at a Mistral host |

`kind` values: `model_id`, `legacy_client`, `import_style_old`, `import_style_new`,
`removed_chat_tool`, `beta_agents`, `beta_conversations`, `safe_prompt`, `fine_tuning_call`.

Skipped directories: `.git`, `node_modules`, virtual environments, build output and caches. Model
IDs are matched inside string literals in code and anywhere in YAML, TOML, JSON, INI and CFG files.

## 3. Classification (`classify_drift.py --out`)

| Field | Meaning |
| ----- | ------- |
| `receipt_kind` | `"mistral-drift-classification"` |
| `context.as_of` | The supplied date every day count uses |
| `context.table_retrieved`, `table_age_days`, `table_stale` | Reference table date; stale after 30 days |
| `context.live_models` | `read`, `offline` (`true` for a `--fixtures` replay), `source`, `captured_at`, `model_count` |
| `context.python_sdk_basis` | The `mistralai` versions that decide version-dependent findings, and whether they came from a `lockfile` or `manifest` |
| `findings[]` | See below, sorted confirmed, then reference table, then offline replay, then at risk |
| `counts` | `total`, `by_status`, `by_certainty` |
| `sdk_versions[]` | Every pin per package, `latest_known`, `versions_disagree` |
| `current_model_notes` | Open questions on current models used (Large 4 stage, research question 8) |
| `live_list_conflicts` | IDs the table flags but the model list shows without a deprecation; the table finding is kept |
| `unclassified_model_like_tokens` | Model-shaped strings not in the table when no model list was read; a human checks them |
| `families_without_recorded_ids` | Retiring or retired families from research with no ID in the table |
| `warnings` | `reference_table_stale`, `live_model_list_not_read`, `model_list_offline_replay`, `scan_incomplete`, `as_of_before_table_retrieval` |

Each finding: `id`, `file`, `line`, `kind`, `value`, `status`, `retirement_date`,
`days_to_retirement` (negative once past), `replacement`, `certainty`, `source`, optional
`detail`, `notes`, `via`.

### Status values

`retiring` (dated, in the future), `retired`, `deprecated`, `pending-deprecation`,
`alias-at-risk`, `breaking-SDK-change`, `compromised`, `absent-from-live-list`.

### Certainty rules

| Certainty | When |
| --------- | ---- |
| `confirmed` | A live list (never an offline replay) carries a `deprecation` for the ID, or does not list an ID the table calls current or does not know; a retired table entry is also absent from the live list; a lockfile or exact manifest pin is a compromised version; an SDK-breaking pattern meets a locked version at or above the breaking release |
| `reference_table` | Only the dated table supports it (no live list, no version to decide, or the model list conflicts with the table) |
| `offline_replay` | Backed only by a `capture_models.py --fixtures` replay (`context.offline`); its source reads "offline capture replay (synthetic, not live)" and it never counts as live proof |
| `at_risk` | `alias-at-risk` IDs before their date, and SDK-breaking code whose locked version is still below the breaking release |

A model-list `deprecation` date replaces the table date. An ID the list shows with a null or
missing `deprecation` keeps its table finding (certainty `reference_table`, with a note saying
which), because the field names are doc-only until a live capture confirms them; it is also listed
under `live_list_conflicts`. Any dated table entry (`retiring` or `alias-at-risk`) becomes
`retired` once `--as-of` reaches its date. When a model list is read, a model-like ID absent from
both the table and the list is reported as `absent-from-live-list`.

Exit codes: 0 no findings, 1 findings, 2 held input (`usages_wrong_kind`, `table_wrong_kind`,
`models_not_a_model_list`, `invalid_date:*`, `output_exists`).

## 4. Report (`render_report.py`)

Markdown with: header (as-of date, scan time, table age, live list state, counts), warnings, the
four finding sections, the two documented retired-ID outcomes when any finding is retired, SDK
versions, current-model notes, model-list conflicts, unclassified tokens, families with no recorded ID, and a "Not read" section. It
copies values from the classification and computes nothing.
