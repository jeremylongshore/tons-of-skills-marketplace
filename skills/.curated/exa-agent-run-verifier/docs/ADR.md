# ADR: exa-agent-run-verifier: judge fields, not the run

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Accepted

## Context

The spec says every stop reason except `error` and `cancelled` means the run completed. Citations are
listed by field name, and the spec does not fix the format of that name.

## Decision

Give each output field its own state and accept a run only when all are accepted. Read several styles of
field name. Check the common schema rules with the standard library and list any others as not checked.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Trust `status: completed` | It includes runs that ran out of budget |
| One score for the run | Hides which fields to drop |
| Use a schema library | The skill would need an install step |
| Check citations by fetching pages | Costs money and needs judgement; left to the user |

## Consequences

**Positive:** the user can keep good fields and drop the rest.

**Accepted tradeoffs:** it does not test whether a source supports a claim. Unusual schema rules are reported, not checked.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| Read | Read the saved run and the report |
| Glob | Find saved runs |
| Bash(python3:*) | Run the check |
