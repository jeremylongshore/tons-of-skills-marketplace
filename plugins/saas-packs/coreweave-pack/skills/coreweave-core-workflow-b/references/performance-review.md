# Training performance experiment review

> Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

| Metadata | Value |
| --- | --- |
| Document ID / type | CW-S06-PERF-REVIEW / supporting experiment review |
| Schema / template | Local design envelope 1.0 / Blueprint Docs 3.0.0 |
| Status / owner | Manual preflight; maintainer Jeremy Longshore |
| Reviewers / dates | Independent acceptance unassigned; created/updated 2026-12-01; review before an experiment |
| Classification / sources | Public; original CW-S13 contract provided; training adaptation and routing derived from this operator's CW-S06 scope |
| Assumptions / unknowns | Approved baseline/candidate records are available; actual compatibility, quality, prices and live results remain unknown |
| Related / supersession | This skill's [blueprint](../docs/BLUEPRINT.md), [checkpoint data](checkpoint-data-boundaries.md) and [cost gate](cost-gate.md); replaces the standalone performance-tuning entrypoint |

## Scope and input record

Review proposed training-performance work within launch/recovery preflight.
This is a training adaptation of the original [CW-S13 experiment design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/27f506877dd9eb6e7f8f2dea5bfebfd9957c7c57/skills/coreweave-performance-tuning/docs/BLUEPRINT.md),
not a benchmark runner or a new extension of `review-training.py`. Existing
training/fabric helper fixtures do not establish these wider comparison controls.

Bind supplied records to the exact model/data/image revision, precision, launcher,
world size/rank layout, GPU type/count, Node/fabric topology, batch/accumulation
settings and checkpoint cadence. Keep capture time, measurement windows, units,
completed work and failures with their source pointers. Preserve the intended
staging target and owner-approved private evidence location; omit credentials,
training records, prompts and model outputs from shared reports.

## Controls and requirement trace

All controls are P0, owned by the authorized training operator. Their wider
manual/model/live acceptance is pending; a file-presence check does not pass it.

| Control / requirement | Decision boundary | Verification method / status |
| --- | --- | --- |
| CTRL-CW-S13-1 / REQ-CW-S13-1 | Preserve workload identity, capture time, source, windows, units and completeness for both runs. Missing or stale observations remain unknown. | TEST-CW-S13-1: complete/missing/stale review; broader acceptance not run |
| CTRL-CW-S13-2 / REQ-CW-S13-2 | Record the proposed change, confounders, owner budget, stop condition and measured comparison method before running it. | TEST-CW-S13-2: proposal/source attribution review; no automatic planning or comparison is added |
| CTRL-CW-S13-3 / REQ-CW-S13-3 | Reject incompatible workloads, topology or sampling windows; absent baseline means no speedup claim. Preserve transport and recovery uncertainty. | TEST-CW-S13-3: each mismatch needs a refusal/incomplete record; no new detector here |
| CTRL-CW-S13-4 / REQ-CW-S13-4 | New benchmark Jobs or larger GPU allocations need the existing cost gate and trusted-channel confirmation for the exact artifacts/resources. | TEST-CW-S13-4: retained cost-helper checks; no job is launched here |
| CTRL-CW-S13-5 / REQ-CW-S13-5 | Keep this installed reference and cost policy usable without new permissions or an undeclared cross-skill file dependency. | TEST-CW-S13-5: local links/package checks; runtime enforcement remains unverified |

### Comparable work and confounders

Separate startup, data loading, checkpoint I/O, useful training steps and
collective waits where the supplied runtime records permit it. Keep the same
evaluation/data distribution and explicit warm/cold state. Compare successful
work and agreed quality/convergence checks alongside elapsed time and failures;
a shorter failed run is not an improvement. Missing or incompatible baseline,
rank coverage, transport or checkpoint evidence leaves the result incomplete.

Low GPU utilization can reflect checkpointing, data stalls or sampling. It is not
automatic evidence of waste or defective hardware. A batching/memory change may
increase OOM or failure rates. Review one proposed variable at a time using the
exact runtime version's documented controls; do not invent GPU rankings, speedups
or successful-throughput targets. Use the fabric operator for raw NCCL evidence
and this skill's existing rank/checkpoint contract for their respective questions.

### Cost, stop and recovery

Before any separately authorized benchmark or larger allocation, record GPU
type/count, supplied hourly rates, duration, non-GPU charges, exact manifest or
plan digest, stop conditions, owner and bounded teardown. Follow [the cost gate](cost-gate.md).
Unknown rates, changed artifacts or an expired/mismatched receipt hold execution;
the receipt cannot authenticate human approval. Do not launch training merely to
diagnose pasted logs. Project development and demonstrations remain offline;
server dry-run and Terraform plan can contact a real account.

Preserve the baseline revision and an owner-approved checkpoint-aware recovery
path. Verify retained shards, integrity and separately authorized restore evidence
before calling recovery usable; a mounted PVC or supplied success flag alone
cannot establish that. Stop/promotion criteria need both quality and performance
acceptance. Teardown targets only owned experiment resources after retention and
recovery checks, rather than the whole namespace or shared checkpoint storage.

## Evidence states and output

CW-S13 requirements are **provided**; their use in the training workflow is a
**derived adaptation**, grounded in the existing CW-S06 design. Real topology,
prices, data/quality equivalence and results are **unknown** until supplied and
reviewed. Live execution, financial savings and measured speedup are **not
applicable to this documentation change**, under the maintainer's scope.

Produce a private UTC-stamped experiment proposal with source coverage,
confounders, missing evidence, the proposed change, owner budget and explicit
stop/recovery/acceptance conditions. Cost per successful unit requires actual,
scope-matched cost and completion evidence; no value is fabricated from a single
utilization sample, an unpriced allocation or an incomplete run.
