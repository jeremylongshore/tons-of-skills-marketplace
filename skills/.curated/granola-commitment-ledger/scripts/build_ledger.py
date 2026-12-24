#!/usr/bin/env python3
"""Build the decision and commitment ledger from a capture receipt. Offline; standard library only.

Reads the receipt written by ``capture_ledger.py``, extracts decisions and commitments with the
rules in ``ledger_rules.py``, decides each commitment's status at the as-of date, lists coverage
gaps, and (with ``--previous``) compares against an earlier ledger. Writes Markdown, CSV and JSON
(each mode 0600, never overwritten without ``--force``). Standard output carries counts only.

Status at the as-of date:
  closed   a later note, dated on or before the as-of date, shows the item done
  overdue  due before the as-of date and not closed (due ON the as-of date is still open)
  open     everything else, including items with no due date

Exit 0 nothing to act on, 1 findings (an overdue commitment, an instruction found in a transcript or
summary, or a note the list endpoint could not see), 2 invalid input (a fixed code on stdout).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ledger_rules as rules  # noqa: E402

RECEIPT_KIND = "granola-commitment-ledger"
LEDGER_KIND = "granola-commitment-ledger/ledger"
SCHEMA_VERSION = 1
MAX_INPUT_BYTES = 64 * 1024 * 1024
CSV_COLUMNS = (
    "item_key",
    "kind",
    "status",
    "row_basis",
    "text",
    "owner",
    "owner_basis",
    "due",
    "due_basis",
    "note_id",
    "note_title",
    "note_date",
    "evidence",
    "span_first_segment",
    "span_last_segment",
    "span_start_time",
    "span_end_time",
    "speaker_labels",
    "closed_by_note_id",
    "closed_by_first_segment",
    "closed_by_last_segment",
)


class LedgerError(Exception):
    def __init__(self, code: str, hint: str = ""):
        super().__init__(code)
        self.code, self.hint = code, hint


def read_json(path: str, code: str) -> Any:
    try:
        raw = Path(path).read_bytes()
    except OSError:
        raise LedgerError(code + "_unreadable", "the file cannot be read") from None
    if len(raw) > MAX_INPUT_BYTES:
        raise LedgerError(code + "_too_large", "over 64 MiB")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise LedgerError(code + "_invalid", "not UTF-8 JSON") from None


def load_receipt(path: str) -> dict[str, Any]:
    receipt = read_json(path, "receipt")
    if not isinstance(receipt, dict) or receipt.get("receipt_kind") != RECEIPT_KIND:
        raise LedgerError("not_a_ledger_receipt", "capture with capture_ledger.py")
    if receipt.get("schema_version") != SCHEMA_VERSION:
        raise LedgerError("receipt_schema_unsupported", f"schema_version {SCHEMA_VERSION} only")
    notes = receipt.get("notes")
    window = receipt.get("window")
    if (
        not isinstance(notes, list)
        or not isinstance(window, dict)
        or receipt.get("source") not in ("api", "mcp", "csv")
    ):
        raise LedgerError("receipt_invalid", "notes, window and source are required; re-capture")
    for note in notes:
        if not isinstance(note, dict) or not isinstance(note.get("id"), str):
            raise LedgerError("receipt_invalid", "every note needs an id; re-capture")
        try:
            dt.date.fromisoformat(str(note.get("created_at"))[:10])
        except ValueError:
            raise LedgerError("receipt_invalid", "every note needs created_at; re-capture") from None
        if note.get("transcript") is not None and not isinstance(note["transcript"], list):
            raise LedgerError("receipt_invalid", "transcript must be a list of segments; re-capture")
    return receipt


def as_of_date(value: str | None, receipt: dict[str, Any]) -> dt.date:
    text = value or str(receipt["window"].get("until") or "")[:10]
    try:
        return dt.date.fromisoformat(text[:10])
    except ValueError:
        raise LedgerError("invalid_as_of", "use --as-of YYYY-MM-DD") from None


def build(receipt: dict[str, Any], as_of: dt.date) -> dict[str, Any]:
    notes = [n for n in receipt["notes"] if rules.has_summary(n) or n.get("transcript")]
    items, flags, quarantine = rules.extract(notes)
    topic_ids = (receipt.get("filters") or {}).get("topic_note_ids")
    if topic_ids is not None:
        items = [i for i in items if i["note_id"] in set(topic_ids)]
    for item in items:
        if item["kind"] != "commitment":
            item["status"] = None
            item["closed_by"] = None
            continue
        closure = rules.find_closure(item, notes, quarantine, as_of)
        item["closed_by"] = closure
        if closure:
            item["status"] = "closed"
        elif item["due"] and dt.date.fromisoformat(item["due"]) < as_of:
            item["status"] = "overdue"
        else:
            item["status"] = "open"
    commitments = [i for i in items if i["kind"] == "commitment"]
    unlisted = receipt.get("unlisted_notes") or []
    counts = {
        "decisions": sum(i["kind"] == "decision" for i in items),
        "commitments": len(commitments),
        "owner_stated": sum(i["owner_basis"] == "stated" for i in commitments),
        "owner_inferred": sum(i["owner_basis"] == "inferred" for i in commitments),
        "closed": sum(i["status"] == "closed" for i in commitments),
        "overdue": sum(i["status"] == "overdue" for i in commitments),
        "open": sum(i["status"] == "open" for i in commitments),
        "with_due_date": sum(bool(i["due"]) for i in commitments),
        "transcript_only": sum(i["evidence"] == "transcript only" for i in items),
        "summary_only": sum(i["evidence"] == "summary only" for i in items),
        "instruction_flags": len(flags),
        "unlisted_notes": len(unlisted),
        "notes_read": len(receipt["notes"]),
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "ledger_kind": LEDGER_KIND,
        "as_of": as_of.isoformat(),
        "source": receipt["source"],
        "synthetic": bool(receipt.get("synthetic")),
        "window": receipt["window"],
        "filters": receipt.get("filters") or {},
        "plan": receipt.get("plan"),
        "counts": counts,
        "items": items,
        "flags": flags,
        "unlisted_notes": unlisted,
        "gaps": coverage_gaps(receipt),
        "diff": None,
    }


def coverage_gaps(receipt: dict[str, Any]) -> list[dict[str, Any]]:
    source = receipt["source"]
    comp = receipt.get("completeness") or {}
    notes = receipt["notes"]
    gaps: list[dict[str, Any]] = []

    def add(code: str, detail: str) -> None:
        gaps.append({"code": code, "detail": detail})

    if source == "api":
        add(
            "UNSUMMARISED_NOTES_INVISIBLE",
            "List endpoints return only notes with an AI summary; a note without one never appears in the list.",
        )
        add(
            "PRIVATE_NOTES_OWNER_KEY_ONLY",
            "Private notes are returned only to their owner on a personal key; a workspace key does not see them.",
        )
    for hit in receipt.get("unlisted_notes") or []:
        add(
            "UNLISTED_NOTE_FOUND",
            f"{hit.get('note_id')} ({hit.get('date') or 'date unknown'}) was found by {hit.get('found_by')} but not by "
            "the list: it has no summary yet, so its content is not in this ledger. Summarise it in Granola and re-run.",
        )
    if source == "mcp":
        add("MCP_30_DAY_CAP", "Through the MCP on Basic, only the last 30 days are visible.")
        if comp.get("window_older_than_mcp_history"):
            add(
                "MCP_WINDOW_BEYOND_HISTORY",
                "The window starts more than 30 days before capture; older notes are missing.",
            )
    if source == "csv":
        add("CSV_OWN_NOTES_ONLY", "A CSV export holds the exporter's own notes; its columns are unconfirmed live.")
    unread = {k: v for k, v in (comp.get("transcript_states") or {}).items() if v != "read"}
    if source == "mcp" and len(unread) == len(notes):
        add("MCP_NO_TRANSCRIPTS", "The MCP path on Basic gives no transcripts: items come from summaries only.")
    elif unread:
        detail = ", ".join(f"{k}: {v}" for k, v in sorted(unread.items()))
        add("TRANSCRIPT_NOT_READ", "No transcript for " + detail + "; items there come from the summary only.")
    if any(n.get("transcript") for n in notes):
        add(
            "SPEAKER_LABELS_ME_THEM",
            "Transcripts label speakers only as me (the note owner) or them; owners taken from a label are inferred.",
        )
    add(
        "PHONE_CALL_NOTES_INCLUDED",
        "iPhone phone-call notes are included like any note once summarised; the API may not mark them as calls.",
    )
    missing_fields = sorted({f for n in notes for f in ("owner_name", "attendees", "folders") if n.get(f) is None})
    if missing_fields:
        add("UNCONFIRMED_FIELDS_ABSENT", "Not returned for some notes: " + ", ".join(missing_fields) + ".")
    for search in comp.get("searches") or []:
        if search.get("state") != "ok":
            add("SEARCH_NOT_READ", f"{search.get('endpoint')} search ({search.get('purpose')}): {search.get('state')}.")
    if source == "api" and not comp.get("complete", False):
        reasons = [
            name
            for name, bad in (
                ("list pagination incomplete", not comp.get("list_complete", False)),
                ("note cap hit", comp.get("note_cap_hit")),
                ("notes unreadable", comp.get("notes_unreadable")),
                ("a search failed", any(s.get("state") != "ok" for s in comp.get("searches") or [])),
            )
            if bad
        ]
        add("CAPTURE_INCOMPLETE", "Capture incomplete: " + (", ".join(reasons) or "see receipt") + ".")
    return gaps


# -- previous ledger -------------------------------------------------------------------------------


def load_previous(path: str) -> dict[str, str]:
    """item_key -> status (empty for decisions) from an earlier ledger's JSON or CSV."""
    if path.endswith(".json"):
        doc = read_json(path, "previous")
        if not isinstance(doc, dict) or doc.get("ledger_kind") != LEDGER_KIND or not isinstance(doc.get("items"), list):
            raise LedgerError("previous_invalid", "give the JSON or CSV a previous run wrote")
        return {str(i.get("item_key")): str(i.get("status") or "") for i in doc["items"] if isinstance(i, dict)}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise LedgerError("previous_unreadable", "the previous ledger cannot be read") from None
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not {"item_key", "status"} <= set(reader.fieldnames):
        raise LedgerError("previous_invalid", "the CSV needs item_key and status columns")
    return {row["item_key"]: row["status"] or "" for row in reader if row.get("item_key")}


def compare(ledger: dict[str, Any], previous: dict[str, str]) -> dict[str, Any]:
    current = {i["item_key"]: i for i in ledger["items"]}

    def keys(test) -> list[str]:  # noqa: ANN001
        return sorted(k for k, item in current.items() if test(k, item))

    return {
        "new": keys(lambda k, i: k not in previous),
        "closed_since_previous": keys(
            lambda k, i: k in previous and previous[k] in ("open", "overdue") and i["status"] == "closed"
        ),
        "newly_overdue": keys(lambda k, i: i["status"] == "overdue" and previous.get(k) != "overdue"),
        "still_overdue": keys(lambda k, i: i["status"] == "overdue" and previous.get(k) == "overdue"),
        "not_in_this_run": sorted(k for k in previous if k not in current),
    }


# -- rendering -------------------------------------------------------------------------------------


def cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def span_text(span: dict[str, Any] | None) -> str:
    if not span:
        return "summary passage (no transcript span)"
    labels = "/".join(span.get("speaker_labels") or [])
    return f"{span['first_segment']} to {span['last_segment']} ({span.get('start_time')} to {span.get('end_time')}, {labels})"


def closed_text(item: dict[str, Any]) -> str:
    closure = item.get("closed_by")
    if not closure:
        return ""
    span = closure["span"]
    return f"{closure['note_id']} ({closure['note_date']}) {span['first_segment']} to {span['last_segment']}"


def render_markdown(ledger: dict[str, Any]) -> str:
    c = ledger["counts"]
    window = ledger["window"]
    lines = [
        "# Decision and commitment ledger",
        "",
        f"As of **{ledger['as_of']}** · source `{ledger['source']}` · window {window.get('since')} to "
        f"{window.get('until')} (end exclusive) · {c['notes_read']} notes read",
    ]
    if ledger["synthetic"]:
        lines.append("")
        lines.append("Synthetic fixture data: no real account was read.")
    if ledger["filters"].get("topic"):
        lines += ["", f"Topic filter: {cell(ledger['filters']['topic'])} (items from matching notes only)."]
    lines += [
        "",
        "## Totals",
        "",
        "| What | Number |",
        "| --- | --- |",
        f"| Decisions | {c['decisions']} |",
        f"| Commitments | {c['commitments']} |",
        f"| Owner stated / inferred | {c['owner_stated']} / {c['owner_inferred']} |",
        f"| Closed / overdue / open | {c['closed']} / {c['overdue']} / {c['open']} |",
        f"| With a due date | {c['with_due_date']} |",
        f"| Found only in a transcript | {c['transcript_only']} |",
        f"| Instructions found in captured text (not followed) | {c['instruction_flags']} |",
        f"| Notes the list could not see | {c['unlisted_notes']} |",
    ]
    commitments = [i for i in ledger["items"] if i["kind"] == "commitment"]
    for status, heading in (("overdue", "Overdue"), ("open", "Open"), ("closed", "Closed")):
        rows = [i for i in commitments if i["status"] == status]
        lines += ["", f"## {heading} commitments ({len(rows)})", ""]
        if not rows:
            lines.append("None.")
            continue
        lines += [
            "| Commitment | Owner | Due | Note | Evidence | Span | Closed by |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for i in sorted(rows, key=lambda r: (r["due"] or "9999", r["note_date"])):
            lines.append(
                f"| {cell(i['text'])} | {cell(i['owner'])} ({i['owner_basis']}) | {i['due'] or 'none'} | "
                f"{i['note_id']}, {cell(i['note_title'])}, {i['note_date']} | {i['evidence']} | {span_text(i['span'])} | "
                f"{closed_text(i)} |"
            )
    decisions = [i for i in ledger["items"] if i["kind"] == "decision"]
    lines += [
        "",
        f"## Decisions ({len(decisions)})",
        "",
        "| Decision | Note | Evidence | Span |",
        "| --- | --- | --- | --- |",
    ]
    for i in decisions:
        lines.append(
            f"| {cell(i['text'])} | {i['note_id']}, {cell(i['note_title'])}, {i['note_date']} | {i['evidence']} | "
            f"{span_text(i['span'])} |"
        )
    diff = ledger.get("diff")
    if diff is not None:
        lines += ["", "## Changes since the previous ledger", ""]
        for key, label in (
            ("new", "New"),
            ("closed_since_previous", "Closed since"),
            ("newly_overdue", "Newly overdue"),
            ("still_overdue", "Still overdue"),
            ("not_in_this_run", "In the previous ledger, not in this run"),
        ):
            lines.append(f"- {label} ({len(diff[key])}): " + (", ".join(f"`{k}`" for k in diff[key]) or "none"))
    lines += ["", "## Instructions found in captured text", ""]
    if not ledger["flags"]:
        lines.append("None.")
    for flag in ledger["flags"]:
        lines.append(
            f"- `{flag['code']}` in {flag['note_id']} segment {flag['segment']} (speaker label {flag['speaker_label']}): "
            f"{flag['action']}. The text is not reproduced here."
        )
    lines += ["", "## Coverage gaps", ""]
    lines += [f"- `{g['code']}`: {cell(g['detail'])}" for g in ledger["gaps"]]
    lines += [
        "",
        "## How to read this",
        "",
        (
            "- `stated`: the owner is a person named in the summary or the spoken text. `inferred`: the owner comes "
            "from an organisation named as the doer or from the me/them speaker label."
        ),
        "- Overdue means due before the as-of date and not closed by a later note; due on the as-of date is open.",
        "- Rules: `references/receipt-contract.md`, section Extraction rules.",
        "",
    ]
    return "\n".join(lines)


def safe_csv(value: Any) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def render_csv(ledger: dict[str, Any]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)
    for i in ledger["items"]:
        span = i.get("span") or {}
        closure = i.get("closed_by") or {}
        cspan = closure.get("span") or {}
        row = [
            i["item_key"],
            i["kind"],
            i.get("status") or "",
            i["row_basis"],
            i["text"],
            i.get("owner") or "",
            i.get("owner_basis") or "",
            i.get("due") or "",
            i.get("due_basis") or "",
            i["note_id"],
            i["note_title"] or "",
            i["note_date"],
            i["evidence"],
            span.get("first_segment") or "",
            span.get("last_segment") or "",
            span.get("start_time") or "",
            span.get("end_time") or "",
            "/".join(span.get("speaker_labels") or []),
            closure.get("note_id") or "",
            cspan.get("first_segment") or "",
            cspan.get("last_segment") or "",
        ]
        writer.writerow([safe_csv(v) for v in row])
    return out.getvalue()


def write_private(path: Path, text: str, force: bool) -> None:
    if path.exists() and not force:
        raise LedgerError("output_exists", f"{path.name} exists; choose a new path or pass --force")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=str(path.parent), prefix=".ledger-", suffix=".tmp")
    try:
        os.fchmod(handle, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(temp, path)
        os.chmod(path, 0o600)
    except BaseException:
        if os.path.exists(temp):
            os.unlink(temp)
        raise


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("receipt", help="receipt written by capture_ledger.py")
    p.add_argument("--as-of", help="date for overdue (YYYY-MM-DD); default: the window end date")
    p.add_argument("--previous", help="an earlier ledger (.json or .csv) to compare against")
    p.add_argument("--out-md", help="write the Markdown ledger here")
    p.add_argument("--out-csv", help="write the CSV ledger here")
    p.add_argument("--out-json", help="write the JSON ledger here (use it as --previous next time)")
    p.add_argument("--force", action="store_true", help="replace existing outputs")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        receipt = load_receipt(args.receipt)
        ledger = build(receipt, as_of_date(args.as_of, receipt))
        if args.previous:
            ledger["diff"] = compare(ledger, load_previous(args.previous))
        targets = [(args.out_md, render_markdown), (args.out_csv, render_csv)]
        targets.append((args.out_json, lambda doc: json.dumps(doc, indent=2, sort_keys=True) + "\n"))
        for out, _ in targets:
            if out and Path(out).exists() and not args.force:
                raise LedgerError("output_exists", f"{Path(out).name} exists; choose a new path or pass --force")
        for out, render in targets:
            if out:
                write_private(Path(out), render(ledger), args.force)
    except LedgerError as exc:
        print(json.dumps({"error": exc.code, "hint": exc.hint}, sort_keys=True))
        return 2
    summary = {
        "as_of": ledger["as_of"],
        "source": ledger["source"],
        "counts": ledger["counts"],
        "gap_codes": sorted({g["code"] for g in ledger["gaps"]}),
        "flag_codes": sorted({f["code"] for f in ledger["flags"]}),
    }
    if ledger["diff"] is not None:
        summary["diff"] = {k: len(v) for k, v in ledger["diff"].items()}
    print(json.dumps(summary, sort_keys=True))
    c = ledger["counts"]
    return 1 if c["overdue"] or c["instruction_flags"] or c["unlisted_notes"] else 0


if __name__ == "__main__":
    sys.exit(main())
