# Capacity, contract and experiment review

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

This reference absorbs the useful planning material from the retired
`coreweave-cost-tuning` entrypoint. It does not create a separate cost tool or
authorize a capacity change. The parent skill's shipped
`scripts/rank-and-report.py` ranks supplied findings; it does not discover rates,
verify invoices, select a GPU or execute changes.

## Review inputs and ownership

Identify the product, actual capacity contract, UTC window, workload and billing
owners. Record the rate source/date, currency, units, reservation term, any
credits/taxes, coverage and missing pages. A missing rate or usage interval
makes the amount unknown; do not replace it with an approximate public price or
a guessed discount. Node quantities and GPU quantities need an observed
conversion, not an assumed GPUs-per-node value.

CKS Reserved Instances and Flex terms differ from Spot and On-Demand usage.
Flex includes holding and active-use rates; stopping a Pod does not establish
that its capacity commitment or holding charge ends. Dedicated and Serverless
Inference also have different billing units. Verify the actual contract and
product instead of converting every replica change into a savings claim.

## Bounded experiment proposal

After excluding expected checkpointing, queueing and availability headroom,
propose one reversible change with an owner and known-good recovery artifact.
For right-sizing, interruption or quantization, require representative quality,
memory, latency, throughput and checkpoint-recovery evidence. A parameter count
does not determine GPU memory, and low utilization alone does not establish
waste. Use only reviewed model artifacts and supported runtime versions.

Keep analysis and execution separate. This review skill does not launch a
benchmark, scale a workload, cancel a reservation or change a contract. The
authorized owner must use the applicable cost-gated deployment/provisioning
workflow for an exact resource, digest, budget, duration and teardown. Review the
complete manifest or a manager-supported targeted change; a JSON merge patch of
the containers array can replace fields outside the intended resource change.

## Result and verification

Return the supplied evidence, explicit assumptions, estimated versus
billing-backed attribution, overlap and proposed verification. Rank findings
with the documented input schema; do not call the removed guide's nonexistent
“cost-review script.” Do not sum overlapping scenarios into a headline or label
estimated exposure as realized savings. Reconcile an executed change with the
billing owner and comparable workload acceptance before claiming an outcome.

## Primary references

Reviewed 2026-11-30; these describe platform behavior, not a customer's rates or
private agreement:

- [CKS capacity plans](https://docs.coreweave.com/platform/capacity-plans)
- [Usage metrics and units](https://docs.coreweave.com/observability/usage-monitoring)
- [Inference billing models](https://docs.coreweave.com/products/inference/billing)
