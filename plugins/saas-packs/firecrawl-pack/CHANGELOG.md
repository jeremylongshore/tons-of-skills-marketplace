# Changelog

All notable changes to `firecrawl-pack`. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.0] - 2026-12-26

### Changed

- **Breaking:** replaced 30 template skills with four that read evidence, compute with tested scripts and leave a
  file: `firecrawl-crawl-auditor`, `firecrawl-migration-auditor`, `firecrawl-webhook-verifier` and
  `firecrawl-cost-estimator`. Every retired name has a permanent redirect; see the README.

### Added

- `pages.csv` and a retry request from a finished crawl, a before-and-after migration report, a webhook regression test
  to keep, and a cost estimate that works back from a budget to a limit.
- 38 dated rules for dead and changed Firecrawl calls, and a dated price table.
- Synthetic fixtures with known answers, worked examples, evaluation cases and design documents.

### Fixed

- Version 1 described API v1 as available in five skills. Firecrawl shut it down on 2026-12-17.

### Known limits

- Offline-tested only. No live call and no behavioural evaluation has been made.

### Removed

- The old scaffolds under `plugins/saas-packs/skill-databases/firecrawl/`; the generator now refuses `firecrawl`.
