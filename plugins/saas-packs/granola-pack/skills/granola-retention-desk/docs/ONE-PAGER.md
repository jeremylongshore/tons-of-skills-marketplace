# Granola Retention Desk

**Turns "delete everything about this person" into a reviewed, hashed plan, and acts only on that
plan.**

## Problem

A deletion request or a legal matter needs every Granola note and transcript that names someone,
the holds that block them, and a careful action. Notes search misses some notes, permanent deletion
is irreversible, API deletion is off by default, and holds are Enterprise-only.

## Solution

A probe → capture → analyse → report pipeline with a gated execute. A read-only capture searches
notes and transcripts, fingerprints every hit and reads holds when an Enterprise key is set. An
offline script writes a dry-run plan with cited spans, hold state and the proposed action (trash by
default) and a SHA-256. Execute runs only that plan, after a confirmation and a drift check.

## W5

| | |
| --- | --- |
| **Who** | Granola workspace admins, compliance and legal leads, team leads handling leavers |
| **What** | Finds every note naming a subject, plans deletion or a hold, executes the hashed plan |
| **When** | A deletion request, a legal hold, or an employee leaving |
| **Where** | Claude Code, against `https://public-api.granola.ai/v1` (or the hosted MCP on Basic) |
| **Why** | Nothing is deleted without review; holds are respected; irreversible steps are explicit |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture_retention.py` with the pack's shared read-only client |
| Analysis | `plan_retention.py`, offline |
| Execute | `execute_plan.py` and `write_transport.py` (two DELETEs, nothing else) |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Trash first, permanent only on request twice**, and never when hold state is unknown.
2. **Plan hash plus drift stop**: what was reviewed is exactly what runs, or nothing runs.
3. **Holds are proposed, never written.**
4. **Status:** offline-tested on synthetic fixtures; not proven live; the hold path is Enterprise
   and ships offline-only.
