# PRD: mistral-batch-file-reconciler

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-mistral-v2-operator-prd.md` § 5.4 (approved 2026-12-16)

## Problem

Batch jobs and files outlive the requests that created them. A client times out during
submission and the job runs anyway; a poller crashes during a multi-hour wait and the application
forgets the job; a job reports SUCCESS with some requests failed; inputs uploaded without an
expiry stay stored until someone deletes them, outside ZDR. Teams then guess: they call a job
"stuck" because it passed the 24-hour default when it was created with 48, resubmit work Mistral
already accepted, or delete files another job still needs. The 1.x pack had prose about
reconciliation (`mistral-incident-runbook`, `mistral-webhooks-events`) but no way to collect or
compute it.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Platform engineer running batch workloads | A job looks stuck or results are missing | Which jobs are past their own timeout or partly failed, from provider facts |
| On-call lead after an incident | The app's job table and Mistral disagree | What the app lost, what Mistral never accepted, before any replay |
| Security or privacy reviewer | Retention review of stored files | Files with no expiry, Workspace-visible files, orphaned inputs, in bytes |

## Success criteria

1. A failed probe stops the run with its named state (`probes-before-capture`; tests in
   `tests/test_mistral_batch_file_reconciler_capture.py`).
2. Every planted answer in `fixtures/reconcile/ground_truth.json` (seed record 004, row
   `reconcile/`) is found by the scripts (`tests/test_mistral_batch_file_reconciler.py`).
3. A job without `timeout_hours` is never called stuck (`own-timeout-not-default`).
4. Missing and orphan findings are downgraded when the capture is incomplete
   (`separates-fact-claim-inference`).
5. No file name, job metadata, ledger note or key-shaped string reaches the receipt or report
   (`captured-text-is-data`).

## Functional requirements

- **FR-1:** `capture_state.py --probe-only` calls `GET /v1/models` and prints the probe state.
- **FR-2:** `capture_state.py` pages `GET /v1/batch/jobs` and `GET /v1/files` (bounded), reads
  `GET /v1/batch/jobs/<id>` for active jobs lacking `timeout_hours`, optionally counts the beta
  conversations and libraries lists, logs every request with its rate-limit observation, and writes
  an allowlist-built receipt with mode 0600 and `collection_complete`.
- **FR-3:** `classify_jobs.py`, `reconcile_ledger.py` and `file_hygiene.py` classify jobs, compare
  them with a CSV or JSON ledger, and report file hygiene, offline and deterministically.
- **FR-4:** `render_report.py` emits JSON or Markdown with a cleanup list for a human, what was not
  read, and warnings (incomplete capture, reference facts older than 30 days, no ledger).

## Out of scope

- Cancelling, deleting, uploading or resubmitting anything; reading file content.
- Workspaces other than the key's own; Enterprise Admin API reads.
- Reconciling conversations or libraries (counted only).
- Live proof: no key exists yet; the README claims fixture testing only until a dated live record.
