# ADR: langfuse-trace-ingestion-medic: a capture script for readbacks, offline analysis

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Accepted

## Context

Version 2.0.0 analysed a receipt that the user had to assemble by hand: the OTLP batch, the
export response and Observations v2 pages with an unbroken cursor chain. Nothing showed how to
collect the pages, so the skill failed rule 2a of `000-docs/843`. The analyzer's contract is
strict (exact query keys, a window covering every span, a window closed by capture time, a
complete cursor chain), which made hand assembly error-prone.

Two facts shaped the fix. The OTLP batch comes from the application's exporter, not from
Langfuse, so it cannot be fetched; only the readback side can. And Langfuse documents two auth
forms: the SDKs send Basic `public:secret`, while the Public API page shows Bearer with the secret
key plus a `langfuse-project-id` header.

## Decision

Add `scripts/capture-readbacks.py`. It takes the batch file as input, runs a projects probe
first, and walks `GET /api/public/v2/observations` per trace with exactly the parameters the
analyzer accepts. It writes the receipt privately and marks truncated walks as incomplete. The
analyzer stays a separate, offline script, so a receipt can be reviewed or shared before
analysis and the analysis is reproducible from the file alone.

The HTTP client is the pack's shared `langfuse_api.py` (a bundled, byte-identical copy). Auth
defaults to Basic, and falls back to Bearer only when `LANGFUSE_PROJECT_ID` is set and Basic is
refused. The receipt records which form succeeded.

The analyzer also now treats `meta.cursor: null` as the end of a chain, the same as an absent
cursor, because the capture client does and the API reference does not say which form a final
page uses.

## Alternatives considered

| Alternative                                  | Why rejected                                                                                       |
| -------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Document `curl` commands instead of a script | Window maths, cursor chaining and 429 handling by hand are exactly the errors the contract rejects |
| Capture and analyse in one script            | Couples network access to analysis; the receipt could not be reviewed or re-analysed offline       |
| Use the Langfuse Python SDK                  | Adds a dependency and hides which query was sent; the receipt must record the literal request      |
| Read v1 `/api/public/observations`           | Removed on Langfuse Cloud on 2026-11-16                                                            |

## Consequences

**Positive:** one command produces a valid receipt; probe failures stop before any data read;
the receipt shows exactly what was asked and when.

**Accepted tradeoffs:**

- The batch file's modification time is only a proxy for export completion. The receipt labels
  its source; `--export-finished-at` overrides it.
- Which `fields` group carries `projectId` and `parentObservationId` comes from the API reference
  and was not verified against a live project here. If a live response lacks them, the analyzer
  holds the receipt (exit 2) instead of passing it.
- Observation IDs must be 16-hex OTel span IDs. Observations created by non-OTel paths in the
  same trace make the analyzer hold the receipt.

## Tool-permission scope

| Tool              | Why it's needed                                                                         |
| ----------------- | --------------------------------------------------------------------------------------- |
| `Read`            | Load the references and inspect the receipt and report                                  |
| `Bash(python3:*)` | Run the probe, capture and analyzer scripts; the capture script makes GET requests only |
