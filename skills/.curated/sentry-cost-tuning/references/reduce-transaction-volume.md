# Reduce Transaction Volume

## Reduce Transaction Volume

### Aggressive Sampling

Trace sampling and error sampling are separate. Check the installed callback
contract and parent decision handling; these examples do not promise invoice
savings or complete trace coverage.

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  // Dynamic sampling example; do not add a second rate as an assumed fallback.
  tracesSampler: (ctx) => {
    // Never trace health checks
    if (ctx.name?.includes('health')) return 0;

    // Very low rate for common endpoints
    if (ctx.name?.includes('/api/')) return 0.001;

    return 0.01;
  },
});
```

### Skip Unimportant Transactions

```typescript
tracesSampler: (ctx) => {
  const name = ctx.name ?? '';

  // Skip static assets
  if (/\.(js|css|png|jpg|svg)$/.test(name)) return 0;

  // Skip bots
  const userAgent = ctx.request?.headers?.['user-agent'];
  if (userAgent?.includes('bot')) return 0;

  return 0.05;
},
```
