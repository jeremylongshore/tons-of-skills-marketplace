# Inference promotion evidence and environment boundaries

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Use this review inside inference preflight when promoting a rendered manifest or
deciding whether a release has adequate evidence. It consolidates supporting
production-checklist, deployment and environment-setup guidance. It is not a
promotion engine, environment provisioner or automated release verdict. No
deployment, account request or credential access occurs by reviewing this file.

## Bind the proposed change

Record the following in the approved private change record. A friendly context
name or a caller-supplied digest does not independently prove target ownership,
artifact authenticity or approval.

| Boundary | Required review record |
| --- | --- |
| Target | Organization/cluster identity, explicit context, namespace, environment, workload and accountable owner. No current-context fallback after a failed check. |
| Artifact | Pinned source/chart/overlay version, image digest, model revision/digest, exact rendered artifact bytes/digest and renderer version. Re-rendering or changing values invalidates earlier artifact approval. |
| Ownership | Named API resources and namespaces, selected deployment manager, existing resource UIDs where relevant, and separately reviewed cluster-scoped objects. |
| Spend | GPU type/count, peak rollout/surge capacity, supplied rates/duration, host/storage/other charges, owner budget, approved artifact and bounded teardown. Use the local [cost gate](cost-gate.md). |
| Authority | Trusted-channel approval of the exact change/window and target, protected CI environment evidence, scoped identity and credential lifetime/cleanup. A reference or JSON flag alone grants no authority. |
| Recovery | Retained prior chart/values/manifest/image/model, compatible external configuration/data/checkpoint state, recovery owner and a current workload acceptance procedure. |

Choose one manager. Review chart hooks, extra Jobs, CRDs and cluster-wide effects
instead of treating a successful render as approval to run them. Avoid ad-hoc
patches that the manager will immediately reconcile away. Docker HEALTHCHECK is
not a Kubernetes startup/readiness/liveness probe configuration.

Capacity review includes overlapping old/new replicas, surge and draining work,
not only steady-state GPU count. A quota or minimum-replica setting is not proof
of available GPUs, warm model state or an SLO. Server dry-run is an account call
and admission check; it does not prove scheduling, runtime or model correctness.

## Keep environments separate

Maintain an explicit matrix for development, staging and production: owner,
organization/cluster/context/namespace, identity and secret source, data
classification, allowed destinations, registry/artifact versions, capacity plan
and budget. Put credential references in this record, never credential values.
Select one environment's credentials at a time; do not load production tokens
into a shared test configuration or copy kubeconfigs to make staging work.

A staging plan that resolves to production, reuses a production credential or
has no owner fails review. Stop rather than guessing a context, granting wider
permissions or falling back to a default. Cross-environment data/artifact copies
need their own owner, destination, integrity and retention review. A namespace
alone does not prove network, storage or tenant isolation.

Compare overlays from a pinned base and review every target, image, exposure,
secret reference, volume and resource difference. Staging needs a representative
runtime/topology for the claim being tested; there is no universal GPU matrix
for every environment. Moving a manifest between namespaces does not move
traffic or establish a blue/green release. Use the actual approved private route,
not an invented public hostname.

## Make a gate-by-gate decision

For each row, retain the exact artifact/revision, target, UTC test time,
underlying evidence and accountable reviewer. Classify it as satisfied, failed
or unproved. A stale result, result from another revision/target, missing source
or asserted pass without underlying evidence cannot satisfy the candidate.

| Gate | Evidence to review |
| --- | --- |
| Scope and cost | Exact resources, environment matrix, current price/capacity inputs, artifact-bound approval and teardown. |
| Platform/runtime | Applicable CRDs/controller versions, image availability and host/GPU/storage configuration for this release. |
| Readiness and model | Current observed generation/readiness plus separate model-specific correctness, latency/error/quality and cold-start results through the approved route. |
| Security and data | Least-privilege identity, secret handling, actually tested network controls, approved data classification/retention and artifact integrity. |
| Operations | Alert-delivery evidence, owner/escalation route, current fallback availability and verified recovery procedure. |

Hold promotion for a failed or unproved critical gate. Do not remove a probe,
increase a timeout or bypass a review merely to get a green result. The owner
makes the release decision; a completed document is not production certification.
The existing inference helper validates its finite supplied KServe contract; it
does not aggregate these gates, authenticate receipts or enforce CI protection.

## Execute or recover only under separate authority

After approval, a separately authorized operator deploys the exact reviewed
artifact and checks rollout plus workload acceptance. A timeout, wrong target,
expired approval or failed acceptance stops promotion. Preserve actual state
and escalate rather than issuing another apply or broad cleanup automatically.

Use the manager-specific recovery procedure and exact owned resources. A
Deployment rollback restores its Pod template, not separately changed Secrets,
PVC contents, external configuration or database state. Verify their recovery
independently and recheck model acceptance. Never delete by a broad label or an
inferred namespace, remove retained datasets, reinstall managed GPU drivers, or
override a managed health cordon as an application rollback shortcut.

Render/diff output can contain secrets. Keep it private, review/redact before
retention and do not echo tokens or kubeconfig. Helm's dry-run secret-hiding
option is not a general sanitizer for all rendered fields. Verify behavior
against the installed manager version. No render, dry-run, rollout or recovery
command was executed to validate this reference.

## Sources and migrated requirements

Public primary references checked 2026-12-01; original review policy, no
proprietary CoreWeave skills copied:

- [Kubernetes Deployment revisions and rollback](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): Pod-template recovery and rollout/surge behavior; actual manager/workload versions still matter.
- [Helm upgrade reference](https://helm.sh/docs/helm/helm_upgrade/): rendering may expose Secret manifests; inspect the installed version's safety options.
- [Kubernetes multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): namespaces require additional controls for isolation.
- [CoreWeave scheduling](https://docs.coreweave.com/products/cks/clusters/scheduling/workload-scheduling) and [Managed Auth](https://docs.coreweave.com/products/cks/auth-access/managed-auth/kubeconfig): inspect the real target/identity and managed placement boundary.

Original designs remain immutable:
[CW-S10 production checklist](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/e63cdc55389e3c1949c4f6f85432fc1b58475294/skills/coreweave-prod-checklist/docs/BLUEPRINT.md),
[CW-S12 deployment](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/e63cdc55389e3c1949c4f6f85432fc1b58475294/skills/coreweave-deploy-integration/docs/BLUEPRINT.md),
[CW-S15 environments](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/e63cdc55389e3c1949c4f6f85432fc1b58475294/skills/coreweave-multi-env-setup/docs/BLUEPRINT.md).

| Original requirement | Preserved review destination / limit |
| --- | --- |
| REQ-CW-S10-1 | Candidate identity/time/completeness in the gate record; no automated receipt attestation. |
| REQ-CW-S10-2 | Satisfied/failed/unproved gate matrix; no automated release verdict. |
| REQ-CW-S10-3 | Stale/wrong-revision evidence cannot satisfy this candidate; new runtime acceptance NOT RUN. |
| REQ-CW-S10-4 | Review grants no deployment/spend authority; no executor added. |
| REQ-CW-S10-5 | Packaged local reference and unchanged permissions; runtime enforcement unverified. |
| REQ-CW-S12-1 | Explicit artifact, target, resource identity and dated evidence. |
| REQ-CW-S12-2 | Manager/rollout/acceptance/recovery sequence under separate authority. |
| REQ-CW-S12-3 | Wrong target, timeout, expired approval and failed acceptance stop promotion; automated enforcement NOT RUN. |
| REQ-CW-S12-4 | Exact ownership/cleanup; no broad deletion or retained-data removal. |
| REQ-CW-S12-5 | Installed reference and existing local cost gate; no new tool permissions. |
| REQ-CW-S15-1 | Explicit environment matrix, owner, target and evidence dates. |
| REQ-CW-S15-2 | Environment boundary and costed artifact plan; existing cost helper unchanged. |
| REQ-CW-S15-3 | Production target/credential reuse/missing owner fails review; automated isolation acceptance NOT RUN. |
| REQ-CW-S15-4 | One explicit context/identity/budget; no default fallback or credential copying. |
| REQ-CW-S15-5 | Self-contained installed reference, existing grants; runtime isolation unverified. |

Consolidation retires the three separate entrypoints. It does not pass their
original model/runtime/live acceptance or expand the existing helper's eval.
