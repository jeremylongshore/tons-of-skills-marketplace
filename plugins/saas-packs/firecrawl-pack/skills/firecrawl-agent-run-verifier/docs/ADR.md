# ADR: firecrawl-agent-run-verifier: check structure and sourcing, and say so

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

Firecrawl reports `failed` with `partial` data when the cap is reached. It does not document per-field confidence or citations, so sourcing depends on the schema.

## Decision

Use a small built-in schema check and a source-address check. Report field positions, not values.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Trust `completed` | It says the run ended, not that every field was found |
| Use a full schema library | Would need an install; rules that are not checked are named instead |
| Ask a model whether the data looks right | The answer cannot be repeated or tested |

## Consequences

**Positive:** the same run always gets the same verdict.

**Accepted tradeoffs:** a well-formed wrong value passes, and the report says this every time.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open the files and the report |
| Glob | Find the files to check |
| Bash(python3:*) | Run the check |
