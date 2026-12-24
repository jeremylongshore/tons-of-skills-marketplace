# Changelog

All notable changes to `mistral-pack`. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.0] - 2026-12-17

### Changed

- **Breaking:** replaced the 24-slot tutorial taxonomy with five evidence-driven operators:
  `mistral-model-sdk-drift-auditor`, `mistral-failure-triage`, `mistral-spend-forensics`,
  `mistral-batch-file-reconciler` and `mistral-data-boundary-auditor`. Every retired skill name
  has a permanent redirect to a successor; see the README migration table.
- Spend forensics reports log-priced estimates and the gap to an invoice total the user supplies.
  It never states a confirmed total.

### Added

- One shared read-only client (`shared/mistral_api.py`), bundled into each skill as
  `scripts/mistral_api.py` by `shared/sync_bundled.py`: GET only (any other method refused in
  code), HTTPS only to the Mistral API hosts and an allowlisted set of read paths, bounded
  `Retry-After` handling, `x-ratelimit-*` header recording and secret-free error codes. The key is
  read from `MISTRAL_API_KEY` and never printed or written to a receipt.
- A `--probe-only` access probe, capture script, deterministic analysis scripts, receipt contract,
  worked example, eval spec and per-skill `docs/PRD.md`, `docs/ADR.md` and `docs/ONE-PAGER.md`
  for every operator.
- Synthetic fixtures, labelled synthetic, with ground truth recorded in
  `000-docs/004-DR-STND-mistral-seed-sources.md`.
- Pack design records in `000-docs/`, a `LICENSE` file and this changelog.

### Known limits

- Every operator is offline-tested on synthetic fixtures; live proof against a real Mistral
  account is pending.
- The Enterprise Admin API paths (spend forensics usage, data-boundary access section) are
  fixture-tested only and not proven live.

### Removed

- The legacy scaffolds under `plugins/saas-packs/skill-databases/mistral/`; the scaffold generator
  now refuses `mistral`.

## [1.14.0] - 2026-09-12

### Changed

- Last release of the 24-skill tutorial pack.
