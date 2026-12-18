#!/usr/bin/env python3
"""Probe Granola, then capture the notes of the CRM-synced folder(s) over a closed window.

Step 1 (``--probe-only``): one small read of ``/notes`` and ``/folders`` through the bundled read-only
client. Exit 0 when notes answered; otherwise exit 2 naming the missing plan, key or admin switch.

Step 2 (capture): ``GET /notes?folder_id=`` for each synced folder (all pages), ``GET /notes/{id}`` for
each note created inside the window (summary present? folder membership?), and, because the list
endpoint never returns a note without a summary, optional transcript searches (``--transcript-query``)
and explicit note IDs (``--note-id``) to reach unsummarised notes by another path. Keeps IDs, titles,
dates, summary presence and folder IDs only: no summary, transcript or attendee text is stored.

``--mcp-notes FILE`` (Basic plan, no REST API) builds the same receipt from notes Claude read through
the hosted MCP after calling ``tools/list``; it records ``source: "mcp"`` and the coverage gaps.

The receipt is written with mode 0600 and never overwritten without ``--force``. GET and the
transcript-search POST only; nothing is written to Granola or to any CRM. Keys come from the
environment and are never printed. Exit 0 ok, 2 on any error (a fixed code on stdout).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import granola_api as api  # noqa: E402
from sync_common import (  # noqa: E402
    RECEIPT_KIND,
    SCHEMA_VERSION,
    InputError,
    emit_input_error,
    parse_day,
    safe_id,
    safe_title,
    write_private,
)

PROBE_SCOPES = ("notes", "folders")
MAX_WINDOW_DAYS = 366
BASIC_HISTORY_DAYS = 30
MAX_QUERY_CHARS = 80
MCP_PLANS = ("basic", "business", "enterprise", "unknown")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--probe-only", action="store_true", help="probe access and stop")
    parser.add_argument("--fixtures", help="replay saved API captures from this directory (offline)")
    parser.add_argument("--profile", help="JSON with synced_folders, folder_automation_enabled_on, window")
    parser.add_argument("--folder", action="append", default=[], help="CRM-synced folder ID (repeatable)")
    parser.add_argument("--from", dest="start", help="first day of the window, YYYY-MM-DD")
    parser.add_argument("--to", dest="end", help="last day of the window, YYYY-MM-DD; must be before today")
    parser.add_argument("--automation-enabled-on", help="day folder auto-share to the CRM was switched on")
    parser.add_argument("--transcript-query", action="append", default=[], help="transcript search term")
    parser.add_argument("--note-id", action="append", default=[], help="a note ID to read directly")
    parser.add_argument("--mcp-notes", help="JSON of notes read through the hosted MCP ('-' for stdin)")
    parser.add_argument("--out", help="receipt path (written mode 0600)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing receipt")
    parser.add_argument("--as-of", help="today's date for the closed-window check (default: today, UTC)")
    parser.add_argument("--max-pages", type=int, default=50, help="page limit per folder listing")
    return parser.parse_args(argv)


def day_or_fail(value: Any, code: str, label: str) -> dt.date:
    try:
        return parse_day(value)
    except (ValueError, TypeError):
        raise InputError(code, f"{label} must be YYYY-MM-DD") from None


def load_profile(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise InputError("profile-invalid", "the profile is not readable JSON") from None
    if not isinstance(data, dict):
        raise InputError("profile-invalid", "the profile must be a JSON object")
    return data


def resolve_settings(args: argparse.Namespace, today: dt.date) -> dict[str, Any]:
    """Merge flags over the profile and validate the window, folders and automation date."""
    profile = load_profile(args.profile)
    window = profile.get("window") if isinstance(profile.get("window"), dict) else {}
    start = args.start or window.get("from")
    end = args.end or window.get("to")
    if not start or not end:
        raise InputError("window-required", "give --from and --to (a closed window); open-ended reads are refused")
    begin = day_or_fail(start, "invalid-window", "--from")
    finish = day_or_fail(end, "invalid-window", "--to")
    if finish < begin:
        raise InputError("invalid-window", "--to is before --from")
    if finish >= today:
        raise InputError("window-not-closed", "the window must end before today; notes for today are still arriving")
    if (finish - begin).days + 1 > MAX_WINDOW_DAYS:
        raise InputError("window-too-long", f"at most {MAX_WINDOW_DAYS} days per receipt")
    folders = list(args.folder)
    if not folders:
        for entry in profile.get("synced_folders") or []:
            if isinstance(entry, dict):
                folders.append(entry.get("id"))
    clean = [safe_id(f) for f in folders]
    if not clean or any(f is None for f in clean):
        raise InputError("folder-required", "give each CRM-synced folder ID with --folder (or in the profile)")
    automation = args.automation_enabled_on or profile.get("folder_automation_enabled_on")
    automation_day = day_or_fail(automation, "invalid-automation-date", "the automation date") if automation else None
    tolerance = None
    match = profile.get("title_date_match")
    if isinstance(match, dict) and isinstance(match.get("date_tolerance_days"), int):
        tolerance = match["date_tolerance_days"]
    queries = []
    for query in args.transcript_query:
        text = str(query).strip()
        if not text or len(text) > MAX_QUERY_CHARS:
            raise InputError("invalid-query", f"a transcript query is 1 to {MAX_QUERY_CHARS} characters")
        queries.append(text)
    note_ids = [safe_id(n) for n in args.note_id]
    if any(n is None for n in note_ids):
        raise InputError("invalid-note-id", "a note ID is a short token such as not_abc123")
    return {
        "from": begin,
        "to": finish,
        "folders": list(dict.fromkeys(clean)),
        "automation": automation_day,
        "tolerance": tolerance,
        "queries": list(dict.fromkeys(queries)),
        "note_ids": list(dict.fromkeys(note_ids)),
    }


def flatten_folders(response: Any) -> dict[str, str]:
    """Folder ID -> name, walking nested ``children``."""
    out: dict[str, str] = {}
    stack = list(api.list_items(response))
    while stack:
        item = stack.pop()
        if not isinstance(item, dict):
            continue
        fid = safe_id(item.get("id"))
        if fid:
            out[fid] = safe_title(item.get("name"))
        stack.extend(child for child in item.get("children") or [] if isinstance(child, dict))
    return out


def summary_state(note: dict[str, Any]) -> bool | None:
    """True/False when a summary field is present; None when no known summary field exists (unconfirmed names)."""
    keys = [k for k in ("summary_text", "summary_markdown", "summary") if k in note]
    if not keys:
        return None
    return any(isinstance(note[k], str) and note[k].strip() for k in keys)


def membership(note: dict[str, Any]) -> list[str] | None:
    """Folder IDs from ``folder_membership`` (unconfirmed live); None when the field is absent."""
    if "folder_membership" not in note or not isinstance(note["folder_membership"], list):
        return None
    return [fid for fid in (safe_id(f.get("id")) for f in note["folder_membership"] if isinstance(f, dict)) if fid]


def note_record(item: dict[str, Any], detail: dict[str, Any] | None, found_by: str, listed: bool) -> dict[str, Any]:
    source = detail if isinstance(detail, dict) else item
    return {
        "id": safe_id(item.get("id") or source.get("id")),
        "title": safe_title(source.get("title") or item.get("title")),
        "created_at": str(source.get("created_at") or item.get("created_at") or ""),
        "updated_at": str(source.get("updated_at") or item.get("updated_at") or ""),
        "summary_present": summary_state(detail) if isinstance(detail, dict) else None,
        "folder_ids": membership(detail) if isinstance(detail, dict) else None,
        "listed": listed,
        "found_by": [found_by],
    }


def in_window(created: Any, settings: dict[str, Any]) -> bool | None:
    try:
        day = parse_day(created)
    except (ValueError, TypeError):
        return None
    return settings["from"] <= day <= settings["to"]


def probe_summary(probe: dict[str, Any]) -> dict[str, Any]:
    answered = probe.get("answered", [])
    if "notes" in answered:
        plan = "business-or-enterprise (the REST API answered)"
    elif any(m.get("state") == "plan-required" for m in probe.get("missing", [])):
        plan = "basic (no REST API): use the MCP path"
    else:
        plan = "unknown"
    return {
        "ok": "notes" in answered,
        "key_present": probe.get("key_present"),
        "key_type": probe.get("key_type"),
        "plan": plan,
        "answered": answered,
        "missing": probe.get("missing", []),
    }


def capture_api(client: api.Client, settings: dict[str, Any], probe: dict[str, Any]) -> dict[str, Any]:
    gaps: list[dict[str, str]] = []
    excluded = {"outside_window": 0, "not_in_synced_folder": 0, "folder_unconfirmed": 0, "undated": 0}
    folder_names: dict[str, str] = {}
    if "folders" in probe["answered"]:
        folder_names = flatten_folders(client.get("/folders"))
        missing = [f for f in settings["folders"] if f not in folder_names]
        if missing:
            raise InputError("folder-not-found", "a --folder ID is not in GET /folders; check the ID")
    else:
        gaps.append({"code": "folders-not-listed", "detail": "GET /folders did not answer; folder IDs not verified"})
    synced = set(settings["folders"])
    notes: dict[str, dict[str, Any]] = {}
    list_complete = True
    get_errors: list[dict[str, Any]] = []
    for folder in settings["folders"]:
        items, complete = client.list_all("/notes", {"folder_id": folder})
        list_complete = list_complete and complete
        for item in items:
            nid = safe_id(item.get("id")) if isinstance(item, dict) else None
            if not nid or nid in notes:
                continue
            inside = in_window(item.get("created_at"), settings)
            if inside is None:
                excluded["undated"] += 1
                continue
            if not inside:
                excluded["outside_window"] += 1
                continue
            try:
                detail = client.get(f"/notes/{api.path_segment(nid)}")
            except api.GranolaApiError as exc:
                detail = None
                get_errors.append({"note_id": nid, "error": exc.code})
            record = note_record(item, detail, "list", listed=True)
            if record["folder_ids"] is not None and not synced.intersection(record["folder_ids"]):
                excluded["not_in_synced_folder"] += 1
                continue
            notes[nid] = record
    if not list_complete:
        gaps.append({"code": "list-incomplete", "detail": "the folder listing stopped before its last page"})
    if excluded["not_in_synced_folder"]:
        gaps.append(
            {
                "code": "folder-filter-not-applied",
                "detail": "the folder listing returned notes from other folders; they were dropped by folder_membership",
            }
        )
    candidates: dict[str, list[str]] = {}
    search_errors: list[dict[str, str]] = []
    for query in settings["queries"]:
        try:
            response = client.search_transcripts({"query": query})
        except api.GranolaApiError as exc:
            search_errors.append({"query": query, "error": exc.code})
            continue
        for hit in api.list_items(response):
            nid = safe_id(hit.get("note_id") or hit.get("id")) if isinstance(hit, dict) else None
            if nid:
                candidates.setdefault(nid, []).append(f"transcript-search:{query}")
    for nid in settings["note_ids"]:
        candidates.setdefault(nid, []).append("note-id")
    unresolved: list[dict[str, Any]] = []
    for nid, ways in candidates.items():
        if nid in notes:
            notes[nid]["found_by"].extend(w for w in ways if w not in notes[nid]["found_by"])
            continue
        try:
            detail = client.get(f"/notes/{api.path_segment(nid)}")
        except api.GranolaApiError as exc:
            unresolved.append({"note_id": nid, "found_by": ways, "error": exc.code})
            continue
        record = note_record({"id": nid}, detail, ways[0], listed=False)
        record["found_by"] = ways
        inside = in_window(record["created_at"], settings)
        if inside is None:
            excluded["undated"] += 1
            continue
        if not inside:
            excluded["outside_window"] += 1
            continue
        if record["folder_ids"] is None:
            excluded["folder_unconfirmed"] += 1
            unresolved.append({"note_id": nid, "found_by": ways, "error": "folder-membership-not-returned"})
            continue
        if not synced.intersection(record["folder_ids"]):
            excluded["not_in_synced_folder"] += 1
            continue
        notes[nid] = record
    for error in search_errors:
        gaps.append({"code": "transcript-search-failed", "detail": f"{error['error']} for one query"})
    if not settings["queries"] and not settings["note_ids"]:
        gaps.append(
            {
                "code": "unsummarised-notes-not-searched",
                "detail": "no --transcript-query or --note-id: notes without a summary were not looked for",
            }
        )
    if any(n["folder_ids"] is None for n in notes.values()):
        gaps.append(
            {"code": "folder-membership-unconfirmed", "detail": "Get Note returned no folder_membership for some notes"}
        )
    if any(n["summary_present"] is None for n in notes.values()):
        gaps.append({"code": "summary-field-unconfirmed", "detail": "no known summary field on some notes"})
    return {
        "folders": [{"id": f, "name": folder_names.get(f, "")} for f in settings["folders"]],
        "notes": sorted(notes.values(), key=lambda n: (n["created_at"], n["id"])),
        "excluded": excluded,
        "completeness": {
            "list_complete": list_complete,
            "get_errors": get_errors,
            "search_errors": search_errors,
            "unresolved": unresolved,
        },
        "gaps": gaps,
    }


def read_mcp(path: str) -> dict[str, Any]:
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
        data = json.loads(text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise InputError("mcp-input-invalid", "the MCP notes file is not readable JSON") from None
    if not isinstance(data, dict) or not isinstance(data.get("notes"), list):
        raise InputError("mcp-input-invalid", 'expected {"tools_list": [...], "plan": ..., "notes": [...]}')
    tools = data.get("tools_list")
    if not isinstance(tools, list) or not tools or not all(isinstance(t, str) for t in tools):
        raise InputError("mcp-tools-list-missing", "call tools/list first and record the tool names it returned")
    return data


def capture_mcp(data: dict[str, Any], settings: dict[str, Any], today: dt.date) -> dict[str, Any]:
    plan = str(data.get("plan") or "unknown").lower()
    if plan not in MCP_PLANS:
        raise InputError("mcp-input-invalid", "plan is basic, business, enterprise or unknown")
    synced = set(settings["folders"])
    excluded = {"outside_window": 0, "not_in_synced_folder": 0, "folder_unconfirmed": 0, "undated": 0}
    notes: dict[str, dict[str, Any]] = {}
    for item in data["notes"]:
        if not isinstance(item, dict) or not safe_id(item.get("id")):
            raise InputError("mcp-input-invalid", "every MCP note needs an id")
        nid = safe_id(item.get("id"))
        inside = in_window(item.get("created_at"), settings)
        if inside is None:
            excluded["undated"] += 1
            continue
        if not inside:
            excluded["outside_window"] += 1
            continue
        folder_ids = item.get("folder_ids")
        folder_ids = [f for f in (safe_id(x) for x in folder_ids) if f] if isinstance(folder_ids, list) else None
        if folder_ids is not None and not synced.intersection(folder_ids):
            excluded["not_in_synced_folder"] += 1
            continue
        summary = item.get("summary_present")
        notes[nid] = {
            "id": nid,
            "title": safe_title(item.get("title")),
            "created_at": str(item.get("created_at") or ""),
            "updated_at": str(item.get("updated_at") or ""),
            "summary_present": summary if isinstance(summary, bool) else None,
            "folder_ids": folder_ids,
            "listed": True,
            "found_by": ["mcp"],
        }
    gaps = [
        {
            "code": "mcp-no-transcripts",
            "detail": "the MCP path reads no transcripts on Basic; unsummarised notes unreachable",
        },
        {"code": "mcp-tool-names-from-tools-list", "detail": "tool names were read from tools/list, not hardcoded"},
        {
            "code": "mcp-note-ids-unconfirmed",
            "detail": "whether MCP note IDs equal the IDs a CRM stores is unconfirmed",
        },
    ]
    if plan == "basic" and settings["from"] < today - dt.timedelta(days=BASIC_HISTORY_DAYS):
        gaps.append(
            {
                "code": "basic-30-day-cap",
                "detail": "Basic shows only the last 30 days; notes before that are missing, not absent",
            }
        )
    if any(n["folder_ids"] is None for n in notes.values()):
        gaps.append({"code": "folder-membership-unconfirmed", "detail": "the MCP gave no folder for some notes"})
    return {
        "folders": [{"id": f, "name": ""} for f in settings["folders"]],
        "notes": sorted(notes.values(), key=lambda n: (n["created_at"], n["id"])),
        "excluded": excluded,
        "completeness": {"list_complete": None, "get_errors": [], "search_errors": [], "unresolved": []},
        "gaps": gaps,
        "mcp": {"plan": plan, "tools_list": [safe_title(t)[:80] for t in data["tools_list"]][:50]},
    }


def build_receipt(
    source: str, settings: dict[str, Any], body: dict[str, Any], probe: dict[str, Any], client: api.Client | None
) -> dict[str, Any]:
    gaps = list(body["gaps"])
    if source == "api":
        gaps.insert(
            0,
            {
                "code": "unsummarised-notes-not-listed",
                "detail": "GET /notes returns only notes with a summary; others need search or an ID (research question 3)",
            },
        )
        gaps.append(
            {"code": "private-notes", "detail": "private notes are returned only to their owner's personal key"}
        )
    if settings["automation"] is None:
        gaps.append({"code": "automation-date-not-supplied", "detail": "Granola-only reasons cannot cite automation"})
    receipt: dict[str, Any] = {
        "kind": RECEIPT_KIND,
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "captured_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window": {
            "from": settings["from"].isoformat(),
            "to": settings["to"].isoformat(),
            "closed": True,
            "applied_to": "note created_at (UTC day), client-side",
        },
        "filters": {
            "folders": body["folders"],
            "transcript_queries": settings["queries"],
            "note_ids": settings["note_ids"],
        },
        "folder_automation_enabled_on": settings["automation"].isoformat() if settings["automation"] else None,
        "match_tolerance_days": settings["tolerance"],
        "probe": probe,
        "plan": probe.get("plan"),
        "key_type": probe.get("key_type"),
        "notes": body["notes"],
        "excluded": body["excluded"],
        "completeness": body["completeness"],
        "gaps": gaps,
    }
    if "mcp" in body:
        receipt["mcp"] = body["mcp"]
    if client is not None:
        receipt["offline_replay"] = client.offline
        receipt["requests"] = client.request_log
        receipt["stats"] = client.stats()
    else:
        receipt["requests"] = []
    return receipt


def main(argv: list[str] | None = None, client: api.Client | None = None, today: dt.date | None = None) -> int:
    args = parse_args(argv)
    try:
        today = today or (day_or_fail(args.as_of, "invalid-as-of", "--as-of") if args.as_of else None)
        today = today or dt.datetime.now(dt.timezone.utc).date()
        if args.mcp_notes:
            if args.probe_only:
                raise InputError("probe-not-applicable", "the MCP path probes with tools/list, not this script")
            if not args.out:
                raise InputError("out-required", "give --out for the receipt")
            settings = resolve_settings(args, today)
            data = read_mcp(args.mcp_notes)
            body = capture_mcp(data, settings, today)
            probe = {"ok": True, "source": "mcp", "plan": body["mcp"]["plan"], "key_type": "mcp-oauth"}
            receipt = build_receipt("mcp", settings, body, probe, None)
            return finish(receipt, Path(args.out), args.force)
        if client is None:
            client = api.Client.from_fixtures(args.fixtures) if args.fixtures else api.Client.from_env()
        settings = None
        if not args.probe_only:
            if not args.out:
                raise InputError("out-required", "give --out for the receipt")
            settings = resolve_settings(args, today)
        probe = probe_summary(client.probe(PROBE_SCOPES))
        if args.probe_only:
            print(json.dumps({"status": "probe-ok" if probe["ok"] else "probe-failed", **probe}, sort_keys=True))
            return 0 if probe["ok"] else 2
        if not probe["ok"]:
            print(json.dumps({"error": "probe-failed", **probe}, sort_keys=True))
            return 2
        assert settings is not None
        body = capture_api(client, settings, probe)
        receipt = build_receipt("api", settings, body, probe, client)
        return finish(receipt, Path(args.out), args.force)
    except InputError as exc:
        return emit_input_error(exc)
    except api.GranolaApiError as exc:
        return api.emit_error(exc)


def finish(receipt: dict[str, Any], out: Path, force: bool) -> int:
    write_private(out, json.dumps(receipt, indent=2, sort_keys=True) + "\n", force)
    notes = receipt["notes"]
    print(
        json.dumps(
            {
                "status": "captured",
                "source": receipt["source"],
                "out": str(out),
                "window": [receipt["window"]["from"], receipt["window"]["to"]],
                "notes_in_scope": len(notes),
                "listed": sum(1 for n in notes if n["listed"]),
                "found_outside_list": sum(1 for n in notes if not n["listed"]),
                "excluded": receipt["excluded"],
                "unresolved": len(receipt["completeness"]["unresolved"]),
                "gaps": [g["code"] for g in receipt["gaps"]],
                "requests": len(receipt["requests"]),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
