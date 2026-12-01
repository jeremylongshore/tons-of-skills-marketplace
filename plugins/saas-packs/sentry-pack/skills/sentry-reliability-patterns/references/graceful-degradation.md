# Graceful Degradation

## Safe Initialization — TypeScript

```typescript
// lib/sentry-safe.ts — contain telemetry failures; keep application errors separate
import * as Sentry from '@sentry/node';

let sentryAvailable = false;

export function initSentrySafe(
  dsn: string,
  options: Partial<Sentry.NodeOptions> = {},
): boolean {
  try {
    Sentry.init({
      dsn,
      environment: options.environment ?? process.env.NODE_ENV ?? 'development',
      release: options.release ?? process.env.RELEASE_SHA,
      sampleRate: options.sampleRate ?? 1.0,
      ...options,
      async beforeSend(event, hint) {
        // Missing hooks keep SDK behavior; configured privacy/filter hooks own
        // their keep/drop decision. Never turn an intentional null into a send.
        if (options.beforeSend === undefined) return event;
        try {
          const filtered = await options.beforeSend(event, hint);
          if (filtered === null) return null;
          if (filtered && typeof filtered === 'object' && !Array.isArray(filtered)) {
            return filtered;
          }
          console.warn('[Sentry] Invalid hook result; event dropped');
          return null;
        } catch {
          // Exception messages/stacks may contain the same restricted data.
          console.warn('[Sentry] Event hook failed; event dropped');
          return null;
        }
      },
    });

    // Verify client was actually created (invalid DSN silently produces no client)
    sentryAvailable = !!Sentry.getClient();
    if (!sentryAvailable) {
      console.warn('[Sentry] Client not created — DSN may be invalid or empty');
    }
    return sentryAvailable;
  } catch {
    console.error('[Sentry] Initialization failed; telemetry unavailable');
    sentryAvailable = false;
    return false;
  }
}

/** Local client state only; not evidence of transport or remote ingestion. */
export function isSentryActive(): boolean {
  return sentryAvailable;
}

/** Clear this helper's local marker; no circuit breaker is implemented here. */
export function setSentryUnavailable(): void {
  sentryAvailable = false;
}

/** Supply only policy-reviewed context; this helper does not certify its contents. */
export function captureError(
  error: Error,
  context?: Record<string, unknown>,
): string | undefined {
  if (!sentryAvailable) {
    writeToFallbackLog();
    return undefined;
  }

  try {
    let eventId: string | undefined;
    Sentry.withScope((scope) => {
      if (context) scope.setContext('error_context', context);
      eventId = Sentry.captureException(error);
    });
    return eventId;
  } catch {
    writeToFallbackLog();
    return undefined;
  }
}

function writeToFallbackLog(): void {
  // Deliberately omit the original event, error, stack, user and context.
  // A richer fallback needs its own reviewed minimizer and retention controls.
  console.warn('[Sentry] Capture unavailable; diagnostic payload omitted');
}
```

The hook wrapper stays after the option spread so a caller cannot replace it.
It awaits supported asynchronous JavaScript hooks, preserves `null`, and drops
the event on invalid results or exceptions. A malformed configured hook is not
an absent hook: non-callable values are contained by the same drop path.
Losing this telemetry is preferable
to bypassing a failed privacy control. It does not make an absent hook a scrubber
or cover other producers such as logs, replay and attachments. Verify the installed
SDK contract and required collection controls separately.

Use an intercepted transport and synthetic canaries to check keep, drop, invalid
return, rejection and fallback paths. Client creation and a returned event ID
are local observations; neither proves delivery. Keep the application's own
error/response contract intact when reporting fails.

## Application Entrypoint Wiring

```typescript
// app.ts — startup
import { initSentrySafe } from './lib/sentry-safe';

const sentryReady = initSentrySafe(process.env.SENTRY_DSN ?? '', {
  environment: process.env.NODE_ENV,
  release: process.env.RELEASE_SHA,
  tracesSampleRate: 0.2,
});

console.log(`Sentry client: ${sentryReady ? 'created locally' : 'unavailable'}`);

// App starts regardless of Sentry status
startServer();
```

## Safe Initialization — Python

```python
import sentry_sdk
import os

_sentry_available = False

def init_sentry_safe(dsn: str, **kwargs) -> bool:
    """Initialize Sentry safely — app continues if SDK fails."""
    global _sentry_available
    try:
        hook = kwargs.get("before_send")

        def guarded_before_send(event, hint):
            if hook is None:
                return event
            try:
                filtered = hook(event, hint)
                if filtered is None or isinstance(filtered, dict):
                    return filtered
                print("[Sentry] Invalid hook result; event dropped")
                return None
            except Exception:
                print("[Sentry] Event hook failed; event dropped")
                return None

        sentry_sdk.init(
            dsn=dsn,
            environment=kwargs.get("environment", os.getenv("SENTRY_ENVIRONMENT", "development")),
            release=kwargs.get("release", os.getenv("RELEASE_SHA")),
            traces_sample_rate=kwargs.get("traces_sample_rate", 0.2),
            **{k: v for k, v in kwargs.items()
               if k not in ("environment", "release", "traces_sample_rate", "before_send")},
            before_send=guarded_before_send,
        )
        client = sentry_sdk.get_client()
        _sentry_available = client is not None and client.is_active()
        if not _sentry_available:
            print("[Sentry] Client not active — DSN may be invalid")
        return _sentry_available
    except Exception:
        print("[Sentry] Initialization failed; telemetry unavailable")
        _sentry_available = False
        return False

def is_sentry_active() -> bool:
    return _sentry_available
```

## Missing DSN Handling

```typescript
Sentry.init({
  // DSN can be undefined — SDK disables itself gracefully
  dsn: process.env.SENTRY_DSN,
  enabled: !!process.env.SENTRY_DSN,
  beforeSend(event) {
    // Only called if DSN is set
    return event;
  },
});

// Safe to call even without DSN — becomes a no-op
Sentry.captureMessage('Test');
```

---
*[Tons of Skills](https://tonsofskills.com) by [Intent Solutions](https://intentsolutions.io)*
