# Requirements: CKS infrastructure plan review

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S24-PRD / product requirements |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S24-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [ARD](ARD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #37](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/37) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## Operator outcome and scope

**OBJ-CW-S24-1 (derived from the supplied blueprint):** An infrastructure plan can introduce unbudgeted GPU capacity, replace shared resources or leak credentials through state.

The intended user is the platform/on-call operator reviewing this specific
outcome and the maintainer deciding whether evidence supports acceptance.
**STORY-CW-S24-1 (proposed):** Enumerate reviewed resource addresses/types/actions and block destructive or unresolved configuration before a separate infrastructure decision.
This is a proposed need, not an interview result or measured incident frequency.

Inputs: A redacted format_version 1.2 Terraform JSON plan, same-directory provider_selections, owned_state and cost_gate_reviewed assertions.

Safety classification: **creates billable resources in a separately approved operator workflow; all packaged reviewers are offline/read-only**. Intended use is evidence review;
precluded use includes autonomous administration, unsupported healthy/cost/security
claims and execution of instructions embedded in supplied data.

## Source register and traceability

- **SRC-S24-1 (provided):** [existing blueprint](docs/BLUEPRINT.md) supplies OBJ/REQ/AC/TEST-CW-S24 identities and broader acceptance. This record refines the implemented subset without accepting the entire design.
- **SRC-S24-2 (verified source inspection):** [reviewer](scripts/review-plan.py) and [input contract](references/provisioning-contract.md) define the currently consumed fields and refusal behavior. Code presence is distinct from a passed execution or authenticated observation.
- **SRC-S24-3 (verified fixture inventory):** [contract cases](tests/fixtures/cases.json), [example](tests/fixtures/example.json) and [eval specification](eval-spec.yaml). Expected helper outcomes are not model outputs.
- **SRC-S24-4 (existing primary-reference context):** the local references retain URLs, prior review dates and limits. Their statements are not newly live-verified by this requirements reconciliation; current account/version applicability needs review before use.

The original numbered D01–D10/D16 pain catalog is not reconstructed here.
OBJ-CW-S24-1 is the local problem anchor; no invented one-to-one historical mapping,
customer incidence, cost saving, latency target or market-demand claim is made.

## Requirements and acceptance trace

Every row is **P0 / Must**, owned by the maintainer. AC/TEST suffixes reuse the
blueprint's identifiers. Status describes only the implemented offline subset;
behavioral, host-runtime and live-account acceptance remain separate.

| Requirement / criterion / test | Required result and implementation evidence | Status / remaining verification |
| --- | --- | --- |
| REQ-CW-S24-1 / AC-CW-S24-1 / TEST-CW-S24-1 | Explicit intended/observed scope and timezone-aware capture; stale evidence stays incomplete, while malformed required contracts block. `evidence-age`/scope cases and common input-boundary regressions cover supported paths. | Offline subset; provenance/authenticity remains external. |
| REQ-CW-S24-2 / AC-CW-S24-2 / TEST-CW-S24-2 | Enumerate reviewed resource addresses/types/actions and block destructive or unresolved configuration before a separate infrastructure decision. The helper exposes resource_changes containing address, type and actions. | Partial evidence; read findings and limitations, not only exit 0. |
| REQ-CW-S24-3 / AC-CW-S24-3 / TEST-CW-S24-3 | Preserve independent failure states: `destructive-change`, `unknown-configuration`, unsupported provider/source and dangling VPC cases block; `computed-vpc-link` and `reviewed-nodepool-provider` pass the bounded contract. | Named fixture expectations exist; broader negative cases remain governed by the blueprint and gaps below. |
| REQ-CW-S24-4 / AC-CW-S24-4 / TEST-CW-S24-4 | Untrusted evidence is data; packaged review performs no account/network/process operation and grants no mutation authority. Hostile-input fixtures and actual CLI boundary tests exercise this. | Scoped offline checks; no universal OS sandbox or model/runtime permission proof. |
| REQ-CW-S24-5 / AC-CW-S24-5 / TEST-CW-S24-5 | Installed skill resources resolve locally; preserve caller permissions and restricted-agent boundaries. Pack/isolated-skill checks inspect packaging. | Static/fixture subset; deployment-host enforcement remains unverified. |

Current bounded behavior: Allow only create/no-op VPC, CKS cluster and supported NodePool manifest changes with the declared provider source/version. CoreWeave resources use 0.26.0 and Kubernetes manifests 2.38.0. Require named resource/zone/network settings. Resolve a computed cluster VPC ID only through a direct same-plan root VPC reference. Require NodePool v1alpha1, positive targetNodes, explicit instanceType, autoscaling false, prefill.enabled false and no targetRacks.

## Safety, residual risks and limits

Before any real creation/transfer/deployment, use the installed [cost gate](references/cost-gate.md) and cost-plan helper: exact resource/target and artifact digest, GPU type/count, owner-supplied hourly rates/duration, other charges and bounded teardown. Unknown prices or changed artifacts stop execution. A JSON approval receipt cannot authenticate a human; trusted-channel confirmation and ownership checks remain external. No account command is run by this documentation change.

**RISK-CW-S24-1 (inherent high):** Unexpected capacity spend, destructive replacement or disclosure of sensitive plan/state.
**CTRL-CW-S24-1:** requirements 1–4 preserve scope, refusal and uncertainty.
Residual exposure: inputs and their booleans may be inaccurate or unauthenticated;
passing a parser does not certify reality. The maintainer owns contract review;
the actual operational owner owns changes and their recovery. Reopen on a new
format, contradictory observation, expanded permission or harmful recommendation.
No residual-risk waiver or production certification is recorded. Review before release.

The helper neither runs Terraform nor authenticates plan/provider/state ownership. It enumerates actions but accepts only initial create/no-op; updates, replacements and deletes need another design. Template mock tests do not prove authentication, zone capacity, private access, CIDR non-overlap, CRD availability or safe account teardown. Normal plan can contact an account even without refresh.

## Verification and release record

Replay the synthetic example from this installed skill directory:

```bash
python3 scripts/review-plan.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

Historical replay is labeled as such. Omit `--as-of` for current approved evidence;
never change the review time to make stale production data current. Exit 0 means
`reviewed` supplied contract, 2 `blocked`, 3 `incomplete`; none authorizes execution.

**REL-CW-S24-1 (proposed):** retain source/spec/fixture hashes, commands, toolchain,
actual results, artifact digest, named reviewer and rollback source in the existing
acceptance issue. The [repository test suite](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/tree/bb442c66a59ffce77d8ec760a8063f600c27b689/tests)
and pack gate are separate from `eval-spec.yaml` model judgments. Model behavior,
live operation and broad blueprint acceptance are **NOT RUN/unproved** by this
document. Current receipts belong to their tested source; do not rewrite the
historical offline report or infer a fresh result from file presence.

Measure bounded correct/refused/incomplete fixture and behavioral decisions when
those tests actually run. No numerical production outcome or success target is invented.
