# Worked example: one-day boundary review

Synthetic data only. The capture ran against the fake Langfuse transport used in
`tests/test_langfuse_data_boundary_capture.py` (two pages, one observation each), and the
auditor output below is the real output of `scripts/audit-boundary.py` on that receipt.

## 1. Inputs the owner supplies

`policy.json`: core identity and timing fields plus one metadata key are approved. `input` and
`output` are deliberately **not** approved.

```json
{
  "project_id": "proj-1",
  "review_ref": "private-policy-review",
  "maximum_age_seconds": 3600,
  "maximum_retention_days": 30,
  "allowed_field_paths": [
    "/data/*/id",
    "/data/*/traceId",
    "/data/*/projectId",
    "/data/*/startTime",
    "/data/*/endTime",
    "/data/*/type",
    "/data/*/parentObservationId",
    "/meta",
    "/meta/cursor",
    "/data/*/metadata/team"
  ]
}
```

`coverage.json`: four of the five reviews exist; nobody has reviewed saved dataset items.

```json
{
  "access_permissions": "private-review-ref",
  "audit_logs": "private-review-ref",
  "external_copies": "private-review-ref",
  "retention_execution": "private-review-ref"
}
```

## 2. Capture

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-boundary.py" \
  --from 2026-11-30T00:00:00Z --to 2026-12-01T00:00:00Z \
  --policy policy.json --coverage-reviews coverage.json --out receipt.json
```

Summary printed (counts only, no payload):

```json
{
  "status": "captured",
  "page_count": 2,
  "observation_count": 2,
  "collection_complete": true,
  "stop_reason": "cursor-exhausted",
  "fields": "core,basic,io,metadata",
  "retention_field_present": true,
  "coverage_reviews_supplied": [
    "access_permissions",
    "audit_logs",
    "external_copies",
    "retention_execution"
  ],
  "warning": "The receipt contains RAW Langfuse observation payloads (prompts, completions, metadata). Keep it private, do not commit or share it, and delete it when the review ends."
}
```

Abridged receipt (first page; the second page carries `"cursor": "c1"` in its request and a
terminal `meta` without a cursor):

```json
{
  "context": {
    "project_id": "proj-1",
    "captured_at": "2026-12-01T12:00:00Z",
    "reviewed_at": "2026-12-01T12:00:00Z",
    "from_start_time": "2026-11-30T00:00:00Z",
    "to_start_time": "2026-12-01T00:00:00Z",
    "collection_complete": true
  },
  "project_lookup": {
    "data": [
      { "id": "proj-1", "name": "prod", "organization": { "id": "org" }, "retentionDays": 30 }
    ]
  },
  "capture": {
    "auth": "basic",
    "contains_raw_payloads": true,
    "stop_reason": "cursor-exhausted",
    "request_count": 4
  },
  "pages": [
    {
      "request": {
        "fields": "core,basic,io,metadata",
        "limit": 100,
        "fromStartTime": "2026-11-30T00:00:00Z",
        "toStartTime": "2026-12-01T00:00:00Z"
      },
      "response": {
        "data": [
          {
            "id": "obs-0",
            "traceId": "trace-0",
            "projectId": "proj-1",
            "startTime": "2026-11-30T06:00:00Z",
            "endTime": "2026-11-30T06:00:01Z",
            "type": "GENERATION",
            "parentObservationId": null,
            "input": "CANARY-PAYLOAD-VALUE prompt 0",
            "output": "CANARY-PAYLOAD-VALUE answer 0",
            "metadata": { "team": "CANARY-PAYLOAD-VALUE" }
          }
        ],
        "meta": { "cursor": "c1" }
      }
    }
  ]
}
```

`request_count` is 4: the probe, the kept projects read and two observation pages.

## 3. Audit output

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit-boundary.py" receipt.json
```

Exit code 1. Output (the six fixed `limits` lines are omitted here):

```json
{
  "status": "needs-investigation",
  "page_count": 2,
  "observation_count": 2,
  "payload_leaf_count": 22,
  "configured_retention_days": 30,
  "trace_restricted_selection": false,
  "findings": {
    "dataset_items-review-unavailable": 1,
    "unapproved-payload-leaf": 4
  },
  "unapproved_path_count": 2,
  "unapproved_paths": [
    {
      "path_sha256": "66d45deb0d959566974f246dde5208a659dfc381c030d300f00da8c5ccbfad8e",
      "occurrences": 2
    },
    {
      "path_sha256": "68fd36fc54e6009778376e5bf83ac5fe9fbe6389824faf2f7dc6946c798b21f8",
      "occurrences": 2
    }
  ],
  "paths_truncated": false,
  "reviewed_at_source": "context",
  "input_sha256": "28379f471815576373ddde6aca3e02b5e9abd22a860471d1006ac30f532ab1ac"
}
```

## 4. How to read it

- **Two unapproved paths, four leaves.** Hashes are SHA-256 of the compact JSON path
  `[[key, is_array_index], ...]`. Resolve them privately against the receipt:

  ```bash
  python3 -c 'import hashlib,json; p=[["data",False],["0",True],["input",False]]; print(hashlib.sha256(json.dumps(p,separators=(",",":")).encode()).hexdigest())'
  ```

  `68fd…f8` is `/data/0/input` and `66d4…8e` is `/data/0/output`, two occurrences each (one per
  page). The owner decides whether prompts and completions may be stored at all; the policy is
  not widened to make the finding disappear.

- **`metadata/team` passed** because the policy names that exact key. Its value still needs a
  private look: field approval is not value-level PII review.
- **Retention:** 30 days is configured and within the 30-day owner bound. That is configuration,
  not evidence that deletion ran; the `retention_execution` reference covers that separately.
- **Coverage gap:** saved dataset items were not reviewed, so the summary must say records may
  persist there regardless of project retention.
- **Completeness:** the cursor chain ended on a terminal page, so this one query is complete for
  the window. It is not a full-project export.
- Rerun the audit later with `--reviewed-at now`: once more than an hour has passed since
  `captured_at`, `stale-capture` appears and a fresh capture is needed.
