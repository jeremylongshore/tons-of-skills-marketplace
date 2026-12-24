# Inference performance experiment review

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S05-PERF-REVIEW / supporting experiment review |
| Schema / template | Local design envelope 1.0 / Blueprint Docs 3.0.0 |
| Status / owner | Manual preflight; maintainer Jeremy Longshore |
| Reviewers / dates | Independent acceptance unassigned; created/updated 2026-12-01; review before an experiment |
| Classification / sources | Public; original CW-S13 contract provided, primary metric reference below checked 2026-12-01, routing derived |
| Assumptions / unknowns | Approved baseline/candidate records are available; pricing, comparability, quality and live results remain unknown until evidenced |
| Related / supersession | This skill's [blueprint](../docs/BLUEPRINT.md) and [cost gate](cost-gate.md); replaces the standalone performance-tuning entrypoint |

## Scope and required record

Review a proposed inference experiment as part of release preflight. Start with
supplied evidence; this reference does not launch a benchmark, collect metrics,
calculate a speedup or authorize resizing. Preserve the original [CW-S13 design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/27f506877dd9eb6e7f8f2dea5bfebfd9957c7c57/skills/coreweave-performance-tuning/docs/BLUEPRINT.md).
The existing inference helper/eval contract is unchanged and does not test these
manual comparison controls.

Record the exact workload/revision, image/model/tokenizer identity, precision,
GPU type/count, Node/topology, input/output-length distribution, concurrency,
batching and warm/cold state for each baseline/candidate. Bind measurements to
capture times, units, observation windows, completed work, failures/timeouts and
the source records. Retain aggregate measurements without prompts or generated
customer content. Missing/stale evidence or an absent baseline gives an
incomplete result, never a speedup or savings claim.

## Controls and requirement trace

All controls are P0, owned by the authorized workload operator. Manual/model/live
acceptance remains pending; repository link checks do not pass it.

| Control / requirement | Decision boundary | Verification method / status |
| --- | --- | --- |
| CTRL-CW-S13-1 / REQ-CW-S13-1 | Preserve resource identity, source, capture time, units, window and completeness for both runs. Unknown data stays unknown. | TEST-CW-S13-1: complete/missing/stale records reviewed; broader acceptance not run |
| CTRL-CW-S13-2 / REQ-CW-S13-2 | Write the proposed change, confounders, owner budget, stop condition and comparison method before execution. | TEST-CW-S13-2: proposal/source attribution reviewed; no experiment planner or result calculator is added |
| CTRL-CW-S13-3 / REQ-CW-S13-3 | Reject incompatible workload/load distributions, sampling windows, metric definitions or warm/cold states. A missing baseline means no speedup claim. | TEST-CW-S13-3: each mismatch requires a refusal/incomplete record; no automated comparison here |
| CTRL-CW-S13-4 / REQ-CW-S13-4 | New benchmark Pods, replicas or larger allocations require the existing digest-bound cost gate and trusted-channel confirmation. | TEST-CW-S13-4: existing cost-helper coverage retained; no launch or live test here |
| CTRL-CW-S13-5 / REQ-CW-S13-5 | Keep this reference and cost policy available in the installed skill; do not widen caller permissions. | TEST-CW-S13-5: local links/package checks; runtime enforcement remains unverified |

### Comparable observations

Separate scheduling, image pull, model load, queue delay, prefill and decode only
where the pinned runtime actually exposes them. Keep metric definitions and
collection/window rules with the evidence; avoid substituting one latency
component for another or comparing a cold launch with a warmed service.
Use the [runtime's production metric reference](https://docs.vllm.ai/en/stable/usage/metrics/)
and the documentation for the exact deployed version, rather than inventing
flags, measurements or units. The documentation does not establish tenant access
or that a particular metric is enabled in this deployment.

Change one reviewed variable at a time and retain the baseline artifact and
load/evaluation set. Compare successful completed work, tail latency, failure
rate and agreed quality measures together. Missing or incompatible evidence
holds a better-performance verdict. A single GPU-utilization sample can reflect
low request volume, data/checkpoint stalls or sampling; it does not establish
waste or a faulty GPU. A batching or memory target can also increase OOM/failures.

### Spend, stop and recovery

Define the resource ceiling, duration, owner-supplied rates and non-GPU costs,
exact proposed artifacts, stop thresholds, teardown scope and recovery owner.
Follow [the mandatory cost gate](cost-gate.md) before any separately authorized
billable experiment. A matching approval JSON is a receipt, not authenticated
permission; changed scope/digest invalidates it. Do not start a benchmark merely
to diagnose supplied observations. Server dry-run and Terraform plan can contact
an account and are outside this project's offline checks.

Use version-bound runtime documentation for tuning flags and verify an actual
metric adapter before proposing metric-based HPA. Preserve correctness/latency
guardrails and the prior revision before promotion. Recovery and teardown target
only reviewed, owned benchmark resources with retention checks; a new reservation
can remain billable even if workload replicas stop.

## Evidence states and output

The original CW-S13 contract is **provided**, runtime metric documentation is a
**verified primary reference**, and consolidation into inference preflight is a
**derived portfolio decision**. Actual compatibility, quality, baseline demand,
prices and results are **unknown**. Live execution and a measured speedup are
**not applicable to this documentation change**, under the maintainer's scope.

Produce a private UTC-stamped review with comparable/missing evidence, the
proposed single change, confounders, budget/stop/recovery owners and acceptance
method. Report incomplete comparisons explicitly. No fabricated tokens/second,
cold-start figures, GPU ranking, cost per successful unit or savings belongs in
the report; any such result needs its own scoped measurement and cost evidence.
