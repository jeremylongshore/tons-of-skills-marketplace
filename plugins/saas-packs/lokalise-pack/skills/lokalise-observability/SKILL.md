---
name: lokalise-observability
description: |
  Monitor a Lokalise integration with metrics for API errors, request time, translation progress
  and webhook freshness, plus Prometheus alerts that separate an API fault from unfinished
  translation. Use when implementing Lokalise monitoring, building a dashboard, or fixing alerts
  that fire for the wrong reason. Trigger with "lokalise monitoring", "lokalise metrics",
  "lokalise alerts", "monitor lokalise".
allowed-tools: Read, Write, Edit, Bash(curl:*), Bash(jq:*), Bash(npm:*), Bash(node:*)
version: 1.16.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- lokalise
- monitoring
- observability
- dashboard
compatibility: Designed for Claude Code
---
# Lokalise Observability

## Overview

Measure four things and alert on each one separately: API calls, translation progress, rate-limit
room and webhook freshness. Low progress is a translation problem, not an API outage, so the two
must never share an alert.

The code uses the official `@lokalise/node-api` SDK. Its field names were checked against version
18.0.0 on 2026-12-26.

## Prerequisites

- Node.js and `npm install @lokalise/node-api prom-client`
- A place that scrapes or receives metrics, such as Prometheus
- A Lokalise project ID

## Authentication

Create a read-only API token in Lokalise and export it as `LOKALISE_API_TOKEN`. The SDK sends it in
the `X-Api-Token` header. Keep it out of logs, metric labels and committed files.

## Instructions

### Step 1: Find what exists

Read the project's Lokalise client, job schedule and metrics setup. Reuse its metrics registry and
naming. Search for direct SDK calls, because a call outside the wrapper is invisible.

### Step 2: Add the collector

Copy the module from [the collector reference](references/collector.md) with Write, or use Edit to
merge it into an existing metrics file. It provides:

- `tracked(operation, call)`, which times a call and records its result and HTTP status
- `collectProject(projectId)`, which reads one project and sets progress and words left per language

One project request returns every language, so do not also list languages.

### Step 3: Check rate-limit room

Lokalise documents 6 requests a second for each token and IP address, and 10 requests at once for
each project. Read the live headers instead of hardcoding a limit:

```bash
curl -sS -o /dev/null -D - "https://api.lokalise.com/api2/projects/${LOKALISE_PROJECT_ID}" \
  -H "X-Api-Token: ${LOKALISE_API_TOKEN}" | grep -iE '^(HTTP|x-ratelimit)'
```

The window is one second, so a remaining count is out of date almost at once. Alert on `429`
answers, not on that count.

### Step 4: Track webhooks by age

In the receiver, check the `X-Secret` header first. Then set `lokalise_webhook_last_received_seconds`
to the current time, and count processing failures separately. A counter alone cannot show that
deliveries have stopped.

### Step 5: Add the alerts

Copy the rules from [the alert reference](references/alerts.md). Set each threshold from at least a
week of the project's own data, and tell the user which values are still guesses.

### Step 6: Prove it works

1. Run the collector once and confirm that every target language appears.
2. Use a wrong token in a test environment and confirm that the error counter rises with status 400
   or 401.
3. Run `promtool check rules` on the alert file.

## Output

- A metrics module with one wrapper for SDK calls and one project collector
- An alert file that has passed `promtool`
- A short note listing the calls that are not wrapped and the thresholds that need real data

## Error Handling

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Errors with status 429 | Too many requests at once | Queue the calls; keep one queue per token |
| Errors with status 400 or 401 | Wrong or revoked token | Replace the token; do not retry |
| Progress is missing for a language | The language is not in the project | Check the project's language list |
| Progress is flat but words left is 0 | Translation is finished | No action; the stall alert ignores it |
| Webhook age keeps growing | No activity, or deliveries stopped | Compare with recent changes in Lokalise |

## Examples

**French has been at 74% for two days.** API errors are at zero and request time is normal, so the
API works. `lokalise_words_to_do{language="fr"}` has not changed. Send it to the translation owner
with the project and language. Do not page the on-call engineer.

**Every language stopped updating at 09:00.** The error counter shows status 401 from 09:00. The
gauges are old values, not real progress. Replace the token, run the collector and check that the
last-success time moves.

## Resources

- [Collector module](references/collector.md)
- [Alert rules](references/alerts.md)
- [Lokalise API rate limits](https://developers.lokalise.com/reference/api-rate-limits)
- [Lokalise status page](https://status.lokalise.com)
- For event handling see `lokalise-webhooks-events`; for outages see `lokalise-incident-runbook`
