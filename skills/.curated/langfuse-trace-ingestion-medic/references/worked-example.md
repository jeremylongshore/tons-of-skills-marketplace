# Worked example: one missing child span

All data here is synthetic. The capture ran against a fake transport in
`tests/test_langfuse_trace_ingestion_capture.py`; the analyzer output below is its real output
for that receipt.

## Situation

A checkout service exports a root span and one child LLM-call span, both ended, in one OTLP JSON
batch. The exporter got HTTP 200 and the flush resolved, but the Langfuse UI shows only the root.

## 1. Probe

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-readbacks.py" --probe-only
```

```json
{ "status": "probe-ok", "auth": "basic", "projects_visible": 1 }
```

## 2. Capture

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-readbacks.py" otlp-batch.json \
  --export-http export-http.json --export-finished-at 2026-10-01T12:00:02Z \
  --out ingestion-receipt.json
```

```json
{
  "status": "captured",
  "out": "ingestion-receipt.json",
  "traces": 1,
  "pages": 1,
  "http_requests": 2,
  "capture_complete": true,
  "export_http": "included"
}
```

Two HTTP requests: the projects probe and one observations page.

## 3. The receipt (abridged)

```json
{
  "schema_version": 1,
  "receipt_kind": "otlp-v2-readback",
  "context": {
    "project_id": "synthetic-project",
    "export_finished_at": "2026-10-01T12:00:02.000Z",
    "readback_finished_at": "2026-10-01T12:01:00.000Z",
    "capture_complete": true
  },
  "capture": {
    "tool": "capture-readbacks.py",
    "readback_started_at": "2026-10-01T12:01:00.000Z",
    "export_finished_at_source": "argument",
    "auth": "basic",
    "max_pages": 20,
    "http_requests": 2
  },
  "otlp_request": {
    "resourceSpans": [
      {
        "scopeSpans": [
          {
            "spans": [
              {
                "traceId": "aaaa…aaaa",
                "spanId": "bbbbbbbbbbbbbbbb",
                "name": "synthetic checkout",
                "…": "…"
              },
              {
                "traceId": "aaaa…aaaa",
                "spanId": "cccccccccccccccc",
                "parentSpanId": "bbbbbbbbbbbbbbbb",
                "name": "synthetic llm call",
                "…": "…"
              }
            ]
          }
        ]
      }
    ]
  },
  "readbacks": [
    {
      "trace_id": "aaaa…aaaa",
      "pages": [
        {
          "request": {
            "traceId": "aaaa…aaaa",
            "fields": "core,basic,time",
            "fromStartTime": "2026-10-01T11:59:00.000Z",
            "toStartTime": "2026-10-01T12:01:00.000Z",
            "limit": 100
          },
          "response": {
            "data": [
              {
                "id": "bbbbbbbbbbbbbbbb",
                "projectId": "synthetic-project",
                "parentObservationId": null,
                "startTime": "2026-10-01T12:00:00.000Z",
                "endTime": "2026-10-01T12:00:01.000Z",
                "…": "…"
              }
            ],
            "meta": {}
          }
        }
      ]
    }
  ],
  "export_http": { "status": 200, "response": {} }
}
```

The real receipt keeps the full 32-character trace ID; `…` marks abridgement here only.

## 4. Analyse

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-ingestion.py" ingestion-receipt.json; echo "exit=$?"
```

```json
{
  "status": "needs-investigation",
  "expected_spans": 2,
  "matched_span_ids": 1,
  "additional_readback_spans": 0,
  "trace_count": 1,
  "findings": {
    "expected-span-not-observed": 1
  },
  "limits": [
    "Supplied export and readback receipts are not independently authenticated.",
    "This compares one captured batch; it cannot prove all application operations were instrumented.",
    "Not observed means absent from supplied pages, not proven provider data loss or a freshness SLA breach.",
    "A successful transport response or flush is not a per-span readback acknowledgement.",
    "No callbacks, retries, network calls, credentials, SDK changes or production mutations are performed."
  ],
  "input_sha256": "778c3c51d92259a5a51f557fc4a89ae7aa86e8dcd6b182a1b3fcb7f56513b618"
}
exit=1
```

## 5. How to read it

- **Confirmed:** the batch held two ended spans; Langfuse returned one of them for this project,
  trace and window, with matching parent and millisecond timing. The cursor chain was complete and
  the export got HTTP 200 with no partial-success envelope.
- **Not established:** why the child is absent. The readback ran 58 seconds after export, so
  processing lag is still possible; so are a sampler or export filter that dropped the child, or a
  pipeline problem after acceptance.
- **Next discriminating check:** capture again to a new file after a few minutes. If the child
  appears, it was lag. If not, check the child's span processor, sampling and filters for that
  instrumentation scope. Do not rerun the checkout or replay the batch.

Handoff line: "1 of 2 exported spans not observed in Langfuse 58 s after an accepted export;
recapture pending; no data loss established."
