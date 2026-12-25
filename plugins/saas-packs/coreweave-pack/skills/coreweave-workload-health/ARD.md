# Architecture: Verify-only workload GPU activity

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S26-ARD / architecture and decisions |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S26-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [PRD](PRD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #39](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/39) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## ADR-CW-S26-1: keep review separate from collection and authority

**Decision: implemented offline boundary; broader design acceptance pending.**
Stakeholders are the evidence-supplying operator, workload/security owner and
maintainer. The operational viewpoint asks what these bytes support; the trust
viewpoint asks who may act. Neither viewpoint makes supplied assertions authentic.
The logical model is explicit file → bounded JSON reader → scope/time checks →
domain analysis → qualified JSON report → external owner decision. The process
does not silently collect missing observations or execute data as instructions.

Require namespace and Pod UID, node assignment and Running/Ready; nonnegative integer application-container GPU limits with a positive total; unique matching GPU UUID allocations covering that total. For each attributed UUID require matching Pod UID, finite utilization in 0–100 and a sample no later than capture and at most 300 seconds old. Positive activity must be present on every attributed requested GPU for the bounded reviewed result.

Rejected alternative: Starting a GPU smoke benchmark or restarting the workload to obtain a positive verify-only result. The consequence is a legitimate
incomplete result and a narrower supported interface rather than automatic repair.

## Components and workflow

| Component | Responsibility and correspondence |
| --- | --- |
| [SKILL.md](SKILL.md) | Trigger, operator workflow, permission declarations and human boundaries. |
| [reviewer](scripts/check-health.py) | Domain checks and the observations described by REQ-CW-S26-2/-3. |
| [review_common.py](scripts/review_common.py) | Bounded input, JSON/time/report utilities; used by the domain reviewer without an account fallback. |
| [input contract](references/evidence-contract.md) | Consumed data shape, supported assumptions and failure/unknown boundaries. |
| [PRD](PRD.md), [blueprint](docs/BLUEPRINT.md), [eval spec](eval-spec.yaml) | Existing requirement identities, broader acceptance and separately executable model criteria. |

1. Validate the explicit Pod incarnation, declared application-container GPU demand and supplied scheduling/readiness state.
2. Join allocations and samples by Pod UID and GPU UUID, requiring coverage of every requested full GPU; preserve missing/idle activity rather than manufacture load.
3. Return bounded observations and request authorized fresh evidence if incomplete; never modify the workload to make the result pass.

## ADR-CW-S26-2: explicit input and failure boundaries

One explicit regular JSON evidence file is bounded to 4,000,000 bytes. The shared
reader refuses nonregular files/final symlinks, over-limit reads and detected
replacement/change during reading; it is not an authenticated filesystem snapshot.
Duplicate keys and deep/structurally malformed consumed data are refused
without raw input echo. Numeric checks are specific to the documented analyzer;
this is not a complete platform schema or universal numeric validator. Fields containing paths, commands or URLs are data, not instructions
to open files, run processes or fetch accounts. A cost-plan file, where present,
has a separate 2,000,000-byte bound. These are local processing policies, not
vendor quotas or proof against every denial-of-service technique.

The evidence envelope is `coreweave-evidence/v1`. Intended/observed scope must
match; capture must be timezone-aware and within the preceding 300 seconds,
without a future timestamp. Explicit `--as-of` is for honest historical replay.
Nested evidence has only the additional age/identity checks in its specific
contract; envelope freshness cannot authenticate or refresh nested observations.

| Condition | Interpretation / response |
| --- | --- |
| Invalid JSON/file boundary or supported-field shape | Block; fixed error, no success claim or raw-input echo. |
| Wrong explicit target or positive bounded risk | Block; do not choose another resource or widen permissions. |
| Missing/stale/partial or unsupported recognized evidence | Incomplete where specified; request approved evidence instead of inventing zero/healthy. |
| Complete supported assertions | Reviewed only within this contract; output includes findings/observations and input digest for parsed evidence. |
| Host or model contradicts a safety boundary | Reject the unsupported action, preserve the discrepancy and reopen acceptance. |

Exit codes are reviewed 0, blocked 2 and incomplete 3. Multiple findings can
coexist; a blocker takes precedence over incomplete. A digest binds the bytes
read, not their author, account, collection provenance or truth.

## ADR-CW-S26-3: permissions and composition stay separate

Current skill declaration: `Read, Write, Edit, Bash(python3:*), Grep`. This is an observed static declaration,
not proof of runtime enforcement. Execute only packaged helpers with reviewed
arguments; a Python or kubectl prefix is broader than this helper's authority.
Local report creation/editing, where allowed by the skill, cannot authorize a
platform change. No tool grant is added by these requirements/design records.

Observability may qualify the origin/window of telemetry, while inference has separate model acceptance. Neither a sibling result nor this helper establishes a global healthy verdict.

Do not create a resource, install a collector, obtain a credential, change policy or generate load to improve the review result. Real collection/mutation has its own owner, data boundary and approval; this review does not grant it.

## Coverage, gaps and recovery

| Local fixture inventory | Evidence class |
| --- | --- |
| [cases.json](tests/fixtures/cases.json) | 9 deterministic case expectations; these are fixtures, not completed model evaluations. |

Fixture IDs/status expectations in the PRD trace to TEST-CW-S26-1–4. Repository
CLI/input-boundary and isolated-skill checks plus the pack validator support
TEST-CW-S26-4/-5; they do not validate every shell command or sandbox the host.
Run the mandatory checks in the repository's CONTRIBUTING guide and retain
source-bound results under `.cache/`. The model-judged eval specification needs
an approved backend/data/spend path and actual recorded outputs; package integrity
or fixture replay cannot pass those judgments.

No benchmark, live metric query, restart or GPU reset is performed. Positive activity does not prove application/model correctness, sustained efficiency or fabric health. A healthy idle batch workload can legitimately remain incomplete for activity. MIG/MPS/time-slicing, init-container scheduling and custom GPU resource names need a reviewed adapter; a supplied allocation is not authenticated device ownership.

**RISK-CW-S26-ARD-1:** a caller may mistake reviewed assertions for a broad safety
verdict. Controls are explicit findings, the PRD requirements and the limits above;
residual live/model/provenance exposure remains open, owned by the maintainer for
review before release. There is no accepted waiver. Roll back source through a
normal reviewed revert/fix, retaining the prior tested source/artifact and receipts.
The helper mutates no account state; actual infrastructure/data recovery is a
separate owner-authorized procedure. These docs do not create a release or migration.

## Installed reference map

- [evidence contract](references/evidence-contract.md)
- [health evidence](references/health-evidence.md)

Reference dates/version claims remain those in the named source register; this
architecture reconciliation is not fresh verification of every external endpoint.
Historical manual requirements remain open where the helper has no corresponding
parser, runtime or live acceptance evidence.
