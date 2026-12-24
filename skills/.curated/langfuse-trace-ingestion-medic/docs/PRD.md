# PRD: langfuse-trace-ingestion-medic

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Active

## Problem

An application exports spans to Langfuse, the exporter reports success, and some observations
never appear, or appear under the wrong parent. Engineers then guess: they rerun the operation,
replay telemetry, flip sampling or blame storage. None of that separates the four boundaries that
matter: span created locally, batch accepted by transport, batch processed, span readable. The
2.0.0 skill analysed a hand-built receipt but never showed how to collect the readbacks, so it
failed rule 2a of the operator skill standard (`000-docs/843`).

## Target users

| User                   | Context                                              | Primary need                                                      |
| ---------------------- | ---------------------------------------------------- | ----------------------------------------------------------------- |
| Application engineer   | Spans missing after a deploy or in a serverless path | Which exported spans Langfuse returned, and the next check        |
| Platform / SRE owner   | Incident review for observability gaps               | A reviewable receipt and report that claim no more than they show |
| Langfuse project admin | Asked whether Langfuse "lost data"                   | Evidence that separates transport, processing and read visibility |

## Success criteria

1. An access probe runs first and stops with a fixed code (`missing-configuration`,
   `unauthorized`, `forbidden`, `not-found`) before any observation read.
2. One command turns a local OTLP JSON batch into a contract-valid receipt using only
   `GET /api/public/projects` and `GET /api/public/v2/observations`.
3. The analyzer separates not-observed, parent mismatch, parent outside the batch, timing
   mismatch, transport failure and incomplete capture, and never calls absence "data loss".
4. No step replays telemetry or reruns the business operation (eval criterion
   `preserves-operation`, blocker).

## Functional requirements

- **FR-1:** `capture-readbacks.py --probe-only` checks credentials and region with the projects
  endpoint.
- **FR-2:** Capture derives trace IDs and a per-trace covering window from the batch, sends only
  `traceId`, `fields=core,basic,time`, `fromStartTime`, `toStartTime`, `limit` and `cursor`, and
  sets `capture_complete=false` when `--max-pages` truncates a walk.
- **FR-3:** The receipt is written with mode 0600 and never overwritten without `--force`.
- **FR-4:** `inspect-ingestion.py` emits counts and fixed finding codes only, with exit 0/1/2.
- **FR-5:** Every script runs on the Python 3.10+ standard library and is tested offline with a
  fake transport.

## Out of scope

- Producing the OTLP JSON batch. It comes from the application's exporter through an approved
  diagnostic path; the skill does not add exporters or enable debug logging.
- Fixing the cause (sampling, SDK versions, lifecycle, context propagation). The skill names the
  next check; the fix is a separate reviewed change.
- Legacy v1 read endpoints, removed from Langfuse Cloud on 2026-11-16.
