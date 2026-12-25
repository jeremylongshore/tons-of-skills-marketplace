# Operating and alert evidence boundaries

Community-contributed; not affiliated with or endorsed by CoreWeave, Inc.

The local helper interprets existing supplied data only. MCP write-tool
availability is not permission to apply monitoring manifests or change a
platform. Installing/exporter changes, live collection and alert tests require
their own approved identity, scope and resource/cost review. The canonical
[cost gate](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/main/shared/cost-gate.md)
does not become approval merely because a JSON receipt matches.

Before a health or SLO claim, the owner needs metric semantics and missing-data
policy, representative baselines, actual allowed/denied access and bounded alert
routing/delivery/restoration evidence. Do not scale a live workload to zero to
simulate an alert. These checks are not executed by the helper or its fixtures.

A CrashLoopBackOff is not proof of a hardware fault. Retain termination and
same-device evidence for the relevant incident/forensics operator. A denied,
empty or incomplete read is not a clean bill of health or no-cost result.

Use the [telemetry contract](telemetry-contract.md) for query/sample/cache
boundaries and source register. Preserve actual source identity, capture times,
versions, hashes, missing permissions and decisions in the approved private
record; separate observations, hypotheses and proposed changes. No raw tenant
payload or secret belongs in a public fixture or report.
