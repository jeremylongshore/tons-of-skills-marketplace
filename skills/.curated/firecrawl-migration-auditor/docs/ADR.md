# ADR: firecrawl-migration-auditor: match dated rules, let Claude edit, and run again

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

Firecrawl's guides describe the changes in prose and offer a migration prompt. Affected code spans seven languages, manifests, MCP configs and workflow exports. SDK behaviour also changed twice after v2: method names were removed, then came back as aliases.

## Decision

Keep the rules in one JSON file with a source for each, strip comments, then match patterns. Report dead, breaks or review. Claude proposes and makes the edits; the script measures before and after.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Parse each language fully | Seven parsers, and it would still miss options built at run time |
| Call the API and see what fails | Costs credits, and only tests code paths that run |
| Let the script rewrite code | Several options have no direct replacement, so each edit needs judgement |
| Only point to Firecrawl's prompt | It gives no list to check against, and no way to show that nothing is left |
| Call old method names dead | Wrong on current SDKs, where they work with a warning |

## Consequences

**Positive:** one table to update, and the result can be repeated by someone else.

**Accepted tradeoffs:** a pattern can match unrelated code in a file that mentions Firecrawl, so each line must be read.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open each line before relying on it |
| Edit | Make the changes the user approved |
| Glob | Find the files to check |
| Bash(python3:*) | Run the audit |
