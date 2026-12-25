# CoreWeave community pack: evidence and limits

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

**Review date:** 2026-11-06. **Scope:** 26 skills, their individual blueprints, three restricted reviewer agents, shared cost gates, eight new offline evidence reviewers and three existing diagnostic helpers.

## Current portfolio — 2026-12-01

The current inventory is 12 skills after fourteen documented standalone-entrypoint
retirements/consolidations. Workload-security guidance now belongs to RBAC review,
and experiment planning belongs to inference/training preflight. A bounded Pod
reviewer now checks declared privileged/host-access fields in supplied JSON;
broader privilege paths and policy enforcement remain unproved. Performance
planning remains manual, without a benchmark or measured verdict. All restricted
agents retain their existing tools, models and permission limits. Data-flow/retention and migration/recovery guidance
now lives in model staging and inference/training references. These manual checks
do not expand the retained helper eval contracts. Production, deployment and environment checks are now
part of inference/training promotion preflight, under their existing cost gates.
No automated promotion or isolation verdict is added. Pod failure triage and support evidence now belong to the incident
operator; its new helper does not build or sanitize archives. Client and
collection guidance is retained in inference preflight; no adapter is implemented
or tested by that reference. Identity/credential review
now belongs to the retained RBAC operator, with a new offline helper and fixtures. Useful staging and smoke-test checks
are part of inference preflight; capacity review is part of GPU cost review. See
[the portfolio decision](docs/PORTFOLIO.md). All 11 original eval packages are retained, with a twelfth added for
observability telemetry review. Original helpers and existing criterion/case semantics are preserved; the RBAC
specification gains the bounded Pod-field contract.
The new reviewer checks supplied query coverage; it does not establish hardware
health, deeper measurement-cache freshness or alert delivery. The dated results below and `offline-results.json` describe the earlier
26-skill snapshot; they are preserved as historical evidence. Current validation
is recorded separately in `.cache/validation-receipt.json` and PR CI.

## Observed results

| Check | Observed result | What it establishes |
| --- | --- | --- |
| Focused Python regressions | 192 passed on Python 3.12.3; zero failures, errors or skips | Cost gates, evidence contracts, diagnostic behavior, documented CI examples and validator link boundaries |
| CI regressions | 41 passed | Existing routing, PR title and injection checks remain intact |
| Pack gate | 26 skills and three agents pass canonical static validation | All skill rubric grades A; advisory warnings retained in the receipt |
| Eval packages | All 11 pass J-Rig package checks | Specification integrity; model judgments NOT run |
| Fixture replay | 77 contract fixtures across eight reviewers, plus three diagnostic self-tests pass | Deterministic offline helper behavior; supplied snapshots are not account attestations |
| Terraform | Two mock-provider plan tests pass with Terraform 1.14.3 | Original private cluster/VPC and bounded node-pool templates parse and satisfy mock assertions |
| Artifact inspection | 26 guides, 26 blueprints, 11 eval specs, three agents and two provider lockfiles included | Required shipped files present; no Python bytecode included |
| Hygiene | Gitleaks 8.24.3, Markdown lint, strict Unicode, Ruff, actionlint and shellcheck pass | Tested static surfaces and scoped secret scan; not a security certification |

See [offline-results.json](offline-results.json) for source hashes, individual scores, warnings and explicit limits. This is an unsigned local receipt. The implementation base commit records branch ancestry; per-file hashes bind the tested source changes atop it. Generated catalog commits may follow. Full [static advisory messages](docs/QUALITY-ADVISORIES.md) remain available and are not waived.

## Safety boundaries tested

Cost-plan validation rejects missing/non-finite rates, stale approvals, changed artifact digests, over-budget totals, duplicate JSON keys and mismatched scope. A matching approval JSON is only a receipt: it cannot authenticate a human or authorize execution. Actual artifact bytes must be rehashed and trusted-channel approval checked immediately before a billable operation.

Evidence helpers preserve missing/stale data, refuse mismatched scope and do not execute instructions embedded in logs. Fixture runs intercept Python socket and subprocess operations and omit account credentials; this is targeted boundary testing, not a universal operating-system sandbox. RBAC group expansion, arbitrary shell semantics and unsupported GPU sharing modes require separate review.

Diagnostic regressions cover RDMA resource defaulting and per-container separation, selected transport versus warnings, GPU-direct evidence, device-specific Xid/remap attribution, non-finite/malformed cost inputs, confirmed versus estimated savings, report escaping and preservation, and private CI credential cleanup after a mocked failure. Terraform review allows a computed VPC ID only when it resolves to the reviewed same-plan root resource; unknown settings remain blocked.

## Current coverage that remains open

All 12 retained operators have eval packages. CW-S09 declared Pod privileged,
hostPath, host-namespace and host-process fields now have bounded offline checks.
The remaining security and CW-S13 performance controls exceed those helper
contracts. Network/admission enforcement, full privilege paths, experiment
comparability and measured performance are not established by this addition.
All 12 retained skill blueprints have proposed acceptance criteria that exceed the observed offline coverage; moved requirements remain open.

No live CoreWeave account, GPU workload, model upload, capacity reservation, billing invoice, recovery or real deployment was exercised. No paid model evaluation, trigger-quality measurement, baseline value comparison, model variance result, production certification, endorsement or partnership is claimed. Plugin agents were checked statically; their skill preloads and tool restrictions still need runtime verification in the deployment environment.

Before live use, the authorized operator must validate account scope, platform versions, pricing, workload acceptance and recovery in a bounded environment. [CoreWeave's official skills](https://github.com/coreweave/skills) are a separate distribution; this pack's implementation is original and does not copy their proprietary code.
