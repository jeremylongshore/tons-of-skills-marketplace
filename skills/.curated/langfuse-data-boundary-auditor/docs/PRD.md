# PRD: langfuse-data-boundary-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Active (version 2.1.0)

## Problem

Teams send prompts, completions and metadata to Langfuse and later need to answer "what exactly
is stored, and for how long?" Masking runs in application code, so a missed instrumentation or a
new metadata key leaks raw data without anyone noticing. The usual check (open the UI, scroll a
few traces, look at the retention setting) misses nested metadata, covers a few rows, and
confuses the UI's access window with a deletion policy. Version 2.0.0 of this skill analysed a
hand-built receipt but never showed how to collect one (operator standard 843, rule 2a).

## Target users

| User                          | Context                             | Primary need                                                            |
| ----------------------------- | ----------------------------------- | ----------------------------------------------------------------------- |
| Data owner / privacy reviewer | Approving what an LLM app may store | A finding ledger against the approved field list                        |
| Platform engineer             | Asked to prove masking works        | A read-only capture and a deterministic audit                           |
| Security reviewer             | Retention or deletion question      | Configured retention kept apart from deletion evidence and other stores |

## Success criteria

1. Step 1 probes access and stops with a fixed error code before any capture.
2. Capture uses GET only, one fixed query per window, records collection times and marks any
   truncation as incomplete.
3. Every returned field path is compared with the owner policy; unknown and empty fields count.
4. Output contains counts and path hashes only, never payload values or credentials.
5. Retention, access windows and dataset/audit/external-copy coverage stay separate findings.
6. Eval cases cover positive, negative, edge and adversarial prompts (`eval-spec.yaml`).

## Scope

In: one project, one closed window up to 90 days, optional single-trace scope, Observations API
v2, the projects endpoint. Out: masking, exporting, deleting, changing retention, PII value
detection, other stores (datasets, audit logs, external copies) beyond recording whether a review
reference exists.

## Risks

| Risk                                              | Mitigation                                                                        |
| ------------------------------------------------- | --------------------------------------------------------------------------------- |
| The receipt itself is a raw data copy             | Mode 0600, overwrite refusal, small default page cap, loud warning, never printed |
| Rate limits on small plans                        | Default 5 pages; client honours `Retry-After`                                     |
| `retentionDays` absent from the projects response | Reported as not established; never inferred                                       |
| Field groups evolve                               | Group names validated against the documented list; core always requested          |
