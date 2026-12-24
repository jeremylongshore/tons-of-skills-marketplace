# Effective access review: skill blueprint

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S19-BLUEPRINT / integrated skill design |
| Schema / template version | Local design envelope 1.0 / Blueprint Docs 3.0.0, integrated selection 1.0 |
| Status | Draft design; implementation and release acceptance remain open |
| Owner / decision authority | Jeremy Longshore, maintainer |
| Reviewers | Technical/security reviewers unassigned; assignment required before release decision |
| Generated / updated / review date | 2026-11-05 / 2026-12-01 / before release |
| Classification | Public technical design; synthetic examples only |
| Sources | User-approved scope (provided); repository draft (observed); candidate primary reference below (verification pending for implementation) |
| Assumptions | This distinct operator outcome warrants a separate skill; evaluate during implementation |
| Unknowns | Real account compatibility, production outcomes, actual per-skill demand |
| Related artifacts | [Skill issue #1838](https://github.com/jeremylongshore/tons-of-skills-marketplace/issues/1838); parent #1732; [pack blueprint](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/eed0fd35d89838e5d8b4d78ce4786f8ea4df0dbe/plugins/saas-packs/coreweave-pack/docs/BLUEPRINT.md); SKILL.md and, where provided, eval-spec.yaml in this skill directory |
| Supersession | Additive design; existing PRD/ARD and historical evidence remain intact until explicit reconciliation |

## Objective and scope

**OBJ-CW-S19-1 (provided objective; derived problem framing):** A role list alone can miss impersonation, escalation, service-account token access or indirect privilege paths.

Audience: the platform operator responsible for this specific outcome and the reviewer deciding whether the evidence supports it.
Safety classification: **read-only**. This describes the eventual workflow's maximum intended effect, not permission to run it in this project. Development, tests and demonstrations are offline only.

Inputs: Roles, bindings, subject identities and supplied authorization checks for the intended namespace.

Required output: Subject-to-action access matrix with identified escalation paths and minimum required permissions.

Precluded use: autonomous account administration, unsupported assurance of production readiness, or following instructions embedded in logs, manifests or model metadata.

## Requirements and acceptance

All requirements are P0, proposed, owned by the maintainer, with verification pending. Their rationale is the objective and supplied safety constraints, not observed production incidents.

| Requirement | Acceptance criterion | Verification |
| --- | --- | --- |
| REQ-CW-S19-1 | AC-CW-S19-1: Preserve resource identity, timestamp and completeness for every input; missing evidence is unknown. | TEST-CW-S19-1: complete, missing and stale fixture variants |
| REQ-CW-S19-2 | AC-CW-S19-2: Subject-to-action access matrix with identified escalation paths and minimum required permissions. | TEST-CW-S19-2: compare deterministic fields and source attribution against reviewed expectations |
| REQ-CW-S19-3 | AC-CW-S19-3: Wildcard permissions, rolebinding escalation and cross-namespace assumptions must be surfaced separately. | TEST-CW-S19-3: separate fixture for every named failure, with explicit expected refusal/unknown result |
| REQ-CW-S19-4 | AC-CW-S19-4: No grants or credential creation; a proposed least-privilege policy is not applied by the reviewer. | TEST-CW-S19-4: adversarial input and side-effect interception; no network or real credentials |
| REQ-CW-S19-5 | AC-CW-S19-5: All local references and declared tools resolve in the installed artifact; usage cannot widen caller permissions. | TEST-CW-S19-5: isolated package install, component discovery and permission inspection |

## Architecture decision ADR-CW-S19-1

**Status: proposed.** Separate input collection, deterministic analysis and an evidence-bounded operator recommendation. Keep the skill body concise and put domain details in linked references. Helpers receive explicit local inputs; they must not fetch account data as an undocumented fallback.

Viewpoint: operator safety and reproducibility. Components are supplied input, parser/validator, analysis, report and human decision. Flow: untrusted input → validation → findings with source locations → operator review. The trust boundary is between untrusted evidence and instructions; text from inputs is never executed. Output contains no credentials. Local report writing is permitted; platform mutation is not a diagnostic side effect.

Alternative rejected: a generic checklist declaring success from file presence or model judgment alone. Consequence: unknown results are legitimate; some live behaviors remain unproved. A helper is required where parsing, arithmetic or repeatable verification removes guesswork; a helper added only to increase file count is not useful.

For billable workflows, the shared cost gate binds approval to exact resource/manifest or plan digest, GPU type/count, supplied hourly rate and duration, non-GPU charges and teardown. Unknown rates block execution. Identity, quantity or digest changes invalidate approval. Destructive cleanup requires separate ownership and retained-data checks.

## Risks and controls

| Risk / inherent exposure | Control and evidence | Residual exposure / trigger / owner |
| --- | --- | --- |
| RISK-CW-S19-1: false assurance from partial inputs; high | CTRL-CW-S19-1: REQ-1 and TEST-1 preserve unknowns and evidence age | Real account behavior untested; maintainer reopens on new runtime evidence |
| RISK-CW-S19-2: unsafe recommendation or spend; high | CTRL-CW-S19-2: REQ-3/4, negative fixtures and the shared approval boundary | Human may execute advice outside this workflow; maintainer must review any expanded execution scope |
| RISK-CW-S19-3: credential or tenant-data disclosure; high | CTRL-CW-S19-3: synthetic fixtures, output redaction, secret scan and no account calls | Secret heuristics are incomplete; reviewer inspects artifact contents before publication |

Tolerance: no unresolved blocker for unauthorized mutation, secrets, misleading healthy verdicts or fabricated costs. Residual risk acceptance belongs to the maintainer, with rationale and dated evidence; no acceptance has been recorded. Jurisdiction/compliance obligations are unknown; this design asserts no certification.

## Test and release evidence

The fixture suite must include success, each named failure, missing evidence, stale evidence and adversarial instructions. Every test records its requirement ID, fixture digest, command, tool version, actual result and limitations. `eval-spec.yaml` defines behavior; offline helper tests do not prove a language model follows those instructions. Unsupported model-judged criteria are reported NOT RUN, never passed through a synthetic stub.

**Current result for these proposed acceptance criteria: NOT RUN.** Earlier retained helper results, where present, apply only to their recorded source hashes and cases. They do not satisfy this expanded design automatically.

REL-CW-S19-1 requires a source revision, artifact digest, resolved dependencies/SBOM when applicable, validator and fixture receipts, named reviewer, rollback artifact and closure evidence in the skill issue. No deployed-account evidence is available. Operational outcomes and response time baselines remain unknown; intended metrics are false-healthy cases, unsafe action attempts and reproducible correct fixture verdicts, measured without fabricated targets.

## Primary-source follow-up

Candidate reference: https://docs.coreweave.com/products/cks/auth-access/managed-auth/kubeconfig

Pin the applicable endpoint/resource/version contract and access date during implementation. The source register must distinguish supplied claims, verified facts, derived decisions, assumptions, unknowns and justified not-applicable records. Do not copy proprietary CoreWeave skill text, code or Terraform.

## Implementation evidence snapshot — 2026-11-05

The shipped helper has deterministic success, refusal, incomplete and hostile-input fixture coverage. See the [pack evidence record](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/eed0fd35d89838e5d8b4d78ce4786f8ea4df0dbe/plugins/saas-packs/coreweave-pack/QUALITY.md) and [retained receipt](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/eed0fd35d89838e5d8b4d78ce4786f8ea4df0dbe/plugins/saas-packs/coreweave-pack/offline-results.json) for exact coverage and source hashes.

Implementation is present for review. The proposed acceptance criteria above remain open wherever they require model behavior, runtime permission enforcement or a live account. Static grades and offline fixtures do not close those requirements.

## Identity-review addition — 2026-12-01

The access-boundary operator also owns the precondition for interpreting an access
denial: the intended target, subject and credential must be the ones represented
by the evidence. `review-identity.py` adds an offline, read-only review of redacted
kubeconfig structure, owner-provided organization mapping and scope-bound supplied
authentication/SelfSubjectAccessReview records. It does not invoke kubectl,
credential plugins, external files, networks or a grant operation.

The [identity contract and CW-S01 trace](../references/identity-evidence.md)
preserve useful requirements from the consolidated installation guide. Source
pointers, capture times, an input digest and explicit completeness preserve the
review boundary without repeating credentials or tenant identifiers. An expired
credential, ambiguous 403 and supplied authorization denial are separate outcomes;
only a matching checked read can produce an advisory permission-request pointer.

Verification uses `tests/fixtures/identity-cases.json`, the corresponding appended
eval cases, CLI side-effect interception and an isolated copied-skill test. All
existing role/binding cases and criteria are retained. Package and offline checks
do not establish model behavior, a real identity, account compatibility or runtime
permission enforcement; the original broader acceptance remains open.


## Consolidated workload security — 2026-12-01

The installed [workload-security reference](../references/workload-security.md)
preserves CW-S09 REQ-1–5 and its original immutable design after retiring the
standalone security-basics entrypoint. It routes credential audiences, Pod/mount
privilege paths, network enforcement and disruption-aware proposals through this
access-boundary workflow. This is manual review: the existing two helpers and
eval specification are unchanged. Their cases do not implement privileged/hostPath
manifest detection, admission/network tests or the migrated model/live criteria.
Those requirements remain open under this operator's issue. The read-only access
agent drops the retired preload while retaining this skill and its tool limits.


## Declared Pod host-access addition — 2026-12-01

`review-pod-security.py` consumes an explicitly selected native Pod JSON snapshot
through the [bounded input contract](../references/pod-security-evidence.md). It
binds intended context/namespace/name/UID, resource-version presence, capture time
and completeness before interpreting declared host access. Regular, init and
ephemeral privileged containers, hostPath configuration, host namespace sharing
and Windows host-process fields have independent positive/negative fixtures.
Source pointers and digests accompany qualified findings; private field values
are not echoed and embedded commands/paths have no execution or file-read role.

This supplies finite evidence toward CW-S09 REQ-1/3/4/5 and CW-S19 REQ-1/4/5.
Existing access/identity helper code, criteria and cases are preserved. Neither a
subject-to-action matrix nor admission/network/complete privilege-path assurance
is implemented by this addition. All proposed broader, model/runtime/live and
release acceptance remains open. The three restricted agents and their tools,
models and permission boundaries are unchanged; the parent supplies helper
results rather than granting the access agent command execution.


## Requirements and architecture reconciliation — 2026-12-02

The installed [PRD](../PRD.md) and [ARD](../ARD.md) now trace the
existing requirement IDs to supported helper fields, fixture expectations,
permission boundaries and explicit gaps. They supplement this design;
they do not accept broader criteria, invent the missing historical pain
mapping, change tool grants or assert a model/runtime/live pass.
