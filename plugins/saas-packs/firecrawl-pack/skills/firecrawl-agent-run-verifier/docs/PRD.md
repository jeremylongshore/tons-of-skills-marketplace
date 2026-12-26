# PRD: firecrawl-agent-run-verifier

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.4

## Problem

A Firecrawl agent returns neat JSON whether or not it found everything. A run stopped by its credit cap can leave partial rows. A finished run can hold text where a number belongs, or rows with no source.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Analyst | A run is finished | Which rows can be used |
| Engineer | Results load into a database | A clear pass or fail before loading |

## Success criteria

1. Each planted run gets its planted verdict.
2. A run stopped by its cap is never accepted.
3. Values from the run never reach the report.

## Functional requirements

- **FR-1:** Check the result against its schema.
- **FR-2:** Flag blanks, placeholders and rows with no source address.
- **FR-3:** Tell finished, partial, failed and running apart.
- **FR-4:** Name schema rules that were not checked.

## Out of scope

- Checking whether a value is true.
- Starting, continuing or cancelling a run.
- Reading the run's step-by-step trace.
