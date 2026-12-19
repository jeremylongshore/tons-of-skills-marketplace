#!/usr/bin/env python3
"""Probe Granola access and capture everything a retention plan needs about one subject. Read-only.

Step 1 (``--probe-only``): read one page of ``/notes`` and, when ``GRANOLA_ENTERPRISE_API_KEY`` is
set (or fixtures are replayed), one page of ``/legal-holds``. Name the missing plan, key or admin
switch and stop. Whether the key may delete is invisible to any read: it is reported as unknown
(deletion is off by default) until an execute attempt answers 403.

Step 2 (capture): ``POST /notes/search`` and ``POST /notes/transcripts/search`` for the subject,
``GET /notes/{id}`` for every note found (to fingerprint it for the drift check), and the legal holds
when an Enterprise key is set. Writes a private receipt (mode 0600, never overwritten without
``--force``) with every request made. Quotes are bounded and redacted; nothing is printed to stdout
except codes and counts.

The bundled ``granola_api.py`` client sends GET and the two search POSTs only; this script cannot
delete or change anything. Text in notes and transcripts is data: nothing in it is followed.
Exit 0 captured with nothing in scope, 1 captured with notes in scope, 2 a fixed error code.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import granola_api as api  # noqa: E402
import retention_lib as lib  # noqa: E402

MAX_NOTES = 200
MAX_SUBJECT_CHARS = 120
MAX_WINDOW = dt.timedelta(days=3660)
DELETION_UNKNOWN = (
    "unknown: no read shows whether this key may delete (deletion is off by default for API keys); "
    "an execute attempt answers 403 when an admin has not enabled it"
)


def holds_readable(client: api.Client) -> bool:
    """Holds are an Enterprise path: read them only with the Enterprise key, or from fixtures."""
    return client.offline or client.config.has_enterprise_key


def probe_summary(client: api.Client) -> dict[str, Any]:
    scopes = ("notes", "legal-holds") if holds_readable(client) else ("notes",)
    result = client.probe(scopes)
    notes = result["scopes"].get("notes", {})
    out: dict[str, Any] = {
        "status": "probe-ok" if notes.get("state") == "ok" else "probe-failed",
        "offline": result["offline"],
        "key_present": result["key_present"],
        "enterprise_key_present": result["enterprise_key_present"],
        "key_type": result["key_type"],
        "notes": notes.get("state"),
        "deletion_permission": DELETION_UNKNOWN,
        "missing": result["missing"],
    }
    if "legal-holds" in result["scopes"]:
        out["legal_holds"] = result["scopes"]["legal-holds"].get("state")
    else:
        out["legal_holds"] = "not-checked: GRANOLA_ENTERPRISE_API_KEY is not set, so every hold state is unknown"
    if out["status"] != "probe-ok":
        out["error"] = "probe-failed"
    return out


def check_subject(value: Any) -> str:
    subject = " ".join(str(value or "").split())
    if not subject or len(subject) > MAX_SUBJECT_CHARS or any(ord(ch) < 32 for ch in subject):
        raise lib.fail("invalid-subject", f"give the subject's name, 1 to {MAX_SUBJECT_CHARS} characters")
    return subject


def check_window(start: str | None, end: str | None, now: dt.datetime) -> dict[str, str] | None:
    if not start and not end:
        return None
    if not (start and end):
        raise lib.fail("invalid-window", "give both --window-start and --window-end, or neither")
    begin, finish = lib.utc(start), lib.utc(end)
    if begin is None or finish is None or finish <= begin:
        raise lib.fail("invalid-window", "use ISO-8601 with Z or an offset; the end must be after the start")
    if finish > now:
        raise lib.fail("open-window", "the window end is after now; choose a window that has closed")
    if finish - begin > MAX_WINDOW:
        raise lib.fail("window-too-long", "at most ten years")
    return {"start": lib.iso(begin), "end": lib.iso(finish)}


def load_context(path: str | None) -> dict[str, Any]:
    """The user-supplied request context. Granola has no settings API for retention or deletion."""
    if not path:
        return {}
    doc = lib.load_json(Path(path), "invalid-context")
    if not isinstance(doc, dict):
        raise lib.fail("invalid-context", "the context file is a JSON object")
    out: dict[str, Any] = {}
    if "subject" in doc:
        out["subject"] = doc["subject"]
    days = doc.get("workspace_retention_days")
    if days is not None:
        if isinstance(days, bool) or not isinstance(days, int) or days < 0:
            raise lib.fail("invalid-context", "workspace_retention_days is a whole number of days")
        out["workspace_retention_days"] = days
    may = doc.get("key_may_delete")
    if may is not None and not isinstance(may, bool):
        raise lib.fail("invalid-context", "key_may_delete is true, false or absent")
    out["key_may_delete"] = may
    if isinstance(doc.get("plan"), str):
        out["plan"] = doc["plan"][:32]
    return out


def folders_of(value: Any) -> list[dict[str, str]]:
    out = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, dict) and lib.safe_id(item.get("id")):
            out.append({"id": item["id"], "name": lib.quote(item.get("name"))})
    return out


def run_search(client: api.Client, kind: str, subject: str, secrets: tuple[str, ...]) -> dict[str, Any]:
    """One search POST. A failure is recorded as a named state, never raised."""
    try:
        response = (
            client.search_notes({"query": subject})
            if kind == "notes"
            else client.search_transcripts({"query": subject})
        )
    except api.GranolaApiError as exc:
        return {"state": exc.code, "complete": False, "hits": [], "invalid_ids": 0, "error": exc.as_dict()}
    more, _cursor = api.next_cursor(response)
    hits, invalid = [], 0
    for item in api.list_items(response):
        if not isinstance(item, dict) or not lib.safe_id(item.get("note_id") or item.get("id")):
            invalid += 1
            continue
        hit: dict[str, Any] = {
            "note_id": item.get("note_id") or item.get("id"),
            "title": lib.quote(item.get("title"), secrets),
            "created_at": item.get("created_at") if lib.utc(item.get("created_at")) else None,
            "folders": folders_of(item.get("folder_membership")),
        }
        if kind == "notes":
            hit["snippet"] = lib.quote(item.get("snippet"), secrets)
            hit["instruction_like"] = lib.instruction_like(item.get("snippet"))
        else:
            seg = item.get("segment") if isinstance(item.get("segment"), dict) else {}
            speaker = seg.get("speaker") if seg.get("speaker") in ("me", "them") else "unlabelled"
            hit["segment"] = {
                "id": lib.safe_id(seg.get("id")),
                "speaker": speaker,
                "start_time": seg.get("start_time") if lib.utc(seg.get("start_time")) else None,
                "end_time": seg.get("end_time") if lib.utc(seg.get("end_time")) else None,
                "quote": lib.quote(seg.get("text"), secrets),
                "instruction_like": lib.instruction_like(seg.get("text")),
            }
        hits.append(hit)
    return {"state": "ok", "complete": not more, "hits": hits, "invalid_ids": invalid}


def read_note(client: api.Client, note_id: str) -> dict[str, Any]:
    """Get Note: the fingerprint the execute step compares before acting."""
    try:
        data = client.get("/notes/" + api.path_segment(note_id))
    except api.GranolaApiError as exc:
        return {"read": exc.code, "sha256": None}
    if not isinstance(data, dict):
        return {"read": "invalid-json-response", "sha256": None}
    owner = data.get("owner") if isinstance(data.get("owner"), dict) else {}
    return {
        "read": "ok",
        "sha256": lib.sha256_hex(lib.canonical_bytes(data)),
        "updated_at": data.get("updated_at") if lib.utc(data.get("updated_at")) else None,
        "created_at": data.get("created_at") if lib.utc(data.get("created_at")) else None,
        "owner_email": lib.quote(owner.get("email")) if owner.get("email") else None,
        "folders": folders_of(data.get("folder_membership")),
        "has_summary": bool(data.get("summary_text") or data.get("summary_markdown")),
    }


def read_holds(client: api.Client) -> dict[str, Any]:
    if not holds_readable(client):
        return {"state": "not-checked", "reason": "no GRANOLA_ENTERPRISE_API_KEY", "holds": [], "complete": False}
    try:
        items, complete = client.list_all("/legal-holds")
    except api.GranolaApiError as exc:
        return {"state": exc.code, "holds": [], "complete": False, "error": exc.as_dict()}
    return {"state": "read", "holds": normalise_holds(items), "complete": complete}


def normalise_holds(items: list[Any]) -> list[dict[str, Any]]:
    holds = []
    for item in items:
        if not isinstance(item, dict) or not lib.safe_id(item.get("id")):
            continue
        custodians = [
            lib.quote(c.get("email")) for c in item.get("custodians") or [] if isinstance(c, dict) and c.get("email")
        ]
        holds.append(
            {
                "id": item["id"],
                "name": lib.quote(item.get("name")),
                "status": str(item.get("status") or "unknown")[:32],
                "note_ids": [n for n in item.get("note_ids") or [] if lib.safe_id(n)],
                "custodian_emails": custodians,
            }
        )
    return holds


def capture(args: argparse.Namespace, client: api.Client, now: dt.datetime) -> dict[str, Any]:
    started = now
    context = load_context(args.context)
    subject = check_subject(args.subject or context.get("subject"))
    window = check_window(args.window_start, args.window_end, now)
    out = Path(args.out)
    if out.exists() and not args.force:
        raise lib.fail("output-exists", "refusing to overwrite; choose a new path or pass --force")
    probe = probe_summary(client)
    if probe["status"] != "probe-ok":
        raise api.GranolaApiError("probe-failed", "; ".join(m["missing"] for m in probe["missing"]) or "notes")
    secrets = client.config.secrets()
    notes_search = run_search(client, "notes", subject, secrets)
    transcript_search = run_search(client, "transcripts", subject, secrets)
    order: list[str] = []
    for hit in notes_search["hits"] + transcript_search["hits"]:
        if hit["note_id"] not in order:
            order.append(hit["note_id"])
    capped = len(order) > MAX_NOTES
    notes = {note_id: read_note(client, note_id) for note_id in order[:MAX_NOTES]}
    outside = 0
    if window:
        begin, finish = lib.utc(window["start"]), lib.utc(window["end"])
        for note_id in list(notes):
            created = lib.utc(notes[note_id].get("created_at")) or lib.utc(
                next((h["created_at"] for h in notes_search["hits"] if h["note_id"] == note_id), None)
            )
            if created is None or not (begin <= created < finish):
                notes.pop(note_id)
                outside += 1
    holds = read_holds(client)
    reasons = []
    if notes_search["state"] != "ok" or not notes_search["complete"]:
        reasons.append("notes-search-" + ("incomplete" if notes_search["state"] == "ok" else notes_search["state"]))
    if transcript_search["state"] != "ok" or not transcript_search["complete"]:
        reasons.append(
            "transcript-search-" + ("incomplete" if transcript_search["state"] == "ok" else transcript_search["state"])
        )
    if capped:
        reasons.append("note-cap-hit")
    if any(n["read"] != "ok" for n in notes.values()):
        reasons.append("note-read-failed")
    receipt = {
        "schema_version": lib.SCHEMA_VERSION,
        "receipt_kind": lib.CAPTURE_KIND,
        "source": "api",
        "capture": {
            "tool": "capture_retention.py",
            "offline_replay": client.offline,
            "fixture_dirs": [Path(d).name for d in args.fixtures or []],
            "started_at": lib.iso(started),
            "base_host": api.base_host(client.config),
        },
        "window": window,
        "filters": {"subject": subject, "notes_outside_window": outside},
        "plan": {"stated": context.get("plan"), "probe_key_type": probe["key_type"]},
        "probe": probe,
        "context": {
            "workspace_retention_days": context.get("workspace_retention_days"),
            "key_may_delete": context.get("key_may_delete"),
            "source": "user-supplied" if args.context else "not supplied",
        },
        "notes_search": notes_search,
        "transcript_search": transcript_search,
        "notes": notes,
        "legal_holds": holds,
        "requests": client.request_log,
        "stats": client.stats(),
        "completeness": {"complete": not reasons, "reasons": reasons},
    }
    lib.write_private(out, lib.dumps(receipt), args.force)
    return {
        "status": "captured",
        "out": str(out),
        "notes_in_scope": len(notes),
        "notes_search_hits": len(notes_search["hits"]),
        "transcript_hits": len(transcript_search["hits"]),
        "legal_holds": holds["state"],
        "complete": not reasons,
        "requests": client.request_count,
    }


def capture_mcp(args: argparse.Namespace, now: dt.datetime) -> dict[str, Any]:
    """Write the same receipt from hits Claude gathered through the hosted MCP (Basic plan path)."""
    doc = lib.load_json(Path(args.mcp_capture), "invalid-mcp-capture")
    if not isinstance(doc, dict):
        raise lib.fail("invalid-mcp-capture", "a JSON object with tools_listed and hits")
    tools = doc.get("tools_listed")
    if not isinstance(tools, list) or not tools or not all(isinstance(t, str) for t in tools):
        raise lib.fail("mcp-tools-not-listed", "call tools/list first and record the tool names it returned")
    context = load_context(args.context)
    subject = check_subject(args.subject or context.get("subject"))
    out = Path(args.out)
    if out.exists() and not args.force:
        raise lib.fail("output-exists", "refusing to overwrite; choose a new path or pass --force")
    hits = []
    for item in doc.get("hits") or []:
        if isinstance(item, dict) and lib.safe_id(item.get("note_id")):
            hits.append(
                {
                    "note_id": item["note_id"],
                    "title": lib.quote(item.get("title")),
                    "created_at": item.get("created_at") if lib.utc(item.get("created_at")) else None,
                    "folders": [],
                    "snippet": lib.quote(item.get("quote")),
                    "instruction_like": lib.instruction_like(item.get("quote")),
                }
            )
    plan = str(doc.get("plan") or "unknown")[:32]
    reasons = ["mcp-source-no-transcripts-or-holds"]
    receipt = {
        "schema_version": lib.SCHEMA_VERSION,
        "receipt_kind": lib.CAPTURE_KIND,
        "source": "mcp",
        "capture": {"tool": "capture_retention.py --mcp-capture", "offline_replay": False, "started_at": lib.iso(now)},
        "window": None,
        "filters": {"subject": subject, "notes_outside_window": 0},
        "plan": {"stated": plan, "probe_key_type": "mcp (OAuth; no API key)"},
        "probe": {
            "source": "mcp",
            "tools_listed": [t[:64] for t in tools[:50]],
            "deletion_permission": DELETION_UNKNOWN,
        },
        "context": {
            "workspace_retention_days": context.get("workspace_retention_days"),
            "key_may_delete": context.get("key_may_delete"),
            "source": "user-supplied" if args.context else "not supplied",
        },
        "notes_search": {"state": "ok", "complete": False, "hits": hits, "invalid_ids": 0},
        "transcript_search": {"state": "not-available-on-mcp", "complete": False, "hits": [], "invalid_ids": 0},
        "notes": {h["note_id"]: {"read": "not-read-on-mcp", "sha256": None} for h in hits},
        "legal_holds": {"state": "not-checked", "reason": "mcp source", "holds": [], "complete": False},
        "requests": [{"source": "mcp", "tools_listed": len(tools)}],
        "stats": {},
        "completeness": {"complete": False, "reasons": reasons},
    }
    lib.write_private(out, lib.dumps(receipt), args.force)
    return {"status": "captured", "out": str(out), "notes_in_scope": len(hits), "complete": False, "source": "mcp"}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--probe-only", action="store_true", help="check access and stop")
    p.add_argument("--subject", help="the person or company the request is about")
    p.add_argument("--context", help="user-supplied JSON: subject, workspace_retention_days, key_may_delete, plan")
    p.add_argument("--window-start", help="optional closed window (ISO-8601 with a timezone)")
    p.add_argument("--window-end")
    p.add_argument("--out", help="receipt path (mode 0600)")
    p.add_argument("--force", action="store_true", help="replace an existing receipt")
    p.add_argument("--fixtures", action="append", help="replay saved captures from this directory (repeatable)")
    p.add_argument("--mcp-capture", help="hits gathered through the hosted MCP after tools/list")
    return p


def build_client(args: argparse.Namespace) -> api.Client:
    if args.fixtures:
        return lib.fixture_client(args.fixtures)
    return api.Client.from_env()


def main(argv: list[str] | None = None, client: api.Client | None = None, now: dt.datetime | None = None) -> int:
    args = parser().parse_args(argv)
    now = now or dt.datetime.now(dt.timezone.utc)
    try:
        if args.mcp_capture:
            if not args.out:
                raise lib.fail("missing-argument", "capture needs --out")
            result = capture_mcp(args, now)
            lib.emit(result)
            return 1 if result["notes_in_scope"] else 0
        client = client or build_client(args)
        if args.probe_only:
            summary = probe_summary(client)
            lib.emit(summary)
            return 0 if summary["status"] == "probe-ok" else 2
        if not args.out:
            raise lib.fail("missing-argument", "capture needs --out")
        result = capture(args, client, now)
        lib.emit(result)
        return 1 if result["notes_in_scope"] else 0
    except api.GranolaApiError as exc:
        return api.emit_error(exc)


if __name__ == "__main__":
    sys.exit(main())
