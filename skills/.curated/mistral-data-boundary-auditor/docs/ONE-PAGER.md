# Mistral Data Boundary Auditor

**Lists every code path that sends data to Mistral, says which ones zero data retention can
cover, checks the region, and counts files stored with no expiry.**

## Problem

ZDR covers only some Mistral endpoints and no Public Preview models, the global host makes no
region promise, and stored files sit outside ZDR. Reviewers get policy prose instead of a list of
the paths their own application uses.

## Solution

Scan the repository offline, probe the key, capture `GET /v1/models` and `GET /v1/files` (and,
on Enterprise, admin users and roles), then classify every call path with deterministic scripts
against dated tables.

## W5

| | |
| --- | --- |
| **Who** | Security and privacy reviewers, platform engineers, Enterprise admins |
| **What** | Code scan plus a read-only capture and a deterministic data-boundary report |
| **When** | A ZDR request, a region requirement, a vendor review or a new integration |
| **Where** | Any repository; Mistral API on the global, EU or US host |
| **Why** | A per-path answer with documented classes, instead of an assumption that ZDR covers everything |

## Output

A Markdown or JSON report: call paths with ZDR class, model stage and region; files with no
expiry or Workspace-wide visibility; inactive organization admins (Enterprise, not proven live);
findings; open items for Mistral.

## Limits

It cannot see whether Mistral approved ZDR for the account or the default retention period, and
it changes nothing. It is not a compliance certification.
