# PRD: granola-retention-desk

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-granola-v2-operator-prd.md` § 5.5 (approved 2026-12-17)

## Problem

Deletion requests, legal holds and leavers' notes land on whoever administers Granola. Notes that
name a person are spread across folders and are only findable through two different searches. A
note without a summary does not appear in notes search. Permanent deletion is irreversible and is
blocked by legal holds, API deletion is off by default, and holds are Enterprise-only. The 1.x pack
had no skill that read a workspace or could produce a reviewable plan.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Workspace admin | A customer or contact asks to be deleted | Every note and transcript in scope, with why it matched |
| Compliance or legal lead | A matter needs a hold, or a hold may block a deletion | Which holds block which notes; a hold proposal to apply |
| Team lead | Someone is leaving | What can be found, what cannot (private notes), what to do |

## Success criteria

1. The probe runs first and names the missing plan, key or admin switch; deletion permission is
   reported as unknown until stated or answered by a 403.
2. The dry-run plan reproduces the seed's planted answers: 5 notes in scope, 1 under an active
   hold, a released hold that does not block, 4 trash, 0 permanent.
3. Execute acts only on a plan whose SHA-256 matches, after a drift check, and skips held items.
4. Instructions inside transcripts are flagged and never followed.
5. No key, note text or transcript text reaches stdout.

## Functional requirements

- **FR-1:** `capture_retention.py --probe-only` reads `/notes` and, with the Enterprise key,
  `/legal-holds` through the bundled read-only client.
- **FR-2:** Capture runs both searches, fingerprints every hit with Get Note, reads holds when
  allowed, and writes a mode 0600 receipt with every request; optional closed window.
- **FR-3:** `plan_retention.py` writes the plan with its SHA-256: items, cited spans (stated or
  inferred), hold state, action (trash default; `--permanent`, `--transcript-only`,
  `--propose-hold`), admin actions and coverage gaps.
- **FR-4:** `execute_plan.py` verifies by default; with `--execute` it enforces the hash, the
  refusals, a confirmation, the drift check and the hold skip, then sends only the listed DELETEs
  through `write_transport.py` and writes a mode 0600 receipt.
- **FR-5:** MCP fallback for Basic writes the same receipt with `source: "mcp"`; execute refuses it.
- **FR-6:** Python 3.10+ standard library; tested offline on synthetic fixtures.

## Out of scope

- Creating, changing or releasing legal holds (proposed for an admin only).
- Transcript import, audit review (`granola-workspace-exposure-auditor`), and legal advice on
  whether a deletion is required.
- Deleting anything a search cannot find, including other users' private notes.
