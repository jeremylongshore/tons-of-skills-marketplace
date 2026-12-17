# PRD: mistral-data-boundary-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Active (version 2.0.0)
**Pack PRD:** `000-docs/003-PR-PRDC-mistral-v2-operator-prd.md` § 5.5 (approved 2026-12-16)

## Problem

A security or privacy reviewer asks "is our Mistral usage covered by zero data retention, and does
it stay in the EU?" ZDR covers stateless endpoints only, excludes agents, conversations,
libraries, batch files, `/v1/files` and Observability traces, and excludes Labs and Public
Preview models. The global host gives no region guarantee. Version 1.x answered with policy prose
(`mistral-data-handling`) whose exclusion list was stale and which had no way to find the code
paths or the stored files.

## Target users

| User | Context | Primary need |
| ---- | ------- | ------------ |
| Security or privacy reviewer | ZDR request, region requirement, vendor review | Every data path with its documented ZDR class and region |
| Platform engineer | New integration sending user data to Mistral | A repeatable scan and a read-only capture |
| Enterprise admin | Access review | Organization admins with no recent activity (not proven live) |

## Success criteria

1. Step 1 probes access and names the missing piece; the code scan still runs without a key.
2. Every call path is found and classified `zdr_eligible`, `zdr_excluded` or
   `zdr_excluded_public_preview` against a dated table, with a warning after 30 days.
3. Region is checked per call path; the global host never counts as EU or US.
4. Files with no expiry or Workspace-wide visibility are counted from `GET /v1/files`.
5. Account state the skill cannot see (ZDR approval, default retention, training opt-out) is an
   open item, never a fact.
6. Every planted answer in the seed fixtures is asserted by a test; eval cases cover positive,
   negative, edge and adversarial prompts.

## Scope

In: code scan, `GET /v1/models`, `GET /v1/files`, optional `GET /v1/admin/users` and
`/v1/admin/roles` (Enterprise, fixture-tested). Out: requesting ZDR, privacy toggles, deleting or
re-uploading files, changing roles, calling any inference endpoint.

## Risks

| Risk | Mitigation |
| ---- | ---------- |
| Large 4 stage Unknown (research Q8) | Treated as Public Preview and listed as an open item |
| File `expiry`/`visibility` and the admin shapes are doc-only | Missing fields counted as "not returned", never assumed; fixtures mark them |
| The scan misses a model held in a variable | Row shows no model; the reviewer is told |
| File names or e-mails leak through the receipt | Stored as SHA-256; tests assert absence |
