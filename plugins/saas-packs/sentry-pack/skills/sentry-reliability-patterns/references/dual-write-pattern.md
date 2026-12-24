# Alternate-Destination Review

Multiple destinations create additional disclosure and retention paths. They do
not automatically make delivery reliable. The former raw console/file payload
copies are withdrawn; the safe-init recipe uses fixed status diagnostics only.

## Before Adding a Destination

Document its owner, purpose, authorization, exact minimized data projection,
credential placement, retention/deletion controls and access evidence. Apply a
reviewed minimizer at every destination; do not copy raw events, exception text,
stacks or contexts when the Sentry privacy hook fails. Keep additional payload
storage and forwarding disabled until those controls are approved.

## Bound Failure and Acknowledgement

Specify each destination's deadline, concurrency, capacity, backoff and overflow
behavior. `Promise.allSettled` or a completed thread reports local task outcomes,
not proof of remote retention or delivery. Keep destination receipts and missing
acknowledgements distinct; one successful destination does not establish the
others. Never print exception details when a destination rejects.

## Synthetic Checks

Test one destination failing, slow or unavailable while others return; exercise
minimizer exceptions, rejected/duplicate/partial acknowledgements, queue limits
and shutdown deadlines. Use only synthetic data and inert adapters. These are
review criteria, not a shipped multi-destination implementation or permission to
send real payloads to a new service.
