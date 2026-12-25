# Declared Pod host-access evidence

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S19-POD-EVIDENCE / bounded input and review contract |
| Schema / template | Local design envelope 1.0 / Blueprint Docs 3.0.0 |
| Status / owner | Offline implementation for review; maintainer Jeremy Longshore |
| Reviewers / dates | Independent acceptance unassigned; created/updated 2026-12-01; review before changing scope |
| Classification / sources | Public; safety requirements provided, primary field references verified 2026-12-01, helper subset derived |
| Assumptions / unknowns | Owner supplies an approved redacted snapshot; source authenticity, live state and enforcement remain unknown |
| Related / supersession | Supporting [workload-security review](workload-security.md) and [skill blueprint](../docs/BLUEPRINT.md); no new skill or policy authority |

## Input and selection

`scripts/review-pod-security.py` reads one local JSON object using
`coreweave-evidence/v1`. It does not parse YAML, select a Pod automatically, load
kubeconfigs, open paths named inside the evidence, invoke commands or contact an
account. Prepare approved evidence in the private workflow before calling it.
The helper validates its consumed fields; it is not a complete Kubernetes schema
validator or a substitute for admission.

| Field | Required meaning |
| --- | --- |
| `context`, `namespace`, `expected_context`, `expected_namespace` | Supplied observed scope and the owner's explicit intended scope; labels do not authenticate the source. |
| `expected_pod_name`, `expected_pod_uid` | Exact owner-selected object identity. A recreated Pod with the same name and a different UID does not match. |
| `captured_at`, `snapshot_complete` | A timezone-aware capture time and a supplied completeness assertion. Neither proves authentic collection. |
| `pod` | One supplied native `apiVersion: v1`, `kind: Pod` JSON object, with metadata name/namespace/UID/resourceVersion and its specification. Lists and controller templates are outside this mode. |
| `pod.spec` | Application containers and any supplied init/ephemeral containers, Pod/container security contexts, host flags and volume declarations. Keep all three container categories when redacting. |

Evidence must be within the preceding five minutes, without future timestamps.
This is the helper's review policy, not a vendor guarantee. `--as-of` enables
honest historical replay; it cannot make stale production evidence current.
Inputs are limited to 4,000,000 bytes, 128 entries per container category and 512
volume entries. These are local processing bounds, not Kubernetes quotas.
Duplicate JSON keys, nonfinite numbers and unsupported consumed-field types are
refused. Missing recognized evidence remains incomplete; malformed contracts are
blocked. A positive declared risk still blocks a partial or stale snapshot.

## Finite checks and interpretation

The reviewer locates declared `securityContext.privileged` in regular, init and
ephemeral containers; Pod host-network/PID/IPC flags; and Pod/container Windows
`hostProcess`. True values require owner review. Missing/nil/false booleans do
not establish isolation, but are not invented positive host-access findings.

Non-null `volumes[*].hostPath` configuration is reported even if its declaration
is incomplete, unused or mounted read-only. Null is treated as unset. The finding
describes the supplied declaration, not proven effective access to a host path.
Never remove driver or device-plugin privileges automatically: a restriction can
disrupt GPU operations and needs its own owner, impact review and recovery plan.

Output uses fixed messages and JSON source pointers, normalized capture time,
an input digest, bounded coverage counts and explicit unverified areas. It does
not echo object names, UIDs, images, host paths, commands, environment values or
annotations. Keep the raw snapshot private; a hash is not an account attestation
or permission to share the input.

- `reviewed` / exit 0: the finite supplied-field contract passed. Security,
  isolation and compliance are **not established**.
- `blocked` / exit 2: a declared risk, mismatched scope/identity or malformed
  supported contract requires correction or separate review. No policy is applied.
- `incomplete` / exit 3: recognized evidence is missing, stale or partial, without
  a stronger blocking finding. Do not substitute a healthy verdict.

RBAC wildcards and subject-to-action paths still use the access reviewer and
human review. Credential/mount paths, capabilities, privilege escalation,
seccomp, admission and NetworkPolicy enforcement remain outside this helper.
Its findings do not establish the full CW-S09 or CW-S19 acceptance. The restricted
access agent cannot run the helper; its parent supplies approved results and the
selected reference without expanding the agent's tools.

## Offline verification and trace

From this installed skill directory, replay the synthetic example:

```bash
python3 scripts/review-pod-security.py \
  --input tests/fixtures/pod-security-example.json \
  --as-of 2026-11-05T12:01:00Z
```

The 47 fixture expectations in `pod-security-cases.json` cover each declared-risk
field, all container categories, false/nil values, identity/time/completeness
gaps and malformed/hostile input. Existing access/identity cases and criteria are
preserved. Extra CLI tests intercept process/network/file effects, check isolated
installation and exercise duplicate/deep/nonfinite/oversized input. Eval prompts
are specifications; model behavior is NOT RUN.

This adds bounded evidence for CW-S09 REQ-1/3/4/5 and CW-S19 REQ-1/4/5. The
subject-to-action matrix, broader privilege paths, manual/model/runtime/live and
release acceptance remain open in [issue #32](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/32).

Primary references checked 2026-12-01:

- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
  identifies the relevant Pod and container field paths and their false/nil cases.
  This helper is not a Pod Security Standards conformance implementation.
- [Kubernetes volume documentation](https://kubernetes.io/docs/concepts/storage/volumes/#hostpath)
  explains hostPath risks and read-only mount limits. No mount or policy test was run.

The input contract and processing bounds are **derived** controls; actual account
compatibility, source authenticity, enforcement and operating outcomes are
**unknown**. Billing, resource creation and policy application are **not applicable**
to this offline reviewer and are not authorized by its result.
