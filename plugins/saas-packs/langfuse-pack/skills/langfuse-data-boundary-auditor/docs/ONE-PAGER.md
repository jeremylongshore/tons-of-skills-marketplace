# Langfuse Data Boundary Auditor

**Shows which observation fields Langfuse actually stores for a project and window, checks them
against the field list the data owner approved, and keeps retention and other-store gaps
visible.**

## Problem

Masking lives in application code, so a new metadata key or a missed instrumentation sends raw
prompts to Langfuse unnoticed. Spot-checking traces in the UI covers a handful of rows, and the
UI's access window is easily mistaken for a deletion policy.

## Solution

Probe access, capture one closed window of Observations API v2 pages with GET requests only,
then audit every field path against the approved policy with a deterministic script. The report
lists unapproved paths as hashes with counts, cursor completeness, configured retention and which
coverage reviews (datasets, audit logs, external copies, permissions, deletion execution) are
missing.

## W5

|           |                                                                                                     |
| --------- | --------------------------------------------------------------------------------------------------- |
| **Who**   | Data owners, privacy reviewers and the platform engineers who run Langfuse                          |
| **What**  | Read-only capture plus an offline field-policy and retention audit                                  |
| **When**  | Before approving a new instrumentation, after a masking change, or when asked "is older data gone?" |
| **Where** | Langfuse Cloud (EU, US, JP, HIPAA) or self-hosted, one project-scoped key                           |
| **Why**   | Field-level evidence instead of a UI impression, with no export or deletion performed               |

## Output

`boundary-review.json`: status, observation and leaf counts, findings, unapproved path hashes,
configured retention days and the receipt's SHA-256. The private receipt (raw payloads, mode 0600) stays with the reviewer and is deleted afterwards.

## Limits

Field approval is not PII detection, anonymization, deletion proof or compliance certification.
The capture covers one query, not the whole project history.
