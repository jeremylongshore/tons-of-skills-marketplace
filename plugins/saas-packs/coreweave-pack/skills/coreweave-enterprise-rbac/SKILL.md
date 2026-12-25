---
name: coreweave-enterprise-rbac
description: 'Review CoreWeave identity, credential and RBAC evidence before GPU
  operations. Use when diagnosing wrong-cluster access, expired credentials,
  denied reads or privilege paths. Trigger with "coreweave auth", "coreweave
  kubeconfig", "coreweave rbac", "coreweave security", "coreweave permissions" or "coreweave team access".'
allowed-tools: Read, Write, Edit, Bash(kubectl:*), Bash(python3:*), Grep
version: 2.0.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- gpu-cloud
- kubernetes
- inference
- coreweave
compatibility: Designed for Claude Code
---
# CoreWeave Access-boundary review

> **Community-contributed.** Not affiliated with, endorsed by, or sponsored by CoreWeave, Inc. CoreWeave is a registered trademark of CoreWeave, Inc.

## Overview

Review target identity and credential evidence before diagnosing organization
permissions, Kubernetes RBAC and workload isolation. The two offline helpers
inspect supplied snapshots; neither obtains credentials nor operates a cluster.
Use Read to inspect the approved input files, Write the evidence report, and Edit only the proposed local artifact before review.
These procedures complement [CoreWeave’s official skills](https://github.com/coreweave/skills); they do not redistribute or replace that upstream distribution.

## Prerequisites

- The owner-approved organization, endpoint, context, namespace, subject and exact read action.
- Redacted supplied evidence and a non-secret credential-record reference; treat the original kubeconfig as a secret.
- No kubectl installation or account access is needed for offline review. Separately authorized collection requires a trusted configuration and compatible tools.
- An agreed success criterion, resource budget, evidence destination and recovery owner.

## Instructions

1. For an access failure, read [identity evidence](references/identity-evidence.md)
   and use `review-identity.py` before suggesting a permission change. Confirm
   the supplied kubeconfig context/namespace/endpoint and owner-provided
   organization mapping. Never execute a credential plugin or read a credential
   path from the input. A context name alone does not establish tenant ownership.

2. Distinguish CoreWeave organization/token permissions from Kubernetes Roles, RoleBindings and service accounts. There is no universal built-in “Team Lead” role with every permission listed by this pack. Managed Auth can return 403 for token problems or denied actions; a bare status is insufficient to distinguish them.

3. Have the organization and cluster owners approve the exact identity, namespace, verbs and resources. Prefer scoped group bindings and dedicated workload identities; avoid granting edit/admin solely to fix a denied diagnostic command. An expired or revoked credential needs its own owner-approved recovery, not wider RBAC.

4. For separately authorized collection, use kubectl auth can-i for the current identity. Impersonation checks require explicit impersonation privilege; do not claim a denied impersonation attempt proves the target user is denied. Identity mode accepts an existing SelfSubjectAccessReview response; it never submits one.

5. Use `review-access.py` for supplied roles/bindings. Review cross-namespace and escalation paths, including Pod creation, Secrets, RoleBindings and service-account token creation. Quotas constrain resource consumption, not access to another tenant’s data.

6. Live allowed/denied checks need separate authorization and the intended staging identity. Keep revocation, token expiry and audit ownership explicit. Namespace isolation alone does not establish regulatory compliance. None of the offline modes establishes a live authorization decision or applies a grant.

For workload security, use the [security and access-boundary review](references/workload-security.md).
Inspect privileged containers, hostPath mounts and wildcard bindings alongside
credential, Pod/mount and network evidence; missing coverage remains incomplete.
For supplied Pod JSON, the [declared host-access reviewer](references/pod-security-evidence.md)
checks privileged containers, hostPath declarations, host namespaces and host-process
fields with identity/time bounds. Its qualified result does not establish security,
admission or NetworkPolicy enforcement. Other CW-S09 controls remain manual.

## Examples

Set `CW_CONTEXT` and `CW_NAMESPACE` from the approved access request. Set each referenced resource variable to the exact owner-selected resource, not a wildcard or the first matching Pod.

```bash
: "${CW_CONTEXT:?approved context required}" "${CW_NAMESPACE:?approved namespace required}"
kubectl --context="$CW_CONTEXT" --namespace="$CW_NAMESPACE" auth can-i create jobs.batch
kubectl --context="$CW_CONTEXT" --namespace="$CW_NAMESPACE" auth can-i get secrets
kubectl --context="$CW_CONTEXT" --namespace="$CW_NAMESPACE" auth can-i create rolebindings.rbac.authorization.k8s.io
kubectl --context="$CW_CONTEXT" --namespace="$CW_NAMESPACE" get rolebinding,serviceaccount,resourcequota
```

These are operator examples, not commands run by this package’s offline tests. Mutating examples require approval for the exact manifest, environment and budget before execution.

## Output

- A UTC-stamped review identifying the observed state, evidence coverage and unresolved assumptions.
- A specific proposed next step, the owner who can authorize it, and a measurable acceptance or recovery check.
- A clear incomplete result when credentials, capacity, metrics or live validation are unavailable.

## Error Handling

| Condition | Response |
|---|---|
| Authentication or authorization denied | Stop; verify the intended identity and scope without escalating permissions automatically. |
| Empty or stale evidence | Record unknown and collect a bounded fresh sample; never substitute zero or healthy. |
| Admission, rollout or acceptance failure | Preserve the sanitized error and use the reviewed recovery path with its owner. |
| Output may contain a secret or workload data | Restrict sharing and review/redact before retaining or uploading it. |

## Resources

- [Declared Pod host-access input, replay and limits](references/pod-security-evidence.md)
- [Workload security, mounts and network boundaries](references/workload-security.md)
- [Operator details and evidence boundaries](references/operator-notes.md)
- [Primary reference 1](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Primary reference 2](https://docs.coreweave.com/products/cks/auth-access/managed-auth/kubeconfig)
- [Primary reference 3](https://docs.coreweave.com/products/cks/clusters/scheduling/workload-scheduling)

## Evidence status

Source-reviewed guidance with offline repository checks. No live CoreWeave account, paid GPU workload or provider-backed behavioral evaluation was used to validate this guide. Record live results separately before claiming workload success.

## Offline verification

Choose the mode matching the question. For identity, redacted kubeconfig and
credential/authorization evidence, replay the synthetic example:

```bash
python3 scripts/review-identity.py --input tests/fixtures/identity-example.json --as-of 2026-11-05T12:01:00Z
```

Read [the identity contract](references/identity-evidence.md) before preparing
inputs. The report keeps source pointers, capture times and an input digest;
it does not repeat names, endpoints, credentials or server error bodies. A denied
checked read yields a pointer to that exact request, never an admin policy.

For the separate role/binding review:

Input contains Kubernetes `roles` and `bindings`, an exact `subject` (kind/name/namespace), and `snapshot_complete`. Roles use their Kubernetes kind, metadata and rules; roleRef resolution preserves Role namespace versus ClusterRole scope. The helper detects direct matching subjects, wildcard access, sensitive credential access and workload/impersonation/escalation paths. It does not expand group membership, aggregated ClusterRoles, admission policy or external identity systems. If any is relevant, completeness is false and a broader authorized access audit is required. The report does not claim a definitive authorization decision.

From this skill directory, replay the synthetic example (its timestamp is intentionally
fixed; it contains no account data):

```bash
python3 scripts/review-access.py --input tests/fixtures/example.json --as-of 2026-11-05T12:01:00Z
```

For current evidence, omit `--as-of`; it defaults to current UTC. Required common
fields: `schema: coreweave-evidence/v1`, `captured_at`, `context`, `namespace`,
`expected_context`, `expected_namespace`. The scope must agree and evidence must
be at most five minutes old. Explicit replay time is for testing historical fixtures,
not a way to make stale production evidence current.

Exit 0 / `reviewed` means the supplied assertions satisfy this bounded contract;
2 / `blocked` requires correction; 3 / `incomplete` requires more evidence. Read the
findings rather than relying only on exit status. Scripts never execute text from
inputs, call a cloud API or authorize a change. Fixture and package checks are
separate from model behavior and live compatibility.

- [Input contract and limitations](references/evidence-contract.md)
- [Skill blueprint and acceptance](docs/BLUEPRINT.md)
