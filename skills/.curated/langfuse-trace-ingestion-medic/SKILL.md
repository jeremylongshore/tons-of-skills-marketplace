---
name: langfuse-trace-ingestion-medic
description: |
  Detect and analyze missing, partial or incorrectly nested Langfuse observations by
  reconciling a captured OTLP batch with Observations API v2 readbacks. Use when
  traces disappear after a serverless exit, exported spans are absent, or parent
  context differs. Trigger with "Langfuse spans missing", "flush succeeded but no
  observations" or "why is this Langfuse child at the root?".
allowed-tools: Read, Bash(python3:*)
version: 2.3.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
tags: [langfuse, tracing, ingestion, diagnostics, opentelemetry]
compatibility: Python 3.10+ standard library. Capture needs a Langfuse project API key with read access; analysis runs offline.
argument-hint: '[otlp-batch.json]'
---

# Langfuse Trace Ingestion Medic

Takes one OTLP JSON export batch from the application, reads the same trace IDs back from
Langfuse Observations API v2, and reports which exported spans Langfuse returned, which it
did not, and whose parent or timing differs.

## Overview

The pipeline is **probe → capture → analyse → interpret**. `capture-readbacks.py` makes GET
requests only; `inspect-ingestion.py` makes no network calls and prints counts and fixed finding
codes, never names, IDs or payloads. Neither script replays the export, reruns the business
operation, flushes an SDK or changes sampling, keys or deployment. Those are separate, reviewed
changes.

## Prerequisites

- One OTLP JSON `ExportTraceServiceRequest` (`resourceSpans[].scopeSpans[].spans[]`) from an
  existing, approved diagnostic path in the application. Binary protobuf and console-exporter
  text are not accepted. Without a batch, stop and return the evidence gap.
- Optionally, that same batch's HTTP status and decoded response, saved as
  `{"status": 200, "response": {...}}`.
- A Langfuse project API key pair for the affected project and region, and Python 3.10+.

## Instructions

### Step 1: Probe access

```bash
export LANGFUSE_BASE_URL=https://cloud.langfuse.com   # EU; US https://us.cloud.langfuse.com,
# JP https://jp.cloud.langfuse.com, HIPAA https://hipaa.cloud.langfuse.com, or self-hosted origin
export LANGFUSE_PUBLIC_KEY=pk-lf-...  LANGFUSE_SECRET_KEY=sk-lf-...
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-readbacks.py" --probe-only
```

The probe calls `GET /api/public/projects`. Stop on any error and report the code:

| Code                    | Meaning                                                | Next action                                       |
| ----------------------- | ------------------------------------------------------ | ------------------------------------------------- |
| `missing-configuration` | A variable is unset; the hint names it                 | Set it; the script never prints values            |
| `unauthorized` (401)    | Wrong key pair, or right keys against the wrong region | Check the base URL matches the project's region   |
| `forbidden` (403)       | The key cannot read projects                           | Ask the project owner for a project API key       |
| `not-found` (404)       | Endpoint absent, usually an old self-hosted version    | Upgrade or read via the UI; v2 reads are required |

`LANGFUSE_HOST` is accepted for `LANGFUSE_BASE_URL`. Auth defaults to Basic `public:secret`
(what the SDKs send); set `LANGFUSE_PROJECT_ID` to allow the documented Bearer form as a fallback,
and when the key sees more than one project.

### Step 2: Capture readbacks

```bash
# --export-finished-at: when the application's export finished (ISO-8601 with timezone)
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-readbacks.py" otlp-batch.json \
  --export-http export-http.json --export-finished-at "$EXPORT_FINISHED_AT" \
  --out "$HOME/private/ingestion-receipt.json"
```

For each trace in the batch the script walks `GET /api/public/v2/observations` with only
`traceId`, `fields=core,basic,time`, a start-time window covering every span (60 s padding,
closed at capture time), `limit` and `cursor`. No other filter is sent, because one could hide
an expected span. It writes the receipt with mode 0600, refuses to overwrite it without
`--force`, and records real capture times. Without `--export-finished-at` the batch file's
modification time is used and labelled as such.

Rate limits are per organization (general API: Hobby 30/min, Core 100/min, Pro 1,000/min). One
capture costs one probe plus at least one request per trace; a 429 is retried after
`Retry-After` (up to 60 s, three times). `--max-pages` (default 20) caps each walk; a capped walk
sets `capture_complete: false`. Readbacks can lag ingestion; capture again later to a new file
rather than editing a receipt.

### Step 3: Analyse

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-ingestion.py" "$HOME/private/ingestion-receipt.json"
```

Exit 0 `observed-supplied-batch`, exit 1 `needs-investigation`, exit 2 held (malformed or
over the 2 MiB / 10,000-span / 100-trace limits; the code is on stderr). The receipt holds raw
telemetry: keep it out of Git.

### Step 4: Interpret

Read each finding with [the receipt contract](references/receipt-contract.md):

- `expected-span-not-observed`: absent from these pages, not proven loss. Check sampling,
  tracing enablement, export filters and whether the span ended before the process exited.
- `parent-outside-export-batch` is a capture boundary; `readback-parent-mismatch` and
  `exported-parent-cycle` are context-propagation evidence.
- `export-http-not-successful`, `export-partial-rejection` and warnings are transport facts; an
  HTTP 200 or a resolved flush is never a per-span acknowledgement.
- `incomplete-capture` and `readback-cursor-not-exhausted` mean recapture with a larger
  `--max-pages`.

Use [runtime diagnostics](references/runtime-diagnostics.md) for SDK versions (Python v5, JS v6),
lifecycle and sampling checks.

## Output

The private receipt, `inspect-ingestion.py`'s JSON report, and a short assessment: expected and
matched span counts, each finding with its consequence and next discriminating check, and the
coverage limits. `observed-supplied-batch` covers this batch and these pages only; it does not
certify service health or complete instrumentation. Full run:
[worked example](references/worked-example.md).

## Examples

- **Flush succeeded; one span is missing.** Capture, analyse, get `expected-span-not-observed: 1`.
  Check the child's end lifecycle and sampling; do not rerun the purchase callback.
- **Child appears at the root.** A parent outside the batch is a boundary; a different returned
  parent is a propagation defect. Investigate context before blaming storage.
- **Exporter returned 200 for an empty batch.** `empty-export-batch` is reported; nothing was
  ingested to prove.

## Error Handling

| Error                                       | Cause                                           | Solution                                          |
| ------------------------------------------- | ----------------------------------------------- | ------------------------------------------------- |
| `output-exists`                             | Receipt already present                         | Choose a new path, or `--force` to replace it     |
| `invalid-otlp-batch`                        | Not OTLP JSON, or base64/invalid trace IDs      | Export hex-ID JSON; protobuf is unsupported       |
| `ambiguous-project` / `project-not-visible` | Key sees several projects, or not the one named | Set `LANGFUSE_PROJECT_ID` to the affected project |
| `rate-limited`                              | Organization quota exhausted                    | Wait, then capture again to a new file            |
| `span-start-in-future`                      | Clock skew between app and capture host         | Fix the clock; do not edit span times             |
| Exit 2 from the analyzer                    | Receipt malformed or over a limit               | Split the batch; never trim evidence to pass      |

## Tests and evidence

- **Offline tests:** [`test_langfuse_trace_ingestion_medic.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_trace_ingestion_medic.py) (22 tests, batch-to-readback evidence); [`test_langfuse_trace_ingestion_capture.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_trace_ingestion_capture.py) (15 tests, readback capture).
  Shared client: [`test_langfuse_api_client.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_api_client.py) (16 tests, read-only transport, refusals). No network or key. Synthetic data is built inside the tests; a full synthetic run is in [`references/worked-example.md`](references/worked-example.md).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 8 cases (7 should trigger, 1 should not). No recorded run.
- **Live proof:** not proven live. Planned: a self-hosted Langfuse seeded with SDK-generated traces, prompts and one experiment ([seed plan](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/000-docs/844-DR-buildplan/848-DR-STND-seed-data.md)).
- **Behavioural evals:** none recorded. Runs are stored in Freshie `forge_proofs` ([DoltHub `jeremylongshore/freshie-inventory`](https://www.dolthub.com/repositories/jeremylongshore/freshie-inventory)); method: Intent Eval Platform lab doc 136, the operator skill evaluation profile.

## Resources

- [`${CLAUDE_SKILL_DIR}/references/receipt-contract.md`](references/receipt-contract.md): receipt format, limits and finding semantics.
- [`${CLAUDE_SKILL_DIR}/references/runtime-diagnostics.md`](references/runtime-diagnostics.md): SDK, sampling, lifecycle and access checks.
- [`${CLAUDE_SKILL_DIR}/references/worked-example.md`](references/worked-example.md): synthetic end-to-end run.
- [Langfuse Public API](https://langfuse.com/docs/api-and-data-platform/features/public-api) and [API reference](https://api.reference.langfuse.com/).
- [Evaluation specification](eval-spec.yaml): proposed behavioural checks, not evidence that they ran.
