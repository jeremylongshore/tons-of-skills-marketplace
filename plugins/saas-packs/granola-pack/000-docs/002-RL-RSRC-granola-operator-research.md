# Granola Operator Research

**Status:** accepted research input for the v2 rebuild
**Date:** 2026-12-15 (all sources retrieved this date unless another date is given)
**Feeds:** [`003-PR-PRDC-granola-v2-operator-prd.md`](003-PR-PRDC-granola-v2-operator-prd.md)

## Method

Primary sources first: docs.granola.ai (API reference, changelog, help center), granola.ai
(pricing, updates, blog). Community and press sources were used to discover pain and legal
context only; every product claim below that drives a design decision cites a Granola source.
Reddit and Hacker News searches returned no usable primary threads, so no user sentiment is
quoted from them. Nothing here was checked against a live Granola account; section 7 lists what
only a live account can settle.

## 1. Access paths

| Path | Status | Auth | Plans | Limits |
| --- | --- | --- | --- | --- |
| REST API `https://public-api.granola.ai/v1` | Official, v1.0.0 Feb 2026 | Bearer key `grn_…` (personal or workspace) | Business, Enterprise | 25 burst, 5 req/s sustained, HTTP 429; personal and workspace keys share the limit |
| Hosted MCP `https://mcp.granola.ai/mcp` | Official, launched 2026-02-04 | OAuth 2.0 with dynamic client registration; no API keys or service accounts | All plans (Basic: 30 days, no transcripts); Enterprise needs admin enablement | Free: about 10 calls/hour per tool; paid about 5 req/s, some tools lower |
| Webhooks | Official | Standard Webhooks HMAC-SHA256 | Business, Enterprise | 15 s response; retries for 4 days, then endpoint disabled; payloads carry no note content |
| Zapier | Official | Zapier connection | Paid, desktop apps | Triggers: note added to folder (new notes only), note shared to Zapier (manual) |
| Native CRM sync (HubSpot, Attio, Salesforce, Pipedrive, Affinity) | Official | Account connection | Per integration | Per note; folder auto-share applies only to notes added after enabling |
| CSV export | Official | Signed-in user | On by default for Basic/Business, off by default for Enterprise | Once per 24 h, link valid 24 h, own notes only, no admin bulk export |
| Enterprise Audit, Analytics, Legal Holds APIs | Official, announced 2026-10-09 | Separate key types that cannot read notes | Enterprise | Audit serves the last year only, never backfilled; analytics refresh about every 6 h |
| Local cache (`~/Library/Application Support/Granola/`) | **Unofficial** | Local file | n/a | Format changed without notice in March 2026 and is now encrypted (`cache-v6.json.enc`, key in an app-scoped Keychain group, per community READMEs). Granola's CEO: "it can change at any point." |

Sources: [API intro](https://docs.granola.ai/introduction.md), [personal API](https://docs.granola.ai/help-center/sharing/integrations/personal-api.md),
[enterprise API](https://docs.granola.ai/help-center/sharing/integrations/enterprise-api.md),
[MCP](https://docs.granola.ai/help-center/sharing/integrations/mcp.md),
[webhooks](https://docs.granola.ai/webhooks.md), [Zapier](https://docs.granola.ai/help-center/sharing/integrations/zapier.md),
[export](https://docs.granola.ai/help-center/sharing/exporting-notes.md), [audit](https://docs.granola.ai/audit.md),
[analytics](https://docs.granola.ai/analytics.md), [legal holds](https://docs.granola.ai/legal-holds.md),
[updates](https://granola.ai/updates); cache: [granary](https://github.com/wassimk/granary),
[Superframeworks](https://superframeworks.com/articles/granola-encrypted-local-notes) (secondary, quoting X).

**Decision input:** build only on the REST API, the hosted MCP, webhooks, CSV export and the
Enterprise APIs. Never read the local cache.

## 2. API surface (from the API reference and changelog)

- Notes: `GET /v1/notes` (filters include `folder_id`, `space_id`), `GET /v1/notes/{note_id}`
  (`include=transcript`), `POST /v1/notes/search` (v1.6.0), `POST /v1/notes/transcripts/search`
  (v1.7.0).
- Transcripts: `GET /v1/notes/{note_id}/transcript` (v1.4.0; HTTP 413 when oversized), and
  `DELETE` on the same path. Segments carry speaker label, text, start/end and
  `diarization_label`; speaker attribution is "me"/"them" (v1.3.0).
- Folders and spaces: List Folders (v1.1.0, nested), List Spaces (v1.6.0).
- Private notes: returned only to the note's owner on a personal key (v1.5.0).
- Attachments: screenshots (v1.7.0) as short-lived signed URLs (v1.8.0: "do not store attachment
  URLs as permanent links").
- Writes: `DELETE /v1/notes/{note_id}` (trash, or `permanent=true`), transcript import
  (`POST /v1/transcript-imports`, personal keys only). Admins can disable deletion, transcript
  reading, transcript import and personal-note access; deletion is off by default.
- **Summary dependency:** list endpoints return only notes with a generated AI summary.
- Audit (`GET /v1/audit`, ordered by `collected_at`) events include `transcription.started/ended`,
  `document.viewed`, `transcript.viewed`, `document.access_granted`, `workspace.member_added`,
  `auth.login_failed`, `workspace.public_api_key_used`, `mcp.tool_used`,
  `data_export.requested`, `notes.transfer_out`.
- Legal holds: `GET/POST /v1/legal-holds`, `GET/PATCH/DELETE /v1/legal-holds/{hold_id}`, custodian
  routes; holds block permanent deletion of covered notes, transcripts and attachments.

Sources: [changelog](https://docs.granola.ai/api-reference/changelog.md), [list notes](https://docs.granola.ai/api-reference/list-notes.md), [audit](https://docs.granola.ai/audit.md), [legal holds](https://docs.granola.ai/legal-holds.md).

**MCP tool names are inconsistent in Granola's own docs** (`search_meetings`, `get_meetings`,
`get_meeting_transcript`, `list_meeting_folders`, `list_templates`, `get_meeting_attachment`,
`get_agent_brief` on the help page; `query_granola_meetings`, `list_meetings`,
`get_account_info` in a blog post). Skills must read `tools/list` at run time, never hardcode names.

## 3. Data model

Notes (title, AI summary, owner, timestamps), transcripts, private notes, folders (including Team
Folders), spaces, templates, recipes (no API), in-app chat (no read path), attachments, agent brief
(MCP, Business+), People and Companies views (no API). **Audio is never retained**, so a transcript
cannot be checked against a recording. Attendees and the linked calendar event are delivered to
Zapier but were not confirmed in the API's Get Note fields.

### 3a. Phone calls (iPhone, added 2026-12-17)

- **What exists:** the iPhone app places outbound cellular calls through its own dialer and takes
  notes on them; the transcript and notes are produced after the call ends. Launched 2025; iOS only.
  The caller ID shown is the number the user registered and verified in the app.
- **What does not:** inbound calls are not supported. Apple does not let a third-party app use the
  microphone during a cellular call unless the call runs through that app, so a call taken in the
  Phone app is never captured. Granola's suggested workaround is to call back through Granola.
- **Audio:** deleted once transcription completes, consistent with § 3. The user can pause
  note-taking during a call without ending it.
- **Operator impact:** a phone-call note has an external party by definition and no meeting page,
  calendar invite or Heads Up notice step to rely on, so the consent operator must treat call notes
  as external captures with no recorded notice unless the user supplies one. Whether the API marks a
  note as a phone call (or leaves calendar and attendee fields empty) is unknown: question 11.

Sources (retrieved 2026-12-17): [phone calls (help center)](https://docs.granola.ai/help-center/ios/phone-calls.md),
[notes on phone calls (update)](https://www.granola.ai/updates/introducing-notes-on-phone-calls),
[AI note taker for phone calls (Granola blog)](https://www.granola.ai/blog/best-ai-note-taker-for-phone-calls-on-android-and-iphone).

## 4. Plans, admin and compliance

| | Basic | Business | Enterprise |
| --- | --- | --- | --- |
| Price (per user/month) | $0 | $14 | from $35, annual |
| History | 30 days | unlimited | unlimited |
| API and webhooks | no | yes | yes |
| Audit, Analytics, Legal Holds | no | no | yes |
| SSO, SCIM, HIPAA BAA | no | no | yes (BAA covers desktop and laptop apps only) |
| Retention, training opt-out | per user | per user | workspace policy; training off by default |

- Data is stored on AWS in the United States; no EU residency. Standard DPA with SCCs; no custom
  DPAs. SOC 2 Type II claimed (update dated 2025-07-07, older than 12 months). ISO 27001 not yet.
- Basic and Business data "may be used" for training (anonymised) unless each user opts out.
- Recording is bot-free and local; the user starts it and "is responsible for obtaining consent."
  Heads Up notice pages are Enterprise-only, off until an admin enables them.

Sources: [pricing](https://www.granola.ai/pricing), [security FAQ](https://docs.granola.ai/help-center/consent-security-privacy/security-privacy-data-faqs.md), [Heads Up](https://docs.granola.ai/help-center/consent-security-privacy/heads-up-for-enterprise.md), [Enterprise blog](https://www.granola.ai/blog/granola-api-for-enterprise-audit-api-usage-analytics-and-compliance-archives).

## 5. Operator pain clusters

1. **Decisions and commitments are scattered across meetings.** Notes are per meeting; finding
   what was decided and who owes what across a folder or quarter is manual. The API now supports
   folder/space listing and full-text search over notes and transcripts, so this is solvable with
   citations back to the note and transcript span.
2. **CRM sync is per note and lossy.** Manual per note; folder auto-share only covers notes added
   after enabling; Attio overwrites manual edits; HubSpot associations are additive and deletions
   propagate; nothing syncs until a summary exists. Teams cannot see which meetings never reached
   the CRM. ([HubSpot](https://docs.granola.ai/help-center/sharing/integrations/hub-spot.md), [Attio](https://docs.granola.ai/help-center/sharing/integrations/attio.md))
3. **Workspace exposure is hard to see.** Shared notes, access grants, API key and MCP use, exports
   and transfers are only visible through the Enterprise Audit API, which keeps one year and never
   backfills.
4. **Consent is the user's job and is now litigated.** *Chamberlain v. Granola, Inc.* (proposed
   class action, N.D. Cal., filed 2026-07-30; CIPA, ECPA, privacy; allegations, unproven) and the
   Otter ruling of August 2026 make recording notice a real operator risk for a bot-free tool.
   ([Computerworld](https://www.computerworld.com/?p=4206255), [UC Today](https://uctoday.com/otter-ai-fails-to-dismiss-core-privacy-claims-in-u-s-court), secondary)
5. **Retention, deletion and holds.** Export is self-only; private notes of departed members are
   unreachable; permanent deletion is irreversible and blocked by holds; deletion is off by default
   for API keys. Deletion requests and holds need a dry-run plan before anything is removed.
6. **Smaller, real but secondary:** transcript names and speakers need correction (no audio to
   check against); seat cost; template sprawl; 30-day cap on Basic.

## 6. Competitive context (scoping only)

Fathom, Fireflies and Otter all ship official MCP servers with different surfaces and limits
([tl;dv comparison](https://tldv.io/blog/meeting-mcp-servers/), competitor source). Granola's
differentiators for an operator are bot-free capture (so consent is on the user), summary-first
listing, and Enterprise audit and legal-hold APIs.

## 7. Open questions that need a live account

1. MCP `tools/list` names.
2. Whether Get Note returns attendees, calendar event and folder membership.
3. Whether unsummarised notes are reachable by any read path.
4. Rate-limit response headers and the 429 body.
5. Whether the HIPAA BAA covers API and MCP use.
6. Full Audit event schema.
7. Whether a recipient's personal key sees transcripts of notes shared with them.
8. CSV export columns.
9. Whether webhooks fire for private notes, and whether admins can disable endpoints.
10. How a deletion request propagates to shared folders, audit records and holds.
11. Whether a phone-call note is distinguishable through the API (a type field, or empty calendar
    and attendee fields), and whether its transcript uses the same `me`/`them` labels.
