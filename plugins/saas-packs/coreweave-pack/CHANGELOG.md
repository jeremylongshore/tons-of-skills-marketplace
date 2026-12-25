# Changelog

Notable changes to the standalone repository are recorded here. Package versions
and plugin display versions are separate; this log does not declare an npm release.

## Unreleased

### Changed

- Plugin display version 2.0.0. The pack now has 12 maintained skills instead of
  26, which is a breaking change for anyone who used a merged skill by name;
  [the portfolio record](docs/PORTFOLIO.md) gives the replacement for each one.
  The package version stays 1.0.7. No npm release was made, no behavioral
  evaluation was run, and nothing was tested on a live CoreWeave account.

### Security

- Pin the Python development installer to pip 26.2, covering the known
  advisories in the previous local pip 24.0 environment. Local setup and CI
  require wheels for the pinned development dependencies.

### Fixed

- Training rank review compares the declared world size with the supplied worker
  count before allocating an expected rank list, so a tiny inconsistent input
  cannot request an allocation proportional to an enormous declared world.

- Evidence reviewers reject non-finite JSON constants and floating-point overflow
  with a structured blocked report, including values in unused fields. Invalid
  inference GPU limits no longer escape through JSON rendering as a traceback;
  ordinary finite scientific notation remains supported.

- Package archives include this changelog, and the release checklist reflects the
  12 maintained skills after fourteen documented consolidations.

- JSON evidence and cost-plan readers now enforce bounded regular-file input,
  refuse symbolic links and special files, and reject detected concurrent changes.
  Deeply nested malformed input returns a blocked report instead of a traceback.
  Existing fixture verdicts and the separate human-approval boundary are preserved.

### Added

- Separate requirements and architecture records for the nine retained operators
  that lacked them. All 12 skills now have PRD/ARD pairs, with existing requirement
  IDs, actual helper/fixture boundaries and unproved acceptance kept explicit.

- Offline GPU telemetry coverage reviewer with native range responses, paired
  source timestamps, collector state, unit/identity boundaries, fixtures and eval
  spec. Inventory at that step: 16 skills with 12 eval packages.

- Offline Pod/container failure triage inside the incident operator, with scoped
  native evidence, host/CUDA memory distinctions and negative fixture/eval cases.

- Offline identity/credential review in the RBAC operator, with scoped supplied
  authentication/access decisions, negative fixtures and eval cases.

- Auditable v2 release checklist separating source checks, per-skill behavioral
  acceptance, marketplace intake, exact-SHA approval and publication evidence.
- Contributor, support, security and agent guidance; ownership and issue/PR templates.
- Shared development dependency pins and automated dependency-update configuration.

### Removed

- Consolidated data-handling into model-staging/training artifact and retention
  review, and upgrade-migration into inference/training compatibility and recovery
  review. Preserved CW-S18/CW-S11 requirements; removed one duplicate cost-policy
  and helper pair. Current inventory: 14 skills and 12 eval packages.

- Consolidated production-checklist, deploy-integration and multi-env-setup into
  inference/training promotion preflight. Retained cost gates and requirement
  traces; removed two duplicate cost-helper/policy copies with the retired guides.
  Inventory at that step: 16 skills and 11 eval packages.

- Consolidated common-errors and debug-bundle into incident triage and support
  evidence, preserving CW-S07/CW-S08 requirements and explicit acceptance limits.
  Inventory at that step: 19 skills and 11 eval packages.

- Consolidated generic SDK-patterns into inference client/collection review,
  preserving CW-S04 requirements and documenting unexecuted adapter acceptance.
  Inventory at that step: 21 skills and 11 eval packages.

- Consolidated the standalone install/auth guide into the RBAC access-boundary
  operator. Inventory at that step: 22 skills and 11 eval packages.

- Consolidated local-dev-loop into inference preflight and cost-tuning into the
  GPU usage/cost operator. Preserved useful review material, corrected agent
  dependencies, and retained all 11 eval packages. Inventory at that step: 23 skills.

- Retired the standalone `coreweave-hello-world` tutorial slot. Preserved its
  bounded GPU smoke-test review in the inference reference; 25 skills remained at that step.
  The pack gate rejects reintroducing that retired entrypoint.

### Changed

- Cost-copy synchronization now rejects a missing registered skill before any
  write, preventing stale entries from recreating partial retired directories.

- CI action pins and time limits, documented local setup, and working-tree secret scanning.
- Ignore rules for local credentials, Terraform state and private evidence.
- Public homepage now points to the canonical repository README instead of a missing marketplace page.

## Standalone extraction — 2026-11-13

- Extracted from the Tons of Skills marketplace with source history preserved.
- Added standalone pinned tooling and offline CI for 26 skills, three reviewer
  agents and 11 eval packages.
- Retained the preceding NCCL transport and ellipsis-redacted Xid parsing fixes.
- Preserved package version 1.0.7 and plugin display version 1.15.0.

Earlier changes remain in [Git history](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/commits/main/).
