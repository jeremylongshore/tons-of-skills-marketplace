# Mistral Live Proof, 2026-12-17

**Status:** recorded (single live run; evidence class E1, a design record, not behavioural evidence)
**Date:** 2026-12-17 (captures between 02:47:01Z and 02:47:30Z)
**Method step:** 5, Prove, rung 3 (`000-docs/844-DR-buildplan/850-DR-STND-prove.md`)
**Seed record:** [`004-DR-STND-mistral-seed-sources.md`](004-DR-STND-mistral-seed-sources.md) § 3
**Pack version:** `mistral-pack` 2.0.0 (scripts as merged in pull request 2001)

## 1. Account

- **Type:** our own personal Organization on the hosted API, pay-as-you-go with a $10 prepaid
  top-up and a $10 Organization spending limit. One Workspace, one standard API key. No
  Enterprise plan and no admin key (`MISTRAL_ADMIN_API_KEY` unset).
- **State:** new and **not seeded**. The seed script proposed in 004 § 3 (three files, two batch
  jobs) was not run, so the account held no files, no batch jobs and no usage. Free mode was not
  captured: the account was prepaid before the first read.
- **Host:** `api.mistral.ai` for every API read; `status.mistral.ai` read without a key.
- **Key handling:** the key was decrypted from SOPS into the environment of each capture command
  only and unset afterwards. A fixed-string search for the key over every receipt and output in
  the private capture folder found nothing.

## 2. Commands

Run from `plugins/saas-packs/mistral-pack/skills/`, with receipts written to a private folder
(mode 0700, outside the repository). `$L` stands for that folder.

```sh
python3 <skill>/scripts/<capture>.py --probe-only                      # all five operators
python3 mistral-model-sdk-drift-auditor/scripts/capture_models.py --out $L/<skill>.receipt.json
python3 mistral-batch-file-reconciler/scripts/capture_state.py --out $L/<skill>.receipt.json
python3 mistral-data-boundary-auditor/scripts/capture_boundary.py --out $L/<skill>.receipt.json
python3 mistral-spend-forensics/scripts/capture_spend.py --month 12 --year 2026 --out ...  # refused
python3 mistral-spend-forensics/scripts/capture_spend.py --month 11 --year 2026 --out $L/<skill>.receipt.json
python3 mistral-failure-triage/scripts/capture_triage.py --log fixtures/triage/app-log-window.jsonl \
  --window-start 2026-12-01T00:00:00Z --window-end 2026-12-16T23:59:59Z --out $L/triage.receipt.json
```

Analysis on the live receipts used each skill's documented Step 3 commands: `scan_repo.py`,
`classify_drift.py --as-of 2026-12-17` and `render_report.py` (drift); `render_report.py` with and
without `--ledger` (batch); `scan_endpoints.py` and `render_report.py --requirements` (boundary);
`classify_errors.py` and `window_stats.py` (triage).

## 3. Receipts

Receipts are private and never committed. Their SHA-256 hashes, recomputed from the files before
this record was committed:

| Receipt | SHA-256 |
| ------- | ------- |
| Drift auditor, `GET /v1/models` capture | `108d0efa289684ab3ebcb9caf8a240146977f7cf459fea7dbba2d26389041dd0` |
| Batch and file reconciler capture | `faa61cebf40f6fa6d913a7beaea694a91600b6cf8653efdd75abd107ebb840ca` |
| Data boundary auditor capture | `0eb9f5d2b3d44fc078ff4938cef8c60d91c3e49e36f23e6713256e77adab651e` |
| Spend forensics capture, November 2026 | `46f4a227321c571b2a200852b3f59da6ebdbba8c037415f69fa022bc0685ed22` |
| Failure triage capture | `de38aea945811b424560d0acff16e563a3956f84b9386d382632e7cd7b52a064` |
| Drift classification output (`drift.json`) | `695d7fbf48c614f906e2ff8059dd572ce4b4d79bb2c3673907de8e81f0e6db28` |

## 4. Results per operator

| Operator | Live reads | Result | Proven live |
| -------- | ---------- | ------ | ----------- |
| Model and SDK drift auditor | Probe and capture of `GET /v1/models` (2 requests, both 200) | 63 models listed, 7 with deprecation fields. Run on the fixture repository `repo-mixed` against the live list, the classifier produced the fixture's 8 findings with the same statuses (2 breaking SDK changes, 2 compromised pins, 1 retiring, 1 pending deprecation, 1 deprecated, 1 alias at risk); 4 confirmed, 3 from the reference table only, 1 at risk | Yes: live model list and classification |
| Failure triage | Probe, `GET /v1/models`, status page `summary.json` and `incidents.json` (3 reads, all ok) | Probe `ok`, key state `ok`, status page read (50 incidents in feed, feed covers the window, 5 live incidents overlap it). The application log was the synthetic fixture (500 records in the window, 0 malformed); its classes and counts are the fixture's, and none of its synthetic errors fell inside a live incident | Partly: probe and status page live; the log is synthetic |
| Spend forensics | Probe, `GET /v1/models`; admin usage probe | Non-Enterprise path. November 2026 captured (1 API request); admin usage `enterprise_admin_key_absent`. No usage logs exist for a new account, so pricing, drivers and the invoice gap were not run live | Probe and capture only |
| Batch and file reconciler | Probe; `GET /v1/batch/jobs` and `GET /v1/files` (both 200, complete) | 0 jobs, 0 files. Report `nothing_to_act_on` (exit 0). With the synthetic ledger supplied, all 6 ledger jobs were reported `missing_at_provider` from a complete capture (exit 1), which is correct for an empty account | Yes for the read path; job and file classes not exercised (nothing seeded) |
| Data boundary auditor | Probe; `GET /v1/models`, `GET /v1/files` (both 200) | 63 models, 0 files at rest; Enterprise access section `not_read` (`enterprise_admin_key_absent`). The code scan of the fixture repository found the fixture's 8 call paths (3 ZDR-eligible, 4 excluded, 1 excluded as Public Preview) and 8 region misses against an `eu` requirement | Yes for `/v1/models` and `/v1/files`; files-at-rest classes not exercised |

## 5. Correct refusals seen

- **`month_not_closed`:** spend capture for December 2026 refused because the month had not
  ended ("the month has not ended; its spend is not final"). Re-run for November, which succeeded.
- **`open_window`:** a first triage capture with a window ending 2026-12-17T23:59:59Z refused
  because the window ended after the capture time. Re-run with a closed window ending
  2026-12-16T23:59:59Z, which succeeded.

## 6. Open questions answered

- **Research question 3 (rate-limit headers on a 200):** partly answered. `GET /v1/models`,
  `GET /v1/batch/jobs` and `GET /v1/files` returned **no** `x-ratelimit-*` headers on a prepaid
  pay-as-you-go key; every receipt recorded `no_rate_limit_headers_observed`. Header names on
  completion endpoints remain open, since the operators never call them.

Questions 1 (Free-mode `GET /v1/models`), 2 (beta billing reads), 4 to 7 and 11 stay open: they
need Free mode, a second Workspace, the seed script or Enterprise access, none of which this run had.

## 7. Still unproven

- Enterprise Admin API paths (spend usage by Workspace; users and roles).
- Real batch jobs and files: job classes, partial failures, files without expiry and
  Workspace-visible files were never present live.
- Real spend: no usage existed, so log pricing and the invoice gap ran only on fixtures.
- Real application failures: triage classes were computed on a synthetic log.
- Free-mode negative paths (402/2314, 429/1300 with a zero limit).
- Behavioural evaluation: no `eval-spec.yaml` has a recorded run.

Running the seed script from 004 § 3 (estimated about $0.01) would prove the reconciler's job and
file classes and the boundary auditor's files-at-rest section.
