# ADR: granola-consent-readiness: report facts for counsel, never a verdict

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Accepted

## Context

Granola holds little of the consent evidence. There is no settings API, notice steps are not recorded
anywhere in Granola, Heads Up and the Audit API are Enterprise-only, and whether Get Note returns
attendees or marks phone-call notes is unconfirmed (research questions 2 and 11). The owner kept the
operator on condition that it reports facts only, headed "evidence for your counsel" (PRD § 10,
answer 2). An open lawsuit makes a confident-sounding verdict a real risk.

## Decision

Three standard-library scripts around one receipt:

- `capture_consent.py` takes the plan from the user's profile (the API does not report it) and routes:
  Business reads `GET /v1/notes`; Enterprise reads `GET /v1/audit` and keeps `transcription.started`
  events; Basic must supply the meeting list from the MCP or an export. Supplied files are validated;
  notice text is never stored, only which notes have a notice entry.
- `analyse_consent.py` marks each meeting external from attendee domains (stated), from a phone-call
  listing (inferred), or unknown. It never guesses an unconfirmed field.
- `render_report.py` writes fixed wording. Verdict words appear nowhere outside quoted source text,
  and a test enforces it. Regions are printed in the order supplied, without comparison.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Map regions to one-party and all-party rules | Legal analysis; the owner ruled it out and it would rank jurisdictions |
| Count audit events on Business when a file is present | The Audit API is Enterprise-only; counting a file the plan cannot produce misstates the evidence |
| Read transcripts to detect a spoken notice | Transcript text is untrusted, speaker labels are only me/them, and detecting a notice would be an inference presented as fact |
| Treat meetings without attendee data as internal | Guesses an unconfirmed field; reported as unknown instead |

## Consequences

**Positive:** every number traces to a receipt; the report cannot drift into advice; plan limits are
stated rather than hidden.

**Accepted tradeoffs:** the notice log and settings are only as good as the user's records; phone
calls need the user to list them until the API marks them; the Enterprise path is offline-only.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Load references, the receipt and the report |
| `Bash(python3:*)` | Run the bundled scripts; the capture makes GET requests only through `granola_api.py` |
