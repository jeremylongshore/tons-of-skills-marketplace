# Receipt contract: mistral-data-boundary-auditor

Four JSON files pass between the scripts. All are this pack's own formats, not Mistral APIs.
Reference tables are dated (`scripts/boundary_tables.py`, retrieved 2026-12-16) and the report
warns when they are more than 30 days old on the review date.

## 1. Requirements file (the reviewer writes it)

```json
{
  "schema_version": 1,
  "review_ref": "private-review-reference",
  "required_region": "eu",
  "zdr_required_paths": ["app/support_bot.py", "services/intake/*.py"]
}
```

- `required_region`: `eu`, `us`, `global` or absent. `eu` and `us` are met only by
  `api.eu.mistral.ai` and `api.us.mistral.ai`; `global` is met by any known host.
- `zdr_required_paths`: repository-relative globs (`fnmatch`, case-sensitive). A call path that
  matches and is not `zdr_eligible` becomes the finding `zdr_required_path_not_covered`.
- Anything else is refused with `invalid_requirements`.

## 2. Scan (`scan_endpoints.py`)

`scan_kind: "mistral-endpoint-scan"`, `files_read`, `files_skipped_unreadable_or_large`,
`scan_complete`, `tree_sha256` (paths and content hashes, not content), `hosts_configured`
(file → hosts found), and `call_paths`: `{file, line, surface, model, host, host_source}`.

- **Files read:** `.py .ts .tsx .js .jsx .mjs .cjs` for calls; those plus `.json .toml .yaml .yml
  .ini .cfg .env*` for hosts. Skips `.git`, `node_modules`, virtual environments, `dist`, `build`.
  Files over 1 MiB are skipped and make `scan_complete` false; so does passing 20,000 files.
- **Model:** the first model-ID literal (`mistral-*`, `codestral-*`, `ministral-*`, `pixtral-*`,
  `magistral-*`, `devstral-*`, `voxtral-*`, `open-mistral-*`, `open-mixtral-*`) from the call
  line through the next six lines, stopping at the next call. A model held in a variable is not
  resolved: `model` is null and the report says so.
- **Host:** one host in the call's own file wins; otherwise the repository's single host;
  otherwise, with no host anywhere, `api.mistral.ai` as the SDK default
  (`sdk_default_no_host_configured`); otherwise `ambiguous_*` and region `unknown`.
- **Not counted:** OpenAI-client calls in a file with no Mistral host; a REST path given as a batch
  job's `endpoint=` keyword or `endpoint:` key within 8 lines of a batch job create call. A path
  assigned to a variable (`endpoint = "/v1/ocr"`) outside a batch call is counted. The Observability pattern is a heuristic: the Studio
  Observability client surface was not in the research read, so confirm those rows by hand.
- No source line, comment or string other than a model-ID literal or an allowlisted host is ever
  written out.

## 3. Capture receipt (`capture_boundary.py`)

Written with mode 0600 via `O_EXCL` (refused if present unless `--force`). Never contains a key:
the script checks the serialized bytes for every configured key before writing.

```json
{
  "schema_version": 1,
  "receipt_kind": "mistral-data-boundary-capture",
  "offline_fixtures": false,
  "source_host": "api.mistral.ai",
  "window": {"kind": "snapshot", "started_at": "...Z", "ended_at": "...Z"},
  "capture_plan": ["GET /v1/models", "GET /v1/files (paged)", "GET /v1/admin/users", "GET /v1/admin/roles"],
  "filters": {"page_size": 100, "max_pages": 10},
  "probe": {"ok": true, "standard": {"state": "ok"}, "admin": {"state": "enterprise_admin_key_absent"}},
  "requests": [{"path": "/v1/files", "params": {"page": 0, "page_size": 100}, "status": 200,
                "rate_limit": {"state": "no_rate_limit_headers_observed", "headers": {}}}],
  "models": {"state": "captured", "complete": true, "items": [{"id": "mistral-small-latest"}]},
  "files": {"state": "captured", "complete": true, "pages": 1, "items": [{"id": "...", "expiry": null}]},
  "admin": {"state": "enterprise_admin_key_absent", "label": "Enterprise only; fixture-tested, not proven live"},
  "collection_complete": true
}
```

- The window is a snapshot: list endpoints have no time filter, so the receipt records when the
  reads ran.
- **Allowlisted fields only.** Models: `id, aliases, deprecation, deprecation_replacement_model`
  (descriptions dropped). Files: `id, bytes, created_at, purpose, expiry, visibility, source`;
  `filename` becomes `filename_sha256`. Users: `id, role, roles, status, created_at,
  last_activity_at`; `email` becomes `email_sha256`. Roles: `id, name`. Each item records
  `dropped_field_count`.
- **Doc-only fields** (not confirmed by a live capture): files `expiry` and `visibility`; the
  whole admin users and roles shape. A file with no `expiry` key is counted as
  `expiry_not_returned`, never as "no expiry".
- `collection_complete` is false when any read failed, the file walk hit `--max-pages`
  (`stop_reason: max_pages`), or an admin read failed after the admin probe passed.
- The admin section is read only when the admin probe returned `ok`; otherwise it records the
  probe state (`enterprise_admin_key_absent`, `admin_key_without_access`).

## 4. Report (`render_report.py`)

`report_kind: "mistral-data-boundary-report"`, `as_of`, `inputs` (SHA-256 of scan, requirements,
receipt), `reference_tables` (retrieved, age, stale, sources), `evidence`, `summary`,
`call_paths` (each with `zdr_class`, `model_stage`, `model_visible_to_key`, `zdr_required`,
`zdr_requirement_met` (true, false, or null when unverified), `zdr_requirement_unverified`, `region`, `region_requirement_met`), `region`, `files_at_rest`, `enterprise_access`, `findings`,
`open_items`, `warnings`.

| ZDR class | Meaning |
| --------- | ------- |
| `zdr_eligible` | An endpoint ZDR covers, with no Public Preview model. Covered only if Mistral approved ZDR for the account |
| `zdr_excluded` | Agents, conversations, libraries, batch, `/v1/files`, Observability traces |
| `zdr_excluded_public_preview` | A covered endpoint called with a Public Preview model (Labs and Public Preview are excluded) |

| Model stage | Meaning |
| ----------- | ------- |
| `public_preview` | In the dated Public Preview list (`mistral-large-latest`, Large 4; stage Unknown, research Q8), or any `voxtral-*` ID (Voxtral 3 family Public Preview since 2026-10-20; exact IDs not recorded) |
| `listed_without_preview_label` | Listed on the models page without a Public Preview label on 2026-12-16 |
| `not_in_table` | Not in either list: an open item, never assumed GA |
| `no_model_literal_found` | No literal near the call |

On a ZDR-required path, an eligible endpoint whose stage is `not_in_table` or
`no_model_literal_found` is unverified: `zdr_requirement_met` is null, never true.

Findings: `zdr_required_path_not_covered`, `zdr_required_path_model_stage_unknown`,
`region_requirement_not_met`,
`region_unknown_host_ambiguous`, `model_unavailable_in_region`, `files_without_expiry`,
`files_workspace_visible`, `inactive_organization_admin` (Enterprise, `--inactive-days`, default
90, from `last_activity_at`), `model_not_visible_to_key`.

Open items, always listed: `zdr_approval_not_visible`, `default_retention_unknown` (research Q12),
`training_opt_out_separate`; plus `large_4_stage_unknown`, `voxtral_stage_by_prefix` and
`model_stage_not_in_table` when they apply.

Warnings name each doc-only field the API did not return (file `expiry` or `visibility`, admin
`last_activity_at`): the check that needs that field could not run for those items.

## Primary sources (retrieved 2026-12-16)

- [Zero data retention](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention): covered
  stateless endpoints; exclusions (agents, conversations, libraries, batch files, `/v1/files`,
  Vibe Work, Chat, Studio Observability traces, Labs and Public Preview models); approval through
  support, visible under Admin Panel › Vibe › Privacy.
- [Known limitations](https://docs.mistral.ai/resources/known-limitations): regional hosts, the
  global host's lack of a region guarantee, `mistral-ocr-4` on the US host, file `expiry`
  (1–336 hours, else kept until deleted) and `visibility` (Workspace by default).
- [Models](https://docs.mistral.ai/models) and [model lifecycle](https://docs.mistral.ai/inference/model-lifecycle):
  Large 4 Public Preview since 2026-10-06; Public Preview models do not support the training opt-out.
- [Files API](https://docs.mistral.ai/api/endpoint/files), [Admin API](https://docs.mistral.ai/admin/admin-api/usage-metrics)
  (Enterprise, Preview).
