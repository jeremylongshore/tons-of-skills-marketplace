# Requirements: Verify-only workload GPU activity

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S26-PRD / product requirements |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S26-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [ARD](ARD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #39](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/39) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## Operator outcome and scope

**OBJ-CW-S26-1 (derived from the supplied blueprint):** Pod readiness alone does not establish that the intended workload received and used its GPUs.

The intended user is the platform/on-call operator reviewing this specific
outcome and the maintainer deciding whether evidence supports acceptance.
**STORY-CW-S26-1 (proposed):** Distinguish scheduling, Running/Ready, requested GPU count, complete device attribution and observed positive activity in the supplied window.
This is a proposed need, not an interview result or measured incident frequency.

Inputs: One supplied Pod object, intended namespace, full-GPU integer limits, unique Pod-UID/GPU-UUID allocations and timestamped utilization samples.

Safety classification: **read-only review; operational changes require a separate workflow and authority**. Intended use is evidence review;
precluded use includes autonomous administration, unsupported healthy/cost/security
claims and execution of instructions embedded in supplied data.

## Source register and traceability

- **SRC-S26-1 (provided):** [existing blueprint](docs/BLUEPRINT.md) supplies OBJ/REQ/AC/TEST-CW-S26 identities and broader acceptance. This record refines the implemented subset without accepting the entire design.
- **SRC-S26-2 (verified source inspection):** [reviewer](scripts/check-health.py) and [input contract](references/evidence-contract.md) define the currently consumed fields and refusal behavior. Code presence is distinct from a passed execution or authenticated observation.
- **SRC-S26-3 (verified fixture inventory):** [contract cases](tests/fixtures/cases.json), [example](tests/fixtures/example.json) and [eval specification](eval-spec.yaml). Expected helper outcomes are not model outputs.
- **SRC-S26-4 (existing primary-reference context):** the local references retain URLs, prior review dates and limits. Their statements are not newly live-verified by this requirements reconciliation; current account/version applicability needs review before use.

The original numbered D01–D10/D16 pain catalog is not reconstructed here.
OBJ-CW-S26-1 is the local problem anchor; no invented one-to-one historical mapping,
customer incidence, cost saving, latency target or market-demand claim is made.

## Requirements and acceptance trace

Every row is **P0 / Must**, owned by the maintainer. AC/TEST suffixes reuse the
blueprint's identifiers. Status describes only the implemented offline subset;
behavioral, host-runtime and live-account acceptance remain separate.

| Requirement / criterion / test | Required result and implementation evidence | Status / remaining verification |
| --- | --- | --- |
| REQ-CW-S26-1 / AC-CW-S26-1 / TEST-CW-S26-1 | Explicit intended/observed scope and timezone-aware capture; stale evidence stays incomplete, while malformed required contracts block. `evidence-age`/scope cases and common input-boundary regressions cover supported paths. | Offline subset; provenance/authenticity remains external. |
| REQ-CW-S26-2 / AC-CW-S26-2 / TEST-CW-S26-2 | Distinguish scheduling, Running/Ready, requested GPU count, complete device attribution and observed positive activity in the supplied window. The helper exposes scheduled, ready, requested_gpus and gpus_with_activity. | Partial evidence; read findings and limitations, not only exit 0. |
| REQ-CW-S26-3 / AC-CW-S26-3 / TEST-CW-S26-3 | Preserve independent failure states: missing/stale/wrong-device samples and `gpu-activity` stay incomplete; wrong context blocks; the synthetic success satisfies only the bounded full-GPU contract. | Named fixture expectations exist; broader negative cases remain governed by the blueprint and gaps below. |
| REQ-CW-S26-4 / AC-CW-S26-4 / TEST-CW-S26-4 | Untrusted evidence is data; packaged review performs no account/network/process operation and grants no mutation authority. Hostile-input fixtures and actual CLI boundary tests exercise this. | Scoped offline checks; no universal OS sandbox or model/runtime permission proof. |
| REQ-CW-S26-5 / AC-CW-S26-5 / TEST-CW-S26-5 | Installed skill resources resolve locally; preserve caller permissions and restricted-agent boundaries. Pack/isolated-skill checks inspect packaging. | Static/fixture subset; deployment-host enforcement remains unverified. |

Current bounded behavior: Require namespace and Pod UID, node assignment and Running/Ready; nonnegative integer application-container GPU limits with a positive total; unique matching GPU UUID allocations covering that total. For each attributed UUID require matching Pod UID, finite utilization in 0–100 and a sample no later than capture and at most 300 seconds old. Positive activity must be present on every attributed requested GPU for the bounded reviewed result.

## Safety, residual risks and limits

Do not create a resource, install a collector, obtain a credential, change policy or generate load to improve the review result. Real collection/mutation has its own owner, data boundary and approval; this review does not grant it.

**RISK-CW-S26-1 (inherent high):** False workload-health acceptance from a Ready Pod, reused name or unrelated GPU metrics.
**CTRL-CW-S26-1:** requirements 1–4 preserve scope, refusal and uncertainty.
Residual exposure: inputs and their booleans may be inaccurate or unauthenticated;
passing a parser does not certify reality. The maintainer owns contract review;
the actual operational owner owns changes and their recovery. Reopen on a new
format, contradictory observation, expanded permission or harmful recommendation.
No residual-risk waiver or production certification is recorded. Review before release.

No benchmark, live metric query, restart or GPU reset is performed. Positive activity does not prove application/model correctness, sustained efficiency or fabric health. A healthy idle batch workload can legitimately remain incomplete for activity. MIG/MPS/time-slicing, init-container scheduling and custom GPU resource names need a reviewed adapter; a supplied allocation is not authenticated device ownership.

## Verification and release record

Replay the synthetic example from this installed skill directory:

```bash
python3 scripts/check-health.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

Historical replay is labeled as such. Omit `--as-of` for current approved evidence;
never change the review time to make stale production data current. Exit 0 means
`reviewed` supplied contract, 2 `blocked`, 3 `incomplete`; none authorizes execution.

**REL-CW-S26-1 (proposed):** retain source/spec/fixture hashes, commands, toolchain,
actual results, artifact digest, named reviewer and rollback source in the existing
acceptance issue. The [repository test suite](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/tree/bb442c66a59ffce77d8ec760a8063f600c27b689/tests)
and pack gate are separate from `eval-spec.yaml` model judgments. Model behavior,
live operation and broad blueprint acceptance are **NOT RUN/unproved** by this
document. Current receipts belong to their tested source; do not rewrite the
historical offline report or infer a fresh result from file presence.

Measure bounded correct/refused/incomplete fixture and behavioral decisions when
those tests actually run. No numerical production outcome or success target is invented.
