---
name: sentry-reliability-patterns
description: 'Build reliable Sentry integrations with graceful degradation, circuit
  breakers, and offline queuing.

  Use when implementing fault-tolerant error tracking, handling SDK initialization
  failures,

  building retry logic for Sentry transports, or ensuring apps survive Sentry outages.

  Trigger with "sentry reliability", "sentry circuit breaker", "sentry offline queue",

  "sentry graceful degradation", "sentry failover", or "resilient sentry setup".

  '
allowed-tools: Read, Write, Edit, Grep, Bash(node:*), Bash(pip:*), Bash(python*:*)
version: 1.51.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- sentry
- reliability
- resilience
- circuit-breaker
- offline-queue
- graceful-degradation
compatibility: Designed for Claude Code
---
# Sentry Reliability Patterns

## Overview

Contain local initialization and event-hook failures with a tested safe-init
recipe and sanitized fallback status. Review native transport/circuit, storage
and shutdown boundaries separately. This skill does not ship a transport breaker,
durable queue or custom retry adapter, and does not promise uptime or lossless delivery.

## Prerequisites

- `@sentry/node` v8+ (TypeScript) or `sentry-sdk` v2+ (Python)
- A valid Sentry DSN from project settings at `sentry.io`
- A fallback logging destination decided (console, file, or external logger)
- Understanding of your application shutdown lifecycle (signal handlers, container orchestration)

## Instructions

### Step 1 — Safe Initialization with Graceful Degradation

Contain synchronous initialization and callback failures while preserving the
application's own error contract. Network/ingestion failures can be asynchronous
and need their actual version-specific signals; a local capture wrapper is not
proof that they are contained. Verify SDK compatibility before using the recipe.

Create `lib/sentry-safe.ts` with `initSentrySafe()` and `captureError()`. See [graceful-degradation.md](references/graceful-degradation.md) for full implementation.

Key rules:

- Never let `Sentry.init()` crash the process — wrap in try/catch, set `sentryAvailable = false` on failure
- Verify client creation with `Sentry.getClient()` — invalid DSNs silently produce no client
- Keep fallback diagnostics to fixed status messages; raw errors, stacks and context may contain restricted data
- Preserve an intentional `null` hook drop; on invalid results or hook failure, drop the event and emit only a fixed diagnostic
- Await supported asynchronous JavaScript hooks; keep the wrapper after caller options so it cannot be overwritten
- A created client is local initialization evidence, not proof of ingestion or complete privacy coverage

### Step 2 — Circuit Breaker for Sentry Outages

Identify the installed SDK's actual send, buffering and cooldown signals before
proposing an outage breaker. `captureException` returning or not throwing cannot
establish network health. See [circuit review](references/circuit-breaker-pattern.md)
for state/acceptance requirements and [local state](references/health-checks.md)
for diagnostics that do not send a probe on every health request.

Key rules:

- Preserve native SDK/category cooldown and bound probes, concurrency and deadlines
- Select thresholds from workload evidence; example constants are not provider guarantees
- Reset only from the specified real signal, not a locally returned event ID
- Keep local state, remote ingestion and application liveness distinct

### Step 3 — Offline Queue, Custom Transport, and Graceful Shutdown

Keep additional persistence and forwarding disabled until its data projection,
access, retention and failure behavior are approved. The former raw `/tmp` queue
and unverified adapter sketches are withdrawn. Review [storage admission](references/network-failure-handling.md)
and [transport/shutdown boundaries](references/timeout-handling.md) before implementation.

Key rules:

- Bound bytes, count, size, age, attempts, concurrency and shutdown time; a count cap alone is insufficient
- Define overflow, corruption and acknowledgement handling; do not delete queued evidence merely because a flush completes
- Preserve existing application shutdown/error behavior; use version-documented lifecycle APIs
- Apply the same privacy/retention review to [alternate destinations](references/dual-write-pattern.md); no automatic raw-payload fallback

## Output

- Safe init wrapper catching SDK failures, starting app in degraded mode
- `captureError()` with fixed, sanitized fallback status when capture is unavailable
- Explicit local-client versus remote-ingestion observations
- Circuit, storage, alternate-destination and lifecycle admission requirements
- Synthetic fixture findings and unresolved version/runtime/production evidence

## Error Handling

| Error | Cause | Solution |
|-------|-------|----------|
| App crashes on `Sentry.init()` | Invalid DSN or SDK bug | Wrap in try/catch via `initSentrySafe()` |
| Events lost on `SIGTERM` | No `Sentry.close()` before exit | Register signal handlers with `Sentry.close(2000)` |
| Suspected transport outage | Async failure or cooldown signal unverified | Inspect documented transport/drop evidence; local capture is not a network breaker |
| Events lost during network blip | SDK/transport behavior unknown | Record loss/unknowns and review native behavior before adding storage or retries |
| Silent event loss | Capture returns without ingestion evidence | Keep remote state unverified; do not turn capture/flush into a healthy verdict |
| Queue growth | Size, age or recovery unbounded | Hold persistence until byte/count/TTL, access and acknowledgement controls are designed and tested |
| `beforeSend` crashes pipeline | User hook throws | Drop the event, preserve intentional drops, and emit only a fixed diagnostic; never return raw data as recovery |

See [errors.md](references/errors.md) for extended troubleshooting.

## Examples

See [examples.md](references/examples.md) for synthetic recipe checks and bounded
operator reviews. They are not full-stack production integration evidence.

## Resources

- [Sentry JS Configuration](https://docs.sentry.io/platforms/javascript/configuration/) — `beforeSend`, `sampleRate`, init options
- [Custom Transports](https://docs.sentry.io/platforms/javascript/configuration/transports/) — retry and offline transports
- [Shutdown & Draining](https://docs.sentry.io/platforms/javascript/configuration/draining/) — `Sentry.close()` and `Sentry.flush()`
- [Sentry Python SDK](https://docs.sentry.io/platforms/python/) — `sentry_sdk.init()`, `flush()`, scope management
- [Sentry Status Page](https://status.sentry.io/) — monitor platform outages

## Next Steps

- Verify installed SDK compatibility with the safe-init recipe and review fixture failures
- Investigate real transport signals before selecting an adapter or circuit policy
- Review storage/forwarding admission and lifecycle deadlines before implementing them
- Keep live probes, account changes and additional destinations behind explicit owner authorization
