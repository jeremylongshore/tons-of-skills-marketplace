---
name: fathom-debug-bundle
description: |
  Create a Fathom diagnostic archive with API status, recent meetings, transcript availability and rate-limit headers to debug an integration.
  Use when transcripts are missing or a support case needs evidence.
  Trigger with "debug Fathom errors", "collect Fathom diagnostics".
allowed-tools: Read, Bash(curl:*), Grep
version: 1.7.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- meeting-intelligence
- ai-notes
- fathom
compatibility: Designed for Claude Code
---
# Fathom Debug Bundle

## Prerequisites

- An issue owner, affected environment, approved incident/support destination, and strict redaction policy for meeting content and credentials.

## Instructions

1. Collect only correlation IDs, environment, versions, configuration state, status classes, and aggregate timing.
2. Review the bundle for recordings, transcripts, participant data, CRM records, tokens, and private links before distribution.
3. Reproduce with a synthetic meeting/test account and retain the minimum approved evidence.

## Output

- A minimal redacted diagnostic bundle with owner, scope, evidence, and safe escalation/recovery path.

## Error Handling

| Condition | Safe response |
|---|---|
| Bundle contains meeting/participant data | Stop distribution, restrict access, and recreate it with stronger redaction. |
| Credentials appear | Revoke/rotate first, then assess the exposure. |
| Issue cannot reproduce | Record environment differences and keep it open for evidence. |

## Examples

For a CRM-sync failure, collect opaque meeting/action IDs, environment, mapping version, status class, and timestamp, then reproduce with a synthetic record. Do not attach recordings, transcript text, contact details, or tokens to the case.

## Overview

Collect Fathom API connectivity status, meeting recording metadata, transcript availability, and authentication state into a single diagnostic archive. This bundle helps troubleshoot missing transcripts, failed meeting syncs, webhook delivery issues, and API authentication problems. Attach the output to Fathom support tickets so engineers can diagnose integration failures without back-and-forth.

## Debug Collection Script

```bash
#!/bin/bash
set -euo pipefail
BUNDLE="debug-fathom-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BUNDLE"

# Environment check
echo "=== Fathom Debug Bundle ===" | tee "$BUNDLE/summary.txt"
echo "Generated: $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$BUNDLE/summary.txt"
echo "FATHOM_API_KEY: ${FATHOM_API_KEY:+[SET]}" >> "$BUNDLE/summary.txt"

# API connectivity
HTTP=$(curl -s -o /dev/null -w "%{http_code}" \
  -H "X-Api-Key: ${FATHOM_API_KEY}" \
  https://api.fathom.ai/external/v1/meetings?limit=1 2>/dev/null || echo "000")
echo "API Status: HTTP $HTTP" >> "$BUNDLE/summary.txt"

# Recent meetings (last 5): IDs and timestamps only, never titles, attendees or summaries
curl -s -H "X-Api-Key: ${FATHOM_API_KEY}" \
  "https://api.fathom.ai/external/v1/meetings?limit=5" 2>/dev/null \
  | jq '{meetings: [.items[]? | {recording_id, created_at}]}' \
  > "$BUNDLE/recent-meetings.json" 2>/dev/null || true

# Check transcript availability for latest meeting
RECORDING_ID=$(curl -s -H "X-Api-Key: ${FATHOM_API_KEY}" \
  "https://api.fathom.ai/external/v1/meetings?limit=1" 2>/dev/null \
  | jq -r '.items[0].recording_id // empty' 2>/dev/null || true)
if [ -n "$RECORDING_ID" ]; then
  # Record only the HTTP status. The transcript itself must not enter the bundle.
  TRANSCRIPT_HTTP=$(curl -s -o /dev/null -w "%{http_code}" \
    -H "X-Api-Key: ${FATHOM_API_KEY}" \
    "https://api.fathom.ai/external/v1/recordings/$RECORDING_ID/transcript" 2>/dev/null || echo "000")
  echo "Latest transcript: HTTP $TRANSCRIPT_HTTP" >> "$BUNDLE/summary.txt"
fi

# Rate limit headers
curl -s -D "$BUNDLE/rate-headers.txt" -o /dev/null \
  -H "X-Api-Key: ${FATHOM_API_KEY}" \
  https://api.fathom.ai/external/v1/meetings?limit=1 2>/dev/null || true

tar -czf "$BUNDLE.tar.gz" "$BUNDLE" && rm -rf "$BUNDLE"
echo "Bundle: $BUNDLE.tar.gz"
```

## Analyzing the Bundle

```bash
tar -xzf debug-fathom-*.tar.gz
cat debug-fathom-*/summary.txt                    # API auth + connectivity
jq '.meetings[] | {recording_id, created_at}' debug-fathom-*/recent-meetings.json
grep -i "ratelimit\|retry" debug-fathom-*/rate-headers.txt
```

## Common Issues

| Symptom | Check in Bundle | Fix |
|---------|----------------|-----|
| API returns 401 | `summary.txt` shows HTTP 401 | Regenerate API key in Fathom Settings > Integrations |
| Meetings list empty | `recent-meetings.json` has no entries | Verify Fathom recorder joined meetings; check calendar integration |
| Transcript unavailable | `summary.txt` shows a transcript status other than 200 | Wait for processing to complete (typically 5-15 min after meeting ends) |
| Rate limited (429) | `rate-headers.txt` shows Retry-After header | Reduce polling frequency; implement exponential backoff |
| Webhook not firing | `summary.txt` shows API is reachable but no data | Verify webhook URL in Fathom dashboard; check endpoint returns 200 |

## Automated Health Check

```typescript
async function checkFathom(): Promise<void> {
  const key = process.env.FATHOM_API_KEY;
  if (!key) { console.error("[FAIL] FATHOM_API_KEY not set"); return; }

  const res = await fetch("https://api.fathom.ai/external/v1/meetings?limit=1", {
    headers: { "X-Api-Key": key },
  });
  console.log(`[${res.ok ? "OK" : "FAIL"}] API: HTTP ${res.status}`);

  if (res.ok) {
    const data = await res.json();
    console.log(`[INFO] Meetings accessible: ${data.items?.length ?? 0} returned`);
  }
  const remaining = res.headers.get("x-ratelimit-remaining");
  if (remaining) console.log(`[INFO] Rate limit remaining: ${remaining}`);
}
checkFathom();
```

## Resources

- [Fathom Status](https://status.fathom.video)

## Next Steps

See `fathom-common-errors` for transcript sync and webhook troubleshooting patterns.
