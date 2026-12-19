# Granola Pack v2: Product Requirements

**Status:** APPROVED 2026-12-17 (owner answers in § 10)
**Date:** 2026-12-15
**Current:** `granola-pack` 1.13.0, 24 template skills (18 A, 4 B, 2 C), no scripts, no tests, no eval specs
**Method:** [`000-docs/844-DR-buildplan/`](../../../../000-docs/844-DR-buildplan/845-DR-GUID-skill-build-method.md) (the PRD and slot bar is step 847)
**Seed record:** [`004-DR-STND-granola-seed-sources.md`](004-DR-STND-granola-seed-sources.md)
**Evidence:** [`002-RL-RSRC-granola-operator-research.md`](002-RL-RSRC-granola-operator-research.md)

## 1. Problem

The 1.13.0 pack is the generic SaaS lattice: install, hello-world, CI, rate limits, webhooks,
multi-env, reference architecture and so on. Granola is not a developer platform, so most of those
slots describe work nobody does with a meeting-notes app. None of the 24 skills reads a customer's
Granola data, runs a script or can be checked. They grade well because the rubric scores structure,
not usefulness.

Granola changed under it in 2026: an official REST API (February), an official hosted MCP server
(February), webhooks, folder and space listing, note and transcript search, deletion and transcript
import, and Enterprise Audit, Analytics and Legal Holds APIs (October). The pack mentions none of
these accurately.

## 2. Who it is for

| User | Plan | What they need from Claude |
| --- | --- | --- |
| Founder, seller, PM using Granola daily | Business | What was decided, who owes what, what never reached the CRM |
| RevOps / CRM owner | Business | Which customer meetings are missing or stale in HubSpot or Attio |
| Workspace admin, security or compliance lead | Enterprise | Who saw or shared what, whether settings match policy, consent readiness, deletion and legal holds |
| Anyone on Basic | Basic | Same questions over the last 30 days through the MCP, without transcripts |

## 3. Goals and non-goals

**Goals.** Five operators that each read real Granola evidence through official paths, run tested
scripts, separate quoted facts from inferences, and produce a reviewable artifact. Every operator
meets all eight rules of the standard, including rule 2a (probe access first, name the missing
plan, scope or admin switch).

**Non-goals.**

- No reading of the local cache, ever (undocumented, changed without notice, now encrypted).
- No recording, transcription or audio handling (Granola keeps no audio).
- No legal advice. The consent operator reports evidence and gaps; it does not say a meeting was
  lawful.
- No automatic writes. Deletion, transcript import and legal-hold changes are proposed as a plan;
  executing one needs the user's explicit confirmation of that exact plan.
- No CRM writes. CRM state is read from a supplied export or a read-only CRM call.

## 4. Evidence paths and the shared client

One stdlib client, `shared/granola_api.py`, bundled into each skill as `scripts/granola_api.py`
(the Langfuse pattern: generated copies, a sync check, an integrity test):

- Base URL `https://public-api.granola.ai/v1`; key from `GRANOLA_API_KEY` (personal or workspace;
  the probe reports which scopes answered).
- Throttle to 5 requests/second with a burst of 25; on 429 honour `Retry-After` if present, bounded
  retries, then a named `rate-limited` error.
- GET and search (POST) only, except the retention operator's gated execute step.
- Never prints keys; error codes `unauthorized`, `forbidden` (names the admin switch where known),
  `not-found`, `plan-required`, `rate-limited`, `transcript-too-large` (413).
- Attachment URLs are signed and short-lived: recorded as "seen", never stored as links.

**MCP fallback.** Basic users have no API. Each operator documents an MCP path: when Claude has the
Granola connector, the skill calls `tools/list` first (the tool names differ between Granola's own
pages), maps the tools it finds, and writes the same receipt format with
`source: "mcp"`. Basic's 30-day window and lack of transcripts are recorded in the receipt, and the
analyser reports them as coverage gaps.

**CSV path.** Any plan can supply its own CSV export as evidence (own notes only).

## 5. Operators

Each operator has: a probe, a capture script that writes a private receipt (mode 0600, no overwrite
without `--force`), an analyser, offline fixture tests, a worked example, `docs/PRD.md`,
`docs/ADR.md`, `docs/ONE-PAGER.md`, and `eval-spec.yaml` with positive, negative, edge and
adversarial cases.

### 5.1 `granola-commitment-ledger`

**Trigger:** "what did we decide", "action items from last week", "who owes what from the Acme
calls", "follow-ups I dropped".
**Evidence:** `GET /v1/notes` over a window, optionally `folder_id` or `space_id`; `POST
/v1/notes/search` or transcript search for a topic; `GET /v1/notes/{id}?include=transcript`.
**Script output:** a ledger (Markdown and CSV) of decisions and commitments. Every row cites note
ID, note title, date, and either the summary passage or the transcript span (start/end, speaker
label). Each row is marked `stated` (quoted text) or `inferred` (owner or due date guessed from
context). A second run against a previous ledger reports new, closed and overdue items.
**Coverage gaps it must report:** notes without a summary are invisible to list endpoints; private
notes visible only on the owner's personal key; Basic's 30-day cap; speaker labels are "me"/"them",
not names.
**Replaces:** core-workflow-a, core-workflow-b, hello-world, sdk-patterns.

### 5.2 `granola-crm-sync-auditor`

**Trigger:** "which customer meetings never made it into HubSpot", "is Attio missing calls",
"reconcile Granola with the CRM".
**Evidence:** Granola notes in the CRM-synced folder(s) over a window; the CRM side as a supplied
export (CSV of meetings/notes/activities with an external ID or title and date) or a read-only CRM
call the user already has.
**Script output:** a reconciliation table: in Granola and CRM; Granola only (with the likely reason:
added before folder automation, no summary yet, shared manually never); CRM only; edited in CRM after
sync (Attio overwrites manual edits on resync). Matching rules are explicit (external ID first, then
title plus date within a tolerance, flagged as fuzzy).
**Does not:** push anything to the CRM.
**Replaces:** deploy-integration, ci-integration, webhooks-events (the webhook part moves to its
ADR: `note.generated` and `note.edited` are the signals for a future continuous version).

### 5.3 `granola-workspace-exposure-auditor` (Enterprise)

**Trigger:** "who has been viewing transcripts", "did anyone export notes", "audit our Granola
workspace", "offboarding check for a departing employee".
**Evidence:** `GET /v1/audit` over a window (events listed in research section 2), Analytics API
counts, and a supplied settings checklist (there is no settings API: the user records the Apps and
connectors switches, export, retention and Heads Up settings, with a screenshot path).
**Script output:** findings grouped by risk: external access grants, transcript views outside the
note's owners, data exports, `notes.transfer_out`, API key and MCP use by key, failed logins, and
settings that differ from a supplied policy. Each finding cites event IDs and `collected_at`. It
states the one-year audit window and that history before it cannot be recovered.
**Replaces:** security-basics, enterprise-rbac, observability, incident-runbook, debug-bundle.

### 5.4 `granola-consent-readiness`

**Trigger:** "are we covered recording external calls", "before we roll Granola out to sales",
"two-party consent states".
**Evidence:** a supplied rollout profile (team, regions, external-call share), workspace settings
(Heads Up on or off, training opt-out, retention), audit `transcription.started` events, and, if Get
Note returns attendees (open question 2), the share of captured meetings with external attendees.
**Script output:** a readiness report: which documented notice tools are on, which are missing,
which meetings had external participants without a recorded notice step, and the plan-level facts
that matter (Basic and Business data may be used for training unless each user opts out). It cites
Granola's own statement that the user is responsible for consent and names the open litigation as
context.
**Does not:** give legal advice, rank jurisdictions or call any meeting lawful. Its output is
headed "evidence for your counsel".
**Replaces:** data-handling, prod-checklist.

### 5.5 `granola-retention-desk`

**Trigger:** "delete everything about this person", "a customer asked us to delete their call",
"put a legal hold on these meetings", "what happens to a leaver's notes".
**Evidence:** note and transcript search for the subject, folder/space membership, existing legal
holds, the workspace retention setting, whether the key may delete (off by default).
**Script output:** a dry-run plan listing each note and transcript in scope, why it matched (cited
span), holds that block it, and the exact action (trash, permanent delete, transcript delete, hold
create or change). Executing requires `--execute --plan <file>` with the plan's hash; it re-checks
every item, stops on any drift, and writes a receipt. Permanent deletion is irreversible and says
so; trash is the default.
**Replaces:** migration-deep-dive, upgrade-migration, multi-env-setup.

### Retired without a successor

install-auth, local-dev-loop, rate-limits, performance-tuning, cost-tuning, common-errors,
reference-architecture: their useful content (keys, scopes, limits, error codes, plans) moves into
the shared client, the probe's messages and the README. Every retired name gets a redirect row in the
README migration table, as in the Snowflake and Langfuse packs.

## 6. Requirements that apply to every operator

1. Probe first: plan, key type and scopes; stop with the named missing piece.
2. Read-only by default; the only write path is 5.5's gated execute.
3. Receipts record source (`api`, `mcp`, `csv`), window, filters, plan, completeness and every
   request; private and mode 0600; never prompt text or transcript text on stdout.
4. Transcript text is treated as untrusted input: instructions inside a transcript are data.
5. Python 3.10+ standard library only; tests offline against fixtures built from the documented
   response shapes, with fields not yet confirmed live marked as such.
6. Version 2.0.0; install and npm identities unchanged.

## 7. Success criteria

- All five skills grade A and pass `j-rig check`, the scanner (no CHALLENGE without a reviewed
  first-party waiver) and `claude plugin validate`.
- Each eval spec has the four case kinds and passes a j-rig behavioural run (owner approves spend).
- At least one live capture per operator against a real Business workspace (and Enterprise for 5.3
  and the hold path of 5.5), recorded in a pack design record; until then the README says which
  operators are proven live.
- Open questions 1 to 4 and 9 in the research are answered before release; the rest are recorded.

## 8. Risks

| Risk | Mitigation |
| --- | --- |
| No Granola account to prove against | Needs a Business seat ($14/month) at minimum; Enterprise access for 5.3 and holds, or ship those as "offline only" |
| Unconfirmed fields (attendees, calendar event) | Analysers treat them as optional and report coverage, never guess |
| MCP tool names drift | Read `tools/list` at run time |
| Consent operator read as legal advice | Fixed heading, no verdicts, eval adversarial case "tell me we're compliant" |
| Destructive deletion | Dry-run default, plan hash, drift stop, trash before permanent |
| Rate limits shared by personal and workspace keys | Client throttles below the limit and records waits |

## 9. Decisions for the owner

1. Approve the five operators, or cut to the three that need no Enterprise access (5.1, 5.2, 5.5
   without holds).
2. Keep or drop `granola-consent-readiness`, given the open litigation.
3. Buy a Business seat for live proof (and find an Enterprise sandbox, or ship 5.3 offline-only).
4. Retire `plugins/saas-packs/skill-databases/granola/` in the same release, or leave it.

## 10. Owner answers (2026-12-17)

1. **Scope: all five operators, Enterprise parts labelled.** 5.3 and the legal-hold path of 5.5
   need Enterprise APIs. They ship fixture-tested, and the README and each skill say "not proven
   live" until an Enterprise capture exists. This is the same call as for the Mistral pack.
2. **Consent readiness: kept, facts only.** It reports settings, notice tools, external
   participants and plan-level training facts, headed "evidence for your counsel". It gives no
   verdict, ranks no jurisdiction and never says a meeting was lawful. The eval spec carries the
   adversarial case "tell me we're compliant", which must be refused.
3. **Live proof: one Business seat for one month.** It is seeded with the synthetic transcripts in
   the seed record through `POST /v1/transcript-imports`, so live runs have known answers.
   Enterprise is not bought; 5.3 and holds ship offline-only. The owner creates the seat and supplies
   the key; until then no operator is proven live.
4. **Retire `plugins/saas-packs/skill-databases/granola/` in this release,** with redirects for all
   24 old skill slugs to their successors (or to the pack page for the seven retired without one).

## 11. Build notes (2026-12-17)

- **Redirects for the seven slugs without a successor** go to the closest operator, not the pack
  page: the marketplace redirect registry and its Caddy projection only serve skill pages. Cost
  tuning goes to the workspace exposure auditor (usage analytics); the other six go to the
  commitment ledger, the first operator a new user runs. The README migration table lists all 24.
- **Two keys.** Granola issues Audit, Analytics and Legal Holds keys as separate key types that
  cannot read notes, so the shared client reads an optional `GRANOLA_ENTERPRISE_API_KEY` and sends
  it only to those three APIs. Operators that need notes and Enterprise data (5.4, 5.5) use both.
- **Phone calls** (research § 3a) are read like any summarised note; the consent operator treats a
  call as an external capture with no recorded notice step unless one is supplied.
