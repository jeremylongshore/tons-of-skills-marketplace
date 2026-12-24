# Worked example: one day of generations, one unknown cost

Synthetic data only. The project, IDs and model names are invented; the capture ran
against a fake transport in `tests/test_langfuse_cost_capture.py`, and the report below
is the analyzer's actual output for that receipt.

## The question

"What did our generations cost on 1 December, and is that the whole number?"

## 1. Probe

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-costs.py" --probe-only
```

```json
{"auth": "basic", "probe": "ok", "project_id": "proj-1", "projects_visible": 1}
```

## 2. Capture

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-costs.py" \
  --from 2026-12-01T00:00:00Z --to 2026-12-02T00:00:00Z \
  --type GENERATION --limit 2 --out ./cost-receipt.json
```

`--limit 2` is only there to force two pages in this example; keep the default (100) in
real use. Summary printed:

```json
{"collection_complete": true, "fits_analyzer_input_limit": true, "out": "./cost-receipt.json",
 "pages": 2, "receipt_bytes": 2540, "requests": 3, "rows": 4, "status": "captured"}
```

Three requests: the probe, then two observation pages (the first returned `meta.cursor`,
the second did not).

## 3. The receipt (abridged)

```json
{
  "schema_version": 1,
  "receipt_kind": "observations-v2",
  "context": {
    "project_id": "proj-1",
    "from_start_time": "2026-12-01T00:00:00.000Z",
    "to_start_time": "2026-12-02T00:00:00.000Z",
    "collection_started_at": "2026-12-15T12:00:02.000Z",
    "collection_finished_at": "2026-12-15T12:00:03.000Z",
    "collection_complete": true
  },
  "capture": {"script": "capture-costs.py", "host": "cloud.langfuse.com", "auth": "basic",
              "requests": 3, "max_pages": 20, "truncated_by_max_pages": false},
  "pages": [
    {"request": {"fields": "core,basic,model,usage", "limit": 2, "type": "GENERATION",
                 "fromStartTime": "2026-12-01T00:00:00.000Z", "toStartTime": "2026-12-02T00:00:00.000Z"},
     "response": {"data": [
       {"id": "obs-1", "model": "synthetic-model", "totalCost": 0.0123, "...": "..."},
       {"id": "obs-2", "model": "synthetic-model", "totalCost": 0, "...": "..."}],
       "meta": {"cursor": "c-2"}}},
    {"request": {"...": "same query", "cursor": "c-2"},
     "response": {"data": [
       {"id": "obs-3", "model": "synthetic-model", "totalCost": null, "...": "..."},
       {"id": "obs-4", "model": "synthetic-model-b", "totalCost": 0.0402, "...": "..."}],
       "meta": {}}}
  ]
}
```

## 4. Analyse

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-costs.py" ./cost-receipt.json
```

Exit code 1. Output, with the fixed `limits` list shortened:

```json
{
  "schema_version": 1,
  "mode": "supplied-observations-v2-pages",
  "status": "needs-investigation",
  "query_sha256": "e975a597da00b81e74647dedf2d4387860eda5edc7dc71c7b1705d0acb458687",
  "pagination_chain_complete": true,
  "retrieved_rows": 4,
  "eligible_rows": 4,
  "known_cost_rows": 3,
  "unavailable_cost_rows": 1,
  "explicit_zero_cost_rows": 1,
  "known_usage_rows": 4,
  "known_rows_recorded_cost_usd": "0.0525",
  "retrieved_set_recorded_cost_usd": null,
  "model_groups": [
    {"model_sha256": "017c21fa…", "retrieved_rows": 1, "known_cost_rows": 1,
     "unavailable_cost_rows": 0, "known_rows_recorded_cost_usd": "0.0402"},
    {"model_sha256": "325c0039…", "retrieved_rows": 3, "known_cost_rows": 2,
     "unavailable_cost_rows": 1, "known_rows_recorded_cost_usd": "0.0123"}
  ],
  "model_group_count": 2,
  "model_groups_truncated": false,
  "finding_count": 1,
  "findings": [
    {"code": "recorded-total-cost-unavailable", "observation_key_sha256": "5f178894…"}
  ],
  "findings_truncated": false,
  "limits": ["…five fixed statements…"],
  "input_sha256": "f99166f81e8341d23eebe7161f71158c4e6dc6ee20ae98e4e61dd6af64ec1e20"
}
```

## 5. How to read it

- **Known subtotal: $0.0525.** That is 0.0123 + 0 + 0.0402, the three rows whose cost was
  recorded. It is a floor for the retrieved rows, not their total.
- **Complete-set total: withheld** (`null`). The pagination chain was complete, but one
  generation (`obs-3`) has no recorded cost, so the true figure for these four rows is
  $0.0525 plus an unknown amount.
- **One zero, one unknown.** `explicit_zero_cost_rows: 1` is `obs-2`, recorded as free.
  `unavailable_cost_rows: 1` is `obs-3`, which is unknown, not free.
- **Where to look next.** The unknown row sits in the hashed model group with one unavailable
  row. Check whether that model has a price definition in Langfuse and whether the SDK sent
  usage for it. Do not price it by guesswork.

Answer to hand on: "For 1 December (UTC) we retrieved 4 generations. Recorded cost for the 3
that have one is $0.0525; one generation has no recorded cost, so the day's total is withheld.
This is Langfuse recorded cost, not the provider invoice. Captured 2026-12-15 12:00 UTC."
