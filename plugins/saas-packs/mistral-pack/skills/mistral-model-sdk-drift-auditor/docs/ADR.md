# ADR: mistral-model-sdk-drift-auditor — static scan, live list first, dated table second

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Accepted

## Context

Version 1.x split this job across `mistral-sdk-patterns`, `mistral-upgrade-migration` and three
feature guides, none of which could read a repository or the API, so none could say what was
actually affected. Three forces shape the rebuild. (1) Mistral publishes model deprecations both in
its docs and per model in `GET /v1/models` (`deprecation`, `deprecation_replacement_model`), and
the two can drift apart. (2) A large share of teams call Mistral through an OpenAI client or a
wrapper, not the `mistralai` SDK. (3) The SDK itself was the vector of a supply-chain attack
(MAI-2026-002), so the auditor must not depend on it.

## Decision

Three deterministic scripts plus a capture script on the pack's shared, GET-only client
(`scripts/mistral_api.py`, standard library). The scanner walks the repository read-only and
stores only matched tokens. The classifier takes model-list deprecation dates over the table but
keeps a table finding the list contradicts, labels each finding `confirmed`, `reference_table`,
`offline_replay` (a fixture replay, never live proof) or `at_risk`, uses lockfile versions to
decide whether an SDK break already applies, and computes every date from an explicit `--as-of`. The table is a
dated JSON file with source URLs that warns after 30 days. The report renders without computing.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Use the `mistralai` SDK to list models | Adds the dependency MAI-2026-002 compromised, and the SDK's import path is itself one of the drifts being audited. |
| Table only, no live call | Misses deprecations announced after the table date and per-Workspace visibility; the live list is the first source when a key exists. |
| Call each model to test retirement behaviour | Costs money and changes nothing; the two documented outcomes are reported instead. |
| Let the skill rewrite model IDs or bump pins | A replacement model changes behaviour and price; "no documented replacement" cases have no correct automatic choice. Authority stays with the owner. |
| Use `rg` from the scripts | Adds a binary dependency and makes tests platform-specific; `rg` patterns are documented for manual cross-checks instead. |

## Consequences

**Positive:** works offline on code alone; every number is reproducible from the receipts; aliases
and table-only facts are never presented as confirmed; OpenAI-compatible callers are covered.

**Negative / accepted:** dynamic model IDs are invisible to a static scan; the table must be
refreshed by hand at least every 30 days; TypeScript 3.0.0 and 4.0.0 breaking changes are not
itemised, so TypeScript upgrades are noted rather than classified.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Load references and show receipts or the report. |
| `Glob`, `Grep` | Locate files and confirm a finding's context during review. |
| `Bash(python3:*)` | Run the four bundled scripts. |
| `Bash(rg:*)` | Optional manual cross-check with the documented `rg` patterns. |
