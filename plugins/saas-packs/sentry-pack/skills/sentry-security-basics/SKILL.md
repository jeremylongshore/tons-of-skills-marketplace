---
name: sentry-security-basics
description: 'Configure Sentry security settings and data protection.

  Use when setting up PII scrubbing, managing sensitive data,

  configuring data scrubbing rules, or hardening Sentry for compliance.

  Trigger with phrases like "sentry security", "sentry PII",

  "sentry data scrubbing", "secure sentry", "sentry GDPR".

  '
allowed-tools: Read, Write, Edit, Grep, Bash(grep:*)
version: 1.52.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- sentry
- security
- pii
- data-scrubbing
- gdpr
compatibility: Designed for Claude Code
---
# Sentry Security Basics

## Overview

Configure Sentry's security posture: PII scrubbing with `beforeSend`, built-in data scrubbing, IP anonymization, browser SDK URL filtering, DSN vs auth token handling, CSP reporting, and GDPR data deletion. Covers both client-side (SDK) and server-side (dashboard) controls.

## Prerequisites

- Existing read access to the relevant project and sanitized SDK configuration; use additional permissions only for an explicitly approved operation
- `@sentry/node` >= 8.x or `@sentry/browser` >= 8.x installed (or `sentry-sdk` >= 2.x for Python)
- Compliance requirements identified (GDPR, SOC 2, HIPAA, CCPA)
- List of sensitive data patterns for your domain (PII fields, API keys, tokens)
- Installed SDK version, enabled producers and accountable security/privacy owner identified

Default to a read-only review and synthetic, intercepted tests. Record proposed
changes, exact targets, impact and rollback before seeking approval for account
mutations. Never print tokens or real customer payloads. Configuration examples
are partial illustrations, not proof of legal compliance or production coverage.

## Instructions

### Step 1 — Understand DSN vs Auth Token Security

The DSN (Data Source Name) is a **client-facing identifier** — it tells the SDK where to send events. It is NOT a secret.

```
https://<public-key>@o<org-id>.ingest.us.sentry.io/<project-id>
```

- The DSN **cannot** read data, delete events, or modify settings
- It is safe to ship in client-side JavaScript bundles
- Review available origin restrictions and quotas for abuse defense; origin headers and a public DSN are not strong authentication of every sender

Auth tokens **ARE secrets** — they grant API access to read/write/delete data:

```bash
# NEVER commit auth tokens — store in CI secrets or vault
# GitHub Actions: Settings > Secrets > SENTRY_AUTH_TOKEN
# GitLab CI: Settings > CI/CD > Variables (protected + masked)

# Generate tokens with MINIMAL scopes:
#   CI releases:   project:releases, org:read
#   Issue triage:  project:read, event:read
#   NEVER:         org:admin, member:admin in CI

# Rotate tokens quarterly — revoke unused tokens immediately
# Create separate tokens per pipeline (staging vs production)
```

### Step 2 — Disable Default PII Collection

First identify the installed SDK and its collection contract. Older JavaScript
versions use `sendDefaultPii`; newer versions provide `dataCollection` controls.
Do not copy the legacy flag into an unknown version and infer that collection is
disabled. Explicit context and enabled integrations need separate review.

For a version that documents this legacy option, an illustrative setting is:

```typescript
import * as Sentry from '@sentry/node';

Sentry.init({
  dsn: process.env.SENTRY_DSN,
  sendDefaultPii: false, // legacy option only; not a universal no-PII guarantee
});
```

Inventory automatic and explicit user/context data, headers, bodies, logs, replay,
attachments and instrumentation separately. Keep untested producers unknown.
An identifier or hash may remain personal data; do not label it anonymous merely
because it is not an email address. Check the Python version's contract separately.

```python
# Python equivalent, sentry-sdk 2.x only
import sentry_sdk

sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    send_default_pii=False,  # 2.x default, but be explicit
)
```

SDK 3.x removed `send_default_pii` and raises `TypeError` for it. On 3.x use `data_collection` instead: its defaults collect user info, HTTP bodies and more, so turn off the categories you do not want (for example `data_collection={"user_info": False, "http_bodies": []}`). The [2.x to 3.x guide](https://docs.sentry.io/platforms/python/migration/2.x-to-3.x/) lists every setting that matches the old `False` behavior. A 3.x example is in [data scrubbing](references/data-scrubbing.md).

### Step 3 — Client-Side PII Scrubbing with beforeSend

Review the installed error-hook contract and the partial TypeScript/Python
examples in [data scrubbing](references/data-scrubbing.md). Test mixed-case
headers, malformed bodies, explicit identity and hook failures with synthetic
canaries and an intercepted transport. Keep unsupported formats and untested
producers unresolved; never recover a failed privacy hook by returning raw data.

### Step 4 — Server-Side Data Scrubbing Rules

Configure in **Project Settings > Security & Privacy**:

| Setting | What it does |
|---------|-------------|
| **Data Scrubber** | Auto-scrubs fields matching common PII patterns (enabled by default) |
| **Sensitive Fields** | Custom field names to always scrub: `password`, `ssn`, `credit_card_number`, `api_key`, `secret`, `token`, `authorization` |
| **Safe Fields** | Fields excluded from scrubbing (e.g., `transaction_id`, `correlation_id`) |
| **Scrub IP Addresses** | Review available IP scrubbing and verify its product/field coverage |
| **Scrub Credit Cards** | Detects and removes card number patterns |

Organization-wide defaults: **Organization Settings > Security & Privacy** applies to all projects unless overridden at project level.

Confirm available controls in the actual deployment. Server-side scrubbing is a
storage defense; it does not prove restricted data never left the application or
that existing records, exports or backups were erased.

Advanced scrubbing rules (regex-based) can target specific event paths:

```
# Example server-side rules (configure in UI):
# Pattern: [a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}
# Target:  $message, $error.value, $extra.**
# Action:  Replace with [Filtered]

# Pattern: \b\d{3}-\d{2}-\d{4}\b
# Target:  $extra.**, $contexts.**
# Action:  Replace with [Filtered] (SSN pattern)
```

### Step 5 — Browser SDK URL Filtering

Use `denyUrls` and `allowUrls` to control which scripts generate captured errors:

```typescript
Sentry.init({
  dsn: process.env.SENTRY_DSN,

  // Ignore errors from third-party scripts
  denyUrls: [
    /extensions\//i,           // Browser extensions
    /^chrome:\/\//i,           // Chrome internal
    /^chrome-extension:\/\//i, // Chrome extensions
    /^moz-extension:\/\//i,    // Firefox extensions
    /graph\.facebook\.com/i,   // Facebook SDK
    /connect\.facebook\.net/i, // Facebook SDK
    /cdn\.jsdelivr\.net/i,     // CDN-hosted third-party
  ],

  // Only capture errors from your own code
  allowUrls: [
    /https?:\/\/(www\.)?example\.com/i,
    /https?:\/\/staging\.example\.com/i,
  ],
});
```

Where supported, review **Allowed Domains** as an origin restriction for the client key.
It is not proof that every sender is authenticated or authorized:

```
example.com
*.example.com
staging.example.com
```

### Step 6 — CSP Reporting via Sentry

Sentry can ingest Content-Security-Policy violation reports. Use the **Security Headers** endpoint (not the main DSN):

```
# Find the report URI in Project Settings > Security Headers
# Format: https://o<org-id>.ingest.us.sentry.io/api/<project-id>/security/?sentry_key=<public-key>
```

Add to your CSP header:

```
Content-Security-Policy: default-src 'self'; script-src 'self'; report-uri https://o123456.ingest.us.sentry.io/api/789/security/?sentry_key=abc123
```

Or use the newer `report-to` directive:

```
Report-To: {"group":"sentry","max_age":86400,"endpoints":[{"url":"https://o123456.ingest.us.sentry.io/api/789/security/?sentry_key=abc123"}]}
Content-Security-Policy: default-src 'self'; report-to sentry
```

### Step 7 — Review an Erasure Request Before Any Destruction

1. Establish the case authority, requester verification and accountable owner.
   Use a case identifier in the report, not a raw subject identifier or token.
2. Inventory the exact organization/projects and relevant data categories,
   including available exports and other copies. Record denied reads, pagination,
   missing products and retention information as gaps.
3. A subject search is a lead, not authorization to delete matching issues.
   Shared issues can contain other people's events. Document collateral impact;
   never pipe search results into deletion or expose an arbitrary-user erase route.
4. Propose exact resource operations using the currently documented provider
   contract and minimum permissions. Hold destructive action until the owner
   approves its scope and collateral impact. Do not escalate to blanket admin
   because a request returns 403.
5. Keep operation acceptance, observed resource state and whole-case acceptance
   separate. A queued response, 404, empty search or retention window alone does
   not prove all copies were erased or a legal request completed.

For the detailed case-review boundary, see
[Sentry data handling](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/68fc0b776833955bda1095f5df6d3ec2c21f7738/plugins/saas-packs/sentry-pack/skills/sentry-data-handling/SKILL.md). This skill produces a
review and proposed next steps; it does not execute erasure or certify compliance.

### Step 8 — Auth Token Hygiene Checklist

```bash
# Scan codebase for leaked auth tokens
grep -rl "sntrys_" --include="*.ts" --include="*.js" --include="*.py" \
  --include="*.env*" --include="*.yaml" --include="*.yml" \
  --exclude-dir=node_modules --exclude-dir=.git .

# Print filenames only, never matching credential values.
# A match needs review; other token formats and historical exposure remain in scope.
# For an exposed active token: revoke/rotate through the authorized owner.
```

Token best practices:

- **Separate tokens per environment** — never share between dev/staging/production
- **Minimal scopes** — `project:releases` + `org:read` for CI source map uploads
- **Set expiration dates** — 90 days max for CI tokens
- **Rotate quarterly** — calendar reminder, automate if possible
- **Audit ownership and use** through the currently documented token inventory; a partial list is not proof that every active token was reviewed

## Output

Write a review distinguishing observed configuration, synthetic checks and gaps:

- Installed-version collection controls and enabled producers inventoried
- Proposed minimization and synthetic pre-transmission checks, with untested fields/producers explicit
- Server-side storage defenses reviewed separately from transmission and erasure
- Browser URL-filter configuration and its coverage/visibility tradeoffs recorded
- Origin restriction and ingestion-abuse limitations documented
- Proposed CSP report endpoint and available verification evidence recorded
- Erasure scope, collateral impact, authority and unresolved evidence recorded; no case completion claimed
- Token placement, scopes, ownership and expiry evidence recorded without token values

## Error Handling

| Error | Cause | Solution |
|-------|-------|----------|
| PII appears in captured events | Versioned collection or explicit data paths are not controlled | Inspect installed SDK and producers, minimize before transmission, and use synthetic intercepted tests; do not assert one flag covers every path |
| Auth token leaked in repo | Token committed to version control | Authorized revocation/rotation and exposure review; `.gitignore` does not revoke a token or remove committed history |
| Events from unknown domains | DSN used by unauthorized origins | Configure Allowed Domains in Project Settings > Client Keys > Configure |
| CSP reports not appearing | Wrong report URI or missing `sentry_key` param | Use the Security Headers endpoint from Project Settings, not the main DSN |
| `beforeSend` drops all events | Callback returns `null` instead of `event` | Ensure every code path returns the `event` object; return `null` only to intentionally drop |
| Server scrubber too aggressive | Safe fields being redacted | Add field names to the Safe Fields list in Security & Privacy settings |
| Erasure operation denied or incomplete | Missing authority, resource scope or permissions | Hold the operation and resolve exact scope/owner authorization; never grant blanket administration or declare the case complete |

## Examples

### TypeScript — Partial Legacy Error-Hook Illustration

Use only after checking SDK compatibility and adding tests for the actual
producer inventory. This example does not establish production privacy coverage.

```typescript
import * as Sentry from '@sentry/node';

Sentry.init({
  dsn: process.env.SENTRY_DSN,
  environment: process.env.NODE_ENV,
  sendDefaultPii: false,

  beforeSend(event, hint) {
    // Strip PII from exception values
    event.exception?.values?.forEach(exc => {
      if (exc.value) {
        exc.value = exc.value
          .replace(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g, '[EMAIL]')
          .replace(/\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b/g, '[IP]')
          .replace(/\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g, '[CC]');
      }
    });

    // Strip auth headers
    if (event.request?.headers) {
      delete event.request.headers['Authorization'];
      delete event.request.headers['Cookie'];
    }

    // Drop user identity here; pseudonymous IDs need their own policy basis.
    delete event.user;

    return event;
  },

  beforeSendTransaction(event) {
    // Scrub PII from transaction names (e.g., /users/john@example.com/profile)
    if (event.transaction) {
      event.transaction = event.transaction.replace(
        /[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g,
        '[EMAIL]'
      );
    }
    return event;
  },
});
```

### Python — Django with PII Scrubbing (`sentry-sdk` 2.x)

On 3.x, replace `send_default_pii` with `data_collection` as shown in [data scrubbing](references/data-scrubbing.md).

```python
import os
import re
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
IP_RE = re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b')

def before_send(event, hint):
    # Scrub exception messages
    for exc in event.get('exception', {}).get('values', []):
        if exc.get('value'):
            exc['value'] = EMAIL_RE.sub('[EMAIL]', exc['value'])
            exc['value'] = IP_RE.sub('[IP]', exc['value'])

    # Strip sensitive headers
    headers = event.get('request', {}).get('headers', {})
    for h in ['Authorization', 'Cookie', 'X-Api-Key']:
        headers.pop(h, None)

    # Scrub user PII
    user = event.get('user', {})
    user.pop('email', None)
    user.pop('ip_address', None)

    return event

sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    integrations=[DjangoIntegration()],
    send_default_pii=False,  # sentry-sdk 2.x only
    before_send=before_send,
    traces_sample_rate=0.1,
)
```

## Resources

- [Scrubbing Sensitive Data](https://docs.sentry.io/platforms/javascript/data-management/sensitive-data/)
- [Advanced Data Scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/advanced-datascrubbing/)
- [Security & Privacy Settings](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/)
- [Auth Tokens](https://docs.sentry.io/api/guides/create-auth-token/)
- [GDPR & Data Privacy](https://docs.sentry.io/security-legal-pii/security/)
- Security Headers (CSP)

## Next Steps

- **sentry-incident-runbook** — investigate security-related events with scoped incident evidence
- **sentry-performance-tracing** — review tracing and its separate data paths
- **sentry-release-management** — review source-map uploads and their privileged credentials
