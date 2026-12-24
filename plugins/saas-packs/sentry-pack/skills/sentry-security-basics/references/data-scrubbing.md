# Error-Event Minimization Review

An error-event `beforeSend` hook runs before that event is transmitted. It does
not establish coverage for every enabled producer. The examples below illustrate
selected fields only; add domain-specific synthetic cases and an intercepted
transport before using a reviewed configuration. Unknown or malformed data must
not take an unsanitized fallback path.

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,
  sendDefaultPii: false,

  beforeSend(event, hint) {
    // --- Scrub sensitive headers ---
    if (event.request?.headers) {
      for (const name of Object.keys(event.request.headers)) {
        if (['authorization', 'cookie', 'x-api-key', 'x-auth-token'].includes(name.toLowerCase())) {
          delete event.request.headers[name];
        }
      }
    }

    // --- Scrub request body fields ---
    if (event.request?.data) {
      try {
        const data = typeof event.request.data === 'string'
          ? JSON.parse(event.request.data)
          : { ...event.request.data };

        const sensitiveKeys = [
          'password', 'passwd', 'secret', 'token',
          'ssn', 'credit_card', 'card_number', 'cvv',
          'api_key', 'apiKey', 'access_token', 'refresh_token',
        ];
        for (const key of Object.keys(data)) {
          if (sensitiveKeys.some(s => key.toLowerCase().includes(s))) {
            data[key] = '[REDACTED]';
          }
        }
        event.request.data = JSON.stringify(data);
      } catch {
        return null; // Unreviewed body format: do not send the original payload
      }
    }

    // --- Scrub PII from exception messages ---
    if (event.exception?.values) {
      for (const exc of event.exception.values) {
        if (exc.value) {
          // Email addresses
          exc.value = exc.value.replace(
            /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g,
            '[EMAIL_REDACTED]'
          );
          // IPv4 addresses
          exc.value = exc.value.replace(
            /\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b/g,
            '[IP_REDACTED]'
          );
          // Credit card numbers (with optional separators)
          exc.value = exc.value.replace(
            /\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g,
            '[CC_REDACTED]'
          );
          // Bearer tokens in messages
          exc.value = exc.value.replace(
            /Bearer\s+[A-Za-z0-9\-._~+/]+=*/g,
            'Bearer [TOKEN_REDACTED]'
          );
        }
      }
    }

    // --- Scrub user context ---
    if (event.user) {
      delete event.user.email;
      delete event.user.ip_address;
      // IDs can also identify people. Retain only with an explicit policy basis.
      delete event.user.id;
    }

    return event;
  },
});
```

Python equivalent using `before_send` (`sentry-sdk` 2.x):

```python
import re

def before_send(event, hint):
    # Scrub emails from exception messages
    if 'exception' in event:
        for exc in event['exception'].get('values', []):
            if exc.get('value'):
                exc['value'] = re.sub(
                    r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}',
                    '[EMAIL_REDACTED]',
                    exc['value']
                )
                exc['value'] = re.sub(
                    r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b',
                    '[IP_REDACTED]',
                    exc['value']
                )

    # Strip user PII
    if 'user' in event:
        event['user'].pop('email', None)
        event['user'].pop('ip_address', None)

    # Scrub request headers
    request = event.get('request', {})
    headers = request.get('headers', {})
    for key in list(headers):
        if key.lower() in ('authorization', 'cookie', 'x-api-key', 'x-auth-token'):
            headers.pop(key, None)

    return event

sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    send_default_pii=False,  # sentry-sdk 2.x only
    before_send=before_send,
)
```

**`sentry-sdk` 3.x:** `send_default_pii` was removed, and passing it raises `TypeError`.
`data_collection` replaces it with more permissive defaults, so a 3.x config must turn
off what `send_default_pii=False` used to exclude:

```python
sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    data_collection={
        "user_info": False,
        "http_bodies": [],
        "graphql": {"document": False, "variables": False},
        "gen_ai": {"inputs": False, "outputs": False},
        "mcp": {"inputs": False, "outputs": False},
        "database_query_data": False,
        "queues": False,
        # 3.x no longer scrubs local variables unless this is set
        "stack_frame_variables": {"mode": "denylist"},
    },
    before_send=before_send,
)
```

The [2.x to 3.x guide](https://docs.sentry.io/platforms/python/migration/2.x-to-3.x/)
also lists header, cookie and query-parameter denylist terms needed for close parity.
Verify the result with synthetic canaries.

## Verification Boundaries

Use synthetic canaries and an intercepted/disabled transport. Check mixed-case
headers, malformed bodies, exception text and explicitly attached identity.
These examples cover selected error fields only; inspect other context, stack
frame data, breadcrumbs and integrations separately. A truncation or hash is not
proof of anonymization. For breadcrumbs, inspect the installed `beforeBreadcrumb`
contract and test URLs, queries and breadcrumb data rather than assuming an error
hook covers them. Server-side controls remain a separate storage defense.
