# PRD: granola-workspace-exposure-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-18
**Status:** Active (Enterprise; not proven live, ships offline-only)
**Pack PRD:** `000-docs/003-PR-PRDC-granola-v2-operator-prd.md` § 5.3 (approved 2026-12-17)

## Problem

In a Granola workspace, shared notes, transcript views, exports, transfers out, API key use and MCP
use are visible only through the Enterprise Audit API, which keeps one year and never backfills.
Admins cannot see who viewed transcripts they do not own, whether a leaver exported and moved notes,
or whether the workspace settings still match policy: there is no settings API. The 1.x pack spread
this over five prose skills (`security-basics`, `enterprise-rbac`, `observability`,
`incident-runbook`, `debug-bundle`) that read no evidence.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Workspace admin | Periodic access review | Findings by risk with event IDs |
| Security or compliance lead | Suspected leak or audit request | What the audit shows, and what it cannot |
| People or IT lead | Offboarding a member | Everything that member did, in one view |

## Success criteria

1. A probe runs first and names the missing piece, including "a notes key alone cannot read audit".
2. Every planted answer in `fixtures/ground-truth.json` (`audit`, `settings`) is reproduced by tests.
3. Every finding cites event IDs and `collected_at`; stated and inferred are labelled.
4. The one-year audit window is stated; a window older than that is reported partially unrecoverable.
5. No key or free text from an audit field reaches any output.

## Functional requirements

- **FR-1:** `capture_exposure.py --probe-only` reads one audit page and exits 0 only when it answers.
- **FR-2:** Capture pages `GET /audit` for a closed window, tries `GET /analytics`, copies the
  user-recorded settings and policy, and writes a mode 0600 receipt it never overwrites without `--force`.
- **FR-3:** `exposure_findings.py` groups findings by risk, with `--subject` for one member;
  `settings_drift.py` compares settings with policy; `render_report.py` lays out the report.
- **FR-4:** Python 3.10+ standard library; tested offline on synthetic fixtures.

## Out of scope

- Any change: revoking keys, removing access, changing settings. A person acts on the report.
- Reading note or transcript content (the commitment ledger and retention desk do that).
- Legal holds and deletion (`granola-retention-desk`); consent evidence (`granola-consent-readiness`).
