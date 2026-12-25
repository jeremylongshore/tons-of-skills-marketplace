---
name: finta-debug-bundle
description: >-
  Build a Finta diagnostic archive of API status, rate headers and record counts for rounds,
  investors and integrations, with no investor details. Use when a Finta sync fails or support needs evidence.
  Trigger with "debug finta", "finta support bundle", "finta investors not syncing".
allowed-tools: Read, Grep
version: 1.8.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- fundraising-crm
- investor-management
- finta
compatibility: Designed for Claude Code
---
# Finta Debug Bundle

## Overview

Collect the smallest diagnostic bundle needed to reproduce an integration failure while preserving investor and financial-data boundaries.

## Prerequisites

- An incident owner, an approved secure evidence location, and a retention deadline.
- A reproducible symptom and opaque correlation identifier.
- Redaction rules for credentials, contact details, financial terms, document links, and provider payloads.

## Instructions

1. Capture timestamps, service version, configuration references, aggregate counters, and redacted error categories.
2. Reproduce with a synthetic record or a read-only probe before collecting live data.
3. Review the bundle for secrets and sensitive fields, encrypt it in the approved location, and limit access to incident responders.
4. Delete or retire the bundle according to the retention decision after resolution.

## Output

Create a redacted incident bundle index with correlation ID, artifacts, access owner, retention date, reproduction outcome, and next action. Keep any sensitive original evidence outside the index in the approved secure location.

## Error Handling

- Stop collection if a secret, unredacted export, or unauthorized recipient is detected; rotate credentials if exposure is possible.
- Record missing diagnostics as a gap rather than expanding collection indiscriminately.
- Escalate suspected data exposure through the incident process before continuing normal troubleshooting.

## Examples

For a synthetic sync failure, retain the service version, an opaque event ID, and aggregate retry count. Verify the bundle contains neither contact emails nor tokens, grant access only to the incident owner, and remove it at the documented retention date.

Collect Finta API connectivity status and record counts for rounds, investors and integrations into a single diagnostic archive. This bundle helps troubleshoot CRM sync failures, missing investor records, round update errors, and authentication problems. Attach the output to Finta support tickets for faster resolution of fundraising workflow issues.

## Debug Collection Script

> Finta publishes no API reference we could verify. Set `FINTA_BASE_URL` to the address Finta gives you. Do not guess it: `finta.io` is a different company, and your key would go to them.

```bash
#!/bin/bash
set -euo pipefail
: "${FINTA_BASE_URL:?set to the API address Finta gave you}"
BUNDLE="debug-finta-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BUNDLE"

# Environment check
echo "=== Finta Debug Bundle ===" | tee "$BUNDLE/summary.txt"
echo "Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$BUNDLE/summary.txt"
echo "FINTA_API_KEY: ${FINTA_API_KEY:+[SET]}" >> "$BUNDLE/summary.txt"

# API connectivity
HTTP=$(curl -s -o /dev/null -w "%{http_code}" \
  -H "Authorization: Bearer ${FINTA_API_KEY}" \
  "${FINTA_BASE_URL}/rounds" 2>/dev/null || echo "000")
echo "API Status: HTTP $HTTP" >> "$BUNDLE/summary.txt"

# Status and record count only. Round terms and investor details must not enter the bundle.
count_only() {
  local body code
  body="$(mktemp)"
  code=$(curl -s -o "$body" -w "%{http_code}" \
    -H "Authorization: Bearer ${FINTA_API_KEY}" "${FINTA_BASE_URL}/$2" 2>/dev/null || echo "000")
  echo "$1: HTTP $code, records: $(jq 'if type == "array" then length else "not a list" end' "$body" 2>/dev/null || echo unknown)" \
    >> "$BUNDLE/summary.txt"
  rm -f "$body"
}
count_only "Rounds" "rounds"
count_only "Investors (first 10)" "investors?limit=10"
count_only "Integrations" "integrations"

# Rate limit headers
curl -s -D "$BUNDLE/rate-headers.txt" -o /dev/null \
  -H "Authorization: Bearer ${FINTA_API_KEY}" \
  "${FINTA_BASE_URL}/rounds" 2>/dev/null || true

tar -czf "$BUNDLE.tar.gz" "$BUNDLE" && rm -rf "$BUNDLE"
echo "Bundle: $BUNDLE.tar.gz"
```

## Analyzing the Bundle

```bash
tar -xzf debug-finta-*.tar.gz
cat debug-finta-*/summary.txt                  # Auth + connectivity overview
grep -i "ratelimit\|retry" debug-finta-*/rate-headers.txt
```

## Common Issues

| Symptom | Check in Bundle | Fix |
|---------|----------------|-----|
| API returns 401 | `summary.txt` shows HTTP 401 | Regenerate API key in Finta Settings > API Keys |
| Rounds list empty | `summary.txt` shows `Rounds` with 0 records | Verify rounds exist in Finta dashboard; check workspace permissions |
| Investor sync missing | `summary.txt` shows fewer `Investors` records than expected | Check the CRM integration in Finta Settings; re-authorize connection |
| Integration disconnected | `summary.txt` shows `Integrations` with a status other than 200 | Re-authenticate the integration from Finta Settings > Integrations |
| Rate limited (429) | `rate-headers.txt` shows Retry-After | Reduce polling frequency; batch investor lookups |

## Automated Health Check

```typescript
async function checkFinta(): Promise<void> {
  const key = process.env.FINTA_API_KEY;
  const baseUrl = process.env.FINTA_BASE_URL;
  if (!key || !baseUrl) { console.error("[FAIL] FINTA_API_KEY or FINTA_BASE_URL not set"); return; }

  const res = await fetch(`${baseUrl}/rounds`, {
    headers: { Authorization: `Bearer ${key}` },
  });
  console.log(`[${res.ok ? "OK" : "FAIL"}] API: HTTP ${res.status}`);

  if (res.ok) {
    const data = await res.json();
    console.log(`[INFO] Active rounds: ${Array.isArray(data) ? data.length : 0}`);
  }
}
checkFinta();
```

## Resources

- [Finta Website](https://www.trustfinta.com)

## Next Steps

See `finta-common-errors` for fundraising CRM sync and investor pipeline troubleshooting patterns.
