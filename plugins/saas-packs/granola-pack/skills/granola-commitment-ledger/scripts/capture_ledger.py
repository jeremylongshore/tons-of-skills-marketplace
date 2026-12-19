#!/usr/bin/env python3
"""Probe Granola access, then capture a closed window of notes into a private ledger receipt.

Step 1 (``--probe-only``): one small read of ``/notes``, ``/folders`` and ``/spaces`` through the
bundled read-only client. Exit 0 when notes answered; otherwise exit 2 naming the missing plan, key
or admin switch.

Step 2 (capture): the same probe (stop if notes did not answer), ``GET /notes`` over an explicit,
closed window (optional ``folder_id`` / ``space_id``), ``GET /notes/{id}?include=transcript`` for each
note, and optional ``POST /notes/search`` and ``/notes/transcripts/search`` for a topic or a coverage
query. Search hits the list never showed are recorded as unlisted notes (a coverage gap: list
endpoints return only notes with a summary); they are never fetched or counted.

The receipt is written with mode 0600 and never overwritten without ``--force``. It holds summary and
transcript text, so keep it outside the repository. Standard output carries counts only: never a key,
transcript text or summary text. ``--from-mcp`` and ``--from-csv`` build the same receipt from an MCP
session (Basic plan) or a CSV export instead of the API.

Exit 0 captured, 2 on any error (a fixed code on stdout).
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

import granola_api as api  # noqa: E402

SCHEMA_VERSION = 1
RECEIPT_KIND = "granola-commitment-ledger"
MAX_WINDOW = dt.timedelta(days=92)
MCP_HISTORY = dt.timedelta(days=30)
DEFAULT_MAX_NOTES = 300
MAX_SEGMENT_CHARS = 4000
MAX_SUMMARY_CHARS = 20000
MAX_EXPORT_BYTES = 32 * 1024 * 1024
SEGMENT_KEYS = ("id", "speaker", "diarization_label", "start_time", "end_time")
TRANSCRIPT_ERRORS = ("forbidden", "transcript-too-large")


def fail(code: str, hint: str = "") -> api.GranolaApiError:
    return api.GranolaApiError(code, hint)


def utc(value: str) -> dt.datetime:
    text = str(value).strip()
    if len(text) == 10:
        text += "T00:00:00+00:00"
    moment = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("no timezone")
    return moment.astimezone(dt.timezone.utc)


def iso(moment: dt.datetime) -> str:
    return moment.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def parse_window(since: str | None, until: str | None, now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    if not since or not until:
        raise fail("missing_window", "give --since and --until (YYYY-MM-DD or ISO-8601 with a timezone)")
    try:
        begin, finish = utc(since), utc(until)
    except (ValueError, TypeError):
        raise fail("invalid_window", "use YYYY-MM-DD or ISO-8601 with a timezone") from None
    if finish <= begin:
        raise fail("invalid_window", "--until must be after --since")
    if finish > now:
        raise fail("open_window", "the window must be closed: --until cannot be after now")
    if finish - begin > MAX_WINDOW:
        raise fail("window_too_long", "at most 92 days per receipt; split the window")
    return begin, finish


def clip(value: Any, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    return value if len(value) <= limit else value[:limit] + " [truncated]"


def normalise_note(raw: Any) -> dict[str, Any] | None:
    """Keep the fields the ledger needs. Unconfirmed fields (owner, attendees, folders) stay optional."""
    if not isinstance(raw, dict):
        return None
    note_id, created = raw.get("id") or raw.get("note_id"), raw.get("created_at")
    try:
        created_at = iso(utc(created))
    except (ValueError, TypeError, AttributeError):
        return None
    if not isinstance(note_id, str) or not note_id:
        return None
    owner = raw.get("owner")
    attendees = raw.get("attendees")
    folders = raw.get("folder_membership")
    note: dict[str, Any] = {
        "id": note_id,
        "title": raw.get("title") if isinstance(raw.get("title"), str) else None,
        "created_at": created_at,
        "owner_name": owner.get("name") if isinstance(owner, dict) and isinstance(owner.get("name"), str) else None,
        "attendees": [a["name"] for a in attendees if isinstance(a, dict) and isinstance(a.get("name"), str)]
        if isinstance(attendees, list)
        else None,
        "folders": [f["name"] for f in folders if isinstance(f, dict) and isinstance(f.get("name"), str)]
        if isinstance(folders, list)
        else None,
        "folder_ids": [f["id"] for f in folders if isinstance(f, dict) and isinstance(f.get("id"), str)]
        if isinstance(folders, list)
        else None,
        "summary_markdown": clip(raw.get("summary_markdown"), MAX_SUMMARY_CHARS),
        "summary_text": clip(raw.get("summary_text") or raw.get("summary"), MAX_SUMMARY_CHARS),
        "transcript": None,
        "transcript_state": "not-requested",
    }
    transcript = raw.get("transcript")
    if isinstance(transcript, dict):
        transcript = transcript.get("segments")
    if isinstance(transcript, list):
        note["transcript"] = normalise_segments(transcript)
        note["transcript_state"] = "read"
    return note


def normalise_segments(raw: list[Any]) -> list[dict[str, Any]]:
    out = []
    for segment in raw:
        if not isinstance(segment, dict) or not isinstance(segment.get("text"), str):
            continue
        kept = {k: segment.get(k) for k in SEGMENT_KEYS if isinstance(segment.get(k), (str, int, float))}
        kept["text"] = clip(segment["text"], MAX_SEGMENT_CHARS)
        out.append(kept)
    return out


def in_window(note: dict[str, Any], begin: dt.datetime, finish: dt.datetime) -> bool:
    return begin <= utc(note["created_at"]) < finish


def write_private(path: Path, text: str, force: bool) -> None:
    """Write mode 0600 atomically; refuse to replace an existing file without force."""
    if path.exists() and not force:
        raise fail("output_exists", "refusing to overwrite; choose a new path or pass --force")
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


def probe_summary(probe: dict[str, Any]) -> dict[str, Any]:
    notes = (probe.get("scopes") or {}).get("notes") or {}
    out = {
        "status": "probe-ok" if "notes" in (probe.get("answered") or []) else "probe-failed",
        "offline": probe.get("offline"),
        "key_present": probe.get("key_present"),
        "key_type": probe.get("key_type"),
        "answered": probe.get("answered"),
        "notes_state": notes.get("state"),
        "missing": probe.get("missing"),
    }
    if notes.get("http_status") is not None:
        out["http_status"] = notes["http_status"]
    return out


def plan_from_probe(summary: dict[str, Any]) -> str:
    if summary["status"] == "probe-ok":
        return "Business or Enterprise (the REST API answered; the API does not name the plan)"
    if summary.get("notes_state") == "plan-required":
        return "Basic (REST API not included): use the MCP path"
    return "unknown (notes did not answer)"


def search(client: api.Client, kind: str, query: str) -> tuple[list[dict[str, Any]], str]:
    """Run one search; return (hits as {note_id, title, date}, state). Failures are recorded, never fatal."""
    try:
        data = client.search_notes({"query": query}) if kind == "notes" else client.search_transcripts({"query": query})
    except api.GranolaApiError as exc:
        return [], exc.code
    hits = []
    for row in api.list_items(data):
        if not isinstance(row, dict) or not isinstance(row.get("note_id") or row.get("id"), str):
            continue
        segment = row.get("segment") if isinstance(row.get("segment"), dict) else {}
        when = row.get("created_at") or segment.get("start_time")
        hits.append(
            {
                "note_id": row.get("note_id") or row.get("id"),
                "title": row.get("title") if isinstance(row.get("title"), str) else None,
                "date": str(when)[:10] if isinstance(when, str) else None,
                "segment": segment.get("id") if isinstance(segment.get("id"), str) else None,
            }
        )
    return hits, "ok"


def read_note(client: api.Client, note_id: str, transcripts: bool) -> tuple[dict[str, Any] | None, str]:
    path = "/notes/" + api.path_segment(note_id)
    if transcripts:
        try:
            raw = client.get(path, {"include": "transcript"})
            note = normalise_note(raw)
            if note and note["transcript_state"] != "read":
                note["transcript_state"] = "absent"
            return note, "ok"
        except api.GranolaApiError as exc:
            if exc.code not in TRANSCRIPT_ERRORS:
                return None, exc.code
            state = exc.code
    else:
        state = "not-requested"
    try:
        note = normalise_note(client.get(path))
    except api.GranolaApiError as exc:
        return None, exc.code
    if note:
        note["transcript_state"] = state
    return note, "ok"


def capture_api(args: argparse.Namespace, client: api.Client, now: dt.datetime) -> dict[str, Any]:
    started = now
    begin, finish = parse_window(args.since, args.until, now)
    out_path = Path(args.out)
    if out_path.exists() and not args.force:
        raise fail("output_exists", "refusing to overwrite; choose a new path or pass --force")
    probe = client.probe(("notes", "folders", "spaces"))
    summary = probe_summary(probe)
    if summary["status"] != "probe-ok":
        missing = next((m["missing"] for m in summary["missing"] or [] if m["scope"] == "notes"), "notes")
        raise api.GranolaApiError("probe_failed", missing)
    params: dict[str, Any] = {"created_after": iso(begin), "created_before": iso(finish)}
    if args.folder_id:
        params["folder_id"] = args.folder_id
    if args.space_id:
        params["space_id"] = args.space_id
    listed, list_complete = client.list_all("/notes", params)
    listed_notes = [n for n in (normalise_note(item) for item in listed) if n]
    malformed = len(listed) - len(listed_notes)
    listed_ids = {n["id"] for n in listed_notes}
    window_notes = sorted((n for n in listed_notes if in_window(n, begin, finish)), key=lambda n: n["created_at"])
    cap_hit = len(window_notes) > args.max_notes
    window_notes = window_notes[: args.max_notes]
    notes, unreadable, filtered_out = [], [], 0
    for listed_note in window_notes:
        note, state = read_note(client, listed_note["id"], not args.no_transcripts)
        if note is None:
            unreadable.append({"note_id": listed_note["id"], "state": state})
            continue
        if args.folder_id and note["folder_ids"] is not None and args.folder_id not in note["folder_ids"]:
            filtered_out += 1
            continue
        notes.append(note)
    searches, hits = [], []
    for kind, query, purpose in [("notes", args.topic, "topic"), ("transcripts", args.topic, "topic")] + [
        ("transcripts", q, "coverage") for q in args.coverage_query or []
    ]:
        if not query:
            continue
        found, state = search(client, kind, query)
        searches.append({"endpoint": kind, "purpose": purpose, "query": query, "state": state, "hits": len(found)})
        hits += [dict(h, found_by=f"{kind}-search", purpose=purpose) for h in found]
    window_ids = {n["id"] for n in notes}
    topic_ids = sorted({h["note_id"] for h in hits if h["purpose"] == "topic" and h["note_id"] in window_ids})
    unlisted: dict[str, dict[str, Any]] = {}
    for hit in hits:
        if hit["note_id"] in listed_ids:
            continue
        if hit["date"] and not (begin.date() <= dt.date.fromisoformat(hit["date"]) < finish.date() + dt.timedelta(1)):
            continue
        unlisted.setdefault(hit["note_id"], {k: hit[k] for k in ("note_id", "title", "date", "found_by")})
    finished = now if client.offline else dt.datetime.now(dt.timezone.utc)
    complete = list_complete and not cap_hit and not unreadable and all(s["state"] == "ok" for s in searches)
    receipt = base_receipt("api", begin, finish, started, finished, client)
    receipt.update(
        {
            "filters": {
                "folder_id": args.folder_id,
                "space_id": args.space_id,
                "topic": args.topic,
                "topic_note_ids": topic_ids if args.topic else None,
                "coverage_queries": args.coverage_query or [],
                "transcripts_requested": not args.no_transcripts,
            },
            "probe": summary,
            "plan": plan_from_probe(summary),
            "completeness": {
                "complete": complete,
                "list_complete": list_complete,
                "notes_listed": len(listed_notes),
                "list_items_malformed": malformed,
                "notes_in_window": len(window_notes),
                "note_cap_hit": cap_hit,
                "notes_read": len(notes),
                "notes_unreadable": unreadable,
                "notes_filtered_out_client_side": filtered_out,
                "transcripts_read": sum(n["transcript_state"] == "read" for n in notes),
                "transcript_states": {n["id"]: n["transcript_state"] for n in notes},
                "searches": searches,
            },
            "notes": notes,
            "unlisted_notes": sorted(unlisted.values(), key=lambda u: u["note_id"]),
            "requests": client.request_log,
            "stats": client.stats(),
        }
    )
    return finish_receipt(receipt, out_path, args.force, client.config.secrets())


def base_receipt(
    source: str,
    begin: dt.datetime,
    finish: dt.datetime,
    started: dt.datetime,
    finished: dt.datetime,
    client: api.Client | None,
) -> dict[str, Any]:
    offline = bool(client and client.offline)
    return {
        "schema_version": SCHEMA_VERSION,
        "receipt_kind": RECEIPT_KIND,
        "source": source,
        "synthetic": offline,
        "capture": {
            "tool": "capture_ledger.py",
            "mode": "offline-fixtures" if offline else ("live" if source == "api" else "import"),
            "started_at": iso(started),
            "finished_at": iso(finished),
            "base_host": api.base_host(client.config) if client else None,
        },
        "window": {"since": iso(begin), "until": iso(finish)},
    }


def finish_receipt(receipt: dict[str, Any], out_path: Path, force: bool, secrets: tuple[str, ...]) -> dict[str, Any]:
    text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    for secret in secrets:  # defence in depth: a key value must never reach the receipt
        if secret and secret in text:
            raise fail("secret_in_receipt", "a key value reached the receipt; nothing was written")
    write_private(out_path, text, force)
    comp = receipt["completeness"]
    return {
        "status": "captured",
        "source": receipt["source"],
        "out": str(out_path),
        "notes_read": comp["notes_read"],
        "transcripts_read": comp["transcripts_read"],
        "unlisted_notes": len(receipt["unlisted_notes"]),
        "complete": comp["complete"],
        "requests": len(receipt.get("requests") or []),
        "attachment_urls_seen": (receipt.get("stats") or {}).get("attachment_urls_seen", 0),
    }


def read_export(path: str) -> str:
    if path == "-":
        data = sys.stdin.read(MAX_EXPORT_BYTES + 1)
    else:
        try:
            with open(path, encoding="utf-8") as handle:
                data = handle.read(MAX_EXPORT_BYTES + 1)
        except (OSError, UnicodeDecodeError):
            raise fail("export_unreadable", "the export cannot be read as UTF-8") from None
    if len(data) > MAX_EXPORT_BYTES:
        raise fail("export_too_large", "the export exceeds 32 MiB; narrow the window")
    return data


def capture_import(args: argparse.Namespace, now: dt.datetime) -> dict[str, Any]:
    """Build the receipt from an MCP session (JSON) or a CSV export. No network."""
    source = "mcp" if args.from_mcp else "csv"
    begin, finish = parse_window(args.since, args.until, now)
    out_path = Path(args.out)
    if out_path.exists() and not args.force:
        raise fail("output_exists", "refusing to overwrite; choose a new path or pass --force")
    text = read_export(args.from_mcp or args.from_csv)
    tools: list[str] = []
    if source == "mcp":
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            raise fail("export_invalid", "the MCP export must be JSON: {tools_listed: [...], notes: [...]}") from None
        if not isinstance(doc, dict) or not isinstance(doc.get("notes"), list):
            raise fail("export_invalid", "the MCP export must be an object with a notes list")
        tools = [t for t in doc.get("tools_listed") or [] if isinstance(t, str)]
        if not tools:
            raise fail("mcp_tools_not_listed", "call tools/list first and record the tool names in tools_listed")
        rows = doc["notes"]
    else:
        reader = csv.DictReader(io.StringIO(text))
        header = set(reader.fieldnames or [])
        if not {"title", "created_at"} <= header or not header & {"id", "note_id"}:
            raise fail("csv_columns_unrecognised", "need id (or note_id), title, created_at and a summary column")
        rows = list(reader)
    notes = []
    malformed = 0
    for row in rows:
        note = normalise_note(row)
        if note is None:
            malformed += 1
            continue
        if in_window(note, begin, finish):
            notes.append(note)
    notes.sort(key=lambda n: n["created_at"])
    receipt = base_receipt(source, begin, finish, now, now, None)
    receipt.update(
        {
            "filters": {
                "folder_id": None,
                "space_id": None,
                "topic": None,
                "topic_note_ids": None,
                "coverage_queries": [],
                "transcripts_requested": source == "mcp",
            },
            "probe": {"status": "not-applicable", "source": source, "tools_listed": tools},
            "plan": "Basic or any plan (MCP)" if source == "mcp" else "any plan (own CSV export)",
            "completeness": {
                "complete": False,
                "list_complete": False,
                "notes_listed": len(rows),
                "list_items_malformed": malformed,
                "notes_in_window": len(notes),
                "note_cap_hit": False,
                "notes_read": len(notes),
                "notes_unreadable": [],
                "notes_filtered_out_client_side": 0,
                "transcripts_read": sum(n["transcript_state"] == "read" for n in notes),
                "transcript_states": {n["id"]: n["transcript_state"] for n in notes},
                "searches": [],
                "mcp_history_days": 30 if source == "mcp" else None,
                "window_older_than_mcp_history": source == "mcp" and begin < now - MCP_HISTORY,
            },
            "notes": notes,
            "unlisted_notes": [],
            "requests": [],
            "stats": {},
        }
    )
    return finish_receipt(receipt, out_path, args.force, ())


def build_client(args: argparse.Namespace) -> api.Client:
    if args.fixtures:
        return api.Client.from_fixtures(args.fixtures, api.Config.from_env())
    return api.Client.from_env()


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--probe-only", action="store_true", help="probe notes, folders and spaces, then stop")
    p.add_argument("--since", help="window start, inclusive (YYYY-MM-DD or ISO-8601 with a timezone)")
    p.add_argument("--until", help="window end, exclusive; not after now")
    p.add_argument("--folder-id", help="only notes in this folder (sent as folder_id; checked when notes say)")
    p.add_argument("--space-id", help="only notes in this space (sent as space_id)")
    p.add_argument("--topic", help="report only notes that notes search or transcript search find for this text")
    p.add_argument(
        "--coverage-query",
        action="append",
        help="transcript search used only to find notes the list cannot see (repeatable)",
    )
    p.add_argument("--no-transcripts", action="store_true", help="read summaries only")
    p.add_argument("--max-notes", type=int, default=DEFAULT_MAX_NOTES, help="read at most this many notes")
    p.add_argument("--out", help="receipt path (mode 0600); keep it outside the repository")
    p.add_argument("--force", action="store_true", help="replace an existing receipt")
    p.add_argument("--fixtures", metavar="DIR", help="answer every read from saved captures in DIR (no network)")
    p.add_argument("--from-mcp", metavar="FILE", help="build the receipt from MCP results saved as JSON ('-' = stdin)")
    p.add_argument("--from-csv", metavar="FILE", help="build the receipt from your own CSV export")
    p.add_argument("--now", help="with --fixtures only: the replay clock (ISO-8601)")
    return p


def main(argv: list[str] | None = None, client: api.Client | None = None, now: dt.datetime | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.now:
            if not args.fixtures:
                raise fail("now_needs_fixtures", "--now only replays fixtures; live captures use the real clock")
            try:
                now = utc(args.now)
            except ValueError:
                raise fail("invalid_now", "use ISO-8601 with a timezone") from None
        now = now or dt.datetime.now(dt.timezone.utc)
        if args.from_mcp or args.from_csv:
            if not args.out:
                raise fail("missing_argument", "capture needs --out")
            print(json.dumps(capture_import(args, now), sort_keys=True))
            return 0
        client = client or build_client(args)
        if args.probe_only:
            result = probe_summary(client.probe(("notes", "folders", "spaces")))
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "probe-ok" else 2
        if not args.out:
            raise fail("missing_argument", "capture needs --out")
        if args.max_notes < 1:
            raise fail("invalid_max_notes", "--max-notes must be at least 1")
        print(json.dumps(capture_api(args, client, now), sort_keys=True))
        return 0
    except api.GranolaApiError as exc:
        return api.emit_error(exc)


if __name__ == "__main__":
    sys.exit(main())
