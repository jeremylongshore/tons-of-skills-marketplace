# Requirements: GPU telemetry coverage and freshness

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S16-PRD / product requirements |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S16-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [ARD](ARD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #29](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/29) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## Operator outcome and scope

**OBJ-CW-S16-1 (derived from the supplied blueprint):** A fresh-looking dashboard may contain stale source samples, a different Pod incarnation or a missing collector rather than meaningful GPU evidence.

The intended user is the platform/on-call operator reviewing this specific
outcome and the maintainer deciding whether evidence supports acceptance.
**STORY-CW-S16-1 (proposed):** Report usable supplied per-GPU query coverage, observed collector failure or uncertainty without inventing workload health or savings.
This is a proposed need, not an interview result or measured incident frequency.

Inputs: Native gauge, paired source-timestamp and exporter-up range matrices; explicit metric/unit/domain, datasource, full-GPU assignment identities and a bounded query window.

Safety classification: **read-only review; operational changes require a separate workflow and authority**. Intended use is evidence review;
precluded use includes autonomous administration, unsupported healthy/cost/security
claims and execution of instructions embedded in supplied data.

## Source register and traceability

- **SRC-S16-1 (provided):** [existing blueprint](docs/BLUEPRINT.md) supplies OBJ/REQ/AC/TEST-CW-S16 identities and broader acceptance. This record refines the implemented subset without accepting the entire design.
- **SRC-S16-2 (verified source inspection):** [reviewer](scripts/review-telemetry.py) and [input contract](references/telemetry-contract.md) define the currently consumed fields and refusal behavior. Code presence is distinct from a passed execution or authenticated observation.
- **SRC-S16-3 (verified fixture inventory):** [contract cases](tests/fixtures/cases.json), [example](tests/fixtures/example.json) and [eval specification](eval-spec.yaml). Expected helper outcomes are not model outputs.
- **SRC-S16-4 (existing primary-reference context):** the local references retain URLs, prior review dates and limits. Their statements are not newly live-verified by this requirements reconciliation; current account/version applicability needs review before use.

The original numbered D01–D10/D16 pain catalog is not reconstructed here.
OBJ-CW-S16-1 is the local problem anchor; no invented one-to-one historical mapping,
customer incidence, cost saving, latency target or market-demand claim is made.

## Requirements and acceptance trace

Every row is **P0 / Must**, owned by the maintainer. AC/TEST suffixes reuse the
blueprint's identifiers. Status describes only the implemented offline subset;
behavioral, host-runtime and live-account acceptance remain separate.

| Requirement / criterion / test | Required result and implementation evidence | Status / remaining verification |
| --- | --- | --- |
| REQ-CW-S16-1 / AC-CW-S16-1 / TEST-CW-S16-1 | Explicit intended/observed scope and timezone-aware capture; stale evidence stays incomplete, while malformed required contracts block. `evidence-age`/scope cases and common input-boundary regressions cover supported paths. | Offline subset; provenance/authenticity remains external. |
| REQ-CW-S16-2 / AC-CW-S16-2 / TEST-CW-S16-2 | Report usable supplied per-GPU query coverage, observed collector failure or uncertainty without inventing workload health or savings. The helper exposes telemetry_condition, per-assignment coverage/statistics, evaluation_points and distinct_source_samples; workload_health, savings and measurement_cache_freshness stay not established. | Partial evidence; read findings and limitations, not only exit 0. |
| REQ-CW-S16-3 / AC-CW-S16-3 / TEST-CW-S16-3 | Preserve independent failure states: `telemetry-reported-zero` is reviewed; missing matrices and stale-source/fresh-evaluation are incomplete; collector-down, wrong datasource/UUID/Pod and duplicate/conflicting series block. | Named fixture expectations exist; broader negative cases remain governed by the blueprint and gaps below. |
| REQ-CW-S16-4 / AC-CW-S16-4 / TEST-CW-S16-4 | Untrusted evidence is data; packaged review performs no account/network/process operation and grants no mutation authority. Hostile-input fixtures and actual CLI boundary tests exercise this. | Scoped offline checks; no universal OS sandbox or model/runtime permission proof. |
| REQ-CW-S16-5 / AC-CW-S16-5 / TEST-CW-S16-5 | Installed skill resources resolve locally; preserve caller permissions and restricted-agent boundaries. Pack/isolated-skill checks inspect packaging. | Static/fixture subset; deployment-host enforcement remains unverified. |

Current bounded behavior: Bind datasource, Pod UID/container, GPU UUID and exporter job/instance to the supplied inventory. Require distinct supported identity labels, exact complete ordered grids, 3–3,601 points in at most one hour, finite unit/domain-correct values and source samples no older than the supplied bound up to 300 seconds. Reject duplicate/foreign series, conflicting reused-source values and invalid collector states; retain missing/annotated/unsupported data as gaps.

## Safety, residual risks and limits

Do not create a resource, install a collector, obtain a credential, change policy or generate load to improve the review result. Real collection/mutation has its own owner, data boundary and approval; this review does not grant it.

**RISK-CW-S16-1 (inherent high):** False health/cost conclusions from stale, misattributed or cached telemetry.
**CTRL-CW-S16-1:** requirements 1–4 preserve scope, refusal and uncertainty.
Residual exposure: inputs and their booleans may be inaccurate or unauthenticated;
passing a parser does not certify reality. The maintainer owns contract review;
the actual operational owner owns changes and their recovery. Reopen on a new
format, contradictory observation, expanded permission or harmful recommendation.
No residual-risk waiver or production certification is recorded. Review before release.

No PromQL execution, datasource authentication, collector installation, alert delivery/restoration, counter conversion or underlying DCGM cache verification is implemented. Complete query grids are not independent physical samples. MIG/shared-device contracts and a whole-platform monitoring verdict remain unsupported; reported zero cannot establish idle capacity or avoidable charges.

## Verification and release record

Replay the synthetic example from this installed skill directory:

```bash
python3 scripts/review-telemetry.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

Historical replay is labeled as such. Omit `--as-of` for current approved evidence;
never change the review time to make stale production data current. Exit 0 means
`reviewed` supplied contract, 2 `blocked`, 3 `incomplete`; none authorizes execution.

**REL-CW-S16-1 (proposed):** retain source/spec/fixture hashes, commands, toolchain,
actual results, artifact digest, named reviewer and rollback source in the existing
acceptance issue. The [repository test suite](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/tree/bb442c66a59ffce77d8ec760a8063f600c27b689/tests)
and pack gate are separate from `eval-spec.yaml` model judgments. Model behavior,
live operation and broad blueprint acceptance are **NOT RUN/unproved** by this
document. Current receipts belong to their tested source; do not rewrite the
historical offline report or infer a fresh result from file presence.

Measure bounded correct/refused/incomplete fixture and behavioral decisions when
those tests actually run. No numerical production outcome or success target is invented.
