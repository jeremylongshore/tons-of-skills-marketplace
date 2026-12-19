# Worked example: a Business team before a sales rollout

All data is synthetic: the pack fixtures in `fixtures/consent/` (planted answers in
`fixtures/GROUND-TRUTH.md` section 5) plus this skill's `fixtures/api/notes.json`, which stands in for
`GET /v1/notes` (see `fixtures/README.md`). The commands below ran on 2026-12-17 from a scratch
directory, with no key set: `--fixtures` answers the probe and the notes list from saved files, so no
request left the machine. `P` is the pack folder and `S` is this skill's folder.
`tests/test_granola_consent_readiness.py` checks that the report below is exactly what
`render_report.py` produces for this receipt.

## Situation

A revenue team of six on Granola Business records customer calls in California, Florida, Illinois
and Texas. Before rolling Granola out to the rest of sales, the team lead wants to know which notice
tools exist on their plan, which external meetings had no notice step on record, and who has not
opted out of training. The lead keeps a notice log of calls where a notice was read or sent.

## 1. Probe

```bash
python3 "$S/scripts/capture_consent.py" --probe-only \
  --profile "$P/fixtures/consent/profile.json" --fixtures "$S/fixtures/api"
```

```json
{"enterprise_key_present": false, "key_present": false, "key_type": "notes (personal or workspace; the API does not say which)", "offline": true, "scopes": {"notes": "ok"}, "status": "probe-ok"}
```

Exit 0. The profile says Business, so only the notes scope is probed; the Audit API is not called.

## 2. Capture

```bash
python3 "$S/scripts/capture_consent.py" \
  --profile "$P/fixtures/consent/profile.json" \
  --attendees "$P/fixtures/consent/attendees.json" \
  --notice-log "$P/fixtures/consent/notice-log.json" \
  --window-start 2026-12-01 --window-end 2026-12-16 \
  --fixtures "$S/fixtures/api" --out receipt.json
```

```json
{"collection_complete": true, "meetings": 9, "plan": "business", "receipt": "receipt.json", "source": "api", "status": "captured"}
```

The receipt is mode 0600. The notes list has 10 notes; `not_SYNC00early` (2026-11-27) is outside the
window and is counted only as outside. An end date after today is refused:

```json
{"error": "open_window", "hint": "the window must have closed: its end may not be after now"}
```

## 3. Analyse

```bash
python3 "$S/scripts/analyse_consent.py" receipt.json
```

```json
{"captured": 9, "coverage_gaps": ["audit_unavailable_on_plan", "heads_up_unavailable_on_plan", "phone_calls_not_identifiable", "retention_not_recorded"], "external": 5, "external_share": 0.556, "external_with_recorded_notice": 2, "external_without_recorded_notice": ["not_SYNC04", "not_SYNC07", "not_SYNC09"], "finding_codes": ["EXTERNAL_NO_RECORDED_NOTICE", "TRAINING_OPT_OUT_MISSING"], "heads_up": "unavailable-on-plan", "phone_calls_identifiable": false, "plan": "business", "users": 6, "users_missing_training_opt_out": 2}
```

Exit 1: there are findings. Standard output carries counts and note IDs only, no titles or addresses.

## 4. Report

```bash
python3 "$S/scripts/render_report.py" receipt.json --out report.md
```

`report.md`, exactly as written:

```markdown
# Evidence for your counsel

Granola consent readiness. This report lists facts, where each came from, and what could not be
checked. It gives no legal opinion, reaches no conclusion about any meeting and does not compare
jurisdictions. Take it to your counsel.

- Team: Revenue team
- Plan (from your profile): business
- Window: 2026-12-01T00:00:00Z to 2026-12-17T00:00:00Z (end excluded)
- Evidence source: api; meeting list from: notes_api
- Regions in the profile, in the order supplied (not compared): California, Florida, Illinois, Texas

## Notice tools

| Tool | State | Basis |
| --- | --- | --- |
| Heads Up notice page | unavailable on this plan (Enterprise-only) | Granola Heads Up page; settings as recorded by you |
| Your notice log | supplied; entries: 2; matching a captured meeting: 2 | user-supplied; Granola does not hold it |

## Meetings with external participants

- Captured meetings in the window: 9
- With attendee data: 9 of 9
- With an external participant: 5 (55.6 percent of captured; your profile states 40.0 percent)
- External meetings with a recorded notice step: 2
- External meetings with no recorded notice step: 3
- Items outside the window, not counted: 1

### External participants, no recorded notice step

| Note ID | Date | Title | External domains | Basis | Phone call | Audit events |
| --- | --- | --- | --- | --- | --- | --- |
| `not_SYNC04` | 2026-12-04 | `Discovery: Hollin Mills` | hollinmills.example.org | stated: attendee data | not identifiable | none read |
| `not_SYNC07` | 2026-12-10 | `Onboarding: Brindlewood Logistics` | brindlewood.example.org | stated: attendee data | not identifiable | none read |
| `not_SYNC09` | 2026-12-14 | `Pricing call: Hollin Mills` | hollinmills.example.org | stated: attendee data | not identifiable | none read |

## Phone calls

Not identifiable from this evidence. The API is not known to mark phone-call notes (research
open question 11) and your profile lists none. If your team uses Granola's iPhone calling, list
those note IDs as `phone_call_note_ids` in the profile and run again.

## Plan-level facts

- Basic and Business data may be used for training (anonymised) unless each user opts out. Source: https://docs.granola.ai/help-center/consent-security-privacy/security-privacy-data-faqs.md
- Users on the profile: 6
- Users recorded as not opted out of training: 2 (marlowe.tesh@example.com, odalys.brennick@example.com)
- Retention setting: not recorded

## What Granola says

Recording is bot-free and local: the user starts it. Granola's own statement, quoted:

> The user "is responsible for obtaining consent."

Source: https://docs.granola.ai/help-center/consent-security-privacy/security-privacy-data-faqs.md (retrieved 2026-12-15).

## Context only: open litigation

Chamberlain v. Granola, Inc.: a proposed class action filed 2026-07-30 in the U.S. District Court for the Northern District of California (CIPA, ECPA and privacy claims). These are allegations; none is proven. Named here as context only; this report draws no
conclusion from it. Source (secondary): https://www.computerworld.com/?p=4206255

## Not read or not proven

- Audit `transcription.started` events: unavailable on this plan (Audit API is Enterprise-only). The meeting list comes from the notes list or the supplied file instead.
- Heads Up notice pages: unavailable on this plan (Enterprise-only, off until an admin enables them).
- Phone-call notes: not identifiable. The API is not known to mark them (research open question 11) and the profile lists none. A phone-call note always has an external party and no Heads Up step.
- Retention setting: not recorded in the supplied settings.
- Attendee data, the audit event schema and phone-call marking are not confirmed against a live account.

## Finding codes

- `EXTERNAL_NO_RECORDED_NOTICE` (3): a meeting with an external participant has no recorded notice step
- `TRAINING_OPT_OUT_MISSING` (2): a user on a Basic or Business plan has not opted out of training
```
