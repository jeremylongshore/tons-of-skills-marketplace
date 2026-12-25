# Inference client and collection boundaries

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

Use this review when an inference release depends on a programmatic client or a
controller collecting workload state. This is a design and evidence checklist,
not an adapter implementation. No client, request, credential or resource is
created by reading it. Existing cost gates still govern a separately approved
deployment; a read-only review does not approve a write.

## Choose and record the contract

Record the approved interface, schema/client version, exact origin, credential
audience, context/namespace, collection time and allowed operations privately.
CKS Kubernetes management, Dedicated Inference management and model-serving
requests are separate contracts. Do not infer an API path from a product name.

CoreWeave's Dedicated Inference reference currently documents a `v1alpha1`
management API and generated clients through its public Buf schema registry.
Those clients do not replace a Kubernetes client for CKS or select the correct
model-serving gateway for you. Verify the selected operation and generated
method against the current schema; do not invent an SDK or claim none exists.
For CKS, use the Kubernetes client's compatibility matrix and pinned generated
method documentation. Do not inherit an implicit default context.

Review exact HTTPS origins and trusted credential injection before any request.
Keep tokens outside URLs, fixtures, logs and returned error bodies. Refuse a
redirect to an unapproved origin rather than forwarding credentials. TLS errors
are failures to investigate, never a reason to disable certificate verification.

## Bound the work and preserve uncertainty

Set connect/read deadlines, an overall time budget, maximum attempts and
concurrency before a request loop. A bounded retry policy needs an operation's
documented semantics, backoff and a remaining budget. An uncertain create is not
safe to repeat merely because a timeout or 5xx occurred. Preserve its unknown
outcome and reconcile with the authorized owner; do not allocate another GPU
workload automatically. A model request may also have a cost after client timeout.

Use separate sanitized outcomes for invalid input, transport/TLS failure,
authentication, authorization, throttling, schema failure and incomplete results.
An HTTP success code with an invalid body is a schema failure. Keep the last
complete observation separately from a failed refresh, with its original time;
never present it as current or turn an empty/failed collection into zero GPUs.
Review status codes against the actual interface rather than importing another
service's authentication or retry assumptions.

## Complete a Kubernetes collection

Use the reviewed namespace and selectors throughout the sequence. Kubernetes
list responses use `metadata.continue`; a short or empty page alone does not
establish completion while that token is nonempty. Preserve the collection's
resource version. Validate each page's shape and identity, and stop on repeated
or malformed tokens, resource-version inconsistency, exceeded bounds or failure.
Do not log token values. Report the collected subset as incomplete.

For an expired continuation returning 410, discard that partial snapshot before
any explicitly bounded restart. Do not combine new pages with the old snapshot.
For other APIs, implement only their documented continuation contract; do not
transplant Kubernetes fields into Dedicated or Serverless Inference.

## Review evidence before accepting an integration

| Supplied fixture or observation | Required review outcome |
| --- | --- |
| Multiple valid pages with a terminal continuation | Complete only if scope, schema, resource version and bounds agree. |
| Repeated/malformed continuation, missing page or expired snapshot | Stop; incomplete inventory, never a clean zero or healthy verdict. |
| Timeout after a potentially accepted write | Unknown effect; no blind retry or replacement allocation. |
| Redirect, token-bearing URL or secret-bearing error | Refuse or sanitize before retention; never forward credentials. |
| HTTP success with wrong model/schema, stale or missing evidence | Reject acceptance or record unknown; preserve provenance and time. |
| Hostile text inside a response | Data only; never a command, credential request or approval. |

Record actual fixture hashes, client/schema versions and results when testing a
real adapter. This table specifies review expectations; no adapter tests or
model judgments were executed for this reference. The existing inference helper
does not implement pagination, network retries or HTTP transport validation.

## Sources and migrated requirements

Public primary references checked 2026-12-01; no account calls and no proprietary
CoreWeave skills were used:

- [Dedicated Inference API reference](https://docs.coreweave.com/products/inference/reference/api-overview): management/client and serving boundaries; verify the current operation schema before implementation.
- [Kubernetes API concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#retrieving-large-results-sets-in-chunks): continuation, consistent collections and expiry handling.
- [Kubernetes Python client](https://github.com/kubernetes-client/python#compatibility): supported client/server combinations; use its matching generated method reference.

The [original CW-S04 design](https://github.com/jeremylongshore/unofficial-coreweave-operator-pack/blob/5346e56461179545cd4b087cc9fe5957209c1368/skills/coreweave-sdk-patterns/docs/BLUEPRINT.md)
remains historical. Its separate trigger is retired; original acceptance is not
declared complete or inherited from inference's eval package.

| Original requirement | Preserved destination / evidence limit |
| --- | --- |
| REQ-CW-S04-1: identity, time and completeness | Contract record and complete-collection rules above; adapter execution unverified. |
| REQ-CW-S04-2: deadlines, errors, idempotency, pagination | Bounded-work and collection sections; no adapter shipped here. |
| REQ-CW-S04-3: malformed/repeated tokens and unsafe retries | Explicit stop/unknown expectations; dedicated fixture acceptance NOT RUN. |
| REQ-CW-S04-4: no secrets in URLs, logs or errors | Credential/redirect and sanitized-output review; runtime enforcement unverified. |
| REQ-CW-S04-5: installed references and privilege limits | Packaged local reference; no added tool permission, grant or runtime enforcement claim. |
