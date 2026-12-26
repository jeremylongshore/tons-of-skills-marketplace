# ADR: firecrawl-migration-auditor: match patterns from a dated rule table

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

Firecrawl's two guides describe the changes in prose. Affected code spans five languages, manifests and MCP configs.

## Decision

Keep the rules in one JSON file with a source for each, strip comments, then match patterns. Report three statuses: dead, breaks, review.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Parse each language fully | Five parsers, and it would still miss options built at run time |
| Call the API and see what fails | Costs credits, and only tests code paths that run |
| Rewrite the code automatically | Several options have no direct replacement |

## Consequences

**Positive:** one table to update, and every finding can be traced to a page.

**Accepted tradeoffs:** a pattern can match unrelated code in a file that mentions Firecrawl, so each line must be read.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open the files and the report |
| Glob | Find the files to check |
| Bash(python3:*) | Run the audit |
