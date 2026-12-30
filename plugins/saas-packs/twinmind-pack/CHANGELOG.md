# Changelog

All notable changes to `twinmind-pack`. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.0.0] - 2026-12-29

### Added

- `twinmind-task-checker` checks TwinMind's task list against the transcript and leaves `tasks.csv` and `report.md`.
- Synthetic fixtures with known answers, evaluation cases and design documents for both skills.

### Changed

- `twinmind-local-dev-loop` has tests for its example.

### Removed

- **Breaking:** 23 skills that described a REST API, API keys, webhooks and hosting that TwinMind does not document. Every
  name has a permanent redirect; see the README.

### Known limits

- Offline-tested only. No real TwinMind account and no behavioural evaluation has been used.
