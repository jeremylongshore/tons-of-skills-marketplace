# Langfuse Trace Ingestion Medic

**Shows which exported spans Langfuse actually returned, and what to check next, without
replaying telemetry or rerunning the application.**

## Problem

Spans go missing or land under the wrong parent while the exporter reports success. Teams guess
at the cause, rerun operations or replay data, and argue about whether Langfuse "lost" anything.

## Solution

A probe → capture → analyse pipeline. A read-only capture script checks access, reads the batch's
trace IDs back through Langfuse Observations API v2 and writes a private receipt. An offline
analyzer reconciles that receipt with the batch and returns fixed finding codes: not observed,
parent mismatch, parent outside the batch, timing mismatch, transport failure, incomplete
capture.

## W5

|           |                                                                                   |
| --------- | --------------------------------------------------------------------------------- |
| **Who**   | Application engineers and SREs running Langfuse tracing                           |
| **What**  | Reconciles one OTLP JSON export batch with Langfuse v2 readbacks                  |
| **When**  | Spans are missing after a flush, a serverless exit, or a child shows at the root  |
| **Where** | Claude Code, against Langfuse Cloud (EU, US, JP, HIPAA) or a self-hosted instance |
| **Why**   | Separates transport acceptance from read visibility, with no retries or replays   |

## Stack

| Layer     | Choice                                                                     |
| --------- | -------------------------------------------------------------------------- |
| Capture   | `scripts/capture-readbacks.py` with the pack's shared read-only API client |
| Analysis  | `scripts/inspect-ingestion.py`, offline, counts and fixed codes only       |
| Runtime   | Python 3.10+ standard library                                              |
| Knowledge | `references/` receipt contract, runtime diagnostics, worked example        |

## Differentiators

1. **Access probe first:** a bad key or wrong region stops with a fixed code before any read.
2. **Receipt before verdict:** the exact query, cursor chain and capture times are on file.
3. **No overclaiming:** "not observed in these pages" is never reported as data loss.
