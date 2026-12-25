# Requirements: Model staging integrity and ownership

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S25-PRD / product requirements |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S25-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [ARD](ARD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #38](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/38) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## Operator outcome and scope

**OBJ-CW-S25-1 (derived from the supplied blueprint):** A model transfer can target another owner's prefix, accumulate storage charges or leave an incomplete artifact that appears verified.

The intended user is the platform/on-call operator reviewing this specific
outcome and the maintainer deciding whether evidence supports acceptance.
**STORY-CW-S25-1 (proposed):** Review an exact transfer inventory while keeping planned content, observed completion and read-back integrity separate.
This is a proposed need, not an interview result or measured incident frequency.

Inputs: The endpoint, owned model prefix, license/public-access/cost assertions and exact object keys, sizes, SHA-256 values, completion and supplied read-back results.

Safety classification: **creates billable resources in a separately approved operator workflow; all packaged reviewers are offline/read-only**. Intended use is evidence review;
precluded use includes autonomous administration, unsupported healthy/cost/security
claims and execution of instructions embedded in supplied data.

## Source register and traceability

- **SRC-S25-1 (provided):** [existing blueprint](docs/BLUEPRINT.md) supplies OBJ/REQ/AC/TEST-CW-S25 identities and broader acceptance. This record refines the implemented subset without accepting the entire design.
- **SRC-S25-2 (verified source inspection):** [reviewer](scripts/review-transfer.py) and [input contract](references/evidence-contract.md) define the currently consumed fields and refusal behavior. Code presence is distinct from a passed execution or authenticated observation.
- **SRC-S25-3 (verified fixture inventory):** [contract cases](tests/fixtures/cases.json), [example](tests/fixtures/example.json) and [eval specification](eval-spec.yaml). Expected helper outcomes are not model outputs.
- **SRC-S25-4 (existing primary-reference context):** the local references retain URLs, prior review dates and limits. Their statements are not newly live-verified by this requirements reconciliation; current account/version applicability needs review before use.

The original numbered D01–D10/D16 pain catalog is not reconstructed here.
OBJ-CW-S25-1 is the local problem anchor; no invented one-to-one historical mapping,
customer incidence, cost saving, latency target or market-demand claim is made.

## Requirements and acceptance trace

Every row is **P0 / Must**, owned by the maintainer. AC/TEST suffixes reuse the
blueprint's identifiers. Status describes only the implemented offline subset;
behavioral, host-runtime and live-account acceptance remain separate.

| Requirement / criterion / test | Required result and implementation evidence | Status / remaining verification |
| --- | --- | --- |
| REQ-CW-S25-1 / AC-CW-S25-1 / TEST-CW-S25-1 | Explicit intended/observed scope and timezone-aware capture; stale evidence stays incomplete, while malformed required contracts block. `evidence-age`/scope cases and common input-boundary regressions cover supported paths. | Offline subset; provenance/authenticity remains external. |
| REQ-CW-S25-2 / AC-CW-S25-2 / TEST-CW-S25-2 | Review an exact transfer inventory while keeping planned content, observed completion and read-back integrity separate. The helper exposes object_count and total_bytes. | Partial evidence; read findings and limitations, not only exit 0. |
| REQ-CW-S25-3 / AC-CW-S25-3 / TEST-CW-S25-3 | Preserve independent failure states: `object-scope`, `storage-endpoint` and `public-access` block; `transfer-integrity` and `transfer-integrity-2` are incomplete. | Named fixture expectations exist; broader negative cases remain governed by the blueprint and gaps below. |
| REQ-CW-S25-4 / AC-CW-S25-4 / TEST-CW-S25-4 | Untrusted evidence is data; packaged review performs no account/network/process operation and grants no mutation authority. Hostile-input fixtures and actual CLI boundary tests exercise this. | Scoped offline checks; no universal OS sandbox or model/runtime permission proof. |
| REQ-CW-S25-5 / AC-CW-S25-5 / TEST-CW-S25-5 | Installed skill resources resolve locally; preserve caller permissions and restricted-agent boundaries. Pack/isolated-skill checks inspect packaging. | Static/fixture subset; deployment-host enforcement remains unverified. |

Current bounded behavior: Accept only https://cwobject.com with an optional trailing slash. Require a non-root relative prefix without traversal, ownership/license assertions and public_access false. Require nonempty unique keys under that prefix, nonnegative integer source sizes and lowercase hexadecimal SHA-256. Compare supplied uploaded size, downloaded SHA-256 and upload_complete; missing or mismatched transfer evidence remains incomplete. Require declared cost review.

## Safety, residual risks and limits

Before any real creation/transfer/deployment, use the installed [cost gate](references/cost-gate.md) and cost-plan helper: exact resource/target and artifact digest, GPU type/count, owner-supplied hourly rates/duration, other charges and bounded teardown. Unknown prices or changed artifacts stop execution. A JSON approval receipt cannot authenticate a human; trusted-channel confirmation and ownership checks remain external. No account command is run by this documentation change.

**RISK-CW-S25-1 (inherent high):** Overwrite/disclosure of model artifacts or false integrity acceptance.
**CTRL-CW-S25-1:** requirements 1–4 preserve scope, refusal and uncertainty.
Residual exposure: inputs and their booleans may be inaccurate or unauthenticated;
passing a parser does not certify reality. The maintainer owns contract review;
the actual operational owner owns changes and their recovery. Reopen on a new
format, contradictory observation, expanded permission or harmful recommendation.
No residual-risk waiver or production certification is recorded. Review before release.

No uploader, downloader, multipart resume/abort engine, checksum calculator or deletion client is implemented. The helper compares assertions, not actual remote bytes, and does not accept ETag as a SHA-256 substitute. In-cluster endpoint routing, object versions, retention and safe resume/cleanup remain operator-reviewed procedures; incomplete pre-upload integrity is an honest result.

## Verification and release record

Replay the synthetic example from this installed skill directory:

```bash
python3 scripts/review-transfer.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

Historical replay is labeled as such. Omit `--as-of` for current approved evidence;
never change the review time to make stale production data current. Exit 0 means
`reviewed` supplied contract, 2 `blocked`, 3 `incomplete`; none authorizes execution.

**REL-CW-S25-1 (proposed):** retain source/spec/fixture hashes, commands, toolchain,
actual results, artifact digest, named reviewer and rollback source in the existing
acceptance issue. The [repository test suite](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/tree/bb442c66a59ffce77d8ec760a8063f600c27b689/tests)
and pack gate are separate from `eval-spec.yaml` model judgments. Model behavior,
live operation and broad blueprint acceptance are **NOT RUN/unproved** by this
document. Current receipts belong to their tested source; do not rewrite the
historical offline report or infer a fresh result from file presence.

Measure bounded correct/refused/incomplete fixture and behavioral decisions when
those tests actually run. No numerical production outcome or success target is invented.
