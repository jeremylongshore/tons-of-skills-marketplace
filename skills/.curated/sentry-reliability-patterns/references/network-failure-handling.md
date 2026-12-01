# Offline Storage Admission Review

The former queue example wrote raw exceptions/context to a fixed plaintext
`/tmp` path and treated flush completion as a delivery receipt. Do not use that
implementation. This reference defines review requirements; no durable queue or
`drainQueue` helper is shipped or claimed production-ready.

## Default and Data Boundary

Keep additional persistence disabled unless there is an approved operational
need. Prefer the installed SDK's documented behavior and inspect drop/client
reports. A queue is a new data store: classify errors, stack frames, identifiers,
context and attachments before deciding what may be retained. A failed scrubber
must not route its original payload into an offline or alternate destination.

## Admission Record

Record an owner, exact data projection, approved storage location and access,
retention/deletion policy and recovery decision before implementing persistence.
Bound event count, total bytes, individual payload size, age, drain concurrency,
retry count and wall time. A 1,000-item cap alone does not bound bytes or lifetime.
Specify overflow/expiry behavior and report data loss explicitly.

Use application-owned storage with verified owner/mode, protection appropriate
to the data policy, safe regular-file/no-symlink handling and crash-safe updates.
A fixed shared temporary filename or default filesystem permissions do not
establish those controls. Do not delete a corrupt file automatically: quarantine
it under the approved retention/incident policy without dumping its contents.

## Recovery Evidence

Separate local enqueue, capture ID, SDK flush and remote ingestion. Do not delete
stored evidence merely because capture returned or a flush succeeded. Define the
actual acknowledgement contract and duplicate/replay behavior before draining.
Respect SDK/category cooldown and avoid an independent retry storm. Keep unknown
acceptance as unknown; delivery completeness cannot be inferred from no exception.

## Offline Verification

Use synthetic records and an inert transport to test byte/count/TTL limits,
malformed data, disk full/permission errors, symlink targets, concurrent writers,
crash/restart, partial acknowledgements, duplicates and shutdown deadlines. Do
not use real customer payloads or a real account as test fixtures. These are
acceptance requirements, not claims that an implementation or test has run.
