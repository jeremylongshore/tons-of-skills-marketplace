# Changelog

All notable changes to `granola-pack`. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.0] - 2026-12-17

### Changed

- **Breaking:** replaced the 24-slot tutorial taxonomy with five evidence-driven operators:
  `granola-commitment-ledger`, `granola-crm-sync-auditor`, `granola-workspace-exposure-auditor`,
  `granola-consent-readiness` and `granola-retention-desk`. Every retired skill name has a
  permanent redirect to a successor; see the README migration table.
- Consent readiness reports evidence for counsel only. It gives no verdict and never says a
  meeting was lawful.

### Added

- One shared read-only client (`shared/granola_api.py`), bundled into each skill as
  `scripts/granola_api.py` by `shared/sync_bundled.py`: GET plus the two documented search POSTs
  only, HTTPS only to `public-api.granola.ai/v1`, redirects refused, bounded `Retry-After`
  handling, secret-free error codes, attachment URLs never stored. `GRANOLA_API_KEY` is the notes
  key; the optional `GRANOLA_ENTERPRISE_API_KEY` is sent only to the Audit, Analytics and Legal
  Holds paths.
- The retention desk's gated execute step: a hashed dry-run plan, a drift re-check before any
  action, trash by default, permanent deletion only on request, and no writes to legal holds.
- A `--probe-only` access probe, capture script, deterministic analysis scripts, receipt contract,
  worked example, eval spec and per-skill `docs/PRD.md`, `docs/ADR.md` and `docs/ONE-PAGER.md`
  for every operator.
- Synthetic fixtures with a machine-readable answer key (`fixtures/ground-truth.json`), pack design
  records in `000-docs/`, a `LICENSE` file and this changelog.

### Known limits

- Every operator is offline-tested on synthetic fixtures; no operator is proven live until the
  Business seat exists.
- The workspace exposure auditor and the legal-hold path of the retention desk need Enterprise
  APIs and ship fixture-tested only.

### Removed

- The legacy scaffolds under `plugins/saas-packs/skill-databases/granola/`; the scaffold generator
  now refuses `granola`.
