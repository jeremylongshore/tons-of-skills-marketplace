# Granola Workspace Exposure Auditor

**Shows who viewed, shared, exported or moved data in a Granola Enterprise workspace, each finding tied
to its audit event IDs, and which settings no longer match your policy.**

## Problem

Granola's exposure signals (transcript views, access grants, exports, transfers out, API key and MCP
use, failed logins) sit in an Audit API that keeps one year and never backfills. Settings have no API
at all. Admins reviewing access or offboarding a member have no quick, cited view.

## Solution

Probe → capture → analyse → report. A read-only capture checks the Audit key, reads the audit log
for a closed window into a private receipt, and copies the admin's recorded settings and policy.
Offline scripts group findings by risk, compare settings with policy, and render a report with event
IDs, `collected_at`, stated versus inferred, and coverage gaps.

## W5

| | |
| --- | --- |
| **Who** | Workspace admins, security and compliance leads, IT during offboarding |
| **What** | Findings by risk from the Audit API plus settings drift from a recorded checklist |
| **When** | Access reviews, suspected leaks, a member leaving |
| **Where** | Claude Code, against `public-api.granola.ai` with an Enterprise Audit key |
| **Why** | Cited evidence, no changes made, honest about the one-year limit |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture_exposure.py` with the pack's shared read-only client |
| Analysis | `exposure_findings.py`, `settings_drift.py`, offline |
| Output | `render_report.py` (Markdown, mode 0600) |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Cited:** every finding carries event IDs and `collected_at`.
2. **Offboarding in one flag:** `--subject` narrows to one departing member.
3. **Honest coverage:** unconfirmed fields are optional and counted; MCP is reported by actor, not key.
4. **Status:** offline-tested on synthetic fixtures; not proven live; Enterprise paths ship offline-only.
