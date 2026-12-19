# ADR: granola-retention-desk: dry-run plan, hashed execute, separate write transport

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Accepted

## Context

This is the only Granola operator that can change data. The API offers `DELETE /v1/notes/{id}`
(trash, or `permanent=true`) and `DELETE /v1/notes/{id}/transcript`; admins can disable deletion and
it is off by default; legal holds block permanent deletion of covered notes, transcripts and
attachments, and are readable only with an Enterprise Legal Holds key that cannot read notes (pack
research 002, § 2). No read reveals whether deletion is enabled. Whether trash is allowed on a held
note, and how a deletion propagates to shared folders and audit records, are unknown (research
question 10). Search bodies and the hold object are documented but not confirmed live.

## Decision

- Four standard-library scripts around three private files: `capture_retention.py` (read-only
  capture), `plan_retention.py` (offline dry run), `execute_plan.py` (verify by default, act only
  with `--execute`), plus `write_transport.py`.
- The shared client stays read-only. The write path is a separate module that permits exactly the
  two DELETEs, re-checks the full URL in the transport, refuses redirects, sends only the notes key
  and reuses the client's redaction. A reviewer can read the whole write surface in one file.
- The plan is bound by SHA-256 over canonical JSON. Execute recomputes it, refuses on mismatch,
  re-reads every note it will touch (Get Note fingerprint) and the holds, and stops on any drift
  before the first action.
- Trash is the default. Permanent deletion needs `--permanent` on both the plan and the execute
  command. When holds were not read, irreversible actions are refused and trash stays allowed, so a
  Business user can still act reversibly. A held note gets no action at all.
- Holds are only ever proposed. The skill never writes a hold.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Add DELETE to the shared client behind a flag | Every operator would bundle a write path; one flag flip away from deleting |
| Execute straight after the search, with a prompt | No reviewable artifact; nothing ties the confirmation to what is deleted |
| Permanent delete when a note is not held | Irreversible; trash first is the method's rule (849, gated execute step) |
| Trash held notes | Whether trash is allowed under a hold is unconfirmed; doing nothing is safe |
| Treat custodian holds as covering all of a custodian's notes | Unconfirmed; those notes are marked unknown instead, so only trash is possible |
| Retry on 429 or 5xx during execute | A partial, repeated destructive run is worse than a clean stop with a receipt |

## Consequences

**Positive:** nothing is deleted without a reviewed, hashed plan; drift between review and action
stops the run; held notes cannot be touched; the write surface is small and tested on its own.

**Accepted tradeoffs:**

- A note without a readable Get Note response gets no action (no fingerprint, no drift check).
- Notes search and transcript search bodies are unconfirmed; incomplete searches are reported, and
  the plan may miss notes neither search returns (private notes of other users).
- The legal-hold path is Enterprise and ships offline-only until an Enterprise capture exists.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Load references, the plan and the receipts |
| `Bash(python3:*)` | Run the bundled scripts; only `execute_plan.py --execute` can send a DELETE, through `write_transport.py` |
