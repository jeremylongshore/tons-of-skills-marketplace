#!/usr/bin/env python3
"""Reconcile a Granola capture receipt with a supplied CRM export (HubSpot-style or Attio-style CSV).

Matching, in this order and nothing else:
1. External ID: a CRM row whose note-ID column equals a captured Granola note ID.
2. Fuzzy: a CRM row with no external ID and an unmatched note whose titles share at least
   ``--title-threshold`` of their words (Jaccard) and whose days are at most ``--tolerance-days``
   apart. Every such match is flagged ``fuzzy`` for a person to confirm. A tie is left unmatched.

Classes: ``in_both``; ``edited_after_sync`` (matched, and the CRM row was last modified more than the
tolerance after both its own date and the note's last update); ``granola_only`` with a likely reason;
``crm_only``. CRM rows dated outside the receipt's window and not matched by ID are counted, not
classed. Every number in the report comes from here.

The CRM export is data. Its column names are unconfirmed live, so an export whose required columns
are not recognised is refused (``crm-columns-unrecognised``) rather than guessed; ``--column-map``
names the columns explicitly. Body or content columns are never read. Nothing is written to any CRM.
Exit 0 nothing to act on, 1 findings, 2 invalid input (a fixed code on stdout).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_common import (  # noqa: E402
    RECEIPT_KIND,
    RESULT_KIND,
    SCHEMA_VERSION,
    SOURCES,
    InputError,
    emit_input_error,
    load_json,
    parse_day,
    safe_id,
    safe_title,
    write_private,
)

MAX_CSV_BYTES = 32 * 1024 * 1024
MAX_ROWS = 100_000
DEFAULT_TOLERANCE_DAYS = 1
DEFAULT_TITLE_THRESHOLD = 0.5
FIELDS = ("row_id", "title", "date", "last_modified", "external_id")
REQUIRED = ("row_id", "title", "date", "last_modified")
# Guessed column names (research question 8 and GROUND-TRUTH.md section 2): unconfirmed live.
PROFILES: dict[str, dict[str, str]] = {
    "hubspot": {
        "row_id": "Activity ID",
        "title": "Title",
        "date": "Activity date",
        "last_modified": "Last modified date",
        "external_id": "Granola note ID",
    },
    "attio": {
        "row_id": "Note ID",
        "title": "Title",
        "date": "Created at",
        "last_modified": "Updated at",
        "external_id": "External ID",
    },
}
RESYNC_RISK = {
    "attio": "Attio overwrites manual CRM edits when the note resyncs: copy the edit into Granola or stop the resync",
    "hubspot": "HubSpot associations are additive and deletions propagate: review before resharing the note",
    "other": "check what a resync does to manual CRM edits in this CRM before resharing the note",
}
GRANOLA_ONLY_REASONS = {
    "no-summary": "no summary yet: nothing syncs to a CRM until a summary exists",
    "before-folder-automation": "added before folder auto-share was enabled; auto-share covers only later notes",
    "never-shared": "never shared to the CRM (manual share not done, or automation did not fire)",
}
_WORD = re.compile(r"[a-z0-9]+")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("receipt", help="receipt from capture_crm_sync.py")
    parser.add_argument("--crm", required=True, help="CRM export CSV (HubSpot-style or Attio-style)")
    parser.add_argument("--vendor", choices=("auto", "hubspot", "attio"), default="auto")
    parser.add_argument("--column-map", help="JSON naming the CSV columns for row_id, title, date, ...")
    parser.add_argument("--tolerance-days", type=int, help="title-plus-date tolerance (default: receipt or 1)")
    parser.add_argument("--title-threshold", type=float, default=DEFAULT_TITLE_THRESHOLD)
    parser.add_argument("--out", required=True, help="reconciliation JSON (written mode 0600)")
    parser.add_argument("--force", action="store_true")
    return parser.parse_args(argv)


def words(title: str) -> set[str]:
    return set(_WORD.findall(title.lower()))


def similarity(a: str, b: str) -> float:
    left, right = words(a), words(b)
    union = left | right
    return round(len(left & right) / len(union), 2) if union else 0.0


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]], str]:
    try:
        raw = path.read_bytes()
    except OSError:
        raise InputError("crm-unreadable", "the CRM export cannot be read") from None
    if len(raw) > MAX_CSV_BYTES:
        raise InputError("crm-too-large", "the CRM export is over 32 MiB; export a narrower window")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError("crm-not-utf8", "export the CRM file as UTF-8 CSV") from None
    try:
        reader = csv.reader(io.StringIO(text, newline=""))
        header = next(reader, None)
        if not header or not any(h.strip() for h in header):
            raise InputError("crm-empty", "the CRM export has no header row")
        header = [h.strip() for h in header]
        if len(set(header)) != len(header):
            raise InputError("crm-columns-unrecognised", "the header repeats a column name")
        rows = []
        for number, values in enumerate(reader, start=2):
            if not any(v.strip() for v in values):
                continue
            if len(values) != len(header):
                raise InputError(
                    "crm-row-invalid", f"row {number} has {len(values)} cells; the header has {len(header)}"
                )
            rows.append(dict(zip(header, values)))
            if len(rows) > MAX_ROWS:
                raise InputError("crm-too-large", f"more than {MAX_ROWS} rows")
    except csv.Error:
        raise InputError("crm-not-csv", "the CRM export is not valid CSV") from None
    return header, rows, hashlib.sha256(raw).hexdigest()


def choose_columns(header: list[str], vendor: str, column_map: str | None) -> tuple[str, dict[str, str | None]]:
    present = set(header)
    if column_map:
        try:
            mapping = json.loads(Path(column_map).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            raise InputError("column-map-invalid", "the column map is not readable JSON") from None
        if not isinstance(mapping, dict) or any(not isinstance(mapping.get(f), str) for f in REQUIRED):
            raise InputError("column-map-invalid", "name a column for each of: " + ", ".join(REQUIRED))
        columns: dict[str, str | None] = {
            f: mapping.get(f) if isinstance(mapping.get(f), str) else None for f in FIELDS
        }
        if any(c not in present for c in columns.values() if c is not None):
            raise InputError("crm-columns-unrecognised", "a column named in --column-map is not in the export header")
        name = mapping.get("vendor") if mapping.get("vendor") in ("hubspot", "attio") else "other"
        return name, columns
    candidates = [vendor] if vendor != "auto" else list(PROFILES)
    fits = [name for name in candidates if set(PROFILES[name].values()) <= present]
    if len(fits) != 1:
        expected = "; ".join(f"{n}: " + ", ".join(PROFILES[n].values()) for n in candidates)
        raise InputError(
            "crm-columns-unrecognised",
            f"required columns not found (expected {expected}); pass --column-map to name them",
        )
    return fits[0], dict(PROFILES[fits[0]])


def crm_rows(rows: list[dict[str, str]], columns: dict[str, str | None]) -> list[dict[str, Any]]:
    out, seen = [], set()
    for number, row in enumerate(rows, start=2):
        rid = safe_id(row.get(columns["row_id"] or ""))
        if not rid or rid in seen:
            raise InputError("crm-row-invalid", f"row {number}: missing, unusable or repeated row ID")
        seen.add(rid)
        try:
            day = parse_day(row.get(columns["date"] or ""))
        except (ValueError, TypeError):
            raise InputError("crm-row-invalid", f"row {number}: the date is not YYYY-MM-DD or ISO-8601") from None
        modified_text = (row.get(columns["last_modified"] or "") or "").strip()
        try:
            modified = parse_day(modified_text) if modified_text else None
        except (ValueError, TypeError):
            raise InputError("crm-row-invalid", f"row {number}: the last-modified date is not readable") from None
        ext_raw = (row.get(columns["external_id"]) or "").strip() if columns["external_id"] else ""
        ext = safe_id(ext_raw) if ext_raw else None
        if ext_raw and not ext:
            raise InputError("crm-row-invalid", f"row {number}: the external ID is not a note ID")
        out.append(
            {
                "id": rid,
                "title": safe_title(row.get(columns["title"] or "")),
                "day": day,
                "modified": modified,
                "ext": ext,
            }
        )
    return out


def receipt_notes(receipt: dict[str, Any]) -> list[dict[str, Any]]:
    notes = []
    for item in receipt.get("notes") or []:
        if not isinstance(item, dict) or not safe_id(item.get("id")):
            raise InputError("receipt-invalid", "a note in the receipt has no usable id")
        try:
            created = parse_day(item.get("created_at"))
            updated = parse_day(item.get("updated_at")) if item.get("updated_at") else created
        except (ValueError, TypeError):
            raise InputError("receipt-invalid", "a note in the receipt has an unreadable date") from None
        notes.append({**item, "day": created, "updated_day": updated, "title": safe_title(item.get("title"))})
    return notes


def granola_only_reason(note: dict[str, Any], automation: Any) -> tuple[str, list[str]]:
    stated = []
    if not note.get("listed", True):
        how = ", ".join(note.get("found_by") or [])
        stated.append(f"not returned by the folder listing; found by {how}")
    if note.get("summary_present") is False:
        stated.append("the note has no summary")
        return "no-summary", stated
    if automation is not None and note["day"] < automation:
        stated.append(
            f"created {note['day'].isoformat()}, before folder auto-share was enabled on {automation.isoformat()}"
        )
        return "before-folder-automation", stated
    return "never-shared", stated


def reconcile(receipt: dict[str, Any], rows: list[dict[str, Any]], vendor: str, tolerance: int, threshold: float):
    notes = receipt_notes(receipt)
    by_id = {n["id"]: n for n in notes}
    window = receipt["window"]
    begin, end = parse_day(window["from"]), parse_day(window["to"])
    automation = (
        parse_day(receipt["folder_automation_enabled_on"]) if receipt.get("folder_automation_enabled_on") else None
    )
    matched: dict[str, dict[str, Any]] = {}
    pairs: list[tuple[dict[str, Any], dict[str, Any], str, float, int]] = []
    leftover, outside = [], []
    for row in rows:
        note = by_id.get(row["ext"]) if row["ext"] else None
        if note is not None and note["id"] not in matched:
            matched[note["id"]] = row
            pairs.append(
                (
                    note,
                    row,
                    "external_id",
                    similarity(note["title"], row["title"]),
                    abs((row["day"] - note["day"]).days),
                )
            )
        elif not begin <= row["day"] <= end:
            outside.append(row)
        else:
            leftover.append(row)
    candidates = []
    for row in leftover:
        if row["ext"]:
            continue
        for note in notes:
            if note["id"] in matched:
                continue
            gap = abs((row["day"] - note["day"]).days)
            score = similarity(note["title"], row["title"])
            if gap <= tolerance and score >= threshold:
                candidates.append((-score, gap, row["id"], note["id"], row, note))
    candidates.sort(key=lambda c: c[:4])
    taken_rows: set[str] = set()
    ambiguous: set[str] = set()
    for index, (neg, gap, rid, nid, row, note) in enumerate(candidates):
        if rid in taken_rows or rid in ambiguous or nid in matched:
            continue
        rivals = [c for c in candidates[index + 1 :] if c[2] == rid and c[:2] == (neg, gap) and c[3] not in matched]
        if rivals:
            ambiguous.add(rid)
            continue
        matched[nid] = row
        taken_rows.add(rid)
        pairs.append((note, row, "fuzzy_title_date", -neg, gap))
    out_rows: list[dict[str, Any]] = []
    for note, row, method, score, gap in sorted(pairs, key=lambda p: (p[0]["day"], p[0]["id"])):
        base = max(row["day"], note["updated_day"])
        edited = row["modified"] is not None and (row["modified"] - base).days > tolerance
        stated = (
            ["the CRM row carries this note ID"]
            if method == "external_id"
            else [
                f"title similarity {score:.2f} (threshold {threshold:.2f}); {gap} day(s) apart (tolerance {tolerance})"
            ]
        )
        inferred = "same meeting" if method == "external_id" else "probably the same meeting: confirm by hand (fuzzy)"
        reason_code = "matched"
        if edited:
            days = (row["modified"] - base).days
            stated.append(
                f"CRM last modified {row['modified'].isoformat()}, {days} days after the later of the row date "
                f"and the note's last update ({base.isoformat()})"
            )
            inferred = "edited in the CRM after sync. " + RESYNC_RISK[vendor]
            reason_code = "crm-edited-after-sync"
        out_rows.append(
            row_entry("edited_after_sync" if edited else "in_both", method, note, row, reason_code, stated, inferred)
        )
    for note in notes:
        if note["id"] in matched:
            continue
        code, stated = granola_only_reason(note, automation)
        out_rows.append(row_entry("granola_only", None, note, None, code, stated, GRANOLA_ONLY_REASONS[code]))
    for row in leftover:
        if row["id"] in taken_rows:
            continue
        out_rows.append(crm_only_entry(row, notes, by_id, ambiguous, tolerance, threshold))
    return notes, out_rows, outside


def crm_only_entry(row, notes, by_id, ambiguous, tolerance, threshold):
    if row["ext"]:
        stated = [f"the row's external ID {row['ext']} is not among the captured notes"]
        code = "external-id-not-captured"
        inferred = "outside the synced folder or window, private, unsummarised and not searched, or deleted in Granola"
    elif row["id"] in ambiguous:
        stated = ["two or more notes fit the title and date rule equally well"]
        code = "ambiguous-fuzzy"
        inferred = "match it by hand"
    else:
        code = "no-matching-note"
        stated = [f"no captured note within {tolerance} day(s) shares at least {threshold:.2f} of its title words"]
        inferred = "entered in the CRM by hand, or its note is outside the synced folder"
        best = max(notes, key=lambda n: (similarity(n["title"], row["title"]), n["id"]), default=None)
        if best is not None and similarity(best["title"], row["title"]) >= threshold:
            gap = abs((row["day"] - best["day"]).days)
            stated.append(
                f"closest title: {best['id']} (similarity {similarity(best['title'], row['title']):.2f}), "
                f"{gap} days apart, outside the {tolerance}-day tolerance"
            )
    return row_entry("crm_only", None, None, row, code, stated, inferred)


def row_entry(cls, method, note, row, reason_code, stated, inferred):
    return {
        "class": cls,
        "method": method,
        "fuzzy": method == "fuzzy_title_date",
        "note_id": note["id"] if note else None,
        "note_title": note["title"] if note else None,
        "note_day": note["day"].isoformat() if note else None,
        "note_listed": note.get("listed") if note else None,
        "note_found_by": list(note.get("found_by") or []) if note else None,
        "crm_row_id": row["id"] if row else None,
        "crm_title": row["title"] if row else None,
        "crm_day": row["day"].isoformat() if row else None,
        "crm_last_modified": row["modified"].isoformat() if row and row["modified"] else None,
        "reason_code": reason_code,
        "stated": stated,
        "inferred": inferred,
    }


def build_result(args, receipt, receipt_sha, vendor, columns, crm_sha, rows, notes, out_rows, outside, tolerance):
    count = {
        cls: sum(1 for r in out_rows if r["class"] == cls)
        for cls in ("in_both", "edited_after_sync", "granola_only", "crm_only")
    }
    matched = [r for r in out_rows if r["class"] in ("in_both", "edited_after_sync")]
    gaps = list(receipt.get("gaps") or [])
    gaps.append(
        {
            "code": "crm-columns-unconfirmed",
            "detail": f"{vendor} column names are guesses until a live export confirms them",
        }
    )
    gaps.append(
        {
            "code": "crm-body-not-compared",
            "detail": "CRM body text is never read; edits are found by last-modified date",
        }
    )
    if not columns.get("external_id") or not any(r["ext"] for r in rows):
        gaps.append({"code": "no-external-ids", "detail": "no CRM row carries a Granola note ID: every match is fuzzy"})
    unlisted = [n["id"] for n in notes if not n.get("listed", True)]
    open_questions = []
    if unlisted:
        open_questions.append(
            "research question 3: whether unsummarised notes are reachable by any read path is open; "
            f"{len(unlisted)} note(s) here were reached only by transcript search or ID"
        )
    unresolved = (receipt.get("completeness") or {}).get("unresolved") or []
    return {
        "kind": RESULT_KIND,
        "schema_version": SCHEMA_VERSION,
        "receipt": {
            "sha256": receipt_sha,
            "source": receipt["source"],
            "window": receipt["window"],
            "plan": receipt.get("plan"),
            "folders": (receipt.get("filters") or {}).get("folders"),
            "folder_automation_enabled_on": receipt.get("folder_automation_enabled_on"),
        },
        "crm": {"sha256": crm_sha, "vendor": vendor, "columns": columns, "rows": len(rows), "source": "csv"},
        "rules": {
            "order": ["external_id", "fuzzy_title_date"],
            "tolerance_days": tolerance,
            "title_threshold": args.title_threshold,
            "edited_after_sync": "CRM last-modified more than the tolerance after both the row date and the note's last update",
        },
        "counts": {
            "granola_notes": len(notes),
            "granola_listed": sum(1 for n in notes if n.get("listed", True)),
            "granola_found_outside_list": len(unlisted),
            "crm_rows": len(rows),
            "crm_rows_outside_window": len(outside),
            "matched": len(matched),
            "matched_external_id": sum(1 for r in matched if r["method"] == "external_id"),
            "matched_fuzzy": sum(1 for r in matched if r["fuzzy"]),
            "in_both_external_id": sum(1 for r in matched if r["class"] == "in_both" and not r["fuzzy"]),
            "in_both_fuzzy": sum(1 for r in matched if r["class"] == "in_both" and r["fuzzy"]),
            **count,
            "unresolved_notes": len(unresolved),
        },
        "rows": out_rows,
        "crm_rows_outside_window": [r["id"] for r in outside],
        "unresolved_notes": unresolved,
        "gaps": gaps,
        "open_questions": open_questions,
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        receipt_path = Path(args.receipt)
        receipt = load_json(receipt_path, RECEIPT_KIND, "receipt-invalid")
        if receipt.get("source") not in SOURCES or not isinstance(receipt.get("window"), dict):
            raise InputError("receipt-invalid", "the receipt has no source or window")
        try:
            parse_day(receipt["window"].get("from"))
            parse_day(receipt["window"].get("to"))
        except (ValueError, TypeError):
            raise InputError("receipt-invalid", "the receipt window is unreadable") from None
        if not 0.0 < args.title_threshold <= 1.0:
            raise InputError("invalid-threshold", "--title-threshold is between 0 and 1")
        tolerance = args.tolerance_days
        if tolerance is None:
            stored = receipt.get("match_tolerance_days")
            tolerance = stored if isinstance(stored, int) else DEFAULT_TOLERANCE_DAYS
        if not 0 <= tolerance <= 14:
            raise InputError("invalid-tolerance", "--tolerance-days is 0 to 14")
        header, raw_rows, crm_sha = read_csv(Path(args.crm))
        vendor, columns = choose_columns(header, args.vendor, args.column_map)
        rows = crm_rows(raw_rows, columns)
        notes, out_rows, outside = reconcile(receipt, rows, vendor, tolerance, args.title_threshold)
        receipt_sha = hashlib.sha256(receipt_path.read_bytes()).hexdigest()
        result = build_result(
            args, receipt, receipt_sha, vendor, columns, crm_sha, rows, notes, out_rows, outside, tolerance
        )
        write_private(Path(args.out), json.dumps(result, indent=2, sort_keys=True) + "\n", args.force)
    except InputError as exc:
        return emit_input_error(exc)
    findings = [r for r in out_rows if r["class"] != "in_both" or r["fuzzy"]]
    print(
        json.dumps(
            {
                "status": "findings" if findings else "clean",
                "out": args.out,
                "vendor": vendor,
                "counts": result["counts"],
                "rows": [[r["class"], r["method"], r["note_id"], r["crm_row_id"], r["reason_code"]] for r in out_rows],
                "gaps": [g["code"] for g in result["gaps"]],
            },
            sort_keys=True,
        )
    )
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
