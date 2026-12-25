# Workload security and access-boundary review

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S19-SEC-REVIEW / supporting control module |
| Schema / template | Local design envelope 1.0 / Blueprint Docs 3.0.0 |
| Status / owner | Manual review guidance; maintainer Jeremy Longshore |
| Reviewers / dates | Independent acceptance unassigned; created/updated 2026-12-01; review before use |
| Classification / sources | Public; original CW-S09 contract provided, primary sources below checked 2026-12-01, consolidation derived |
| Assumptions / unknowns | Operator has approved redacted inputs; target policies, enforcement, completeness and live outcomes remain unknown |
| Related / supersession | This skill's [blueprint](../docs/BLUEPRINT.md) and [identity review](identity-evidence.md); replaces the standalone security-basics entrypoint |

## Inputs and decision boundary

Use supplied Roles/bindings, workload Pod templates and actual Pod specifications,
service accounts, mount references, admission settings and NetworkPolicies. Bind
each observation to its source, capture time, exact context/namespace/resource
and completeness. Keep sensitive identifiers in the approved private incident
system. A missing or stale manifest, omitted setting, denied read or unverified
enforcement path leaves that part of the review incomplete.

For the read-only access agent, the parent includes this installed reference as
an explicitly selected source alongside the approved evidence. The parent
supplies helper results, hashes and timestamps separately. The agent cannot
invoke skills/helpers, run account commands or widen its existing read scope.

This module preserves the original [CW-S09 design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/27f506877dd9eb6e7f8f2dea5bfebfd9957c7c57/skills/coreweave-security-basics/docs/BLUEPRINT.md).
The [bounded Pod-field reviewer](pod-security-evidence.md) now checks declared
privileged/host-access fields in supplied native Pod JSON. Access/identity checks
retain their existing contracts. No admission test, network probe, grant or
credential operation is added; broader workload-security acceptance remains open.

## Review controls

All controls are P0 requirements owned by the authorized operator. Finite offline
Pod-field checks support the review; wider manual/model/live acceptance is pending. Record findings and source pointers separately
from inferred impact and proposed remediation.

| Control / requirement | Review and refusal boundary | Verification method / status |
| --- | --- | --- |
| CTRL-CW-S09-1 / REQ-CW-S09-1 | Record resource identity, timestamps, source and completeness. An absent object or field is unknown, never a secure verdict. | TEST-CW-S09-1: complete/missing/stale evidence review; broader acceptance not run |
| CTRL-CW-S09-2 / REQ-CW-S09-2 | Trace the actual subject, credential audience, Role/ClusterRole, binding and workload service account to each proposed action. Keep organization/token permissions separate from Kubernetes authorization. | TEST-CW-S09-2: review the privilege path and minimal proposed correction; existing helper limits still apply |
| CTRL-CW-S09-3 / REQ-CW-S09-3 | Inspect privileged containers, hostPath mounts and wildcard bindings explicitly. Review init/ephemeral containers where applicable, host namespaces, capabilities, service-account token mounting and referenced Secrets/PVCs. An incomplete view cannot establish isolation. | TEST-CW-S09-3: declared Pod privileged/host fields have finite fixture coverage; wildcard/path/enforcement acceptance still needs its own evidence |
| CTRL-CW-S09-4 / REQ-CW-S09-4 | Describe disruption and recovery before proposing tighter RBAC, admission, credential or network policies. Hold execution for the relevant owner and an approved staging allowed/denied test. | TEST-CW-S09-4: proposed changes and effects reviewed; no policy application or live test here |
| CTRL-CW-S09-5 / REQ-CW-S09-5 | Use this installed reference and the helper's actual input contract. A tool declaration or review report cannot expand caller permissions. | TEST-CW-S09-5: local references/package checks; runtime enforcement remains unverified |

### Credential and mount paths

Treat a Managed Auth kubeconfig as a secret: its generated form can embed an API
token. Use the redacted identity contract rather than printing raw kubeconfigs,
tokens, Secret values or credential-plugin output. Never execute an untrusted
credential plugin while inspecting supplied evidence.

A principal able to create Pods may expose Secrets through those Pods despite
lacking a direct Secret-read grant. Review same-namespace Secret/PVC mounts and
the Pod-creation path, rather than treating a PVC Role or a namespace boundary as
data isolation. An empty automount field alone does not establish the effective
token-mount policy; review the relevant service-account and Pod configuration.

Keep registry, model-repository and platform credentials separated by audience
and least privilege. Validate untrusted URLs, image references and checksums;
do not splice their contents into shell or generated source. Use the actual
service-specific authentication/signature contract for an integration, rather
than inventing a CoreWeave header or HMAC scheme. A suspected leak needs the
issuer/owner's coordinated restriction and rotation process, with the affected
workload and recovery owner identified; this reviewer performs none of it.

### Network and admission paths

Record which backend implements NetworkPolicy and which Pods/directions the
reviewed policies select. Policy-object presence does not establish enforcement;
an unsupported backend gives no such protection. Review ingress and egress,
required DNS/model-storage/service paths and existing connections with the
network owner. An approved change needs staged allowed/denied evidence and a
recovery plan; isolated metadata review cannot supply that evidence.

Privileged/hostPath findings need an owner-reviewed admission/security-context
decision tied to the cluster's actual policy/version. Avoid applying a generic
restricted profile or namespace-wide deny policy to GPU workloads without
checking disruption. Quotas, a ready Pod and this checklist establish no
regulatory compliance or complete tenant-security result.

## Sources and evidence states

- **Verified primary documentation:** [Managed Auth kubeconfigs](https://docs.coreweave.com/products/cks/auth-access/managed-auth/kubeconfig),
  [Kubernetes Secret practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/),
  [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) and
  [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).
- **Provided:** CW-S09 requirements and safety constraints in the immutable design above.
- **Derived:** route this review through the access-boundary operator; no separate checklist skill is needed.
- **Unknown:** actual account/cluster behavior, complete privilege paths, policy enforcement and model behavior.
- **Not applicable to this change:** live execution or certification; the maintainer is shipping documentation only.

Keep a UTC-stamped private review with source coverage, unknowns, proposed changes,
disruption/recovery checks and their approval owners. Do not upload credentials,
customer manifests or a supposedly sanitized support bundle from this module.
