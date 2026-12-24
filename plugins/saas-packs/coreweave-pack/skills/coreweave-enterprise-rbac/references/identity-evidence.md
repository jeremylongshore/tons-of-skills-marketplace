# Identity and access-failure evidence

Community-contributed; not affiliated with or endorsed by CoreWeave, Inc.

Use this mode to separate a wrong target, a credential problem and a supplied
authorization decision before a GPU operator requests broader access. It replaces
the installation tutorial's separate entrypoint. It does not install tools,
download a kubeconfig, obtain a token or query an account.

## Input boundary

Supply one JSON object using `coreweave-evidence/v1`. Start from the packaged
`tests/fixtures/identity-example.json`; it contains only synthetic names, a
reserved `.invalid` endpoint and the literal `REDACTED` token marker. Do not feed
an original credential-bearing kubeconfig to this helper or convert it by running
kubectl against an untrusted configuration. Inspect/redact selected material in
the approved private workflow first. This helper reads JSON only, not YAML.

| Input | Required meaning |
| --- | --- |
| `captured_at`, `snapshot_complete` | UTC collection time and the supplied snapshot's completeness assertion. |
| `context`, `namespace`, `organization` and corresponding `expected_` fields | Observed/supplied target mapping versus the owner's explicit scope. Names do not independently prove organization ownership. |
| `expected_server`, `expected_subject` | Exact approved HTTPS endpoint and subject from the access request. |
| `credential_ref` | Non-secret private record label binding the redacted configuration and both evidence records. Never use the token itself. |
| `kubeconfig` | Redacted native JSON structure: `apiVersion`, `kind`, `current-context`, `contexts`, `clusters`, `users`. Referenced entries must exist uniquely. |
| `namespace_override` | Optional explicitly selected namespace override. Without it, the context namespace or Kubernetes' `default` applies. |
| `credential_expires_at`, `credential_revoked` | Optional supplied credential metadata, associated with that same record. A future expiry or a false revocation flag does not prove authentication. |
| `authentication` | Supplied identity-check result with `captured_at`, `context`, `server`, `subject`, `credential_ref`, and `state` (`authenticated`, `unauthenticated`, `unknown`). |
| `requested_permission` | Exactly `namespace`, `verb`, `group`, `resource`: the owner-approved namespaced diagnostic read. |
| `authorization` | The same record bindings/capture time plus `review`, an existing `authorization.k8s.io/v1` SelfSubjectAccessReview response. Its resource attributes must exactly match the requested read. |
| `http_status` | Optional observed status. It cannot substitute for the identity/authorization records. |

Each snapshot and nested result must be no more than five minutes old at review,
without future timestamps. This is the pack's bounded evidence contract, not a
provider freshness guarantee. Use actual UTC by default; `--as-of` is for honest
historical fixture replay, never for making old production evidence current.

The supported permission subset is `get`, `list` or `watch` on core `pods`,
`events`, `resourcequotas`, `persistentvolumeclaims`, or apps `deployments` and
`replicasets`, in the exact approved namespace. Secrets, cluster-wide requests,
subresources, wildcard groups and writes need separate review. This restriction
limits an advisory permission request; the helper does not grant or exercise it.

## Interpretation and refusal

- Wrong context, effective namespace, endpoint, organization assertion, subject,
  credential association or reviewed action blocks that scope. Missing evidence
  and stale results remain unconfirmed; they do not become an allowed read.
- The helper inspects credential structure without invoking plugins or opening
  file references. `exec`, legacy `auth-provider`, credential/trust paths,
  impersonation, unredacted credentials, TLS bypass/name overrides and proxy configuration are refused or
  referred for separate review. It does not load client libraries or merge other
  kubeconfig files. Custom CA metadata is a trust-path question, not an instruction
  to remove a certificate setting automatically.
- An expired/revoked supplied credential is separate from permission denial.
  A bare 403 remains ambiguous. A 401 prompts authentication-method/endpoint
  review rather than a claim that a Managed Auth token merely expired.
- A fresh, matching identity record plus a matching structured access decision
  permits only a qualified observation about that supplied decision. Evaluation
  errors, malformed booleans or contradictory allowed/denied flags do not pass.
  No model interpretation of an error message supplies the missing proof.
  An allowed decision paired with a 403 remains a conflict; other failed or
  redirected requests also need explanation. Do not treat an access-review
  result as proof that a separate request succeeded.
- For a supported read not allowed by that decision, the report points to
  `/requested_permission`, says namespace-only and sets `apply: false`. Ask the
  appropriate owner to review that action; never request edit/admin as a shortcut.
  An IAM policy, Kubernetes role and service-account token are distinct mechanisms.

Reports contain an input digest, normalized capture times and source pointers,
not raw names, endpoints, plugin commands, tokens or error bodies. Keep the
underlying snapshot private. A digest and caller-supplied labels do not authenticate
the records, prove actual organization ownership, or establish a live identity.
`reviewed` / exit 0 means only that the supplied bounded contract passed;
`blocked` / 2 requires correction and `incomplete` / 3 requires more evidence.
No account, grant, workload, credential renewal or GPU spend is authorized.

## Source register

Primary documentation checked 2026-12-01; no live account checked. These original
instructions and scripts do not copy CoreWeave's proprietary skills.

- [CoreWeave Managed Auth kubeconfig](https://docs.coreweave.com/products/cks/auth-access/managed-auth/kubeconfig):
  the generated file embeds an API access token. The managed endpoint can return
  403 for token failures or denied actions; its public trust path differs from
  direct API-server/proxy authentication. Use the Console-generated file and the
  documented method for the actual path rather than guessing endpoints or roles.
- [Kubernetes kubeconfig trust warning](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/):
  untrusted configurations can expose files or execute code; context selection
  and namespace defaults must be explicit.
- [Kubernetes credential plugins](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#client-go-credential-plugins):
  `user.exec` is executable configuration, not a passive identity assertion.
- [Kubeconfig field reference](https://kubernetes.io/docs/reference/config-api/kubeconfig.v1/):
  impersonation and TLS certificate-name settings can alter the identity/trust
  boundary even when the context label remains unchanged.
- [Kubernetes access checks](https://kubernetes.io/docs/reference/access-authn-authz/authorization/#checking-api-access):
  `auth can-i` uses SelfSubjectAccessReview. An impersonation error or a failed
  review request is not the requested subject's access decision.

## Migrated CW-S01 trace

The [original standalone design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/b7c1df3ff74371198af38a4676729facdb4315e0/skills/coreweave-install-auth/docs/BLUEPRINT.md)
remains historical evidence. Consolidation does not declare its proposed live or
model acceptance complete. The retained operator adds these deterministic checks:

| Original requirement | Added evidence |
| --- | --- |
| REQ-CW-S01-1: identity/time/completeness | Source pointers and capture times; scope, stale, future, partial and missing fixture cases. |
| REQ-CW-S01-2: mismatch/minimum request/no secrets | Exact target/action checks; `identity-denied` emits only the bounded request pointer; secret-bearing cases never echo input values. |
| REQ-CW-S01-3: mismatch/expired versus forbidden | Native-context, expired-403, bare-403, denied and wrong-subject/action cases. |
| REQ-CW-S01-4: untrusted exec without effects | Exec/provider/file cases; actual CLI tests intercept file, network and process operations. |
| REQ-CW-S01-5: installed resources/permission limits | Isolated copied-skill CLI test, installed-reference gate and package inspection. Runtime caller permission enforcement remains unverified. |

All original role/binding fixtures and eval criteria remain. Added eval cases are
specifications; model-judged behavior is NOT RUN. The retained RBAC skill's broader
acceptance, indirect membership/aggregation and real platform behavior remain open.
