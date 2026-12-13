# Transport and Shutdown Boundaries

Prefer the installed SDK's documented transport and lifecycle behavior. The
former custom retry sketch returned an invented success-like response after
failure and did not implement its promised offline queue. It is withdrawn; no
`makeRetryTransport` or shutdown module is shipped by this reference.

## Transport Changes

Inspect the exact SDK transport contract before proposing an adapter. Preserve
native buffering/category cooldown and distinguish a filtered event, a rejected
queue entry, a send failure and remote acceptance. Bound attempts, concurrency,
deadline and data retention; do not wrap native retries with an unbounded second
loop. Never return a fabricated status or log a raw envelope/exception as recovery.

## Lifecycle Review

Map the application's actual termination deadline and leave time for cleanup.
Use the documented `flush`/`close` contract and an explicit bounded budget;
completion is a local observation, not a universal ingestion receipt. Check short
lived/serverless handlers and long-running services separately. Do not replace
existing signal handlers or invent a successful process exit while application
cleanup has failed.

## Fixture Acceptance

Use an inert transport and synthetic clocks to test timeout, rejection,
applicable cooldown, concurrent shutdown, cleanup failure and budget exhaustion.
Record retained/dropped/unknown work explicitly. A two-second example budget is
not proof it is sufficient for a real network or workload. No actual SDK runtime,
account, network, production uptime or lossless-delivery test is claimed here.
