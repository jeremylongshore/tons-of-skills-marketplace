# Workspace dependency audit

| Document control             | Value                                                                                                                        |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| ID / type; schema / template | DEP-AUDIT-001 / operational design and verification; 1 / blueprint-docs tailored design 3.0.0                                |
| Status                       | Implemented; PR and main hosted acceptance verified 2026-12-01                                                               |
| Owner / reviewers            | Repository maintainers / independent implementation review and PR checks                                                     |
| Created / updated / review   | 2026-12-01 / 2026-12-01 / next workspace or audit-policy change                                                              |
| Classification               | Public design; live receipts remain outside Git                                                                              |
| Sources                      | S1–S5 below                                                                                                                  |
| Assumptions / unknowns       | A1 and U2–U3 below; hosted acceptance recorded separately                                                                    |
| Related / supersession       | `claude-4l09.13`, parent `claude-4l09`, issue #1814; recovers implementation from closed PR #1856, not its obsolete workflow |

The blocking production audit reads the root pnpm lock because CI installs MCP
workspace members from that graph. The adapter adds an explicit coverage check,
an isolated frozen-lock check and retained evidence. It preserves the existing
high/critical threshold. It does not renew a waiver or promote an advisory lane.

## Sources and requirements

| Source | Evidence state                                                                                                                                                                                                                                                                                                                       |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| S1     | Verified source: [blocking workflow](../.github/workflows/validate-plugins.yml), [workspace membership](../pnpm-workspace.yaml) and root lock. The root audit has been blocking since the Nov 14 mechanism repair.                                                                                                                   |
| S2     | Implemented: [adapter](../scripts/audit-workspace-dependencies.mjs), with the existing [workspace-pattern helper](../scripts/audit-changed-plugin-dependencies.mjs).                                                                                                                                                                 |
| S3     | Executed offline: [boundary tests](../scripts/audit-workspace-dependencies.test.mjs), including the actual CLI with explicit subprocess fixtures.                                                                                                                                                                                    |
| S4     | Verified historical pnpm 9.15.9 response projection: [fixture provenance](../tests/fixtures/pnpm-audit/pnpm-9-counts.json) and its adjacent MIT license. It is a parser fixture, not a current vulnerability inventory.                                                                                                              |
| S5     | Executed hosted: [PR #1904 validation](https://github.com/jeremylongshore/tons-of-skills-marketplace/actions/runs/46740354673) and [merged main validation](https://github.com/jeremylongshore/tons-of-skills-marketplace/actions/runs/46741719460), with downloaded receipts checked against the reviewed implementation and graph. |

All requirements below are owned by repository maintainers, priority P1.

| Requirement | Rationale and verification                                                                                                                                                                                            |
| ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REQ-DEP-01  | Enumerate actual workspace manifests and root lock importers; require exact set equality. Map every MCP root package to that lock. Missing, extra, symlinked or unsupported inputs fail as incomplete. S2/S3.         |
| REQ-DEP-02  | Prove frozen-lock coherence offline with pinned pnpm 9.15.9 before requesting advisory data. Preserve production and optional dependency inclusion. S2/S3.                                                            |
| REQ-DEP-03  | Copy only graph declarations into a temporary workspace. Exclude executable scripts, pnpm hooks, registry configuration, inherited credentials, proxy variables and Node injection options. S2/S3.                    |
| REQ-DEP-04  | Keep high/critical findings and incomplete observations blocking. Do not interpret a tool error, timeout, malformed report or inconsistent result as a pass. S2/S3 and workflow integration.                          |
| REQ-DEP-05  | Retain original audit JSON, bounded tool diagnostics, implementation/input digests, exact commands, pnpm version, coverage and policy outcome. Recheck original input hashes and membership after the request. S2/S3. |

## Operation and trust boundary

Run from the reviewed checkout, selecting a new local evidence directory:

```bash
node scripts/audit-workspace-dependencies.mjs --output /path/to/new-audit-receipt
node --test scripts/audit-workspace-dependencies.test.mjs
```

The adapter reads bounded regular files and hashes the original manifests, lock
and workspace declaration. Unsupported workspace policies or patterns refuse
coverage instead of silently dropping members. Its scratch manifests preserve
dependency and root override declarations, with executable scripts removed. It
does not install dependency bodies or run lifecycle hooks: the coherence command
uses offline, lockfile-only, frozen and ignore-scripts modes, with pnpm hooks
disabled. A public registry is selected explicitly for the subsequent audit.

The child environment contains the execution path, fixed locale/CI settings,
disabled Corepack downloads and explicit empty npm user/global configurations.
PnPM's separate global rc is also redirected into an empty scratch configuration
directory through `XDG_CONFIG_HOME`; removing inherited variables alone would
still allow pnpm to find the real user's global rc.
Original `.npmrc`, hook files and inherited token/proxy/`NODE_OPTIONS` variables
are not supplied. No credential is required for this public advisory query.

Each command has a 120-second supervision bound and a 16 MiB output bound.
Files are capped at 32 MiB. Original file identity, size and nanosecond change
metadata are checked while reading; membership and hashes are checked again
after the audit. This is a checked working-tree observation, not an authenticated
atomic filesystem snapshot or protection against a compromised same-UID host.

| State / exit     | Meaning                                                                                                                |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `clean` / 0      | Complete observation with no high or critical finding. Lower-severity findings can remain and are reported explicitly. |
| `findings` / 1   | Complete observation with at least one high or critical finding.                                                       |
| `incomplete` / 2 | Coverage, coherence, tool, transport, schema or input-stability evidence is missing or invalid.                        |

PnPM 9 JSON mode returns a nonzero result for lower-severity findings too. Its
registry occurrence counts can differ from the number of unique advisory
records. The adapter validates the response and computes policy outcome
separately; it does not force those two denominators to match.

CI runs the boundary tests before the existing blocking audit step. The existing
`validate` job still feeds `ci-required`; there is no failure suppression. When
the audit step is attempted, its receipt directory is uploaded under the exact
workflow checkout SHA and run attempt, including on failure. Missing evidence
files fail the upload. Artifacts have 14-day retention, not indefinite retention.
Raw tool output is retained separately from the sanitized console summary;
review it before distributing a receipt outside its original audience.

## Verification and limitations

The focused adapter and adjacent standalone-audit suites pass 40 tests locally.
They cover missing/stale graphs, changed membership/bytes, symlinks, credential
and hook isolation, count interpretation, tool failures and actual CLI exit
codes. The workflow test verifies that findings and incomplete states remain
blocking and that attempted evidence is retained. The historical pnpm fixture's
upstream bytes and license were independently checked before reuse.
An actual pinned-pnpm offline control loads `optional=false` from a fixture
global rc; the adapter's child configuration excludes it at every tool phase.

One local real advisory query mapped **15 MCP root packages within 116 workspace
members**, with **0 critical, 0 high, 12 moderate and 2 low** occurrence counts.
The original input hashes remained unchanged. This is a dated local observation;
the retained implementation digest identifies the adapter that performed it.
It is not hosted acceptance, a performance comparison or a claim that all
dependencies are free of known vulnerabilities.

**A1 (assumed):** the public registry returns its current advisory database. This
audit identifies known findings; it is not a source audit, exploitability proof,
SBOM, malware detector or certification.

**Hosted acceptance (verified 2026-12-01):** PR #1904 passed all three required
gates and merged as `2f1ea8d50482ee33f2e1a5850d1a737f21b18bbe`. Its main validation,
Gitleaks, skill-conform and CodeQL workflows succeeded. The boundary tests,
blocking audit and receipt upload actually executed in both PR and main runs.
Main [artifact 15537779768](https://github.com/jeremylongshore/tons-of-skills-marketplace/actions/runs/46741719460/artifacts/15537779768)
binds that main SHA; downloaded raw JSON, input and implementation digests match.
It maps 15 MCP packages within 116 workspace members, with 0 high/critical,
12 moderate and 2 low occurrences. This verifies the root-workspace integration
at that revision; it does not certify other dependency graphs or future runs.

**U2 (scope limit):** this receipt describes the root pnpm workspace graph.
Package-local npm/Bun locks, nested native launchers and installed bundles outside
that graph need their own evidence. The existing changed-standalone blocking
audit remains separate and unchanged.

**U3 (open in the parent):** lower-severity findings, source-intake permissions,
and remaining security/governance work are not resolved by a successful audit.
Any change to threshold, waiver or authority remains a separate decision.

A normal revert restores the previous direct root `pnpm audit` command. Preserve
already retained receipts; the adapter removes only its own scratch directory
and never upgrades dependencies, changes the source lock, publishes a package
or writes to GitHub.
