# Model artifact identity, transfer and retention boundaries

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Use this review within model staging. It preserves useful data-handling guidance
without a separate generic entrypoint. It is a manual review contract, not a
data-classification engine, license determination, transfer executor or sanitizer.
The existing transfer helper does not evaluate every boundary below.

## Bind the artifact and proposed data flow

Keep the record in an approved private location. Record evidence, owner and UTC
review time for each field; a name, URL or caller-supplied flag is not attestation.

| Boundary | Required evidence / stop condition |
| --- | --- |
| Source | Model/dataset revision, provenance, applicable license and permitted use, separately trusted SHA-256 and exact byte size. Unknown license or provenance holds transfer approval. |
| Classification | Data owner, sensitivity, allowed recipients/regions and applicable obligations. Do not invent a classification, legal basis or residency requirement. |
| Destination | Actual organization, bucket, versioned key/prefix, access policy and ownership evidence. A bucket-name substring or endpoint spelling does not establish region or ownership. Unknown ownership holds approval. |
| Transfer | Approved tool/version, allowlisted endpoint, scoped identity, credential source reference, request/storage/egress budget and manifest digest. No embedded keys or public ACL shortcut. |
| Retention | Owner-approved retention/deletion policy, existing shared consumers, retained prior version and exact cleanup scope. Unknown retention holds approval; a successful checksum is insufficient. |
| Verification | Actual upload completion plus independent read-back size/SHA-256 tied to the same object/version. Preserve expected and observed fields separately. |

Review the complete source-to-destination path, including local temporary files,
staging caches, replicas, failed multipart uploads and support exports. Define
who may retain each copy and what happens after a failed attempt. Do not include
model contents, tokens, signed URLs or raw customer data in a public report.

## Verify bytes without executing the artifact

Hash large files incrementally and compare against the separately trusted
expected digest. A newly printed hash proves neither provenance nor a match;
an ETag is not portable SHA-256 proof. Check every expected shard and sidecar,
not just the largest file. Quarantine an incomplete or mismatched set.

Do not deserialize untrusted pickle-based model/checkpoint content to inspect
it. Use an owner-reviewed format and inspection tool, with separate authority
for code execution. Treat URLs, filenames and metadata as data: do not paste
them into generated shell/Python source or follow credential-bearing redirects
to another origin automatically. A supplied file path grants no extra read access.

Object verification does not establish runtime compatibility, model quality,
restore success, access enforcement or a compliant retention policy. The helper's
`reviewed` status covers only its documented supplied transfer contract; it is
not an approved-transfer verdict for this wider data-flow review.

## Storage and cleanup need separate evidence

For a dataset/checkpoint mounted through a PVC, identify its namespace, UID,
StorageClass, bound PV/backend, application access and deletion/reclaim policy.
Read permission on PVC objects does not constrain everyone who can create Pods
and mount data. Volume access modes are not a general tenant-isolation or write
protection guarantee. Review admission, workload identity and backend controls;
do not infer encryption, backup or a retention duration from an example manifest.

Retain the last complete source and recovery version until integrity and actual
application restore compatibility are demonstrated. Cleanup needs explicit owner
approval for exact owned object versions, upload IDs or volumes and a retained-data
decision. Never use recursive prefix deletion, a broad label or namespace deletion
as default teardown. A proposed transfer or retained copy can incur charges; use
the local [cost gate](cost-gate.md) before any separately authorized billable step.

## Sources and migrated CW-S18 requirements

Public primary sources inspected 2026-12-01; policy above is original:

- [CoreWeave object operations](https://docs.coreweave.com/products/storage/object-storage/using-object-storage/manage-objects): object-transfer surface; actual bucket policy and observations remain unverified.
- [Kubernetes persistent volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): access-mode and reclaim-policy boundaries; inspect the actual backend/version.
- [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): Pod/workload creation can expose namespace resources; PVC metadata access alone is insufficient isolation.

The [original CW-S18 design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/6bd9b3f4732497227803780df85877e29299b0f7/skills/coreweave-data-handling/docs/BLUEPRINT.md)
remains immutable in history. Retiring that entrypoint does not pass its original
acceptance or the retained staging skill's broader model/runtime/live criteria.

| Requirement | Preserved review destination / evidence limit |
| --- | --- |
| REQ-CW-S18-1 | Exact source/destination/version, UTC evidence and completeness; supplied records are not authenticated. |
| REQ-CW-S18-2 | Data-flow, classification, integrity, retention and cleanup assessment above; no automated assessment added. |
| REQ-CW-S18-3 | Unknown license, ownership or retention holds transfer approval; new automated/model negative acceptance NOT RUN. |
| REQ-CW-S18-4 | No public ACLs, embedded credentials or automatic deletion; no transfer/cleanup executor added. |
| REQ-CW-S18-5 | Packaged local reference and unchanged tools; runtime permission enforcement remains unverified. |
