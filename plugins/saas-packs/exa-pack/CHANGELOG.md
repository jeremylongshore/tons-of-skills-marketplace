# Changelog

All notable changes to `exa-pack`. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.0] - 2026-12-25

### Changed

- **Breaking:** replaced 30 template skills with four that read evidence and compute with tested scripts:
  `exa-response-auditor`, `exa-contract-auditor`, `exa-spend-reconciler` and `exa-agent-run-verifier`. Every
  retired name has a permanent redirect; see the README.

### Added

- Rules for outdated API fields, generated from Exa's OpenAPI spec with its date and hash.
- A shared client that can send priced search calls under a ceiling, read one Agent run and read one key's
  usage, and refuses everything else.
- Synthetic fixtures with known answers, worked examples, evaluation cases and design documents.

### Fixed

- Version 1 gave wrong advice in four places. It called the `x-api-key` header outdated, listed an Agent
  effort `max` that does not exist, called three legacy search types current, and said that leaving out
  `maxAgeHours` makes `/search` fall back to a live page.

### Known limits

- Offline-tested only. No successful live call and no behavioural evaluation has been made.

### Removed

- The old scaffolds under `plugins/saas-packs/skill-databases/exa/`; the generator now refuses `exa`.
