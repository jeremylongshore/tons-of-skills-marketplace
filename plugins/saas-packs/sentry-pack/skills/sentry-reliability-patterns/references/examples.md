# Synthetic Reliability Review Examples

## Initialization and Hook Failure

Use the safe-init recipe in `graceful-degradation.md` with an inert SDK. Check
absent hooks, sanitized replacement, intentional null/None drops, invalid returns,
synchronous failure and asynchronous JavaScript rejection. Failure diagnostics
must omit event payloads, exception messages/stacks and user context. These
checks exercise the published recipe; they do not establish SDK compatibility or
remote delivery.

In a marketplace source checkout with its pinned dependencies:

```bash
node --test scripts/sentry-safety-recipes.test.mjs
python3 -m unittest tests.test_sentry_safety_recipes -v
```

These tests live in the source repository, not as installed SDK or pack helpers.
They use only synthetic canaries and an inert SDK; no provider/account is called.

## An Outage with a Locally Returned Event ID

Input: local capture returns an ID; remote ingestion evidence is unavailable.
A useful report preserves that boundary and checks documented drop/transport
signals. Do not simulate five capture calls and claim that a network breaker
tripped: asynchronous transport failure needs a different actual signal.

## Durable Storage or Multiple Destinations

Input: an operator asks to avoid event loss during an outage. Keep additional
persistence/forwarding disabled while reviewing data classification, approved
projections, access/retention, byte/count/TTL limits, acknowledgement semantics
and recovery. Follow the queue and alternate-destination references. No raw
fallback, completed implementation, live test or lossless guarantee follows from
this example.
