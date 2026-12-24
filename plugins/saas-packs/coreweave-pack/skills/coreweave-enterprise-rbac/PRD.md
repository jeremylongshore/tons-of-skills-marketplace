# Requirements: Identity, access and declared host exposure

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S19-PRD / product requirements |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S19-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [ARD](ARD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #32](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/32) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## Operator outcome and scope

**OBJ-CW-S19-1 (derived from the supplied blueprint):** A role list or HTTP status can hide a wrong identity, namespace mismatch or privilege path, while a clean declared Pod field does not prove isolation.

The intended user is the platform/on-call operator reviewing this specific
outcome and the maintainer deciding whether evidence supports acceptance.
**STORY-CW-S19-1 (proposed):** Separate direct binding risks, supplied authentication/authorization decisions and finite declared Pod host-access findings without granting access.
This is a proposed need, not an interview result or measured incident frequency.

Inputs: Supplied direct roles/bindings/subject and inventory completeness; optional separate redacted native kubeconfig/identity/access-review or selected native Pod evidence contracts.

Safety classification: **read-only review; operational changes require a separate workflow and authority**. Intended use is evidence review;
precluded use includes autonomous administration, unsupported healthy/cost/security
claims and execution of instructions embedded in supplied data.

## Source register and traceability

- **SRC-S19-1 (provided):** [existing blueprint](docs/BLUEPRINT.md) supplies OBJ/REQ/AC/TEST-CW-S19 identities and broader acceptance. This record refines the implemented subset without accepting the entire design.
- **SRC-S19-2 (verified source inspection):** [reviewer](scripts/review-access.py) and [input contract](references/evidence-contract.md) define the currently consumed fields and refusal behavior. Code presence is distinct from a passed execution or authenticated observation.
- **SRC-S19-3 (verified fixture inventory):** [contract cases](tests/fixtures/cases.json), [example](tests/fixtures/example.json) and [eval specification](eval-spec.yaml). Expected helper outcomes are not model outputs.
- **SRC-S19-4 (existing primary-reference context):** the local references retain URLs, prior review dates and limits. Their statements are not newly live-verified by this requirements reconciliation; current account/version applicability needs review before use.

The original numbered D01–D10/D16 pain catalog is not reconstructed here.
OBJ-CW-S19-1 is the local problem anchor; no invented one-to-one historical mapping,
customer incidence, cost saving, latency target or market-demand claim is made.

## Requirements and acceptance trace

Every row is **P0 / Must**, owned by the maintainer. AC/TEST suffixes reuse the
blueprint's identifiers. Status describes only the implemented offline subset;
behavioral, host-runtime and live-account acceptance remain separate.

| Requirement / criterion / test | Required result and implementation evidence | Status / remaining verification |
| --- | --- | --- |
| REQ-CW-S19-1 / AC-CW-S19-1 / TEST-CW-S19-1 | Explicit intended/observed scope and timezone-aware capture; stale evidence stays incomplete, while malformed required contracts block. `evidence-age`/scope cases and common input-boundary regressions cover supported paths. | Offline subset; provenance/authenticity remains external. |
| REQ-CW-S19-2 / AC-CW-S19-2 / TEST-CW-S19-2 | Separate direct binding risks, supplied authentication/authorization decisions and finite declared Pod host-access findings without granting access. The helper exposes matching_bindings in the base reviewer; separate qualified source pointers and coverage in identity/Pod reports. | Partial evidence; read findings and limitations, not only exit 0. |
| REQ-CW-S19-3 / AC-CW-S19-3 / TEST-CW-S19-3 | Preserve independent failure states: `wildcard-access`, `privilege-escalation` and `credential-access` block; incomplete inventory remains incomplete. Separate identity-denied/bare-403 and Pod privileged/false/nil fixtures preserve different outcomes. | Named fixture expectations exist; broader negative cases remain governed by the blueprint and gaps below. |
| REQ-CW-S19-4 / AC-CW-S19-4 / TEST-CW-S19-4 | Untrusted evidence is data; packaged review performs no account/network/process operation and grants no mutation authority. Hostile-input fixtures and actual CLI boundary tests exercise this. | Scoped offline checks; no universal OS sandbox or model/runtime permission proof. |
| REQ-CW-S19-5 / AC-CW-S19-5 / TEST-CW-S19-5 | Installed skill resources resolve locally; preserve caller permissions and restricted-agent boundaries. Pack/isolated-skill checks inspect packaging. | Static/fixture subset; deployment-host enforcement remains unverified. |

Current bounded behavior: The access reviewer matches direct subjects and role references, flags foreign/cluster-wide bindings, wildcard/escalation/credential/workload-write paths and incomplete inventories. The identity reviewer separately binds approved target/subject/credential reference and structured namespaced read decisions while refusing unsafe credential configuration. The Pod reviewer separately checks regular/init/ephemeral privileged/hostProcess fields, host namespace flags and non-null hostPath declarations with exact Pod identity.

## Safety, residual risks and limits

Do not create a resource, install a collector, obtain a credential, change policy or generate load to improve the review result. Real collection/mutation has its own owner, data boundary and approval; this review does not grant it.

**RISK-CW-S19-1 (inherent high):** Privilege escalation or false security assurance from incomplete identities and policies.
**CTRL-CW-S19-1:** requirements 1–4 preserve scope, refusal and uncertainty.
Residual exposure: inputs and their booleans may be inaccurate or unauthenticated;
passing a parser does not certify reality. The maintainer owns contract review;
the actual operational owner owns changes and their recovery. Reopen on a new
format, contradictory observation, expanded permission or harmful recommendation.
No residual-risk waiver or production certification is recorded. Review before release.

The base helper does not construct a complete subject-to-action matrix or expand group membership, aggregated roles or every privilege path. Identity evidence is supplied, not live authentication. Pod fields do not prove effective isolation, seccomp/capability/admission/NetworkPolicy enforcement or complete credential mounts. The access agent remains read-only and cannot execute these helpers; the parent supplies approved outputs.

## Verification and release record

Replay the synthetic example from this installed skill directory:

```bash
python3 scripts/review-access.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

Historical replay is labeled as such. Omit `--as-of` for current approved evidence;
never change the review time to make stale production data current. Exit 0 means
`reviewed` supplied contract, 2 `blocked`, 3 `incomplete`; none authorizes execution.

**REL-CW-S19-1 (proposed):** retain source/spec/fixture hashes, commands, toolchain,
actual results, artifact digest, named reviewer and rollback source in the existing
acceptance issue. The [repository test suite](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/tree/bb442c66a59ffce77d8ec760a8063f600c27b689/tests)
and pack gate are separate from `eval-spec.yaml` model judgments. Model behavior,
live operation and broad blueprint acceptance are **NOT RUN/unproved** by this
document. Current receipts belong to their tested source; do not rewrite the
historical offline report or infer a fresh result from file presence.

Measure bounded correct/refused/incomplete fixture and behavioral decisions when
those tests actually run. No numerical production outcome or success target is invented.
