# Incident state reconciliation (from the retired mistral-incident-runbook)

The 1.x `mistral-incident-runbook` skill held two kinds of content. The triage part moved to
`mistral-failure-triage`. This page keeps the state-reconciliation part (PRD 003 § 5.6), rebuilt
around what this skill can capture. It applies after a Mistral outage, a retry storm, a deploy that
crashed mid-submission, or a spend or key incident that stopped work part-way.

## Why state needs reconciling at all

A failed or timed-out request on the application side does not mean nothing happened at Mistral.
Batch jobs, uploaded files, conversations and libraries persist after the request that created
them; a job may have been accepted even though the client saw a network error. Replaying blindly
can submit the same billable work twice. The order below exists to stop that.

## Order of work

1. **Freeze submission, not evidence.** Pause the code path that submits batch jobs or uploads
   files (a human decision in the application, outside this skill). Do not purge queues, delete
   files or cancel jobs yet: they are the evidence.
2. **Probe.** `capture_state.py --probe-only`. During a spend or key incident the probe names the
   blocker (`no_api_budget`, `spend_limit_*`, `invalid_api_key`); reconcile only after it is `ok`.
3. **Capture with a closed window.** `capture_state.py --out ... --created-after <incident start
   minus one timeout period>`. Check `collection_complete`; raise `--max-pages` until it is `true`.
4. **Export the ledger for the same period** (job IDs the application believes it submitted, with
   status and created time) and run `render_report.py --ledger`.
5. **Act on the classes, in this order:**
   - `missing_at_provider` / `missing_at_provider_unconfirmed`: the application thinks a job
     exists that the key's Workspace does not show. Confirm the Workspace and the capture's
     completeness first; only then mark the ledger row as never accepted and eligible for replay.
   - `unknown_to_app`: accepted jobs the application lost track of, the usual product of a client
     timeout during submission. Adopt them into the ledger rather than resubmitting their requests.
   - `status_mismatch`: update the ledger from the provider status.
   - `past_own_timeout` and `timeout_unknown`: see the report's proposed actions; never assume the
     24-hour default.
   - `partial_failure`: replay only the failed requests, after reading the job's error file.
   - Orphaned files: delete only after every job that could reference them is reconciled.
6. **Replay only what is proven missing.** A replay is a new billable job; record its new ID in the
   ledger before resuming normal submission.
7. **Re-capture after replay** and confirm the ledger and provider agree (exit 0 or only expected
   findings) before closing the incident.

## Facts this relies on (retrieved 2026-12-16)

- Job statuses QUEUED, RUNNING, SUCCESS, FAILED, TIMEOUT_EXCEEDED, CANCELLATION_REQUESTED,
  CANCELLED; `timeout_hours` default 24, below 7 days
  ([batch processing](https://docs.mistral.ai/inference/batch-processing)).
- A Studio API key is scoped to one Workspace
  ([API keys](https://docs.mistral.ai/admin/identity-access/api-keys)), so a capture never shows
  other Workspaces' jobs.
- Batch files, `/v1/files`, agents, conversations and libraries are outside ZDR
  ([zero data retention](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention)).
- Files without an expiry are kept until deleted
  ([known limitations](https://docs.mistral.ai/resources/known-limitations)).
- Public SDK issue reports include `BatchClient.wait()` crashing on transient errors during
  multi-hour polls (pack research 002, cluster 12, citing
  [client-python issues](https://github.com/mistralai/client-python/issues) #625, #159 and #246).
  A crashed poller is one way a job ends up `unknown_to_app` or stale in the ledger.

## What stays outside this skill

Cancelling jobs, deleting files, rotating keys, raising limits or replaying work. Each is a human
action with its consequence stated in the report's `proposed_cleanup`.
