# Training promotion and environment boundaries

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

These checks retain the training-related material from the consolidated release,
deployment and environment guides. They are manual preflight, not an executor or
an additional behavioral pass for `review-training.py`.

- Bind the launch to its exact manifest/image/model/dataset/checkpoint revisions,
  organization/cluster/context/namespace, launcher, rank/GPU topology and owner.
  Review a costed resource envelope and teardown with the local
  [cost gate](cost-gate.md), then obtain trusted-channel approval. Extra staging,
  retry, surge or replacement allocations need their own reviewed budget.
- Record separate environment identities, secret sources, data classification,
  storage destinations and budgets. A production context or reused production
  credential in a staging plan, missing owner or failed access check stops the
  launch. Never fall back to current-context or copy production tokens/data to
  make a smoke test work. Namespace names alone do not prove isolation.
- Compare rendered artifacts from the reviewed pinned source. Include launcher
  hooks, Jobs and cluster-scoped changes, not only the primary training Pod.
  Select one deployment manager and retain its prior manifest/values/image and
  external configuration. Rendering and server dry-run are not GPU execution,
  collective correctness or checkpoint-restoration evidence.
- Associate every result with its actual target, revision and UTC time. Keep
  satisfied, failed and unproved criteria separate: full rank/rendezvous and
  transport evidence, model/data integrity, representative runtime/topology,
  alert delivery, ownership and actual recovery acceptance. A stale or
  different-revision pass cannot satisfy the candidate. Hold a critical gap;
  do not relax a probe or relabel stateful work as interruptible to pass it.
- Verify the last complete checkpoint/shards and restore compatibility in a
  separately approved bounded environment before claiming resumability. A
  manager's workload rollback does not restore PVC contents, changed Secrets,
  optimizer/data state or external configuration automatically. Verify these
  separately. Preserve the only complete checkpoint; no broad-label cleanup,
  managed health-uncordon, reset or driver replacement is authorized here.

Primary references checked 2026-12-01:
[Kubernetes Deployment rollback](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
for Pod-template recovery boundaries and
[multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/)
for namespace/isolation limits. The training/recovery review rules above are
original policy; no workload, checkpoint, environment or model evaluation ran
for this reference.

The full CW-S10/CW-S12/CW-S15 consolidation trace is retained in the repository's
[inference promotion reference](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/main/skills/coreweave-core-workflow-a/references/promotion-review.md).
This installed training reference is self-contained for the checks above; it
does not need another skill to execute them. The original standalone acceptance
and this training skill's broader model/runtime/live acceptance remain open.
