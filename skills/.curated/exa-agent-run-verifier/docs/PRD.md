# PRD: exa-agent-run-verifier

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-exa-v2-operator-prd.md` § 5.4

## Problem

An Agent run that hits its cost cap is still marked completed and returns what it found. Fields may be
empty, uncited or low in confidence. Someone reading "completed" relies on all of it.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Analyst | About to use Agent output | Which fields are ready |
| Engineer | Runs Agent jobs in a pipeline | A check that fails loudly |

## Success criteria

1. Every planted field gets its known state.
2. A run that stopped at a limit is never accepted.
3. Field values never appear in the report.
4. The report says that a citation is not proof.

## Functional requirements

- **FR-1:** Check status, stop reason, cost and cap.
- **FR-2:** Check the output against the request's schema and name the rules not checked.
- **FR-3:** Mark each field accept, review or reject.
- **FR-4:** Compare records returned with records wanted.
- **FR-5:** Get a run by ID without saving it.

## Out of scope

- Starting, stopping or cancelling runs.
- Reading the cited pages.
- Runs without structured output, beyond saying so.
