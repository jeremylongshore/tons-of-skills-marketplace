# Inference deployment preflight: evidence and failure boundaries

## Review details

Do not resolve model licensing or authentication errors by embedding a model token into YAML. Use the approved secret reference.

Pod Running does not prove readiness or inference quality. Preserve the failure and rollback to the prior artifact when acceptance fails.

## Local-to-staging evidence review

This preflight also owns the useful checks from the retired
`coreweave-local-dev-loop` guide. Review the build owner's Dockerfile, dependency
lock, image scan and registry digest. Verify credentials, model tokens,
kubeconfigs and datasets were excluded from the build context by a reviewed
`.dockerignore`. A local build does not justify deploying a moving tag.

Render the reviewed staging overlay from its pinned base, then inspect its
namespace, image digest, secret references, resource bounds, volume mounts,
service exposure and observed node-pool labels. A denied or broken cluster
connection stops the review; never fall back to a default context or identity.
Server dry-run is an account call and validates admission, not image pulls,
capacity or model quality. For a separately authorized diff, exit 1 means
changes to review; an exit greater than 1 is an error.

Any staging apply must use the parent skill's [mandatory cost gate](cost-gate.md)
and trusted-channel approval for the exact manifest, environment and budget.
Retain the prior manifest/image and the agreed recovery owner. Observe readiness
and aggregate workload acceptance separately; a failed acceptance check requires
the reviewed recovery path. This reference does not widen the skill's tool
permissions or authorize commands during offline review.

## Optional bounded GPU runtime check

When a reviewed inference change specifically needs a GPU runtime check, inspect
the proposed Job as part of this preflight. This checklist absorbs the useful
content of the retired `coreweave-hello-world` skill. It is not an additional
deploy workflow or an instruction to launch a Job during evidence review.

- Start with the exact owner-approved context, namespace, Job name and image
  digest. Review `resources.limits["nvidia.com/gpu"]`, CPU/memory, service account,
  `activeDeadlineSeconds`, `backoffLimit` and `ttlSecondsAfterFinished`.
- Use the [cost gate](cost-gate.md) for supplied GPU type/count, hourly rates,
  maximum duration, other charges and exact cleanup. Missing prices, changed
  artifacts or missing trusted-channel approval block scheduling. Server
  dry-run still contacts an account and needs separately approved access.
- A one-shot Job can finish without an observable Pod Ready condition. Require
  its actual completion or failure state and bounded CUDA/device output;
  scheduling alone does not prove GPU execution. A timeout is inconclusive.
- Distinguish container `OOMKilled` from a CUDA out-of-memory error. Record the
  observed failure without inferring a GPU hardware fault from either alone.
- Retain approved evidence before any TTL cleanup. Remove only the approved
  test Job and its identified dependents. Preserve existing dataset PVCs;
  deleting retained data requires separate ownership and approval. Job cleanup
  does not establish that separately provisioned capacity has stopped billing.

These are manual review criteria, not a new executable adapter or a behavioral
pass for the inference helper. The workload-health skill remains verify-only;
it does not launch a smoke test to obtain missing evidence.

Primary Kubernetes references, checked 2026-11-30:
[Job deadlines and failures](https://kubernetes.io/docs/concepts/workloads/controllers/job/),
[finished-Job cleanup](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/),
and [GPU resource limits](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/).

## Source contract

Sources checked 2026-11-05. Read the current API/tool contract before adapting examples; tenant access and rollout state were not tested against a live CoreWeave account.

- [Primary reference 1](https://docs.coreweave.com/products/cks/clusters/scheduling/workload-scheduling)
- [Primary reference 2](https://docs.coreweave.com/products/cks/deploy-model)
- [Primary reference 3](https://docs.coreweave.com/products/inference/scaling)

## Receipt fields

Record context/namespace identifiers only in the approved private incident system, UTC collection time, selected resource names, command exit status, missing permissions, and any review decision. Separate observed state, inferred cause and proposed change. A denied or incomplete check remains unknown, never a clean bill of health.
