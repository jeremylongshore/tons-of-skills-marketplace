# Erasure request review

This is an engineering decision procedure for the selected privacy case. It does
not decide legal applicability or execute removal. Keep the case and identifiers
in the approved restricted system; a public report uses non-sensitive references.

## 1. Establish authority and scope

Confirm the requester through the organization's existing authenticated process.
Bind the request to the correct tenant, organization, projects, time window and
subject evidence. Record the accountable privacy and operational owners. A URL
parameter, email address, search match or an SDK user ID alone proves none of
those relationships. Do not expose an application deletion endpoint from a sample.

Inventory each relevant category and copy, including errors, replay, attachments,
logs, traces, profiles, feedback, exports, forwarding and application-side records.
A completed errors search is not a complete cross-product erasure inventory.
Identify access limits, pagination, missing projects and retention/hold constraints.
Use separately authorized read scopes for discovery; no token is needed to review
supplied redacted evidence. Do not request organization administration by default.

## 2. Review collateral impact before choosing an operation

An issue can contain events from several people. Do not turn a subject search
into a loop over delete requests. Review every proposed target, affected subjects,
preserved operational/legal evidence and the owner's decision about collateral
loss. An unapproved target or unreviewed category remains on hold. If no safe
supported disposition is established, escalate to the privacy owner and provider
rather than expanding deletion to a project or organization.

## 3. Verify API semantics; do not infer a user-erasure endpoint

Primary API references checked 2026-12-01:

| Interface                                                                             | Documented boundary                                                                                                                                                                  |
| ------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [Single issue removal](https://docs.sentry.io/api/events/remove-an-issue/)            | `DELETE /api/0/organizations/{organization_id_or_slug}/issues/{issue_id}/` uses `event:admin`; 202 queues work asynchronously.                                                       |
| [Issue/event permissions](https://docs.sentry.io/api/permissions/)                    | Error events are immutable; deleting their issue removes its events, not only one subject's record. Diagnostic issue/event reads use `event:read`.                                   |
| [Bulk issue removal](https://docs.sentry.io/api/events/bulk-remove-a-list-of-issues/) | Omitted target IDs can select a broad/default set; the documented response can succeed without mutation when targets are out of scope. Never construct an unbounded cleanup request. |

These are reference facts, not runnable erasure commands or execution approval.
The former project `/users/{id}/` deletion recipe is not a supported erasure
contract in these references. A 404 from an invented path confirms no removal.
Do not substitute the bulk endpoint for an unverified individual endpoint.

## 4. Require a concrete owner decision

Before any destructive action, require the exact reviewed resource list,
authenticated authority, collateral impact, intended result, provider-supported
operation, credentials/scopes, stop conditions and verification evidence. Reuse
existing authorization when it covers those exact facts; do not infer it from
an emergency, from this skill, or from a supplied confirmation field. If the
approved scope changes, return the changed impact for a new decision.

Deletion may be irreversible. Do not promise a rollback or retain extra personal
data as a supposed backup without the privacy owner's retention decision.
No action is performed by this guide; execution belongs to the authorized owner.

## 5. Verify and qualify the case outcome

Separate request acceptance, operation completion, resource visibility and the
case's wider obligations. A 202 means queued; a 404 or empty search alone does
not distinguish wrong scope, missing access, expiry or completed removal.
Retain authorized completion evidence, failures and residual categories in the
restricted case record. Do not log the raw subject search, token or event body.

Record the actual retention and backup policies for the relevant product and
deployment with a source/date and owner. Waiting for retention is not an automatic
case decision, and successful issue removal is not proof about every copy or
backup. Obtain provider confirmation where existing evidence is insufficient;
keep the case incomplete until its approved evidence requirements are met.
