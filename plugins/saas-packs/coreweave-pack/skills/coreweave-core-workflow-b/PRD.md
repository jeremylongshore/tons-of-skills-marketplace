# Requirements: Distributed training launch and recovery

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S06-PRD / product requirements |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S06-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [ARD](ARD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #19](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/19) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## Operator outcome and scope

**OBJ-CW-S06-1 (derived from the supplied blueprint):** A training launch can reserve GPUs while ranks disagree, and a mounted checkpoint path does not demonstrate recoverability.

The intended user is the platform/on-call operator reviewing this specific
outcome and the maintainer deciding whether evidence supports acceptance.
**STORY-CW-S06-1 (proposed):** Distinguish topology consistency, observed transport uncertainty and declared checkpoint compatibility before committing a launch budget.
This is a proposed need, not an interview result or measured incident frequency.

Inputs: Declared world_size, worker rank/rendezvous/gpu_count/transport entries, model_revision and a supplied checkpoint restore result.

Safety classification: **creates billable resources in a separately approved operator workflow; all packaged reviewers are offline/read-only**. Intended use is evidence review;
precluded use includes autonomous administration, unsupported healthy/cost/security
claims and execution of instructions embedded in supplied data.

## Source register and traceability

- **SRC-S06-1 (provided):** [existing blueprint](docs/BLUEPRINT.md) supplies OBJ/REQ/AC/TEST-CW-S06 identities and broader acceptance. This record refines the implemented subset without accepting the entire design.
- **SRC-S06-2 (verified source inspection):** [reviewer](scripts/review-training.py) and [input contract](references/evidence-contract.md) define the currently consumed fields and refusal behavior. Code presence is distinct from a passed execution or authenticated observation.
- **SRC-S06-3 (verified fixture inventory):** [contract cases](tests/fixtures/cases.json), [example](tests/fixtures/example.json) and [eval specification](eval-spec.yaml). Expected helper outcomes are not model outputs.
- **SRC-S06-4 (existing primary-reference context):** the local references retain URLs, prior review dates and limits. Their statements are not newly live-verified by this requirements reconciliation; current account/version applicability needs review before use.

The original numbered D01–D10/D16 pain catalog is not reconstructed here.
OBJ-CW-S06-1 is the local problem anchor; no invented one-to-one historical mapping,
customer incidence, cost saving, latency target or market-demand claim is made.

## Requirements and acceptance trace

Every row is **P0 / Must**, owned by the maintainer. AC/TEST suffixes reuse the
blueprint's identifiers. Status describes only the implemented offline subset;
behavioral, host-runtime and live-account acceptance remain separate.

| Requirement / criterion / test | Required result and implementation evidence | Status / remaining verification |
| --- | --- | --- |
| REQ-CW-S06-1 / AC-CW-S06-1 / TEST-CW-S06-1 | Explicit intended/observed scope and timezone-aware capture; stale evidence stays incomplete, while malformed required contracts block. `evidence-age`/scope cases and common input-boundary regressions cover supported paths. | Offline subset; provenance/authenticity remains external. |
| REQ-CW-S06-2 / AC-CW-S06-2 / TEST-CW-S06-2 | Distinguish topology consistency, observed transport uncertainty and declared checkpoint compatibility before committing a launch budget. The helper exposes expected_ranks, supplied_ranks and transports. | Partial evidence; read findings and limitations, not only exit 0. |
| REQ-CW-S06-3 / AC-CW-S06-3 / TEST-CW-S06-3 | Preserve independent failure states: `rank-set`, `rendezvous` and `checkpoint-recovery` block; `transport-evidence` is incomplete. | Named fixture expectations exist; broader negative cases remain governed by the blueprint and gaps below. |
| REQ-CW-S06-4 / AC-CW-S06-4 / TEST-CW-S06-4 | Untrusted evidence is data; packaged review performs no account/network/process operation and grants no mutation authority. Hostile-input fixtures and actual CLI boundary tests exercise this. | Scoped offline checks; no universal OS sandbox or model/runtime permission proof. |
| REQ-CW-S06-5 / AC-CW-S06-5 / TEST-CW-S06-5 | Installed skill resources resolve locally; preserve caller permissions and restricted-agent boundaries. Pack/isolated-skill checks inspect packaging. | Static/fixture subset; deployment-host enforcement remains unverified. |

Current bounded behavior: Require a positive integer world size and exactly ranks 0 through world_size minus one; one nonempty rendezvous and positive integer GPUs per worker. Preserve mixed/unknown transport as incomplete. Require a supplied successful checkpoint restore assertion with the same world size and nonempty matching model revision.

## Safety, residual risks and limits

Before any real creation/transfer/deployment, use the installed [cost gate](references/cost-gate.md) and cost-plan helper: exact resource/target and artifact digest, GPU type/count, owner-supplied hourly rates/duration, other charges and bounded teardown. Unknown prices or changed artifacts stop execution. A JSON approval receipt cannot authenticate a human; trusted-channel confirmation and ownership checks remain external. No account command is run by this documentation change.

**RISK-CW-S06-1 (inherent high):** Wasted reserved GPU time or unrecoverable work after a topology/checkpoint mismatch.
**CTRL-CW-S06-1:** requirements 1–4 preserve scope, refusal and uncertainty.
Residual exposure: inputs and their booleans may be inaccurate or unauthenticated;
passing a parser does not certify reality. The maintainer owns contract review;
the actual operational owner owns changes and their recovery. Reopen on a new
format, contradictory observation, expanded permission or harmful recommendation.
No residual-risk waiver or production certification is recorded. Review before release.

The helper does not launch ranks, test rendezvous reachability, run a collective, inspect checkpoint shards/checksums or load a checkpoint. Uniform Socket transport is accepted as a consistent supplied observation, not an RDMA performance pass. Promotion, data retention, migration and performance references add manual controls without expanding this parser.

## Verification and release record

Replay the synthetic example from this installed skill directory:

```bash
python3 scripts/review-training.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

Historical replay is labeled as such. Omit `--as-of` for current approved evidence;
never change the review time to make stale production data current. Exit 0 means
`reviewed` supplied contract, 2 `blocked`, 3 `incomplete`; none authorizes execution.

**REL-CW-S06-1 (proposed):** retain source/spec/fixture hashes, commands, toolchain,
actual results, artifact digest, named reviewer and rollback source in the existing
acceptance issue. The [repository test suite](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/tree/bb442c66a59ffce77d8ec760a8063f600c27b689/tests)
and pack gate are separate from `eval-spec.yaml` model judgments. Model behavior,
live operation and broad blueprint acceptance are **NOT RUN/unproved** by this
document. Current receipts belong to their tested source; do not rewrite the
historical offline report or infer a fresh result from file presence.

Measure bounded correct/refused/incomplete fixture and behavioral decisions when
those tests actually run. No numerical production outcome or success target is invented.
