# Verification Steps

Use synthetic intercepted checks by default. Any later live canary needs owner
authorization, exact project/environment/release scope and a bounded operation.
Keep missing observations UNKNOWN and distinguish local capture from ingestion.

## Verification Steps

### Test Error Capture

```typescript
// Test script to verify production setup
async function verifySentry() {
  const eventId = Sentry.captureMessage('Production verification test', {
    level: 'info',
    tags: { test: 'production-verify' },
  });

  console.log(`Local capture ID: ${eventId}; remote arrival unverified`);
  console.log('Check Sentry dashboard for this event');
}
```

### Verify Source Maps

```bash
# After deploying, verify source maps work
sentry-cli releases list
sentry-cli releases files $VERSION list

# Use an approved synthetic exception, not real customer payloads.
# Verify the exact event/build mapping before claiming source-map resolution.
```

### Check Connectivity

```bash
# Verify Sentry is reachable from production
curl -I https://sentry.io/api/0/

# Check DSN endpoint
curl -I "https://o123456.ingest.sentry.io/api/123456/envelope/"
```
