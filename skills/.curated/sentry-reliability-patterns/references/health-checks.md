# Local Telemetry State and Delivery Evidence

Do not send an event on every health request. It creates volume and cannot prove
end-to-end delivery from a capture ID or flush result. Keep telemetry diagnostics
behind existing authorized management access and separate from app liveness.

## Local State Example

The following function performs no network probe and makes no delivery claim:

```typescript
import * as Sentry from '@sentry/node';

export function describeSentryLocalState() {
  return {
    local_client: Sentry.getClient() ? 'present' : 'absent',
    remote_ingestion: 'unverified',
  };
}
```

A present client may be disabled, filtered, rate-limited or unable to transmit.
Do not rename that observation `healthy`. Avoid exposing raw configuration,
credentials, release metadata or exception text in a public status endpoint.

## Separate Verification

Inspect sanitized SDK drop/queue evidence and version-specific transport
observations separately. If authorized live verification is required, propose one
bounded synthetic canary with exact project/environment/release scope, time and
owner approval. Correlate remote evidence for that event; do not generalize it to
all producers or future delivery. This repository's checks use an inert SDK and
synthetic fixtures only; live ingestion and production health remain unproved.
