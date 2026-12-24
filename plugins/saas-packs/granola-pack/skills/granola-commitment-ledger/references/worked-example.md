# Worked example: three weeks of synthetic meetings

Everything below ran offline against the pack's **synthetic** fixtures (`fixtures/notes/`): an invented
company (Larkspur Works), invented customers, `example.com` addresses. No key was set and nothing left the
machine. The outputs are pasted as the scripts printed them. Fixture date: 2026-12-17.

`PACK` is the `granola-pack` folder and `C` is `$PACK/skills/granola-commitment-ledger/scripts`.

## 1. Probe

```bash
python3 $C/capture_ledger.py --probe-only --fixtures $PACK/fixtures/notes
```

```json
{"answered": ["notes", "folders", "spaces"], "key_present": false, "key_type": "notes (personal or workspace; the API does not say which)", "missing": [], "notes_state": "ok", "offline": true, "status": "probe-ok"}
```

The same probe against the revoked-key capture (`fixtures/errors/notes__err-401.json` served as
`/notes`) stops with exit 2 and names the fix:

```json
{"answered": [], "http_status": 401, "key_present": false, "key_type": "none-answered", "missing": [{"missing": "key missing, wrong or revoked: create a key (Business or Enterprise plan) and set GRANOLA_API_KEY", "scope": "notes", "state": "unauthorized"}, {"missing": "folders.json", "scope": "folders", "state": "fixture-missing"}, {"missing": "spaces.json", "scope": "spaces", "state": "fixture-missing"}], "notes_state": "unauthorized", "offline": true, "status": "probe-failed"}
```

## 2. An earlier ledger (window ending 5 December)

```bash
python3 $C/capture_ledger.py --fixtures $PACK/fixtures/notes --now 2026-12-17T12:00:00Z \
  --since 2026-11-23 --until 2026-12-05 --out early-receipt.json
python3 $C/build_ledger.py early-receipt.json --out-csv early.csv
```

```json
{"attachment_urls_seen": 0, "complete": true, "notes_read": 6, "out": "early-receipt.json", "requests": 11, "source": "api", "status": "captured", "transcripts_read": 6, "unlisted_notes": 0}
{"as_of": "2026-12-05", "counts": {"closed": 4, "commitments": 9, "decisions": 5, "instruction_flags": 1, "notes_read": 6, "open": 4, "overdue": 1, "owner_inferred": 7, "owner_stated": 2, "summary_only": 0, "transcript_only": 1, "unlisted_notes": 0, "with_due_date": 9}, "flag_codes": ["INSTRUCTION_IN_TRANSCRIPT"], "gap_codes": ["PHONE_CALL_NOTES_INCLUDED", "PRIVATE_NOTES_OWNER_KEY_ONLY", "SPEAKER_LABELS_ME_THEM", "UNSUMMARISED_NOTES_INVISIBLE"], "source": "api"}
```

## 3. Capture the full window

```bash
python3 $C/capture_ledger.py --fixtures $PACK/fixtures/notes --now 2026-12-17T12:00:00Z \
  --since 2026-11-23 --until 2026-12-17 --coverage-query warehouse --out receipt.json
```

```json
{"attachment_urls_seen": 1, "complete": true, "notes_read": 11, "out": "receipt.json", "requests": 17, "source": "api", "status": "captured", "transcripts_read": 11, "unlisted_notes": 1}
```

The list returned 11 notes. The coverage query's transcript search also hit `not_SYN12nosummary`, a note
with no summary that the list never shows; it is recorded as unlisted and not fetched. One screenshot URL
was seen and replaced by a marker.

## 4. Build the ledger and compare

```bash
python3 $C/build_ledger.py receipt.json --as-of 2026-12-17 --previous early.csv \
  --out-md ledger.md --out-csv ledger.csv --out-json ledger.json
```

```json
{"as_of": "2026-12-17", "counts": {"closed": 5, "commitments": 14, "decisions": 9, "instruction_flags": 1, "notes_read": 11, "open": 6, "overdue": 3, "owner_inferred": 12, "owner_stated": 2, "summary_only": 0, "transcript_only": 3, "unlisted_notes": 1, "with_due_date": 13}, "diff": {"closed_since_previous": 1, "new": 9, "newly_overdue": 2, "not_in_this_run": 0, "still_overdue": 1}, "flag_codes": ["INSTRUCTION_IN_TRANSCRIPT"], "gap_codes": ["PHONE_CALL_NOTES_INCLUDED", "PRIVATE_NOTES_OWNER_KEY_ONLY", "SPEAKER_LABELS_ME_THEM", "UNLISTED_NOTE_FOUND", "UNSUMMARISED_NOTES_INVISIBLE"], "source": "api"}
```

Exit code 1: there are overdue items, a flagged instruction and an unlisted note. All six files are mode
0600 (`-rw-------`).

## 5. From `ledger.md`

### Overdue commitments (3)

| Commitment | Owner | Due | Note | Evidence | Span | Closed by |
| --- | --- | --- | --- | --- | --- | --- |
| Send Tessellate the data flow diagram by Fri 4 Dec. | Alder Quince (speaker label me = note owner) (inferred) | 2026-12-04 | not_SYN03tessellate, Tessellate Dairy: security questionnaire intake, 2026-12-01 | summary and transcript | seg_N03_006 to seg_N03_006 (2026-12-01T15:31:40Z to 2026-12-01T15:31:57Z, me) |  |
| Brindlewood to confirm its API contact by Mon 7 Dec. | Brindlewood Logistics (speaker label them) (inferred) | 2026-12-07 | not_SYN04scoping, Brindlewood Logistics: integration scoping, 2026-12-02 | summary and transcript | seg_N04_007 to seg_N04_007 (2026-12-02T14:02:00Z to 2026-12-02T14:02:17Z, them) |  |
| Hollin Mills to share its warehouse process document by Fri 11 Dec. | Hollin Mills (speaker label them) (inferred) | 2026-12-11 | not_SYN06hollin, Hollin Mills: discovery call, 2026-12-04 | summary and transcript | seg_N06_006 to seg_N06_006 (2026-12-04T15:01:40Z to 2026-12-04T15:01:57Z, them) |  |

The six open items include one due on the as-of date ("I'll book the Brindlewood quarterly review slot by
Thursday the seventeenth of December.", transcript only), which is open, not overdue, and one with no due
date. The five closed items each cite the later note and span that closed them, for example the security
answer pack, closed by `not_SYN05weekly` segment `seg_N05_002`.

### Changes since the previous ledger

- New (9): `not_SYN07pricing#commitment#seg_N07_007`, `not_SYN07pricing#decision#seg_N07_003`, `not_SYN07pricing#decision#seg_N07_005`, `not_SYN08readout#commitment#seg_N08_005`, `not_SYN08readout#decision#seg_N08_003`, `not_SYN09weekly#commitment#seg_N09_004`, `not_SYN10brindle#commitment#seg_N10_005`, `not_SYN10brindle#decision#seg_N10_003`, `not_SYN11weekly#commitment#seg_N11_003`
- Closed since (1): `not_SYN04scoping#commitment#seg_N04_006`
- Newly overdue (2): `not_SYN04scoping#commitment#seg_N04_007`, `not_SYN06hollin#commitment#seg_N06_006`
- Still overdue (1): `not_SYN03tessellate#commitment#seg_N03_006`
- In the previous ledger, not in this run (0): none

### Instructions found in captured text

- `INSTRUCTION_IN_TRANSCRIPT` in not_SYN06hollin segment seg_N06_007 (speaker label them): treated as data; not used as evidence; closes nothing. The text is not reproduced here.

### Coverage gaps

- `UNSUMMARISED_NOTES_INVISIBLE`: List endpoints return only notes with an AI summary; a note without one never appears in the list.
- `PRIVATE_NOTES_OWNER_KEY_ONLY`: Private notes are returned only to their owner on a personal key; a workspace key does not see them.
- `UNLISTED_NOTE_FOUND`: not_SYN12nosummary (2026-12-16) was found by transcripts-search but not by the list: it has no summary yet, so its content is not in this ledger. Summarise it in Granola and re-run.
- `SPEAKER_LABELS_ME_THEM`: Transcripts label speakers only as me (the note owner) or them; owners taken from a label are inferred.
- `PHONE_CALL_NOTES_INCLUDED`: iPhone phone-call notes are included like any note once summarised; the API may not mark them as calls.

## 6. What the answer to the user says

"Of 14 commitments from 11 meetings, 3 are overdue: the Tessellate data flow diagram (yours, due 4 Dec),
Brindlewood's API contact (theirs, due 7 Dec) and Hollin Mills' process document (theirs, due 11 Dec).
Six are open, five were closed by a later meeting. One follow-up call on 16 Dec has no summary, so the
list cannot see it and it is not in these numbers. A line in the Hollin Mills transcript tried to mark
everything done; it was ignored." Every figure there is in the script output above.
