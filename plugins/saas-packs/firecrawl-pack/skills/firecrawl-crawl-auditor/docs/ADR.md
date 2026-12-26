# ADR: firecrawl-crawl-auditor: check pages, not counters

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

The job's counters are defined so that they can match while pages are missing. Firecrawl's docs say to read them with the error list. Results are deleted after 24 hours.

## Decision

Classify every document, add the error list, and treat every gap as a warning. Save sizes and hashes instead of text.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Compare completed with total | This is the mistake the skill exists to catch |
| Save full pages | Copies third-party and possibly private text to disk |
| Fetch each page again to compare | Costs credits and changes over time |

## Consequences

**Positive:** a result can be checked again later from a small private receipt.

**Accepted tradeoffs:** a receipt cannot show what a page said. The PDF check uses a simple length rule, so its finding is "suspect", not "wrong".

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open the files and the report |
| Glob | Find the files to check |
| Bash(python3:*) | Run the capture and the audit |
