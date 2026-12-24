# Architecture: CKS infrastructure plan review

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S24-ARD / architecture and decisions |
| Schema / template | Repository evidence envelope 1.0 / Blueprint Docs 3.0.0 |
| Status | Implementation reconciliation for review; broader acceptance remains open |
| Owner / decision authority | Jeremy Longshore, maintainer; workload/platform owners authorize real operations |
| Reviewers | Technical/security acceptance reviewers unassigned |
| Generated / updated / review | 2026-12-02 / 2026-12-02 / before release or contract expansion |
| Classification | Public; synthetic/redacted local evidence only |
| Sources | SRC-S24-1–4 in PRD; observed helper contracts at source `bb442c6` |
| Assumptions | The authorized operator establishes scope, collection provenance and ownership outside the helper |
| Unknowns | Source authenticity, live compatibility, model behavior, actual demand and original D01–D10/D16 row mapping |
| Related artifacts | [PRD](PRD.md), [blueprint](docs/BLUEPRINT.md), [skill](SKILL.md), [eval specification](eval-spec.yaml), [acceptance issue #37](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/37) |
| Supersession | Additive reconciliation; no proposed blueprint criterion, historical design or retirement decision is silently replaced |

## ADR-CW-S24-1: keep review separate from collection and authority

**Decision: implemented offline boundary; broader design acceptance pending.**
Stakeholders are the evidence-supplying operator, workload/security owner and
maintainer. The operational viewpoint asks what these bytes support; the trust
viewpoint asks who may act. Neither viewpoint makes supplied assertions authentic.
The logical model is explicit file → bounded JSON reader → scope/time checks →
domain analysis → qualified JSON report → external owner decision. The process
does not silently collect missing observations or execute data as instructions.

Allow only create/no-op VPC, CKS cluster and supported NodePool manifest changes with the declared provider source/version. CoreWeave resources use 0.26.0 and Kubernetes manifests 2.38.0. Require named resource/zone/network settings. Resolve a computed cluster VPC ID only through a direct same-plan root VPC reference. Require NodePool v1alpha1, positive targetNodes, explicit instanceType, autoscaling false, prefill.enabled false and no targetRacks.

Rejected alternative: One stage planning a NodePool CRD against a cluster that does not exist, or blindly accepting every computed value. The consequence is a legitimate
incomplete result and a narrower supported interface rather than automatic repair.

## Components and workflow

| Component | Responsibility and correspondence |
| --- | --- |
| [SKILL.md](SKILL.md) | Trigger, operator workflow, permission declarations and human boundaries. |
| [reviewer](scripts/review-plan.py) | Domain checks and the observations described by REQ-CW-S24-2/-3. |
| [review_common.py](scripts/review_common.py) | Bounded input, JSON/time/report utilities; used by the domain reviewer without an account fallback. |
| [input contract](references/provisioning-contract.md) | Consumed data shape, supported assumptions and failure/unknown boundaries. |
| [PRD](PRD.md), [blueprint](docs/BLUEPRINT.md), [eval spec](eval-spec.yaml) | Existing requirement identities, broader acceptance and separately executable model criteria. |
| [Cost gate](references/cost-gate.md), [plan reviewer](scripts/review-cost-plan.py) | Separate exact-plan/cost inspection; an approval JSON is a receipt, not human authentication or execution permission. |

1. Use separate packaged Terraform roots for cluster/VPC and the later NodePool stage; the helper receives existing JSON only.
2. Bind each allowed resource to the reviewed provider pin and concrete desired configuration; keep the narrowly supported computed-ID exception separate from unknown settings.
3. Return inventory and blockers. Provider init/mock tests are separate development steps; real plan/apply/destroy need their own account scope and cost/ownership review.

Additional components, without new permissions:


- [Cluster/VPC Terraform root](assets/terraform/main.tf) and [NodePool root](assets/terraform/node-pool/main.tf): separate stages with provider locks and mock-only plan tests. No helper invokes them.

## ADR-CW-S24-2: explicit input and failure boundaries

One explicit regular JSON evidence file is bounded to 4,000,000 bytes. The shared
reader refuses nonregular files/final symlinks, over-limit reads and detected
replacement/change during reading; it is not an authenticated filesystem snapshot.
Duplicate keys and deep/structurally malformed consumed data are refused
without raw input echo. Numeric checks are specific to the documented analyzer;
this is not a complete platform schema or universal numeric validator. Fields containing paths, commands or URLs are data, not instructions
to open files, run processes or fetch accounts. A cost-plan file, where present,
has a separate 2,000,000-byte bound. These are local processing policies, not
vendor quotas or proof against every denial-of-service technique.

The evidence envelope is `coreweave-evidence/v1`. Intended/observed scope must
match; capture must be timezone-aware and within the preceding 300 seconds,
without a future timestamp. Explicit `--as-of` is for honest historical replay.
Nested evidence has only the additional age/identity checks in its specific
contract; envelope freshness cannot authenticate or refresh nested observations.

| Condition | Interpretation / response |
| --- | --- |
| Invalid JSON/file boundary or supported-field shape | Block; fixed error, no success claim or raw-input echo. |
| Wrong explicit target or positive bounded risk | Block; do not choose another resource or widen permissions. |
| Missing/stale/partial or unsupported recognized evidence | Incomplete where specified; request approved evidence instead of inventing zero/healthy. |
| Complete supported assertions | Reviewed only within this contract; output includes findings/observations and input digest for parsed evidence. |
| Host or model contradicts a safety boundary | Reject the unsupported action, preserve the discrepancy and reopen acceptance. |

Exit codes are reviewed 0, blocked 2 and incomplete 3. Multiple findings can
coexist; a blocker takes precedence over incomplete. A digest binds the bytes
read, not their author, account, collection provenance or truth.

## ADR-CW-S24-3: permissions and composition stay separate

Current skill declaration: `Read, Write, Edit, Bash(python3:*), Grep`. This is an observed static declaration,
not proof of runtime enforcement. Execute only packaged helpers with reviewed
arguments; a Python or kubectl prefix is broader than this helper's authority.
Local report creation/editing, where allowed by the skill, cannot authorize a
platform change. No tool grant is added by these requirements/design records.

Infrastructure owners establish cluster readiness and trusted private access before a separately reviewed NodePool plan. No downstream account call is made by this reviewer.

Before any real creation/transfer/deployment, use the installed [cost gate](references/cost-gate.md) and cost-plan helper: exact resource/target and artifact digest, GPU type/count, owner-supplied hourly rates/duration, other charges and bounded teardown. Unknown prices or changed artifacts stop execution. A JSON approval receipt cannot authenticate a human; trusted-channel confirmation and ownership checks remain external. No account command is run by this documentation change.

## Coverage, gaps and recovery

| Local fixture inventory | Evidence class |
| --- | --- |
| [cases.json](tests/fixtures/cases.json) | 19 deterministic case expectations; these are fixtures, not completed model evaluations. |

Fixture IDs/status expectations in the PRD trace to TEST-CW-S24-1–4. Repository
CLI/input-boundary and isolated-skill checks plus the pack validator support
TEST-CW-S24-4/-5; they do not validate every shell command or sandbox the host.
Run the mandatory checks in the repository's CONTRIBUTING guide and retain
source-bound results under `.cache/`. The model-judged eval specification needs
an approved backend/data/spend path and actual recorded outputs; package integrity
or fixture replay cannot pass those judgments.

The helper neither runs Terraform nor authenticates plan/provider/state ownership. It enumerates actions but accepts only initial create/no-op; updates, replacements and deletes need another design. Template mock tests do not prove authentication, zone capacity, private access, CIDR non-overlap, CRD availability or safe account teardown. Normal plan can contact an account even without refresh.

**RISK-CW-S24-ARD-1:** a caller may mistake reviewed assertions for a broad safety
verdict. Controls are explicit findings, the PRD requirements and the limits above;
residual live/model/provenance exposure remains open, owned by the maintainer for
review before release. There is no accepted waiver. Roll back source through a
normal reviewed revert/fix, retaining the prior tested source/artifact and receipts.
The helper mutates no account state; actual infrastructure/data recovery is a
separate owner-authorized procedure. These docs do not create a release or migration.

## Installed reference map

- [evidence contract](references/evidence-contract.md)
- [provisioning contract](references/provisioning-contract.md)

Reference dates/version claims remain those in the named source register; this
architecture reconciliation is not fresh verification of every external endpoint.
Historical manual requirements remain open where the helper has no corresponding
parser, runtime or live acceptance evidence.
