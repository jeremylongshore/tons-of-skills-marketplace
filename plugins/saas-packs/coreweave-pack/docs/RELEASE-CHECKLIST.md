# CoreWeave operator pack v2: release checklist and definition of done

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Record | Value |
| --- | --- |
| Document ID / type | CW-RELEASE-AT-PLAN / release plan and acceptance checklist |
| Owner / decision authority | Jeremy Longshore, maintainer |
| Date / status | 2026-12-02 / preflight in progress; no publication |
| Source requirement | Bead `claude-k1qr.4`; [integration umbrella #1732](https://github.com/jeremylongshore/tons-of-skills-marketplace/issues/1732) |
| Technical authorities | [Pack blueprint](BLUEPRINT.md), [portfolio](PORTFOLIO.md), [development checks](../CONTRIBUTING.md), [evidence limits](../QUALITY.md) |

This document completes the checklist-writing artifact. It does not complete
the product, change versions, authorize account access, run paid evaluations,
publish an artifact, or waive an unresolved requirement. Individual issues own
implementation acceptance. A source merge, static A grade, fixture pass,
behavioral pass, marketplace sync and published release are different states.

## Establish the candidate

Record the repository, full default-branch SHA and tree, UTC time, tool versions,
proposed package/display versions and exact artifacts. Fetch without pruning
unrelated work, compare local/remote state, and preserve dirty trees, stashes and
unfinished branches. Resolve release-relevant approved PRs and security fixes
before presenting a candidate. Unknown remote state is inconclusive.

The current source snapshot has 12 skills and 12 eval packages, after fourteen
documented consolidations. This count is not approval of every retained slot or
the final v2 portfolio. Reconcile the older eight-operator proposal and the
later five-upgrade/three-gap scope with the owner before declaring scope locked.
Retirement requires a reason, maintained destination and reopening condition;
the inventory guard must agree. Do not add filler to meet a count.

## Gate A: deterministic source and artifact checks

Use the versions pinned in `requirements-dev.txt` and `tools/setup.sh`. Setup
downloads tools; the checks below need no CoreWeave credentials or model API.
Run from the repository root in the supported Linux/Python/Node environment:

```bash
set -e
.venv/bin/python -m pip install --only-binary=:all: -r requirements-dev.txt
tools/setup.sh
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python -m pytest -q tests
.venv/bin/python tools/validate-pack.py --report .cache/release-validation.json
npm pack --dry-run --ignore-scripts --json > .cache/release-package-inventory.json
```

Retain the actual stdout/exit codes, source/tree identity and tool versions. The
pack gate covers canonical marketplace metadata, local/isolated references,
agent preloads, shared cost/evidence copies, all registered eval packages,
offline contract replays and Git-history/working-tree gitleaks. Verify its
inventory matches the proposed artifact. Do not describe a package dry-run as a
published tarball or Terraform's normal provider plan as an offline test.

The original checklist requirement names **zero marketplace errors and 90+ per
skill**. Record each actual score and the grading authority. That score threshold
cannot replace useful behavior or override a later ratified rubric decision;
resolve any policy conflict explicitly. Do not hand-edit grades or weaken the
validator. Missing tooling, a skipped applicable check or an unbound receipt
cannot pass this gate.

## Gate B: requirements, references and safety

For every retained skill, inspect its **PRD.md, ARD.md, references and
eval-spec.yaml**, with requirements traced to operator pains and tests. A
blueprint is useful evidence but does not silently replace those named v2
deliverables. Retired skills use their accepted retirement record instead.

References need their source, access date, applicable version and supported
claim. Resolve `[UNVERIFIED]` items or retain an explicit, dated, scoped owner
risk decision where the governing policy permits one. Unassigned review and
missing historical pain mappings remain open. Unsupported commands, unsafe
advice, secrets and fabricated results cannot be accepted through a formatting
waiver. Write original implementation; proprietary vendor skills are comparison
material only.

Review least privilege, untrusted evidence boundaries, agent composition and
installed references. For billable workflows, require exact resources/target,
GPU type/count, owner-supplied rates and duration, other charges, artifact digest,
trusted-channel confirmation and bounded teardown. Approval JSON alone grants
no authority. Account calls, destructive recovery and retained-data deletion
need their own scope. Verify disclaimer and attribution in every shipped skill.

## Gate C: actual per-skill behavioral acceptance

The original v2 release requirement is a **behavioral eval-spec pass for each
retained skill**. J-Rig package integrity and deterministic helper fixtures do
not satisfy it. Review criterion coverage, trigger cases, adversarial input,
missing/stale evidence and unsafe-action refusals before execution.

Provider, model, spend and data use require separate explicit authorization.
Use the approved governed evaluation/recording path, bind the actual source,
specification and fixture hashes, and retain the full outputs, failures,
uncertainty and actual backend identity. This standalone CI has no approved paid
evaluation runner: its result for model-judged criteria is **NOT RUN**. Do not
invent a command or enable a provider to tick this box. An absent eval spec,
unexecuted criterion or skipped required dimension leaves Gate C incomplete.

Live-account compatibility is separate. Do not infer production readiness,
measured savings, runtime permission enforcement or vendor endorsement from a
behavioral or offline result. Limit release claims to the evidence obtained.

## Gate D: distribution and version reconciliation

The stable identity is `coreweave-pack`. `package.json` and
`.claude-plugin/plugin.json` have independent version namespaces; do not force
them equal. The original task names **plugin display v2.0.0** as a release target,
not its current value or permission to bump it. Select a valid, greater SemVer
against the actual tags, released versions and breaking changes. Review the
dated CHANGELOG and all version diffs before approval.

Build the exact candidate archive with lifecycle scripts disabled, hash it and
inspect its files. Check all retained guides, designs, references, eval specs,
helpers, licenses and provider locks. Refuse secrets, bytecode, caches, private
corpora, kubeconfigs, Terraform state/plans and escaping links. Record installed
component discovery separately from runtime agent execution. Inspect dependency
and license evidence; `pip check` alone is not a vulnerability audit. Unknown
security inventory blocks a release verdict.

The original task also names a **TRACKER.csv row**. It exists in the marketplace
at [plugins/saas-packs/TRACKER.csv](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/a684735e965e1b6d202e632677c094244ecb0617/plugins/saas-packs/TRACKER.csv).
That inspected snapshot names the legacy `coreweave-skill-md-pack`, marks its
npm status reserved and its marketplace status not added. Its recorded
23-skill count is stale relative to the current source and is not a release receipt. Reconcile the row's package,
source, epic and distribution state during the reviewed marketplace intake;
do not create a competing tracker here or infer acceptance from the old row.

## Gate E: marketplace integration

The standalone repository owns the source. The marketplace mirror, its catalog
entry and all generated projections need a separate reviewed intake pinned to
the chosen source SHA. A source PR does not synchronize that copy.

Use the marketplace's current source-lock review, canonical catalog generation,
source-bound grading and curated/search/README writers. Verify intended retired
routes/install identifiers and any migration behavior. Never hand-edit generated
grades or silently re-admit a retired tutorial. Pass the marketplace's required
`ci-required`, `gitleaks` and `skill-conform` checks on the reviewed integration
head; existing advisory/exception authority remains unchanged.

Check the actual install route and installed files against the reviewed source
and archive, including independently installed skill references. If catalog,
mirror, artifact or runtime results are absent, report them incomplete.

## Gate F: approval, publication and verification

Only after the applicable gates pass, present the exact candidate SHA, versions,
included commits, file diffs, test/security evidence, artifact digest and intended
tag/push/release/publish operations. Follow the owner's release skill's checksum
gate: approval of the current seven-character HEAD prefix is required. A changed
HEAD invalidates that approval. An approved source PR or “continue” is not that
release confirmation.

Use normal protection, an audited release commit, an annotated tag and a GitHub
release. If npm publication is included, verify the registry version, tarball
digest/integrity and provenance, not merely a successful upload message. Retain
the signed/evidenced release records required by the governing release policy;
an unsigned local validation JSON is not a signed bundle. This repository's CI
validates; it has no automatic publishing workflow.

After publication, read back tag objects/commit, release URL/assets, version
files, registry data where applicable, install behavior and updated marketplace
state. Missing post-release evidence makes the release inconclusive. Record
receipts in the existing issues/Beads, preserving the source/fixture/model/live
distinctions. A green badge is not the definition of done.

## Recovery and release verdict

Retain the previous reviewed source, artifact, version and install evidence.
Source correction uses a normal reviewed revert/fix PR; do not reset or
force-push protected history. Never rewrite published tags or replace an
existing registry version. Any deprecation or follow-up release needs its own
authorization and evidence. Account, storage and workload recovery remain
outside this offline release checklist.

| Verdict | Required basis |
| --- | --- |
| BLOCKED | A specific unmet product, safety, security, policy or distribution gate |
| INCONCLUSIVE | Required evidence or tooling is unavailable, skipped or unbound |
| READY FOR APPROVAL | Applicable gates pass; exact-SHA release approval is still pending |
| RELEASED AND VERIFIED | Approved operations and all required remote/install readbacks are verified |

The current work does not assert READY or RELEASED. Keep scope approval,
per-skill behavioral acceptance, tracker reconciliation and integration evidence
visible until actually resolved.
