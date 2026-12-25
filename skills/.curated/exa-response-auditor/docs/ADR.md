# ADR: exa-response-auditor: compare the response with the request

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Accepted

## Context

The response lists a status for each URL it knows about. A URL it leaves out can only be noticed by
comparing with the request. `statuses[].source` says `cached` or `crawled`, and Exa may return an older
cached copy when a refetch fails, marked the same way as a recent one.

## Decision

Join on the requested URLs, not on the results. Report a cached page after a freshness request as
`unconfirmed`. Capture is a separate script: it prices the requests first, refuses any field whose price is
unknown, sends each call once and stores lengths and hashes.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Trust the HTTP status | It is 200 for the failures this skill exists to find |
| Search page text for error words | A page about rate limits would be flagged |
| Save full responses | Exa's terms may restrict storing results, and pages can hold personal data |
| Retry failed calls | A retry can be billed |

## Consequences

**Positive:** missing pages are visible and receipts can be kept safely.

**Accepted tradeoffs:** some fresh pages are reported as unconfirmed. Requests with unpriced fields must be captured elsewhere.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| Read | Read saved calls and receipts |
| Glob | Find saved calls |
| Bash(python3:*) | Run the audit and the capped capture |
