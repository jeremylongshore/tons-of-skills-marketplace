# Strategies To Reduce Event Volume

## Strategies to Reduce Event Volume

### 1. Error Sampling

This example samples nonfatal events in the hook only. It leaves SDK error
sampling at 1.0 so a fatal event is not randomly discarded before this hook.
Earlier filters and downstream failures can still drop it; this is not a
delivery guarantee. Obtain an explicit coverage/loss decision before adoption.

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  // No earlier random error sampling.
  sampleRate: 1.0,

  // Or use dynamic sampling
  beforeSend(event, hint) {
    // Keep eligible fatal events at this hook; do not claim forced ingestion.
    if (event.level === 'fatal') return event;

    // Sample other errors
    if (Math.random() > 0.1) return null;
    return event;
  },
});
```

### 2. Transaction Sampling

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  // Dynamic trace example; check installed SDK callback semantics.
  tracesSampler: (ctx) => {
    // Parent trace sampling is not a signal that an error occurred.
    if (typeof ctx.parentSampled === 'boolean') return ctx.parentSampled;

    // Skip health checks
    if (ctx.name?.includes('health')) return 0;

    // Lower rate for high-volume endpoints
    if (ctx.name?.includes('/api/')) return 0.01;

    return 0.1;
  },
});
```

### 3. Ignore Common Errors

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  ignoreErrors: [
    // Browser errors
    'ResizeObserver loop limit exceeded',
    'ResizeObserver loop completed with undelivered notifications',

    // Network errors
    'Network request failed',
    'Failed to fetch',
    'Load failed',

    // User-caused
    'User aborted',
    'AbortError',
  ],

  denyUrls: [
    // Third-party scripts
    /extensions\//i,
    /^chrome:\/\//i,
    /^moz-extension:\/\//i,
  ],
});
```

### 4. Deduplication

Fingerprinting controls grouping, not captured/billed event count. Any SDK
dedupe integration must be checked against the installed platform/version.

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  // Custom fingerprinting for grouping
  beforeSend(event) {
    if (event.exception?.values?.[0]?.type === 'NetworkError') {
      event.fingerprint = ['network-error'];
    }
    return event;
  },
});
```

### 5. Client-Side Filtering

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  beforeSend(event, hint) {
    const error = hint.originalException;

    // Don't send validation errors
    if (error?.name === 'ValidationError') return null;

    // Don't send 4xx client errors
    if (error?.status >= 400 && error?.status < 500) return null;

    // Don't send during development
    if (process.env.NODE_ENV === 'development') return null;

    return event;
  },
});
```
