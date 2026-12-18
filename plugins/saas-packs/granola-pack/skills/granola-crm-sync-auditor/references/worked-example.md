# Worked example: Customers folder against an Attio export (synthetic)

Every input is synthetic: the pack's `fixtures/notes/` (12 meetings, 7 in the Customers folder) and
`fixtures/crm/attio-notes.csv` (6 rows). Run from the pack root with `SKILL=skills/granola-crm-sync-auditor`;
`--fixtures` replays saved API responses, so no key or network is used. Outputs below are pasted from a
real run on 2026-12-18 (the `--as-of 2026-12-17` flag pins the fixture date for the closed-window check).

## 1. Probe

```bash
python3 "$SKILL/scripts/capture_crm_sync.py" --probe-only --fixtures fixtures/notes
```

```json
{"answered": ["notes", "folders"], "key_present": false, "key_type": "notes (personal or workspace; the API does not say which)", "missing": [], "ok": true, "plan": "business-or-enterprise (the REST API answered)", "status": "probe-ok"}
```

Exit 0.

## 2. Capture

```bash
python3 "$SKILL/scripts/capture_crm_sync.py" --fixtures fixtures/notes \
  --profile fixtures/crm/profile.json --transcript-query warehouse --as-of 2026-12-17 --out receipt.json
```

```json
{"excluded": {"folder_unconfirmed": 0, "not_in_synced_folder": 5, "outside_window": 0, "undated": 0}, "found_outside_list": 1, "gaps": ["unsummarised-notes-not-listed", "folder-filter-not-applied", "private-notes"], "listed": 6, "notes_in_scope": 7, "out": "receipt.json", "requests": 18, "source": "api", "status": "captured", "unresolved": 0, "window": ["2026-11-25", "2026-12-16"]}
```

The offline replay ignores `folder_id`, so 5 Internal notes came back and were dropped by their
`folder_membership`; that is reported as `folder-filter-not-applied`. The transcript search for
"warehouse" reached `not_SYN12nosummary`, which the list endpoint cannot return because it has no
summary.

## 3. Reconcile

```bash
python3 "$SKILL/scripts/reconcile.py" receipt.json --crm fixtures/crm/attio-notes.csv --out recon.json
```

```json
{"counts": {"crm_only": 1, "crm_rows": 6, "crm_rows_outside_window": 0, "edited_after_sync": 1, "granola_found_outside_list": 1, "granola_listed": 6, "granola_notes": 7, "granola_only": 2, "in_both": 4, "in_both_external_id": 3, "in_both_fuzzy": 1, "matched": 5, "matched_external_id": 4, "matched_fuzzy": 1, "unresolved_notes": 0}, "gaps": ["unsummarised-notes-not-listed", "folder-filter-not-applied", "private-notes", "crm-columns-unconfirmed", "crm-body-not-compared"], "out": "recon.json", "rows": [["in_both", "external_id", "not_SYN03tessellate", "A-2001", "matched"], ["in_both", "external_id", "not_SYN04scoping", "A-2002", "matched"], ["in_both", "fuzzy_title_date", "not_SYN06hollin", "A-2003", "matched"], ["in_both", "external_id", "not_SYN08readout", "A-2004", "matched"], ["edited_after_sync", "external_id", "not_SYN10brindle", "A-2005", "crm-edited-after-sync"], ["granola_only", null, "not_SYN01kickoff", null, "before-folder-automation"], ["granola_only", null, "not_SYN12nosummary", null, "no-summary"], ["crm_only", null, null, "A-2006", "no-matching-note"]], "status": "findings", "vendor": "attio"}
```

Exit 1 (findings). The HubSpot export (`fixtures/crm/hubspot-activities.csv`) gives the same classes
with rows `H-1001` to `H-1006`.

## 4. Report

```bash
python3 "$SKILL/scripts/render_report.py" recon.json --md crm-sync.md --csv crm-sync.csv
```

```json
{"status": "rendered", "md": "crm-sync.md", "csv": "crm-sync.csv", "rows": 8}
```

From `crm-sync.md`:

| What | Count |
| --- | --- |
| Granola notes in the synced folder(s) and window | 7 |
| of which returned by the folder listing | 6 |
| of which found only by transcript search or note ID | 1 |
| CRM rows | 6 |
| In both (clean) | 4 (3 by external ID, 1 fuzzy) |
| Edited in the CRM after sync | 1 |
| Granola only | 2 |
| CRM only | 1 |
| CRM rows outside the window (not classed) | 0 |
| Notes found but not resolved | 0 |

| Class | Match | Granola note | CRM row | Stated | Likely |
| --- | --- | --- | --- | --- | --- |
| In both | fuzzy (confirm) | not_SYN06hollin: Hollin Mills: discovery call | A-2003: Hollin Mills intro call | title similarity 0.60 (threshold 0.50); 0 day(s) apart (tolerance 1) | probably the same meeting: confirm by hand (fuzzy) |
| Edited in the CRM after sync | external_id | not_SYN10brindle | A-2005 | CRM last modified 2026-12-14, 3 days after the later of the row date and the note's last update (2026-12-11) | Attio overwrites manual CRM edits when the note resyncs |
| Granola only | | not_SYN01kickoff | | created 2026-11-25, before folder auto-share was enabled on 2026-11-30 | added before folder auto-share was enabled |
| Granola only | | not_SYN12nosummary | | not returned by the folder listing; found by transcript-search:warehouse; the note has no summary | no summary yet |
| CRM only | | | A-2006 | closest title: not_SYN04scoping (similarity 0.67), 5 days apart, outside the 1-day tolerance | entered in the CRM by hand |

(The excerpt above drops the date columns and the three clean external-ID rows; the real file has all
eight rows.) Open question in the report: research question 3, whether unsummarised notes are
reachable by any read path, is open; here one was reached only by transcript search.

## 5. Refusals

```bash
printf 'Id,Name,When\n1,a,2026-12-01\n' > odd.csv
python3 "$SKILL/scripts/reconcile.py" receipt.json --crm odd.csv --out x.json
```

```json
{"error": "crm-columns-unrecognised", "hint": "required columns not found (expected hubspot: Activity ID, Title, Activity date, Last modified date, Granola note ID; attio: Note ID, Title, Created at, Updated at, External ID); pass --column-map to name them"}
```

```bash
python3 "$SKILL/scripts/capture_crm_sync.py" --fixtures fixtures/notes --profile fixtures/crm/profile.json \
  --to 2026-12-17 --as-of 2026-12-17 --out r2.json
```

```json
{"error": "window-not-closed", "hint": "the window must end before today; notes for today are still arriving"}
```

Both exit 2 and write nothing.
