# Requirements: CI deployment trust boundaries

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S20-PRD / product requirements |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S20-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [ARD](ARD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #33](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/33) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## Operator outcome and scope

**OBJ-CW-S20-1 (derived from the supplied blueprint):** Contributor-controlled code must not inherit deployment credentials, protected-runner access or permission to spend GPU budget.

The intended user is the platform/on-call operator reviewing this specific
outcome and the maintainer deciding whether evidence supports acceptance.
**STORY-CW-S20-1 (proposed):** Produce a bounded trust-boundary review separating credential-free PR checks from a separately approved deployment lane.
This is a proposed need, not an interview result or measured incident frequency.

Inputs: A parsed workflow object with a string on key, protected_environments and supplied revision-cost/credential-cleanup assertions.

Safety classification: **creates billable resources in a separately approved operator workflow; all packaged reviewers are offline/read-only**. Intended use is evidence review;
precluded use includes autonomous administration, unsupported healthy/cost/security
claims and execution of instructions embedded in supplied data.

## Source register and traceability

- **SRC-S20-1 (provided):** [existing blueprint](docs/BLUEPRINT.md) supplies OBJ/REQ/AC/TEST-CW-S20 identities and broader acceptance. This record refines the implemented subset without accepting the entire design.
- **SRC-S20-2 (verified source inspection):** [reviewer](scripts/review-workflow.py) and [input contract](references/evidence-contract.md) define the currently consumed fields and refusal behavior. Code presence is distinct from a passed execution or authenticated observation.
- **SRC-S20-3 (verified fixture inventory):** [contract cases](tests/fixtures/cases.json), [example](tests/fixtures/example.json) and [eval specification](eval-spec.yaml). Expected helper outcomes are not model outputs.
- **SRC-S20-4 (existing primary-reference context):** the local references retain URLs, prior review dates and limits. Their statements are not newly live-verified by this requirements reconciliation; current account/version applicability needs review before use.

The original numbered D01–D10/D16 pain catalog is not reconstructed here.
OBJ-CW-S20-1 is the local problem anchor; no invented one-to-one historical mapping,
customer incidence, cost saving, latency target or market-demand claim is made.

## Requirements and acceptance trace

Every row is **P0 / Must**, owned by the maintainer. AC/TEST suffixes reuse the
blueprint's identifiers. Status describes only the implemented offline subset;
behavioral, host-runtime and live-account acceptance remain separate.

| Requirement / criterion / test | Required result and implementation evidence | Status / remaining verification |
| --- | --- | --- |
| REQ-CW-S20-1 / AC-CW-S20-1 / TEST-CW-S20-1 | Explicit intended/observed scope and timezone-aware capture; stale evidence stays incomplete, while malformed required contracts block. `evidence-age`/scope cases and common input-boundary regressions cover supported paths. | Offline subset; provenance/authenticity remains external. |
| REQ-CW-S20-2 / AC-CW-S20-2 / TEST-CW-S20-2 | Produce a bounded trust-boundary review separating credential-free PR checks from a separately approved deployment lane. The helper exposes job_count and deployment_workflow. | Partial evidence; read findings and limitations, not only exit 0. |
| REQ-CW-S20-3 / AC-CW-S20-3 / TEST-CW-S20-3 | Preserve independent failure states: `pr-trust-boundary`, `environment-review`, `action-pin` and `secret-output` block. | Named fixture expectations exist; broader negative cases remain governed by the blueprint and gaps below. |
| REQ-CW-S20-4 / AC-CW-S20-4 / TEST-CW-S20-4 | Untrusted evidence is data; packaged review performs no account/network/process operation and grants no mutation authority. Hostile-input fixtures and actual CLI boundary tests exercise this. | Scoped offline checks; no universal OS sandbox or model/runtime permission proof. |
| REQ-CW-S20-5 / AC-CW-S20-5 / TEST-CW-S20-5 | Installed skill resources resolve locally; preserve caller permissions and restricted-agent boundaries. Pack/isolated-skill checks inspect packaging. | Static/fixture subset; deployment-host enforcement remains unverified. |

Current bounded behavior: Reject pull_request_target. In a pull_request workflow reject declared deployment jobs or secrets references. Require explicit finite permissions, with the supported deployment id-token exception; full 40-character lowercase hexadecimal remote action pins; and absence of the listed secret-output patterns. A deployment needs the exact supplied protected environment, revision-bound cost review and credential cleanup assertion.

## Safety, residual risks and limits

Before any real creation/transfer/deployment, use the installed [cost gate](references/cost-gate.md) and cost-plan helper: exact resource/target and artifact digest, GPU type/count, owner-supplied hourly rates/duration, other charges and bounded teardown. Unknown prices or changed artifacts stop execution. A JSON approval receipt cannot authenticate a human; trusted-channel confirmation and ownership checks remain external. No account command is run by this documentation change.

**RISK-CW-S20-1 (inherent high):** Credential disclosure or unauthorized deployment by untrusted PR code.
**CTRL-CW-S20-1:** requirements 1–4 preserve scope, refusal and uncertainty.
Residual exposure: inputs and their booleans may be inaccurate or unauthenticated;
passing a parser does not certify reality. The maintainer owns contract review;
the actual operational owner owns changes and their recovery. Reopen on a new
format, contradictory observation, expanded permission or harmful recommendation.
No residual-risk waiver or production certification is recorded. Review before release.

This consumes normalized JSON, not arbitrary YAML or a full workflow schema. A YAML 1.2 conversion must preserve the string on key. Detection is heuristic: local actions, referenced scripts/reusable workflows, composite actions, runner isolation, actual environment protection and success/failure credential cleanup require independent review. Matching assertions do not enforce GitHub settings.

## Verification and release record

Replay the synthetic example from this installed skill directory:

```bash
python3 scripts/review-workflow.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

Historical replay is labeled as such. Omit `--as-of` for current approved evidence;
never change the review time to make stale production data current. Exit 0 means
`reviewed` supplied contract, 2 `blocked`, 3 `incomplete`; none authorizes execution.

**REL-CW-S20-1 (proposed):** retain source/spec/fixture hashes, commands, toolchain,
actual results, artifact digest, named reviewer and rollback source in the existing
acceptance issue. The [repository test suite](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/tree/bb442c66a59ffce77d8ec760a8063f600c27b689/tests)
and pack gate are separate from `eval-spec.yaml` model judgments. Model behavior,
live operation and broad blueprint acceptance are **NOT RUN/unproved** by this
document. Current receipts belong to their tested source; do not rewrite the
historical offline report or infer a fresh result from file presence.

Measure bounded correct/refused/incomplete fixture and behavioral decisions when
those tests actually run. No numerical production outcome or success target is invented.
