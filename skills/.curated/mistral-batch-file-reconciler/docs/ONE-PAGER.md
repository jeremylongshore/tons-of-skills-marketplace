# Mistral Batch and File Reconciler

**Captures the batch jobs and files one Mistral key can see, compares them with your application's
job ledger, and lists what is stuck, lost, partly failed or left stored, for a human to act on.**

## Problem

Batch jobs and uploaded files outlive the requests that created them. Teams call a job stuck by
the 24-hour default when it was created with 48, resubmit work Mistral already accepted, miss
partial failures inside a SUCCESS job, and keep files with no expiry, outside ZDR, indefinitely.

## Solution

Four steps. A key probe that names what is missing. A bounded, read-only capture of
`GET /v1/batch/jobs` and `GET /v1/files` into a private, allowlist-built receipt. Offline scripts
that classify jobs against their own timeouts, reconcile them with the ledger and total file
hygiene in bytes. A report whose cleanup list states each action's consequence and leaves it to a
human.

## W5

| | |
| --- | --- |
| **Who** | Platform engineers running batch workloads, on-call leads after an incident, retention reviewers |
| **What** | A 0600 capture receipt and a JSON or Markdown reconciliation report with a human cleanup list |
| **When** | A job looks stuck, results are missing, the job table disagrees with Mistral, or storage keeps growing |
| **Where** | Claude Code, against `api.mistral.ai`, `api.eu.mistral.ai` or `api.us.mistral.ai`, one Workspace per key |
| **Why** | Provider facts, ledger claims and inferences stay separate, and nothing irreversible happens |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture_state.py` over the pack's shared GET-only client |
| Analysis | `scripts/classify_jobs.py`, `reconcile_ledger.py`, `file_hygiene.py`, `render_report.py` (standard library) |
| Knowledge | `references/receipt-contract.md`, `worked-example.md`, `incident-state-reconciliation.md` |
| Tests | `tests/test_mistral_batch_file_reconciler.py`, `tests/test_mistral_batch_file_reconciler_capture.py` (offline, synthetic fixtures) |

## Evidence level

Offline-tested on synthetic fixtures shaped from Mistral's documentation. Not yet proven against a
live account; fields marked doc-only in `fixtures/reconcile/README.md` await a live receipt.
