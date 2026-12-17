# ADR: mistral-batch-file-reconciler: allowlisted read-only capture, per-job timeouts, human-only cleanup

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Accepted

## Context

Mistral batch jobs carry a status (QUEUED, RUNNING, SUCCESS, FAILED, TIMEOUT_EXCEEDED,
CANCELLATION_REQUESTED, CANCELLED), request counters, input, output and error file IDs, and a
`timeout_hours` set at creation (default 24, below 7 days). Files carry a purpose, size, optional
expiry (1–336 hours, else kept until deleted) and a visibility (Workspace by default). A Studio key
sees one Workspace. Batch files and `/v1/files` are outside ZDR. Whether the list endpoint returns
`timeout_hours`, and the exact names of the expiry and visibility fields, are documented but not
yet confirmed on a live account (pack research 002 § 3, seed record 004 § 1). No live key exists
during the build.

## Decision

1. **Probe, capture, analyse, report as separate scripts.** The capture is the only part that
   touches the network, through the pack's GET-only shared client (`scripts/mistral_api.py`, a
   byte-identical copy of `shared/mistral_api.py`).
2. **Allowlist the receipt.** Job and file records are rebuilt field by field; file names are
   hashed, job metadata becomes a presence flag, and any value that is not ID- or status-shaped is
   stored as `null`. Captured text therefore cannot reach the report or the model's context.
3. **Judge each job against its own timeout.** Read `timeout_hours` from the list, then from a
   detail read; if still absent, report `timeout_unknown`. Never substitute the default.
4. **Downgrade instead of guessing.** A truncated job list turns "missing at provider" and
   "orphaned file" into unconfirmed classes; a `created_after` filter moves older ledger rows to
   `outside_capture_filter`.
5. **Cleanup is a list, not an action.** Every proposed action names its consequence and
   `executed_by: human`. The client cannot cancel, delete or read content even if asked.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Use the `mistralai` SDK | Adds a dependency with a recent supply-chain advisory (MAI-2026-002) and hides the exact requests. |
| Keep raw API pages in the receipt | They carry file names and job metadata, which are untrusted text and could hold secrets. |
| Treat 24 hours as the timeout when absent | Mislabels a job created with a longer timeout as stuck, and invites a wrong cancel. |
| Offer a gated `--execute` cleanup | Deletion and cancellation are irreversible and billable decisions with no undo; the PRD scopes the skill read-only. |
| Reconcile conversations and libraries | No ledger convention exists for them; counting them is enough to flag ZDR-excluded storage. |

## Consequences

**Positive:** every class and byte total traces to a receipt and a tested script; a prompt
injection in a file name or ledger note has nothing to act on; no Mistral state can change.

**Accepted trade-offs:** one Workspace per run (one key); fields marked doc-only may need renaming
once a live receipt exists; an orphan is an inference from captured jobs, not a proof that nothing
else uses the file.

## Tool-permission scope

| Tool | Why |
| --- | --- |
| `Read` | Load the references and read the report. |
| `Bash(python3:*)` | Run `capture_state.py` (GET-only reads) and the offline analysis scripts. |
| `Bash(date:*)` | Compute a `--created-after` time for the capture. |

No `Write` or `Edit`: the capture writes its own receipt with mode 0600 and the report goes to
standard output.
