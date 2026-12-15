# ADR: langfuse-prompt-release-guardian — read-only capture, hash-pinned review, proposal only

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Accepted

## Context

Version 2.0.0 analysed a hand-built receipt but never showed how to collect it, which fails
rule 2a of `000-docs/843-DR-STND-operator-skill-standard.md`. Three forces shape the fix.
(1) A label is a moving pointer: a review is only meaningful if it names explicit versions and
proves the label still points where the reviewer saw it. (2) Langfuse removed several legacy
v1 read endpoints on Cloud on 2026-11-16; prompts were not among them, and the v2 list
endpoint is deprecated in favour of `GET /api/public/v3/prompts`. (3) The person asking is
often hoping the agent will just move the label.

## Decision

Add `scripts/capture-release.py`, built on the pack's shared read-only client
(`scripts/langfuse_api.py`, GET only, `/api/public/` paths only). It probes
`/api/public/projects`, confirms the prompt exists through the v3 index, then fetches the
current version by label and the candidate by number with `resolve=true` through
`GET /api/public/v2/prompts/{promptName}`, and writes the exact receipt
`inspect-release.py` already validates. The reviewer pins content with fingerprints before
the gate can pass. The skill's output is a proposal; the label move stays with the owner.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Use the Langfuse Python SDK (`langfuse>=5`) `get_prompt` | It caches and can fall back to a stale or default prompt; the receipt must hold native API responses, and the pack takes no dependencies. |
| Use the deprecated `GET /api/public/v2/prompts` list | Scheduled for removal in the next major Langfuse version; v3 is the documented replacement. |
| Let the skill move the label after a clean gate | A label move is a production release; one PATCH call would turn a reviewer into a deployer. Rejected as a matter of authority, not tooling. |
| Diagnose a missing label by retrying with `latest` | Would silently review the wrong version. The capture stops with `label-not-found`. |

## Consequences

**Positive:** every receipt comes from real API reads with real timestamps; prompt, label and
version absence are distinct errors; the receipt feeds the existing, tested gate unchanged.

**Negative / accepted:** the runtime variable list is still supplied by a person, because no
Langfuse API knows what the app sends. Reads are not atomic, so the owner must re-read the
label just before moving it. The receipt contains prompt text and must be kept private.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Load references and show the receipt to the reviewer. |
| `Edit` | Add the reviewed hashes and review reference to the receipt's `policy`. |
| `Bash(python3:*)` | Run the three bundled scripts. No other binary is needed. |
