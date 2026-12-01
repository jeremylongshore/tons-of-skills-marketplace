# Reduce Error Volume

## Reduce Error Volume

### 1. Client-Side Filtering

Review installed SDK semantics and approved critical-path coverage before
changing filters. Keep random error sampling disabled unless its loss budget is
explicitly accepted; later hooks cannot restore an earlier drop.

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  // Do not randomly discard errors in this example.
  sampleRate: 1.0,

  // Ignore common noisy errors
  ignoreErrors: [
    'ResizeObserver loop limit exceeded',
    'Non-Error promise rejection',
    /Loading chunk \d+ failed/,
    'Network request failed',
    'AbortError',
  ],

  // Ignore errors from specific URLs
  denyUrls: [
    /extensions\//i,
    /^chrome:\/\//i,
    /^moz-extension:\/\//i,
    /^safari-extension:\/\//i,
  ],
});
```

### 2. Server-Side Filtering (Inbound Filters)

Enable in Sentry Dashboard:

Obtain approval for the exact rule/target and test synthetic critical cases
before activation. These controls can suppress meaningful events.

1. Project Settings > Inbound Filters
2. Enable:
   - Legacy browsers
   - Browser extensions
   - Web crawlers
   - Filtered by IP

### 3. Rate Limits

Use a client-key limit, not an undocumented project `sentry:rate-limit` option.
Review the exact key, current value, error-loss budget and restoration value
before owner-approved application. This example caps errors, not every billable
category, and does not reserve a bypass for critical errors.

```bash
# Approved example only: 1000 errors per hour on one selected client key.
curl --fail --silent --show-error -X PUT \
  -H "Authorization: Bearer $SENTRY_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"rateLimit": {"window": 3600, "count": 1000}}' \
  "https://sentry.io/api/0/projects/$ORG/$PROJECT/keys/$KEY_ID/" \
  | jq '{id, rateLimit}'
```

Do not print the full key response: it can include credentials and DSNs. Verify
the selected key's returned limit and separately review observed loss. Restore
the recorded prior `rateLimit` on the same key if the approved rollback triggers;
`null` disables this limit. Confirm the installed service contract against
[Update a Client Key](https://docs.sentry.io/api/projects/update-a-client-key/).
