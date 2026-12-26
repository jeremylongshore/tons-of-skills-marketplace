# ADR: firecrawl-spend-reconciler: price from a dated table and refuse the unknown

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

Firecrawl reports credits per job, but bills crawls in the background. Its billing page lists what each extra costs.

## Decision

Copy the published prices into one dated file. Show a range where the docs and user reports differ about the first PDF page.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Run a small job and scale it up | Costs credits, and the mix of pages changes |
| Give an agent run an average price | It has no fixed price; only the cap is certain |
| Call every mismatch an overcharge | Billing can arrive hours later |

## Consequences

**Positive:** a limit can be set before the job runs.

**Accepted tradeoffs:** the table must be read again when prices change, and a few cases can only be answered from the dashboard.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open the files and the report |
| Glob | Find the files to check |
| Bash(python3:*) | Run the report |
