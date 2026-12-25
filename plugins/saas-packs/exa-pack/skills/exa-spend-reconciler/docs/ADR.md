# ADR: exa-spend-reconciler: keep three cost figures apart

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Accepted

## Context

Exa publishes prices, returns `costDollars` with each response and records usage per key. Its spec says
the response value is not an invoice record. The usage response puts the live key in `api_key_id`.

## Decision

Show three separate figures with the number of calls each covers. Use exact decimal arithmetic. Fetch
usage in memory and keep only the total, period and price lines.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| One blended total | Hides which part is known and which is estimated |
| Price every call from the table | Metered Agent runs have no fixed price |
| Treat a missing cost as zero | Understates spend without saying so |
| Ask the user to save the usage response | It would put a live key on disk |

## Consequences

**Positive:** each number can be traced to its source.

**Accepted tradeoffs:** the three totals often differ, and the report must explain why. Billed usage needs access that many teams lack.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| Read | Read saved calls and the report |
| Glob | Find saved calls |
| Bash(python3:*) | Run the report |
