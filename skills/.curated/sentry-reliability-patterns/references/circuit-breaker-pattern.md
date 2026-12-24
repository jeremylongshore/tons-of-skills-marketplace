# Circuit Breaker Evidence Boundary

A `captureException` call normally observes local SDK capture, not completion of
an asynchronous network send. Catching exceptions around it cannot establish a
Sentry-outage circuit breaker. The former capture-based example and its claimed
network recovery are withdrawn; no transport breaker implementation is shipped
by this reference.

## Select the Actual Signal

Identify the installed SDK/transport version and its documented failure,
backpressure and cooldown signals. Distinguish configuration/callback errors,
queue rejection, network failure, 429/category cooldown and remote acceptance.
An event ID or successful local flush must not reset an outage breaker as proof
of ingestion. Do not retry a policy-filtered event to defeat a deliberate drop.

## Bound the State Machine

If an application-owned adapter is justified, specify closed/open/half-open
transitions, scoped failure counters, cooldown, a single bounded probe,
concurrency, deadline and reset authority. Existing SDK cooldown must remain
effective. Choose limits from workload evidence; example constants such as five
failures or sixty seconds are not provider guarantees.

A transport outage must not silently change the application's own success/error
contract. Expose fixed local state and loss counters to authorized operators,
without raw errors, contexts, tokens or customer identifiers. Keep application
liveness separate from optional telemetry dependency state.

## Verify Before Adoption

Use an inert version-matched adapter to test concurrent half-open entry,
applicable cooldown, partial failure, invalid response, dropped events, timeout,
reset and recovery. Check that an unavailable downstream never becomes a healthy
verdict merely because local capture returns. Document unsupported signals and
unproved recovery instead of claiming an active production breaker.
