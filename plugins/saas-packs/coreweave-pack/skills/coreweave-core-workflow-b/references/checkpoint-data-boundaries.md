# Training data and checkpoint review

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Use this manual review alongside training launch/recovery preflight. It retains
the training-specific data-handling checks; no new transfer, checkpoint parser,
restore executor or behavioral evaluation is implemented by this reference.

1. Identify the exact model/dataset/checkpoint revision, provenance, permitted
   license/use, trusted expected size/digest, classification and owner. Record
   source and destination organization, namespace, storage identity, allowed
   recipients/region and evidence time. Unknown license, destination ownership
   or retention policy blocks approval of a data movement; a caller flag or
   bucket-name substring is not proof.
2. Inventory all ranks/shards and the checkpoint's documented contents: model,
   optimizer/scheduler, random-state and data-position state where the training
   framework requires them. Compare the complete set to the trusted manifest.
   Do not infer resumability from file presence or deserialize untrusted
   pickle-based files merely to inspect them.
3. Bind mounted storage to the actual PVC UID, PV/backend, StorageClass, access
   and reclaim policy. Review who can create Pods and mount that data, not just
   who can read the PVC object. Access modes and namespace names are not a
   general tenant-isolation guarantee; encryption, backup and retention need
   their own evidence. Do not infer a fixed retention duration from YAML.
4. Preview an owner-approved copy with an allowlisted destination, scoped
   credentials, bounded retries and separately reviewed cost. Never embed keys,
   publish an ACL, interpolate supplied URLs into executable source, or follow
   a credential-bearing redirect to another origin automatically. Track temporary
   files, caches and failed multipart uploads as copies with their own retention.
5. Compare actual read-back sizes/digests against separately trusted expected
   values for every shard. Keep missing/mismatched evidence incomplete and retain
   the last complete checkpoint. A checksum match is not framework, topology or
   application compatibility; a separately approved bounded restore must verify
   resumed progress and agreed application acceptance before that claim.
6. Review explicit cleanup ownership, retained consumers and policy before any
   deletion. Preserve source/target recovery data until restore is demonstrated;
   no broad-label, recursive prefix, shared-volume or namespace deletion. A new
   storage copy, staging workload or retry needs its own [cost gate](cost-gate.md).
   This reference grants no execution authority.

The review output is a private data-flow and retention assessment: exact artifact
and storage identities, evidence dates, expected/observed integrity, permissions,
gaps, owner-approved retention and bounded proposed cleanup. Do not include raw
datasets, prompts, credentials or signed URLs. Missing evidence is unknown,
never an approved transfer or successful restore.

Public primary sources inspected 2026-12-01:
[Kubernetes persistent volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
for access-mode/reclaim limits, and
[RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
for workload-creation/data-access boundaries. Framework-specific checkpoint
compatibility needs the owner's exact framework/version documentation.

CW-S18 trace: REQ-1 binds identities/time/completeness; REQ-2 maps data flow and
retention; REQ-3 holds unknown license/ownership/retention; REQ-4 prohibits public
ACLs, embedded keys and automatic deletion; REQ-5 retains installed local guidance
without new grants. The [original design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/6bd9b3f4732497227803780df85877e29299b0f7/skills/coreweave-data-handling/docs/BLUEPRINT.md)
is retained in Git. These manual checks do not expand `review-training.py`'s
finite eval contract. Model/runtime/live transfer and restore acceptance remain
unverified; original checkpoint/storage implementation tasks are not completed
by consolidating this guide.
