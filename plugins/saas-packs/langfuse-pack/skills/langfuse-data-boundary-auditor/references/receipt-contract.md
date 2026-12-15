# Observation payload boundary review

`scripts/audit-boundary.py` inventories the captured observation response JSON against a reviewed field policy and checks supplied project retention and coverage evidence. It makes no network calls, creates no export, rewrites no data and performs no deletion. A passing result is `matches-supplied-policy`, not “safe,” “anonymous,” “deleted,” “encrypted” or “compliant.”

```sh
python3 scripts/capture-boundary.py --from 2026-12-01T00:00:00Z --to 2026-12-08T00:00:00Z \
  --policy policy.json --coverage-reviews coverage.json --out private-boundary-receipt.json
python3 scripts/audit-boundary.py --reviewed-at now private-boundary-receipt.json
```

`scripts/capture-boundary.py` builds the receipt with GET requests only: it probes `GET /api/public/projects`, keeps that response as `project_lookup`, and walks `GET /api/public/v2/observations` for one fixed query. It writes the file with mode 0600, refuses to overwrite without `--force`, prints counts only and exits 0 on success or 2 with a fixed error code. **The receipt contains raw observation payloads** (input, output, metadata): keep it private and delete it when the review closes. `--reviewed-at now` (or an ISO timestamp) overrides `context.reviewed_at` so `maximum_age_seconds` measures real evidence age; the report records `reviewed_at_source`.

Exit 0 matches the supplied policy; exit 1 needs investigation; exit 2 holds invalid, unreadable or oversized input with a fixed error code. Keep real receipts private. Output contains counts, configured retention days, fixed findings, hashes of unapproved paths and a SHA-256 of the complete input bytes. Names, pointer strings, keys, credentials, row identities and payload values are not echoed. Hashes can still correlate operational evidence and require an appropriate sharing policy. The original files remain sensitive.

## Owned receipt and native evidence

The wrapper is our format, not a Langfuse API. The capture script fills it; a hand-built receipt must follow the same shape. `project_lookup` retains the native project GET response, while every `pages` entry retains actual Observations API v2 request arguments and native `{data, meta}` response JSON. Do not reconstruct success-shaped pages or substitute a UI access window for a project retention setting.

```json
{
  "schema_version": 1,
  "receipt_kind": "observation-boundary-review",
  "context": {
    "project_id": "reviewed-project",
    "reviewed_at": "2026-10-02T12:00:00Z",
    "captured_at": "2026-10-02T11:59:00Z",
    "from_start_time": "2026-10-01T00:00:00Z",
    "to_start_time": "2026-10-02T00:00:00Z",
    "collection_complete": true
  },
  "policy": {
    "project_id": "reviewed-project",
    "review_ref": "private-field-and-retention-review",
    "maximum_age_seconds": 300,
    "maximum_retention_days": 30,
    "allowed_field_paths": [
      "/data/*/id",
      "/data/*/traceId",
      "/data/*/projectId",
      "/data/*/startTime",
      "/meta"
    ]
  },
  "project_lookup": {
    "data": [
      {
        "id": "reviewed-project",
        "name": "reviewed-name",
        "organization": { "id": "reviewed-org", "name": "reviewed-org-name" },
        "metadata": {},
        "retentionDays": 30
      }
    ]
  },
  "coverage_reviews": {
    "access_permissions": "private-reviewed-permission-evidence",
    "dataset_items": "private-reviewed-dataset-scope",
    "audit_logs": "private-reviewed-audit-scope",
    "external_copies": "private-reviewed-copy-inventory",
    "retention_execution": "private-reviewed-retention-execution"
  },
  "pages": [
    {
      "request": {
        "fields": "core,basic",
        "limit": 50,
        "fromStartTime": "2026-10-01T00:00:00Z",
        "toStartTime": "2026-10-02T00:00:00Z"
      },
      "response": { "data": [], "meta": {} }
    }
  ]
}
```

Field files the capture script reads: `--policy` is the `policy` object above, verbatim; `--coverage-reviews` is the `coverage_reviews` object (any subset of the five keys; a missing key stays a finding). The capture also adds a `capture` object (tool, base URL, auth form, `contains_raw_payloads`, `stop_reason`, `finished_at`, `request_count`) that the auditor ignores but the input hash covers. `captured_at` is the time the projects read started; `collection_complete` is true only when the cursor chain ended (`stop_reason: cursor-exhausted`). A `max-pages` or `receipt-bound` stop leaves it false; the script never drops part of a page and stays inside the auditor's bounds below.

Observations API v2 returns only requested field groups: `core` (id, traceId, startTime, endTime, projectId, parentObservationId, type) is always included; `io` adds `input` and `output` as **raw strings**, so a policy can approve or reject them only as whole leaves and their contents need value-level review; `metadata` adds the metadata object, whose keys are visible as paths and whose values are cut at 200 characters unless `expandMetadata` is used (the capture never sends it). The capture defaults to `core,basic,io,metadata`.

The empty example intentionally cannot establish observation coverage. Replace it with actual retained rows and requests. Field groups may return more fields than the example policy allows: those are findings, not a reason to expand the policy automatically. Review the purpose and approval of each additional field. The tool audits the parsed response structure, not the byte-level serialization of a separate file or the original SDK export. Retain the original capture and mapping receipt to bind it to the input hash.

## Field policy

Paths use JSON Pointer escaping: `~1` for a slash and `~0` for a tilde. `*` is a local extension matching **one array position only**. `/data/*/id` covers IDs in observation rows; `/data/*/metadata/*` cannot approve arbitrary object keys. Literal object keys named `*` are outside this policy syntax. Paths are exact leaves, not subtree grants. Empty objects, empty arrays and null count as leaves, so an empty `metadata` object still needs its own approval. `/meta` approves an empty terminal metadata object; a page containing a cursor (or a terminal `"cursor": null`) needs a separate `/meta/cursor` path, so approve both.

All response keys are visited, including fields the analyzer does not recognize. No object spread, ignored metadata subtree or substring test can make an unknown leaf disappear. Unapproved paths are reported only as hashes, preserving object-versus-array distinctions. This is deliberately **not PII detection**: an approved string field may still contain a secret or personal data. Inspect values privately under the appropriate policy, and do not treat field approval as permission to publish the raw payload. This tool does not produce a sanitized replacement export.

Bounds are 2 MiB for the receipt, 100 pages, 1,000 rows per page, 10,000 unique observations, 50,000 leaves, 64 nesting levels, 1,000 approved paths and 256 characters per key. At most 100 unapproved path hashes are emitted, with full counts and a truncation flag. Split legitimately larger work into independently scoped reviews; never truncate evidence and mark the collection complete.

## Scope, project and completeness

The project lookup must select exactly the reviewed project, and every row must match it. This checks the correspondence of supplied evidence; it does not independently authenticate the account or permissions. Keep the region, credential binding and permission review privately available. A user role or key prefix is not an API capability test.

Use explicit `fromStartTime` and `toStartTime` with an inclusive start and exclusive end. Every returned row must fit that window. The closed window is bounded here to 90 days as a **local review limit**, not a provider entitlement or completeness guarantee. Capture must follow the selected window, review must follow capture, and evidence age must meet the owner's policy, bounded to one day. These timestamps are supplied declarations, not a trusted clock.

Retain a fixed query while following opaque `meta.cursor` values until the terminal response omits the cursor or sets it to null. Gaps, cycles, query changes and duplicate observation identities are held; a missing terminal page or `collection_complete: false` remains a finding. A `traceId` restriction is supported and disclosed in the report. Advanced filters are held rather than replayed incorrectly. Cursor exhaustion only covers this selected query and accessible history; it proves neither an atomic snapshot nor a complete project export. An empty selection never establishes coverage.

## Retention and other stores

The capture keeps whatever the projects response returned and reports `retention_field_present`; it never fills in `retentionDays` from the UI or another source. Native `retentionDays` omitted, null or zero does not establish a configured deletion period. A positive setting must be at least three days and no longer than the reviewed owner maximum. This checks **configuration**, not enforcement or deletion completion. SDK 6.0.2's generated type documents null but only types an optional number; fixture checks omit the unset field rather than casting away that mismatch.

Keep Cloud access windows separate from deletion policies. Project retention does not remove saved dataset items or audit logs, and retained external copies need their own policy. Each coverage review is a private evidence reference, not a string that magically proves the control. Missing references remain findings; supplied references still require actual human or separately authorized evidence review. `retention_execution` should identify the reviewed enforcement evidence and its limits, not just repeat a configuration screenshot.

For source-side exposure, inspect export-stage masking and all relevant instrumentations separately. Late observation updates or regex replacements do not prove that raw data never left the application. `ENCRYPTION_KEY` must not be treated as proof of database, disk or blob encryption. If deletion is requested, establish all relevant stores and access limits and obtain its separate authorization; this analyzer executes no destructive workflow and issues no legal, privacy, security or DoD certification.

Rate limits apply per organization (general API including Observations v2: Hobby 30, Core 100, Pro 1,000 requests a minute); the shared client honours `429 Retry-After` up to three times, then stops with `rate-limited`. Legacy v1 read endpoints (`/api/public/traces`, `/observations`, `/metrics`) were removed on Langfuse Cloud on 2026-11-16 and are never used.

Primary sources: [Observations API v2](https://langfuse.com/docs/api-and-data-platform/features/observations-api), [retention](https://langfuse.com/docs/administration/data-retention), [deletion and verification limits](https://langfuse.com/docs/administration/data-deletion), [RBAC and project keys](https://langfuse.com/docs/administration/rbac), [export-stage masking](https://langfuse.com/docs/observability/features/masking), [self-hosted hardening](https://langfuse.com/self-hosting/configuration/hardening), and [native API contracts](https://api.reference.langfuse.com/).
