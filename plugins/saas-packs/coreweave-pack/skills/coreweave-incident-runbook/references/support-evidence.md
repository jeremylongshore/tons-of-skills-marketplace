# Scoped incident support packet

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Support evidence is part of the incident workflow. Agree the incident owner,
affected workload/namespace/Pod UID, UTC interval, authorized fields, recipients,
private workspace and retention before collection. Use already supplied evidence
first. Any live collection needs its own approved context, least-privilege read
and time/size bounds; this reference does not perform it.

## Collect the minimum useful evidence

Prefer selected status fields, termination reasons, replica/readiness counts,
reviewed namespace events and pointers to the relevant specialist findings.
Do not collect every namespace, raw Pod YAML, Secrets, kubeconfigs, environment
variables, model prompts, customer payloads or a whole project directory.
Even an allowlisted status field can reveal internal names; retain identities
privately and include only what the approved recipient needs.

Use current documented tools only. Mission Control MCP includes different tool
classes; explicit authorization for a bounded read does not permit its writes.
Review actual result scope, pagination, errors and collection times. Do not probe
an undocumented legacy endpoint or treat a denied/empty collection as no faults.
Raw application logs require explicit selection and human review/redaction.
Regexes and secret scanners cannot guarantee removal of customer data.

## Review a local manifest before packaging

Record one entry per selected source, including unavailable sources:

| Field | Meaning |
| --- | --- |
| Source and incident scope | Approved private source/resource reference; sanitized destination filename. |
| Time and version | UTC collection time and relevant workload/runtime version. |
| Collection outcome | Collected, denied, missing, stale or failed; never substitute a blank clean result. |
| Review | Allowed fields, removed sensitive material and human review decision. |
| Integrity | Digest and byte count of the final reviewed file; a digest does not establish sanitization. |
| Distribution | Approved recipient/channel, retention owner and verified delivery status. |

During separately approved manual assembly, reject absolute/traversing source
names and symlinks, including symlinked parent directories. Verify each actual
source stays inside the approved real input directory; never follow a pasted
path outside it or recursively archive its parent. Stage only reviewed regular
files with reviewed filenames. A filename can contain a credential too. Inspect
both final filenames and contents; do not include an unreviewed source alongside
its sanitized copy. Recheck the manifest against the actual final file set.

No archive builder or sanitizer is shipped by this reference. Path containment,
symlink rejection and a secret-canary check are requirements for any future
builder, not behavior supplied by the Pod-triage helper. Do not use that helper's
pass as evidence that a packet is sanitized. If these checks cannot be established
for the chosen packaging procedure, stop and retain the evidence privately.

## Sharing and retention

There is no automatic upload. The owner reviews the final manifest/files and
authorizes the specific recipient and approved support channel. Verify delivery
before applying the retention rule; do not delete the only complete local copy
merely because an upload command returned zero. If a secret or customer data may
have been exposed, restrict further distribution and use the owner's exposure
procedure. No rotation, deletion or export is authorized by this guide.

Public primary references rechecked 2026-12-01:
[CoreWeave Mission Control tool reference](https://docs.coreweave.com/observability/mission-control-mcp/reference/tools)
and [managed node lifecycle](https://docs.coreweave.com/platform/fleet-management/node-lifecycle/state-transitions).
They identify platform surfaces/ownership; the local minimization and packaging
rules here are original review policy, not a vendor sanitization guarantee.

## Migrated CW-S08 requirements

The [original CW-S08 design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/4c43da53553918c2f75cb810eb49b6422a0deff5/skills/coreweave-debug-bundle/docs/BLUEPRINT.md)
remains historical. The standalone debug-bundle guide is consolidated into this
incident reference, not replaced by an unevaluated archive tool.

| Original requirement | Preserved destination / limit |
| --- | --- |
| REQ-CW-S08-1: identity/time/completeness | Incident scope and per-source manifest, including gaps. |
| REQ-CW-S08-2: locally retained sanitized manifest | Manual review/retention contract above; no automated builder tested. |
| REQ-CW-S08-3: canary absent from names/contents; missing remains missing | Explicit final-file review and collection-outcome requirements; original archive-canary acceptance NOT RUN. |
| REQ-CW-S08-4: no upload, traversal or escaping symlinks | Manual containment/rejection and trusted-channel sharing; automated archive enforcement NOT RUN. |
| REQ-CW-S08-5: installed resources and least privilege | Packaged local reference, no added permission or uploader; runtime agent enforcement remains unverified. |
