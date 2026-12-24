# Inference compatibility and recovery review

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Use these checks within inference promotion preflight. They retain the useful
upgrade/migration guidance without another generic entrypoint. This is manual
evidence review, not a compatibility solver or an upgrade executor. The existing
inference helper does not automatically evaluate these checks.

## Compare the actual current and target systems

Bind the comparison to exact current/target artifacts, organization/cluster,
namespace, resource UIDs, evidence times and owner. Record image digests, model
and tokenizer revisions/formats, GPU allocation/topology, driver/CUDA/framework
versions, serving runtime, applicable CRDs/controllers and storage/data state.
Retain the relevant version-specific vendor/runtime compatibility documentation.
A manifest that parses is not that evidence; a GPU label is not an installed
driver inventory. Do not infer deprecation or relative performance from a fixed
GPU list or invent a compatible version range.

| Review | Evidence / stop condition |
| --- | --- |
| Runtime and API compatibility | Documented current/target contracts plus actual installed versions. Missing compatibility evidence blocks a safe-to-upgrade verdict. |
| Model and data | Artifact identity/integrity and schema/format compatibility in both directions. An irreversible data conversion blocks a safe-to-upgrade verdict here; a separately governed migration is required. |
| Representative acceptance | Same reviewed evaluation inputs/load, model correctness/quality and latency/error guardrails, with cold model-load behavior measured separately. A ready Pod alone is insufficient. |
| Replacement capacity | Peak old/new, surge/canary, retry and retained-storage overlap, owner-supplied rates/duration and bounded teardown under the local cost gate. No assumed free staging capacity. |
| Recovery artifacts | Prior immutable image/model/manifest or chart/values, an available explicit revision, configuration/data recovery and actual image pull/restore availability. Missing history or unavailable prior image holds recovery approval. |

Separate observed, inferred and proposed state in the private change record.
An unverified item remains a hold; do not invent a pass to complete a matrix.

## Stage, verify and recover under separate authority

Use a pinned renderer and one selected deployment manager. Preview the exact
artifact and review its diff before any approved change. Server dry-run still
contacts the account and does not prove GPU scheduling, model loading or runtime
compatibility. No plan, dry-run, canary or rollback is run by this reference.

Define a bounded canary, accountable owner, stop conditions and an independently
reviewed recovery path. Confirm the exact target and artifact-bound
[cost gate](cost-gate.md) before replacement/surge allocations. Stop for a failed
acceptance criterion, wrong target, expired approval or changed artifact.

A rollout restart does not restore the prior image/configuration. A Deployment
rollback restores its Pod template; it does not revert separately changed
Secrets, PVC contents or external state. Choose the explicit prior revision and
manager-specific recovery procedure only after approval, then verify application
acceptance and external data/configuration independently. Preserve the last
complete data/checkpoint copy. If recovery is not demonstrated, report it
unproved rather than claiming that the old manifest makes the change reversible.

Do not perform in-place driver changes on managed Nodes, override health cordons,
delete a production PVC, or use broad-label/namespace cleanup as a migration
shortcut. Traffic routing and storage migrations need their own reviewed scope;
an application rollout cannot attest to their completion.

## Sources and migrated CW-S11 requirements

Public primary source inspected 2026-12-01:
[Kubernetes Deployment revisions, rollback and surge](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).
Compatibility and checkpoint claims still require the actual runtime/framework
version documentation; no universal CoreWeave GPU compatibility matrix is asserted.
The [original CW-S11 design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/6bd9b3f4732497227803780df85877e29299b0f7/skills/coreweave-upgrade-migration/docs/BLUEPRINT.md)
remains immutable in Git.

| Requirement | Preserved review destination / evidence limit |
| --- | --- |
| REQ-CW-S11-1 | Exact current/target versions, artifacts, identity, time and completeness; missing data remains unknown. |
| REQ-CW-S11-2 | Compatibility, staged acceptance and recovery review above; no automatic upgrade verdict. |
| REQ-CW-S11-3 | Missing compatibility or irreversible conversion blocks a safe-to-upgrade verdict; automated/model negative acceptance NOT RUN. |
| REQ-CW-S11-4 | Separate replacement-capacity cost approval; retain previous artifacts and complete data. Existing cost gate unchanged. |
| REQ-CW-S11-5 | Self-contained local reference, no new tools; runtime permission enforcement unverified. |

Consolidation retires the standalone migration entrypoint. It does not establish
its original model/runtime/live acceptance or certify the retained inference
workflow's compatibility and recovery.
