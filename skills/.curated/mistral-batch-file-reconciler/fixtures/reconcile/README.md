# Synthetic fixture: batch and file reconciliation

**Everything in this folder is SYNTHETIC.** Every job ID, file ID, file name, size, timestamp and
ledger row was invented for testing. No customer data, no real key and no live capture is here.
The one key-shaped string uses the fake `SYNTHETIC-KEY-` prefix.

Planted answers are in [`ground_truth.json`](ground_truth.json), which the root tests
(`tests/test_mistral_batch_file_reconciler*.py`) and the skill's `eval-spec.yaml` cite. They follow
the `reconcile/` row of the pack's seed record (`000-docs/004-DR-STND-mistral-seed-sources.md`).

## Files

| File | Shaped like | Seed record name |
| --- | --- | --- |
| `api/v1__batch__jobs.json` | `GET /v1/batch/jobs` (one page, 7 jobs) | `reconcile/batch-jobs.json` |
| `api/v1__batch__jobs__SYNTHETIC-job-0004.json` | `GET /v1/batch/jobs/{id}` for the job with no `timeout_hours` | (detail read) |
| `api/v1__files.json` | `GET /v1/files` (one page, 18 files) | `reconcile/files.json` |
| `api/v1__models.json` | `GET /v1/models`, used only by the probe | (probe) |
| `api/v1__conversations.json`, `api/v1__libraries.json` | Beta list reads, counted only | (optional beta reads) |
| `ledger.csv` | The application's own job ledger | `reconcile/ledger.csv` |

The `api/` file names are the names the shared client's offline mode looks up
(`mistral_api.fixture_name`), so `capture_state.py --fixtures api/ --as-of 2026-12-15T12:00:00Z`
replays them through the same paging and error code as a live capture.

## Fields not yet confirmed live (doc-only, seed record rule 7)

- `timeout_hours` on list and detail responses: the docs name it as a creation parameter; whether
  `GET /v1/batch/jobs` returns it is not confirmed.
- `succeeded_requests` versus `completed_requests` naming.
- File `expiry` (hours, or absent or null for "kept until deleted") and `visibility`
  (`workspace` or `user`): field names and value spellings are shaped from the docs.
- `source` (`upload` or `mistral`) as the way to tell batch inputs from batch outputs.

Step 5 of the build method removes these marks when a live receipt confirms a field.
