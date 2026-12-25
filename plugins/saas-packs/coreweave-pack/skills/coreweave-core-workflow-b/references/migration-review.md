# Training runtime and checkpoint migration review

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Use this manual review within training promotion/recovery preflight. No upgrade,
checkpoint conversion, GPU driver change or new compatibility solver is added.

- Bind current/target manifest and image digests, model/dataset revisions,
  framework/driver/CUDA versions, launcher, rank/GPU topology, storage identity
  and checkpoint format to the exact organization/cluster/context/namespace,
  owner and UTC evidence. Supply version-specific compatibility documentation.
  A new GPU SKU or syntactically valid manifest is not compatibility proof.
- Review model, optimizer/scheduler, random-state and data-position recovery
  requirements for the actual framework. Check every shard and separately trusted
  integrity record. Missing compatibility evidence or irreversible conversion
  blocks a safe-to-upgrade verdict. Preserve the last complete original data;
  an untrusted checkpoint must not be deserialized merely for inspection.
- Compare a bounded representative run and resume against the approved baseline:
  full rank/rendezvous/transport, application correctness, resumed progress,
  quality and performance conditions. Missing baseline or restore observations
  remain unproved. Do not infer speedup or checkpoint portability from a GPU name,
  a successful image pull or a ready Pod.
- Budget old/new replacement, staging, retries and retained-storage overlap with
  owner-supplied rates and a bounded duration. Use the local
  [cost gate](cost-gate.md) and trusted-channel confirmation for the exact proposed
  artifact; the retired migration skill's duplicate gate is not needed. No free
  or already-approved replacement capacity is assumed.
- Retain prior manifest/chart values, immutable image, external configuration and
  complete checkpoint. Confirm history and actual image availability. Recovery
  must select the real manager/resource/revision and restore external state
  independently; a rollout restart is not rollback, and Deployment rollback only
  restores the Pod template. If prior state cannot be recovered, stop and escalate
  to its owner rather than claiming reversibility.
- Hold on wrong target, failed acceptance, expired approval or changed artifact.
  No in-place managed-Node driver change, health-uncordon, production-PVC deletion
  or broad cleanup is authorized. A separately approved operator owns execution
  and verification of any migration or recovery.

Output a private compatibility and staged migration assessment with explicit
evidence gaps, capacity approval, stop conditions and rollback limitations.
Neither this reference nor `review-training.py` attests to framework compatibility,
restore success or model behavior from supplied flags.

Public primary source inspected 2026-12-01:
[Kubernetes Deployment rollback](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
for Pod-template scope. Current/target compatibility needs the actual pinned
framework/runtime sources; none is inferred from this generic review.

CW-S11 trace: REQ-1 preserves current/target identity/time/completeness; REQ-2
maps compatibility, staging and recovery; REQ-3 holds missing compatibility and
irreversible conversion; REQ-4 retains separate capacity approval and original
artifacts; REQ-5 adds local guidance with no new grants. The
[original design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/6bd9b3f4732497227803780df85877e29299b0f7/skills/coreweave-upgrade-migration/docs/BLUEPRINT.md)
is preserved. Original model/runtime/live acceptance remains unverified;
checkpoint/resume implementation tasks are not closed by this consolidation.
