# Operator portfolio decisions

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Current inventory: **12 skills / 12 existing eval packages** under
CW-PORTFOLIO-SEC-PERF-1 below. Earlier dated decisions retain their historical
inventory counts and evidence limits.

## Admission rule

A skill needs a distinct operator problem, explicit inputs and an actionable
output. A generic tutorial slot, static grade or file count does not establish
value. Supporting checks belong in an existing operator workflow when they do
not justify a separate trigger and acceptance contract. Per-skill issues remain
the source of acceptance status; this document records product decisions.

## 2026-11-30: retire the standalone hello-world slot

Decision authority: Jeremy Longshore's direction to focus the pack on GPU
operators rather than hello-world tutorials. Tracked in
[issue #15](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/15).

`coreweave-hello-world` was a bounded GPU smoke-test guide with a shared cost
helper, not a dedicated diagnostic or evaluated operator tool. Its useful
deadline, GPU execution, memory-failure and cleanup checks fit inside inference
deployment preflight. A separate tutorial trigger duplicated that workflow and
created another acceptance ticket without a distinct operating outcome.

The maintained destination is the
[inference preflight reference](../skills/coreweave-core-workflow-a/references/operator-notes.md#optional-bounded-gpu-runtime-check).
The standalone skill and its duplicate shared-cost files are removed. The
read-only [workload-health skill](../skills/coreweave-workload-health/SKILL.md)
continues to review existing evidence without launching a Job. No replacement
hello-world entrypoint or forwarding skill is shipped.

That decision left 25 skills and 11 eval packages. The existing eval
packages and all account, cost and secret boundaries remain required. The gate
also refuses reintroducing the retired entrypoint at the same inventory count.
The dated 26-skill receipt remains historical evidence; it is not rewritten to
claim a new validation run. Marketplace synchronization and artifact publication
require their own evidence.

Close #15 as a retirement decision after the focused PR is merged and its checks
pass. Its proposed implementation acceptance is not being declared complete.
Reopen only for a concrete GPU operator problem that inference preflight and
verify-only health cannot cover, with a distinct output and negative acceptance
cases. A first-deploy tutorial alone does not warrant restoring the slot.

The remaining skills still require individual value and acceptance review. This
decision neither approves the other tutorial-shaped guides nor closes their
issues by association.

## 2026-11-30: consolidate staging and cost preflight

The maintained inventory is now 23 skills and 11 eval packages. Two supporting
guides overlapped existing operator outcomes; neither justified a separate
entrypoint or acceptance track. This implements the owner's direction to favor
useful GPU operations over a tutorial-slot taxonomy.

| Retired entrypoint | Preserved material and destination | Reason / issue |
| --- | --- | --- |
| `coreweave-local-dev-loop` | [Inference preflight: local-to-staging review](../skills/coreweave-core-workflow-a/references/operator-notes.md#local-to-staging-evidence-review) | Image/overlay review duplicates inference release preparation. Its read-only classification contradicted its apply example, and it lacked the shared cost gate. [#16](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/16) |
| `coreweave-cost-tuning` | [GPU cost review: capacity, contracts and experiments](../skills/coreweave-gpu-cost-leak-hunter/references/capacity-review.md) | Contract and right-sizing review belongs with supplied cost findings. The guide promised a cost-review script it did not ship. [#27](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/27) |

The staging material now sits inside the existing cost-gated inference workflow.
Cost review remains read-only; its shipped ranker accepts the existing finding
schema and does not authorize benchmarks, scaling or commitments. The cost-plan
agent preloads the retained cost operator and provisioning reviewer; its tools
are unchanged. The cost eval's obsolete sibling comparison is removed, while all
criteria and cases remain. No automatic alias, forwarding skill or new generic
helper replaces either guide.

Close #16 and #27 as consolidated/retired after their merged PR and required
checks are verified. This does not complete their old implementation acceptance
by assertion. Reopen only for a concrete missing operator outcome, distinct
inputs/outputs and negative acceptance that the maintained destinations cannot
cover. All other skill acceptance issues remain independent.

## 2026-12-01: consolidate installation/authentication into access review

The maintained inventory is 22 skills and 11 eval packages. A separate installation
entrypoint duplicated the access operator's identity, scope and least-privilege
preconditions. Its useful outcome is access-failure diagnosis before a GPU
operation, not another first-connection tutorial.

`coreweave-install-auth` is retired into
[the RBAC identity/credential review](../skills/coreweave-enterprise-rbac/references/identity-evidence.md).
The retained skill adds an original offline helper, redacted structured inputs,
synthetic positive and negative fixture cases and corresponding eval cases. It distinguishes native
context/namespace/endpoint mismatch, supplied credential expiry/revocation,
ambiguous 403s and matched authorization decisions. It never executes credential
plugins, reads input credential-file references, calls an account or grants access.
A permission request points only to the approved diagnostic read.

The original CW-S01 blueprint remains recoverable from Git; its requirement trace
is retained in the access reference. All existing RBAC fixtures/criteria and all
28 existing skill scripts are unchanged. The 11 eval packages remain; model
judgments and live/platform/runtime enforcement are not claimed by offline checks.
No automatic alias, forwarding skill or replacement tutorial entrypoint is added.

Close [#14](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/14)
as consolidated/retired only after its focused PR merges with required checks.
This does not mark its old live/model acceptance complete. Reopen for a concrete
missing operator outcome with distinct inputs, output and negative acceptance
that the maintained access operator cannot cover. The retained RBAC acceptance
issue remains independent; the older eight-operator scope proposal and marketplace
release/intake requirements are not settled by this inventory change.

## 2026-12-01: consolidate generic SDK patterns into inference review

This decision leaves 21 maintained skills and 11 eval packages. The standalone
`coreweave-sdk-patterns` guide offered general adapter advice without a distinct
GPU operator result, executable adapter or dedicated eval. Its useful supporting
checks belong in the release workflow that depends on those clients.

The maintained destination is [inference client and collection review](../skills/coreweave-core-workflow-a/references/client-boundaries.md).
It preserves interface selection, endpoint/credential boundaries, deadlines,
bounded retries, sanitized typed errors and complete collection rules. It also
retains the CW-S04 requirement trace and immutable original design link. Current
public client/API documentation is referenced; no proprietary skills were copied.

No new adapter, helper or forwarding skill is shipped. The inference helper does
not implement transport, pagination or retries; its existing eval does not prove
those behaviors. All existing skill scripts, agents and 11 eval specs are
byte-identical. The dated 26-skill receipt stays historical. Runtime, model and
live acceptance are not declared complete by moving this guidance.

Close [#17](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/17)
as consolidated/retired only after the focused PR merges with required checks.
Reopen for a concrete missing GPU operating outcome with distinct inputs, output
and negative acceptance that the maintained inference workflow cannot cover.
The inference acceptance issue remains open independently. The older portfolio
scope decision, remaining per-skill designs/implementation and marketplace
integration are not resolved by this consolidation.

## 2026-12-01: consolidate error routing and support evidence into incidents

This decision leaves 19 maintained skills and 11 eval packages. Error routing
and a scoped escalation packet are existing incident outcomes. Common-errors and
debug-bundle added generic entrypoints without helpers or dedicated evals;
keeping useful material in the incident workflow avoids parallel acceptance tracks.

| Retired entrypoint | Maintained destination | Issue |
| --- | --- | --- |
| `coreweave-common-errors` | [Pod failure evidence](../skills/coreweave-incident-runbook/references/pod-triage.md), original offline triage helper and fixtures | [#20](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/20) |
| `coreweave-debug-bundle` | [Scoped support packet](../skills/coreweave-incident-runbook/references/support-evidence.md), including manifest, filename/content review, path/symlink boundaries, missing sources, no automatic upload and retention | [#21](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/21) |

CW-S07/CW-S08 requirements and immutable original designs remain traceable. The
new triage helper distinguishes supported host-memory termination and reported
CUDA allocation signals, checks Pod/container/attempt/date scope, and preserves
unknown root cause and health. It never resets, restarts, drains or grants access.
The original incident timeline/recovery helper is unchanged, and all original
eval cases/criteria remain. New cases are specifications with deterministic
fixture evidence, not model judgments. All other eval packages are unchanged.

The support reference is manual review guidance. No archive builder, sanitizer,
collector or uploader replaces the old guide; its original archive-canary and
automated path-enforcement acceptance is NOT RUN. A triage pass does not establish
packet sanitization, recovery or authorization to share evidence. No forwarding
skills are added. The dated receipt remains historical.

Close #20/#21 as consolidated/retired only after the focused PR merges with
required checks, preserving destinations and these limits. Reopen either for a
concrete missing GPU operating outcome with distinct inputs, output and negative
acceptance that the maintained incident operator cannot cover. Incident #30
remains open independently; original scope/design requirements and marketplace
integration are not completed by this decision.

## 2026-12-01: consolidate workload promotion phases

This decision leaves 16 maintained skills and 11 eval packages. Production-checklist,
deploy-integration and multi-env-setup describe phases of an existing workload
launch/release, not separate GPU operations. None has a dedicated eval. Retain
the useful checks where the operator chooses and accepts the workload change.

| Retired entrypoint | Maintained destination | Issue |
| --- | --- | --- |
| `coreweave-prod-checklist` | [Inference promotion evidence](../skills/coreweave-core-workflow-a/references/promotion-review.md) and [training preflight](../skills/coreweave-core-workflow-b/references/promotion-boundaries.md) | [#23](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/23) |
| `coreweave-deploy-integration` | The same promotion references: exact rendered artifacts, manager/ownership, capacity/surge, workload acceptance and recovery | [#25](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/25) |
| `coreweave-multi-env-setup` | The same promotion references: explicit environment/identity/data/budget matrix, no default fallback and no production-credential reuse in staging | [#28](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/28) |

CW-S10/CW-S12/CW-S15 requirement traces and immutable original designs remain in
the inference reference. Training has self-contained installed preflight material.
These are manual review rules, not a new executor, evidence aggregator or
isolation controller. A stale or wrong-revision result, failed critical gate,
wrong target, missing owner or unapproved cost cannot satisfy review. Original
model/runtime/live acceptance is NOT RUN, not inherited from another eval.

All retained helper bytes, all 11 eval specs and three agents are unchanged.
Only the two exact duplicate shared cost helpers/policy copies inside the retired
billable guides are removed. The canonical shared gate and all seven retained
billable-skill copies remain unchanged. The cost-copy registry drops the retired
entries and now fails before writing when a registered SKILL.md is absent; it
must not silently recreate a partial retired directory. No forwarding skills or
replacement tutorial slots are added; the dated receipt remains historical.

Close #23/#25/#28 as retired/consolidated only after the focused PR and final main
CI pass. Reopen for a concrete missing GPU operating outcome with distinct inputs,
output and negative acceptance that the maintained workflows cannot cover.
Inference #18, training #19 and CI #33 remain open independently. Original scope,
per-skill design/implementation and marketplace integration are not completed
by this decision. No account/provider, release, publish or mirror action occurs.

## 2026-12-01: deepen the telemetry operator

Retain `coreweave-observability`: checking whether GPU telemetry can be interpreted
is a distinct operator outcome before health and cost analysis. The maintained
inventory stays 16 skills; eval packages increase from 11 to 12. Four retained
guides still lack eval specs and require independent value/implementation review.

The original offline reviewer parses supplied native Prometheus range matrices
for one reviewed gauge, paired source timestamps and exporter-up observations.
It checks explicit metadata/unit/domain, datasource/resource/exporter identity,
assignment validity, time-grid/cardinality and sample-age boundaries. Empty,
failed, stale, foreign, duplicate, partial and non-finite data never becomes
reported zero. Per-GPU summaries do not hide gaps behind a global average.

A recent evaluation time is not source-sample freshness. Fresh Prometheus samples
still do not prove fresh DCGM measurement-cache state, physical health or savings.
Those remain unestablished. Field semantics/unit metadata and source provenance
are supplied contracts, not authenticated vendor claims. Shared/MIG, counters,
histograms, actual alert delivery and whole-platform health remain outside the
implemented helper; broader acceptance remains open in issue #29.

The skill gains a self-contained common module, native-response fixtures, eval
spec, detailed input/source reference, installed-skill and side-effect tests.
Its declared tools become Read/Python for the packaged helper; Python prefix
declarations are not a sandbox, and runtime enforcement remains unverified.
No connector, live collector, platform change, report uploader or new agent
permission is added. All 28 pre-existing
skill scripts, 11 original eval specs, three agents, shared policies and the
dated evidence receipt stay unchanged. Static/package/fixture evidence is
separate from model/runtime/live acceptance. No retirement closure, release,
provider/account execution or marketplace synchronization follows from this work.

## 2026-12-01: consolidate artifact and migration reviews

Maintainer decision under the owner's direction to remove tutorial/checklist
slots without losing useful GPU operator checks. Data movement and recovery are
real problems, but the separate `data-handling` and `upgrade-migration` guides
duplicate stages of model staging and workload promotion. Neither has its own
executable reviewer or eval spec. A second generic trigger does not add a distinct
operating result. This decision retires those two entrypoints; it does not retire
data integrity, checkpoint recovery or migration requirements.

| Retired skill / issue | Maintained destination | Preserved operator value |
| --- | --- | --- |
| `coreweave-data-handling` / [#31](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/31) | [CAIOS artifact boundaries](../skills/coreweave-caios-stage-model/references/artifact-boundaries.md) and [training data/checkpoint review](../skills/coreweave-core-workflow-b/references/checkpoint-data-boundaries.md) | Provenance/license, source/destination ownership, classification, trusted integrity, Pod/PVC access, retention and bounded cleanup. Unknown license, destination ownership or retention holds transfer approval. |
| `coreweave-upgrade-migration` / [#24](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/24) | [Inference compatibility/recovery](../skills/coreweave-core-workflow-a/references/migration-review.md) and [training runtime/checkpoint migration](../skills/coreweave-core-workflow-b/references/migration-review.md) | Current/target compatibility evidence, staged acceptance, separately costed replacement capacity, retained artifacts and honest rollback limits. Missing compatibility or irreversible conversion blocks a safe-to-upgrade verdict. |

Each installed destination is self-contained and linked from its skill. Original
CW-S18/CW-S11 designs remain pinned in Git and every REQ-1–5 has a destination and
explicit evidence limit. The new references add manual review, not an automated
transfer approval, compatibility solver or expanded helper evaluation. An existing
helper pass cannot override a missing license/retention/compatibility gate.

The upgrade guide's removed cost helper/policy are byte-identical duplicates of
the canonical shared files. Six retained billable workflows keep their existing
local gates; the sync registry no longer recreates a retired skill. Shared policy,
remaining Python helpers, all 12 eval packages and three agents are unchanged.
The inventory becomes **14 skills / 12 eval packages**, with twelve retirements in
total. Security basics and performance tuning still need their own value/depth
review and eval specs. The gate rejects either retired entrypoint even if another
operator is removed to keep the count unchanged.

Close #24/#31 as retired / not planned only after the source PR and required CI
pass. Do not mark their original implementation acceptance completed. Reopen
#31 for a concrete cross-workflow data-governance outcome that staging/training
cannot cover, with explicit input/output and negative cases. Reopen #24 for a
distinct compatibility/recovery analysis that the workload operators cannot
cover, with version-bound evidence and negative cases. A generic migration or
storage checklist alone does not justify another slot.

### Original v2 outcomes remain requirements

This is a current portfolio decision, not the final eight-operator scope approval
requested by Bead `claude-k1qr.3`. That decision, the missing historical pain
catalog mappings, named PRD/ARD deliverables and marketplace integration stay
open. The original outcome requirements must survive entrypoint consolidation:

| Original proposed operator | Current destination / remaining work |
| --- | --- |
| CKS bootstrap | CKS provisioning, RBAC and workload verification; original bootstrap PRD/ARD, first-workload and integration acceptance remain separate. |
| GPU node forensics | Retained node-forensics operator; original design/behavioral/live acceptance is not inferred from static grades. |
| Fabric diagnostics | Retained fabric operator; full original design and transport acceptance remain scoped requirements. |
| Distributed training launch | Training operator; original launch PRD/ARD and full rank/topology acceptance still need reconciliation. |
| Checkpoint and resume | Training recovery/data/migration references plus finite existing helper checks; original checkpoint implementation and restore acceptance remain incomplete. |
| Storage and data pipeline | CAIOS staging and training data boundaries; original pipeline design/implementation and broader data-flow enforcement remain incomplete. |
| Inference cold start | Inference preflight and its performance-review reference; original cold-start design and measured behavioral acceptance remain incomplete. |
| Cost and capacity | GPU cost/capacity operator; original financial/provenance and implementation acceptance remain separately evidenced. |

No original child task is closed by that mapping. No model/runtime/live test,
account operation, release, artifact publication or marketplace mirror update is
performed by this consolidation.

## 2026-12-01: consolidate security and performance guidance

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-PORTFOLIO-SEC-PERF-1 / portfolio and architecture decision |
| Schema / template | Local design envelope 1.0 / Blueprint Docs 3.0.0 |
| Status / authority | Maintainer consolidation decision under the owner's operator-value direction; implementation/closure gated by PR and final CI |
| Owner / reviewers | Jeremy Longshore, maintainer; automated gate evidence recorded separately, independent human/model/live acceptance unassigned |
| Generated / updated / review date | 2026-12-01 / 2026-12-01 / before reintroducing either entrypoint |
| Classification / sources | Public; issue contracts provided, base 27f5068 source verified, consolidation derived |
| Assumptions / unknowns | Supporting checks fit existing operator workflows; actual demand, runtime behavior and wider acceptance remain unknown |
| Related / supersession | Issues #22/#26 and retained #32/#18/#19; supersedes the earlier 14-skill placement of the two guides, preserving every original outcome requirement |

### Decision and migration

Security and comparable experiments matter to GPU operators. The two standalone
guides provide manual advice that belongs inside access and workload preflight;
neither has a distinct executable reviewer or eval contract. Keeping duplicate
entrypoints adds another trigger without another observed operating result.
Retire the standalone slots and retain their useful controls in installed,
self-contained references. No measured usage ranking or claim that the underlying
security/performance problems are solved supports this decision.

| Retired entrypoint / source contract | Maintained destination | Preserved value and unfinished acceptance |
| --- | --- | --- |
| `coreweave-security-basics` / CW-S09 / [#22](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/22) | [RBAC workload-security review](../skills/coreweave-enterprise-rbac/references/workload-security.md), under [#32](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/32) | Credential audiences, Pod/Secret/PVC privilege paths, privileged containers/hostPath/wildcards, actual network enforcement and disruption-aware policy proposals. The new reference is manual; no Pod manifest scanner, network test or comprehensive security verdict is implemented. |
| `coreweave-performance-tuning` / CW-S13 / [#26](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/26) | [Inference experiment review](../skills/coreweave-core-workflow-a/references/performance-review.md) and [training experiment review](../skills/coreweave-core-workflow-b/references/performance-review.md), under [#18](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/18)/[#19](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/issues/19) | Identity/window/metric comparability, confounders, quality and failed work, owner budget/stop conditions and cost-gated benchmarks. No benchmark runner, comparison calculator, speedup or savings verdict is added. |

All REQ-CW-S09-1–5 and REQ-CW-S13-1–5 have an explicit destination and evidence
limit. The original [security design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/27f506877dd9eb6e7f8f2dea5bfebfd9957c7c57/skills/coreweave-security-basics/docs/BLUEPRINT.md)
and [performance design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/27f506877dd9eb6e7f8f2dea5bfebfd9957c7c57/skills/coreweave-performance-tuning/docs/BLUEPRINT.md)
remain immutable in Git. Existing PRD/ARD, original eight-outcome scope approval,
missing historical Dxx mappings and model/runtime/live acceptance stay open.
This is entrypoint consolidation, not completion of the retired guides' tests.

### Implementation boundary and risks

The performance guide's removed policy/helper are exact canonical shared-file
duplicates. The five remaining billable workflows retain their local gates and
unchanged approval/teardown contract. The sync registry drops the retired name;
the inventory gate refuses either retired name even at the correct total count.
The access agent removes only the retired preload; its existing RBAC preload
exposes the supporting reference, and every tool, model and permission limit is
unchanged. No Skill/Agent invocation or new runtime capability is granted.

| Risk / inherent exposure | Control / evidence requirement | Residual exposure, trigger and owner |
| --- | --- | --- |
| RISK-CW-SP-1: drop meaningful security controls; high | CTRL-CW-SP-1: retain all CW-S09 IDs, negative cases and source pointers in the installed RBAC reference; verify local links and package contents | Actual manifest detection/enforcement remains unproved; maintainer reopens for a distinct evidence-backed reviewer |
| RISK-CW-SP-2: imply benchmark success from unrelated fixtures; high | CTRL-CW-SP-2: preserve CW-S13 comparability/unknown/cost controls and label manual acceptance separately; retained helpers/specs remain byte-identical | No observed performance or live spend result; workload owner supplies an authorized experiment and its proof |
| RISK-CW-SP-3: lose spend or reviewer boundaries; high | CTRL-CW-SP-3: verify canonical duplicate hashes, all remaining copies, and the agent's exact preload-only diff; no executor is added | Runtime enforcement remains unverified; maintainer reviews any later expanded execution scope |

No credential disclosure, unauthorized mutation or fabricated healthy/savings
verdict is acceptable. Owner approval for any future live action is separate
from this portfolio decision. Validation records source hashes, actual commands,
package contents and limits in `.cache/` and the PR; model behavior is NOT RUN.
The original dated `offline-results.json` remains unchanged.

### Closure and reopening

Close #22/#26 as **retired / not planned** only after the source PR and required
final CI pass, with migration comments and the retained issues left open. Do not
check off their original implementation/model/live acceptance as completed.
Reopen #22 for a distinct manifest/privilege/network review with concrete inputs,
outputs and negative cases beyond the access operator. Reopen #26 for a distinct,
version-bound experiment-comparison outcome with baseline/window/quality/cost
evidence that the workload operators cannot cover. Another generic checklist or
a static grade alone does not justify restoring a standalone slot.

This leaves **12 maintained operators / 12 existing eval packages**, fourteen
entrypoint retirements in total. The retained helpers and 12 eval specifications
are unchanged; their passing cases do not cover the moved manual controls. No
account call, billable action, release, package publication or marketplace mirror
write is part of this change.


## 2026-12-01: implement bounded Pod-field review within RBAC

CW-S19-POD-EVIDENCE extends the retained access operator after
CW-PORTFOLIO-SEC-PERF-1; it does not restore a standalone security-basics skill.
The [input contract](../skills/coreweave-enterprise-rbac/references/pod-security-evidence.md)
and skill blueprint identify the finite fields, evidence bounds and open work.
Native supplied Pod identity/time/completeness and declared privileged/host-access
fields now have an original offline reviewer and 47 synthetic expectations.
Model/runtime/live enforcement, complete tenant isolation, the broader access
matrix and original eight-outcome/design/release obligations remain open.

The existing role/binding and identity helper code, three original RBAC eval
criteria and 59 original case semantics are preserved. All other 11 eval specs,
three agents, canonical shared policies and historical receipt remain unchanged.
The new criterion/prompts are specifications, not behavioral passes. Isolated
CLI tests exercise source pointers, replay freshness, malformed input and denied
process/network/embedded-file effects without a real account or private corpus.

This adds one reviewer within an existing skill: inventory stays 12 skills and
12 eval packages, with twelve offline reviewer commands across nine workflows.
No credential, grant, resource creation, automatic policy correction, release,
package-version change or marketplace mirror update is authorized. Validation
receipts and exact source/fixture digests belong in `.cache/` and the PR; issue
#32 stays open for acceptance beyond the observed finite contract.
