# Changelog

All notable changes to `langfuse-pack`. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.1.1] - 2026-12-17

### Fixed

- The shared client no longer follows HTTP redirects. Python's `urllib` follows a 30x and resends
  the `Authorization` header to the new URL, so a misconfigured or hostile server could have
  received the Langfuse keys. A redirect now stops the request with the `redirect-refused` error
  and asks for the final origin as the base URL. Covered by a test that runs a local server.

## [2.1.0] - 2026-12-15

### Added

- A read-only capture step for every operator. Each skill now probes access first
  (`GET /api/public/projects`), then collects its own evidence from the current Langfuse public API
  and writes the receipt its analyzer reads. One shared client (`shared/langfuse_api.py`) is bundled
  into each skill as `scripts/langfuse_api.py`: GET-only, `/api/public/` paths only, HTTPS required
  except loopback, bounded `Retry-After` handling, and secret-free error codes.
- A worked example per operator, and per-skill `docs/PRD.md`, `docs/ADR.md` and `docs/ONE-PAGER.md`.
- Pack design records in `000-docs/`, a `LICENSE` file and this changelog.

### Changed

- Instructions rewritten as concrete steps (probe, capture, analyse, interpret) with each safety
  boundary stated once.
- SDK references updated to the current majors: Python `langfuse>=5`, JS/TS `@langfuse/client@6`.
- The README now covers setup (environment variables, region base URLs, rate limits); the value
  decision and restoration boundary moved to `000-docs/002`.

## [2.0.0] - 2026-10-24

### Changed

- Replaced the 24-slot tutorial taxonomy with five evidence-driven operators (#1764). Every retired
  skill name redirects to a successor; see the README migration table.
