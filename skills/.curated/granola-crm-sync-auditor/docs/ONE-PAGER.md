# Granola CRM Sync Auditor

**Shows which customer meetings in Granola never reached HubSpot or Attio, which CRM entries have no
Granola note, and which were edited in the CRM after sync, with the likely reason for each.**

## Problem

Granola's CRM sync is per note. Notes added before folder auto-share was enabled never sync, notes
without a summary never sync, and Attio overwrites manual edits on resync. Nobody can see the gaps.

## Solution

A probe → capture → analyse → report pipeline. A read-only capture lists the CRM-synced folder over a
closed window and finds unsummarised notes by transcript search. Offline scripts match it against the
user's own CRM export (external ID first, then title plus date, flagged fuzzy) and write a Markdown
report and CSV table.

## W5

| | |
| --- | --- |
| **Who** | RevOps, CRM owners and sellers using Granola with HubSpot or Attio |
| **What** | Reconciles Granola notes with a CRM export: in both, Granola only, CRM only, edited after sync |
| **When** | Pipeline reviews, after enabling folder auto-share, or when calls seem to be missing |
| **Where** | Claude Code, against `public-api.granola.ai` (or the hosted MCP on Basic) |
| **Why** | Finds lost meetings with a stated reason, and writes nothing to either system |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture_crm_sync.py` with the pack's shared read-only client |
| Analysis | `reconcile.py`, offline |
| Output | `render_report.py` (Markdown and CSV) |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Unlisted notes found**: notes without a summary are invisible to the list endpoint; transcript
   search reaches them and the report says how.
2. **Explicit matching**: external ID first; fuzzy matches are flagged, never presented as certain.
3. **No guessing**: an export with unrecognised columns is refused.
4. **Status:** offline-tested on synthetic fixtures; not yet proven against a live account.
