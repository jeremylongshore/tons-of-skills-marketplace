#!/usr/bin/env python3
"""Render a reconciliation JSON from reconcile.py as a Markdown report and a CSV table.

Lays out numbers that reconcile.py computed; computes none of its own. Titles from Granola and the
CRM are printed as data inside table cells (pipes and line breaks escaped, CSV formula prefixes
neutralised); nothing in them is followed. Both files are written mode 0600 and never overwritten
without ``--force``. Prints only file paths and the row count. Exit 0 ok, 2 invalid input.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sync_common import RESULT_KIND, InputError, emit_input_error, load_json, write_private  # noqa: E402

CLASS_LABELS = {
    "in_both": "In Granola and the CRM",
    "edited_after_sync": "Edited in the CRM after sync",
    "granola_only": "Granola only",
    "crm_only": "CRM only",
}
CSV_COLUMNS = (
    "class",
    "method",
    "fuzzy",
    "note_id",
    "note_title",
    "note_day",
    "note_listed",
    "note_found_by",
    "crm_row_id",
    "crm_title",
    "crm_day",
    "crm_last_modified",
    "reason_code",
    "stated",
    "inferred",
)
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        value = "; ".join(str(v) for v in value)
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        value = "; ".join(str(v) for v in value)
    text = str(value)
    return "'" + text if text.startswith(_FORMULA_START) else text


def markdown(result: dict[str, Any]) -> str:
    receipt, crm, counts, rules = result["receipt"], result["crm"], result["counts"], result["rules"]
    folders = ", ".join(f"{f.get('name') or ''} ({f.get('id')})".strip() for f in receipt.get("folders") or [])
    lines = [
        "# Granola to CRM sync reconciliation",
        "",
        f"- **Window:** {receipt['window']['from']} to {receipt['window']['to']} (closed; note creation day, UTC)",
        f"- **Granola source:** `{receipt['source']}`; plan from the probe: {receipt.get('plan') or 'unknown'}",
        f"- **Synced folder(s):** {cell(folders) or 'unknown'}",
        f"- **Folder auto-share enabled on:** {receipt.get('folder_automation_enabled_on') or 'not supplied'}",
        f"- **CRM export:** `{crm['vendor']}` style CSV, {crm['rows']} rows, sha256 `{crm['sha256'][:16]}`",
        f"- **Matching:** external ID first, then title plus date within {rules['tolerance_days']} day(s) "
        f"and title similarity of at least {rules['title_threshold']:.2f} (flagged fuzzy)",
        "- **Writes:** none. Nothing was sent to Granola or to the CRM.",
        "",
        "## Summary",
        "",
        "| What | Count |",
        "| --- | --- |",
        f"| Granola notes in the synced folder(s) and window | {counts['granola_notes']} |",
        f"| of which returned by the folder listing | {counts['granola_listed']} |",
        f"| of which found only by transcript search or note ID | {counts['granola_found_outside_list']} |",
        f"| CRM rows | {counts['crm_rows']} |",
        f"| In both (clean) | {counts['in_both']} ({counts['in_both_external_id']} by external ID, "
        f"{counts['in_both_fuzzy']} fuzzy) |",
        f"| Edited in the CRM after sync | {counts['edited_after_sync']} |",
        f"| Granola only | {counts['granola_only']} |",
        f"| CRM only | {counts['crm_only']} |",
        f"| CRM rows outside the window (not classed) | {counts['crm_rows_outside_window']} |",
        f"| Notes found but not resolved | {counts['unresolved_notes']} |",
        "",
        "## Reconciliation table",
        "",
        "Stated = read from the evidence. Likely = an inference for a person to confirm.",
        "",
        "| Class | Match | Granola note | Note day | CRM row | CRM day | Stated | Likely |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in result["rows"]:
        match = "fuzzy (confirm)" if row["fuzzy"] else (row["method"] or "")
        note = f"{row['note_id']}: {row['note_title']}" if row["note_id"] else ""
        crm_row = f"{row['crm_row_id']}: {row['crm_title']}" if row["crm_row_id"] else ""
        lines.append(
            "| "
            + " | ".join(
                cell(v)
                for v in (
                    CLASS_LABELS[row["class"]],
                    match,
                    note,
                    row["note_day"],
                    crm_row,
                    row["crm_day"],
                    row["stated"],
                    row["inferred"],
                )
            )
            + " |"
        )
    lines += ["", "## CRM rows outside the window", ""]
    outside = result.get("crm_rows_outside_window") or []
    lines.append(", ".join(cell(r) for r in outside) if outside else "None.")
    lines += ["", "## Notes found but not resolved", ""]
    unresolved = result.get("unresolved_notes") or []
    if unresolved:
        for item in unresolved:
            lines.append(
                f"- {cell(item.get('note_id'))}: {cell(item.get('error'))} (found by {cell(item.get('found_by'))})"
            )
    else:
        lines.append("None.")
    lines += ["", "## Coverage gaps", ""]
    lines += [f"- `{cell(g.get('code'))}`: {cell(g.get('detail'))}" for g in result.get("gaps") or []] or ["None."]
    lines += ["", "## Open questions", ""]
    lines += [f"- {cell(q)}" for q in result.get("open_questions") or []] or ["None."]
    return "\n".join(lines) + "\n"


def csv_text(result: dict[str, Any]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for row in result["rows"]:
        writer.writerow([csv_cell(row.get(column)) for column in CSV_COLUMNS])
    return buffer.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("result", help="reconciliation JSON from reconcile.py")
    parser.add_argument("--md", required=True, help="Markdown report path")
    parser.add_argument("--csv", required=True, help="CSV table path")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = load_json(Path(args.result), RESULT_KIND, "result-invalid")
        if not isinstance(result.get("rows"), list) or not isinstance(result.get("counts"), dict):
            raise InputError("result-invalid", "the reconciliation has no rows or counts")
        try:
            report, table = markdown(result), csv_text(result)
        except (KeyError, TypeError, AttributeError):
            raise InputError("result-invalid", "the reconciliation is missing fields") from None
        if Path(args.md).resolve() == Path(args.csv).resolve():
            raise InputError("output-paths-equal", "give --md and --csv different paths")
        if not args.force and (Path(args.md).exists() or Path(args.csv).exists()):
            raise InputError("output-exists", "the report or table already exists; choose new paths or pass --force")
        write_private(Path(args.md), report, args.force)
        write_private(Path(args.csv), table, args.force)
    except InputError as exc:
        return emit_input_error(exc)
    print(json.dumps({"status": "rendered", "md": args.md, "csv": args.csv, "rows": len(result["rows"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
