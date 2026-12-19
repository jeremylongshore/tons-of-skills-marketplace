#!/usr/bin/env python3
"""Capture the evidence for a Granola consent-readiness report into a private receipt.

Step 1 (``--probe-only``) checks the key against the scope the plan needs: the notes list on Basic
API-less runs is skipped, Business reads ``GET /notes``, Enterprise reads ``GET /audit``. Step 2 reads,
for one closed window, the list of captured meetings and adds the user-supplied evidence: the rollout
profile, attendee data, the notice log and the recorded settings. Nothing is written to Granola.

Sources:
  api  Business: ``GET /notes`` lists captured meetings. Enterprise: ``GET /audit`` lists
       ``transcription.started`` events (offline-only until an Enterprise capture exists).
  mcp  Claude read the meetings through the hosted MCP and wrote them in the attendees-file shape.
  csv  The user supplied the meeting list (attendees-file shape) from their own export.

Exit codes: 0 receipt written (or probe ok), 2 invalid input or failed probe, with a fixed error code.
Standard output never carries a key, a transcript, a note title or a notice text.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import granola_api as api  # noqa: E402

RECEIPT_KIND = "granola-consent-readiness"
SCHEMA_VERSION = 1
PLANS = ("basic", "business", "enterprise")
SOURCES = ("api", "mcp", "csv")
MAX_WINDOW_DAYS = 366
MAX_INPUT_BYTES = 8 * 1024 * 1024
MAX_TITLE_CHARS = 160
NOTE_ID = re.compile(r"^[A-Za-z0-9._:\-]{1,128}$")
EMAIL = re.compile(r"^[^@\s]{1,128}@([A-Za-z0-9.\-]{1,253})$")
CONTROL = re.compile("[\\x00-\\x1f\\x7f\\u200b-\\u200f\\u202a-\\u202e\\u2066-\\u2069]")


def fail(code: str, hint: str = "") -> api.GranolaApiError:
    return api.GranolaApiError(code, hint)


# -- inputs ----------------------------------------------------------------------------------------


def parse_instant(text: str, end: bool) -> dt.datetime:
    """A date (whole day; an end date includes that day) or an ISO-8601 time with a timezone."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text or ""):
        day = dt.datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
        return day + dt.timedelta(days=1) if end else day
    try:
        value = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        raise fail("invalid_window", "use YYYY-MM-DD or ISO-8601 with a timezone") from None
    if value.tzinfo is None:
        raise fail("invalid_window", "a time needs a timezone (Z or an offset)")
    return value.astimezone(dt.timezone.utc)


def parse_window(start: str, end: str, now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    begin, finish = parse_instant(start, False), parse_instant(end, True)
    if finish <= begin:
        raise fail("invalid_window", "the end must be after the start")
    if finish > now:
        raise fail("open_window", "the window must have closed: its end may not be after now")
    if finish - begin > dt.timedelta(days=MAX_WINDOW_DAYS):
        raise fail("window_too_long", f"at most {MAX_WINDOW_DAYS} days (the Audit API keeps one year)")
    return begin, finish


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(value: Any) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.astimezone(dt.timezone.utc) if parsed.tzinfo else None


def load_json(path: str | None, code: str) -> Any:
    if not path:
        return None
    file = Path(path)
    try:
        if file.stat().st_size > MAX_INPUT_BYTES:
            raise fail(code, "file over 8 MiB")
        return json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise fail(code, "file not found") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise fail(code, "not readable JSON") from None


def clean_text(value: Any, secrets: tuple[str, ...]) -> str:
    """Untrusted text: control and bidi characters removed, keys redacted, length capped."""
    text = CONTROL.sub(" ", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip()
    text = api.redact(text, secrets)
    return text[:MAX_TITLE_CHARS]


def note_id(value: Any, code: str) -> str:
    if not isinstance(value, str) or not NOTE_ID.match(value):
        raise fail(code, "a note_id is missing or has characters a note ID never has")
    return value


def email_row(value: Any) -> dict[str, str] | None:
    if not isinstance(value, str):
        return None
    match = EMAIL.match(value.strip().lower())
    if not match:
        return None
    return {"email": value.strip().lower(), "domain": match.group(1)}


def read_profile(doc: Any) -> dict[str, Any]:
    if not isinstance(doc, dict):
        raise fail("invalid_profile", "the profile is a JSON object")
    plan = str(doc.get("plan", "")).strip().lower()
    if plan not in PLANS:
        raise fail("invalid_profile", "plan must be basic, business or enterprise")
    domain = str(doc.get("workspace_domain", "")).strip().lower()
    if not re.fullmatch(r"[a-z0-9.\-]{1,253}", domain):
        raise fail("invalid_profile", "workspace_domain is required (the domain of your own people)")
    internal = [domain]
    for extra in doc.get("internal_domains") or []:
        if isinstance(extra, str) and re.fullmatch(r"[a-z0-9.\-]{1,253}", extra.strip().lower()):
            internal.append(extra.strip().lower())
    regions = doc.get("regions") or []
    if not isinstance(regions, list) or not all(isinstance(r, str) for r in regions):
        raise fail("invalid_profile", "regions is a list of names")
    share = doc.get("claimed_external_call_share")
    if share is not None and (isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 <= share <= 1):
        raise fail("invalid_profile", "claimed_external_call_share is a number from 0 to 1")
    users = []
    for row in doc.get("users") or []:
        email = email_row(row.get("email") if isinstance(row, dict) else None)
        if email is None:
            raise fail("invalid_profile", "each user needs an email")
        opt = row.get("training_opt_out")
        users.append({"email": email["email"], "training_opt_out": opt if isinstance(opt, bool) else None})
    phone = doc.get("phone_call_note_ids")
    if phone is not None:
        if not isinstance(phone, list):
            raise fail("invalid_profile", "phone_call_note_ids is a list of note IDs")
        phone = sorted({note_id(item, "invalid_profile") for item in phone})
    return {
        "team": clean_text(doc.get("team"), ()),
        "plan": plan,
        "regions": [clean_text(r, ()) for r in regions],
        "claimed_external_call_share": share,
        "workspace_domain": domain,
        "internal_domains": sorted(set(internal)),
        "users": users,
        "phone_call_note_ids": phone,
    }


def read_attendees(doc: Any, secrets: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    """Attendees file: ``{"meetings": [{"note_id", "title", "started_at", "attendees": [{"email"}]}]}``."""
    if doc is None:
        return {}
    rows = doc.get("meetings") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        raise fail("invalid_attendees", 'expected {"meetings": [...]}')
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise fail("invalid_attendees", "each meeting is an object")
        nid = note_id(row.get("note_id"), "invalid_attendees")
        attendees = row.get("attendees")
        if attendees is not None and not isinstance(attendees, list):
            raise fail("invalid_attendees", "attendees is a list")
        people = []
        for person in attendees or []:
            email = email_row(person.get("email") if isinstance(person, dict) else person)
            if email is not None:
                people.append(email)
        out[nid] = {
            "title": clean_text(row.get("title"), secrets),
            "started_at": iso(parse_time(row.get("started_at"))) if parse_time(row.get("started_at")) else None,
            "attendees": people if attendees is not None else None,
        }
    return out


def read_notice_log(doc: Any) -> dict[str, Any]:
    """Notice log: ``{"entries": [{"note_id", "notice"}]}``. Only the note IDs are kept, never the text."""
    if doc is None:
        return {"supplied": False, "note_ids": []}
    rows = doc.get("entries") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        raise fail("invalid_notice_log", 'expected {"entries": [...]}')
    ids = []
    for row in rows:
        if not isinstance(row, dict):
            raise fail("invalid_notice_log", "each entry is an object")
        nid = note_id(row.get("note_id"), "invalid_notice_log")
        if str(row.get("notice") or "").strip():
            ids.append(nid)
    return {"supplied": True, "note_ids": sorted(set(ids)), "entries_without_text": len(rows) - len(ids)}


def read_settings(doc: Any) -> dict[str, Any]:
    """The user-recorded settings checklist (Granola has no settings API). Values only, no screenshots."""
    if doc is None:
        return {"supplied": False, "rows": []}
    rows = doc.get("settings") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        raise fail("invalid_settings", 'expected {"settings": [...]}')
    out = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("key"), str):
            raise fail("invalid_settings", "each setting needs a key")
        value = row.get("value")
        if not isinstance(value, (str, int, float, bool)) or isinstance(value, float) and math.isnan(value):
            raise fail("invalid_settings", "each setting value is a string, number or true/false")
        out.append(
            {
                "key": clean_text(row["key"], ()),
                "scope": clean_text(row.get("scope") or "workspace", ()),
                "value": value,
            }
        )
    return {"supplied": True, "recorded_on": clean_text(doc.get("recorded_on"), ()), "rows": out}


# -- API reads -------------------------------------------------------------------------------------


def probe_scopes(plan: str | None, read_attendees_api: bool, config: api.Config) -> tuple[str, ...]:
    if plan == "enterprise":
        return ("audit", "notes") if read_attendees_api else ("audit",)
    if plan in ("business", "basic"):
        return ("notes",)
    return ("notes", "audit") if config.has_enterprise_key else ("notes",)


def probe_summary(probe: dict[str, Any]) -> dict[str, Any]:
    scopes = {name: entry.get("state") for name, entry in probe.get("scopes", {}).items()}
    out = {
        "status": "probe-ok" if probe.get("ok") and not probe.get("missing") else "probe-failed",
        "offline": probe.get("offline"),
        "key_present": probe.get("key_present"),
        "enterprise_key_present": probe.get("enterprise_key_present"),
        "key_type": probe.get("key_type"),
        "scopes": scopes,
    }
    if probe.get("missing"):
        out["missing"] = probe["missing"]
    return out


def notes_in_window(client: api.Client, begin: dt.datetime, finish: dt.datetime, secrets: tuple[str, ...]):
    items, complete = client.list_all("/notes")
    meetings = {}
    outside = 0
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not NOTE_ID.match(item["id"]):
            continue
        created = parse_time(item.get("created_at"))
        if created is None or not begin <= created < finish:
            outside += 1
            continue
        meetings[item["id"]] = {"title": clean_text(item.get("title"), secrets), "started_at": iso(created)}
    return meetings, complete, outside


def audit_captures(client: api.Client, begin: dt.datetime, finish: dt.datetime):
    items, complete = client.list_all("/audit")
    meetings: dict[str, dict[str, Any]] = {}
    outside = 0
    for event in items:
        if not isinstance(event, dict) or event.get("type") != "transcription.started":
            continue
        when = parse_time(event.get("collected_at"))
        target = event.get("target") if isinstance(event.get("target"), dict) else {}
        nid = target.get("note_id")
        if not isinstance(nid, str) or not NOTE_ID.match(nid):
            continue
        if when is None or not begin <= when < finish:
            outside += 1
            continue
        if nid not in meetings:
            meetings[nid] = {"started_at": iso(when), "event_ids": []}
        if isinstance(event.get("id"), str) and NOTE_ID.match(event["id"]):
            meetings[nid]["event_ids"].append(event["id"])
    return meetings, complete, outside


def api_attendees(client: api.Client, ids: list[str]) -> dict[str, list[dict[str, str]] | None]:
    """Read ``attendees`` from Get Note (unconfirmed live: research question 2). Absent means unknown."""
    out: dict[str, list[dict[str, str]] | None] = {}
    for nid in ids:
        note = client.get("/notes/" + api.path_segment(nid))
        raw = note.get("attendees") if isinstance(note, dict) else None
        if not isinstance(raw, list):
            out[nid] = None
            continue
        people = [row for row in (email_row(p.get("email") if isinstance(p, dict) else p) for p in raw) if row]
        out[nid] = people
    return out


# -- receipt ---------------------------------------------------------------------------------------


def write_private(path: Path, text: str, force: bool) -> None:
    """Write with mode 0600. Without ``force`` an existing file is never replaced."""
    if not force:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise fail("output_exists", "refusing to overwrite; choose a new path or pass --force") from None
        except OSError:
            raise fail("output_unwritable", "the output path cannot be created") from None
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        return
    fd, temp = tempfile.mkstemp(dir=str(path.parent), prefix=".receipt-", suffix=".tmp")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temp, path)
    except BaseException:
        if os.path.exists(temp):
            os.unlink(temp)
        raise


def capture(args: argparse.Namespace, client: api.Client | None, now: dt.datetime) -> dict[str, Any]:
    begin, finish = parse_window(args.window_start, args.window_end, now)
    profile = read_profile(load_json(args.profile, "invalid_profile"))
    secrets = client.config.secrets() if client else ()
    supplied = read_attendees(load_json(args.attendees, "invalid_attendees"), secrets)
    notices = read_notice_log(load_json(args.notice_log, "invalid_notice_log"))
    settings = read_settings(load_json(args.settings, "invalid_settings"))
    plan = profile["plan"]
    gaps: list[str] = []
    audit_state = "unavailable-on-plan" if plan != "enterprise" else "not-read"
    probe: dict[str, Any] = {"state": "not-applicable", "reason": f"source {args.source}: no REST API call"}
    complete = True
    outside = 0
    listed: dict[str, dict[str, Any]] = {}

    if args.source == "api":
        if plan == "basic":
            raise fail("plan_has_no_api", "Basic has no REST API: use --source mcp (30 days) or --source csv")
        assert client is not None
        scopes = probe_scopes(plan, args.read_attendees, client.config)
        probe = client.probe(scopes)
        summary = probe_summary(probe)
        if summary["status"] != "probe-ok":
            missing = "; ".join(f"{m['scope']}: {m['missing']}" for m in summary.get("missing", []))
            raise fail("probe_failed", missing or "no scope answered")
        if plan == "enterprise":
            listed, complete, outside = audit_captures(client, begin, finish)
            audit_state = "read"
            list_source = "audit"
        else:
            listed, complete, outside = notes_in_window(client, begin, finish, secrets)
            list_source = "notes_api"
        from_api = api_attendees(client, sorted(listed)) if args.read_attendees else {}
    else:
        if not args.attendees:
            raise fail("missing_argument", f"--source {args.source} needs --attendees (the meeting list)")
        list_source = "supplied"
        from_api = {}
        for nid, row in supplied.items():
            when = parse_time(row.get("started_at"))
            if when is None or not begin <= when < finish:
                outside += 1
                continue
            listed[nid] = {"title": row["title"], "started_at": row["started_at"]}
        if args.source == "mcp":
            gaps.append("mcp_source")
            if plan == "basic":
                gaps.append("basic_30_day_cap")
        if plan == "enterprise":
            audit_state = "not-read"

    meetings = []
    for nid in sorted(listed, key=lambda n: (listed[n].get("started_at") or "", n)):
        base = listed[nid]
        side = supplied.get(nid, {})
        people, attendee_source = None, None
        if from_api.get(nid) is not None:
            people, attendee_source = from_api[nid], "api"
        elif side.get("attendees") is not None:
            people, attendee_source = side["attendees"], "supplied"
        meetings.append(
            {
                "note_id": nid,
                "title": base.get("title") or side.get("title") or "",
                "started_at": base.get("started_at") or side.get("started_at"),
                "list_source": list_source,
                "event_ids": base.get("event_ids", []),
                "attendees": people,
                "attendee_source": attendee_source,
            }
        )

    if not complete:
        gaps.append("capture_incomplete")
    stats = client.stats() if client else None
    return {
        "schema_version": SCHEMA_VERSION,
        "receipt_kind": RECEIPT_KIND,
        "source": args.source,
        "capture": {
            "tool": "capture_consent.py",
            "captured_at": iso(now),
            "offline_replay": bool(client and client.offline),
            "base_host": api.base_host(client.config) if client else None,
        },
        "window": {"start": iso(begin), "end": iso(finish), "end_exclusive": True},
        "filters": {
            "meeting_list": list_source,
            "window_filter": "client-side on created_at, collected_at or started_at",
            "audit_event_type": "transcription.started" if list_source == "audit" else None,
            "read_attendees_from_get_note": bool(args.read_attendees),
        },
        "probe": probe,
        "plan": {"stated_by": "profile (user-supplied)", "plan": plan, "audit_events": audit_state},
        "profile": profile,
        "settings": settings,
        "notice_log": notices,
        "attendee_file": {"supplied": bool(args.attendees), "meetings": len(supplied)},
        "meetings": meetings,
        "meetings_outside_window": outside,
        "requests": list(client.request_log) if client else [],
        "client_stats": stats,
        "coverage_gaps": gaps,
        "collection_complete": complete,
    }


def build_client(args: argparse.Namespace) -> api.Client:
    if not args.fixtures:
        return api.Client.from_env()
    transports = []
    for directory in args.fixtures:
        if not Path(directory).is_dir():
            raise api.GranolaApiError("fixture-dir-missing", str(directory))
        transports.append(api.fixture_transport(directory))

    def chained(request, timeout):  # noqa: ANN001, ANN202
        last: api.GranolaApiError | None = None
        for transport in transports:
            try:
                return transport(request, timeout)
            except api.GranolaApiError as exc:
                if exc.code != "fixture-missing":
                    raise
                last = exc
        assert last is not None
        raise last

    return api.Client(api.Config(), transport=chained, sleep=lambda _s: None, offline=True)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--probe-only", action="store_true", help="probe the scope the plan needs and stop")
    p.add_argument("--source", choices=SOURCES, default="api", help="where the meeting list comes from")
    p.add_argument("--profile", help="rollout profile JSON (plan, team, regions, users, workspace_domain)")
    p.add_argument("--attendees", help="attendee data JSON; with --source mcp or csv it is also the meeting list")
    p.add_argument("--notice-log", help="your record of meetings with a notice step (Granola does not hold it)")
    p.add_argument("--settings", help="the recorded settings checklist (there is no settings API)")
    p.add_argument(
        "--read-attendees", action="store_true", help="also read attendees from Get Note (unconfirmed field)"
    )
    p.add_argument("--window-start", help="first day (YYYY-MM-DD) or ISO-8601 time with a timezone")
    p.add_argument("--window-end", help="last day, included, or ISO-8601 end; must not be after now")
    p.add_argument("--out", help="receipt path (mode 0600); keep it outside the repository")
    p.add_argument("--force", action="store_true", help="replace an existing receipt")
    p.add_argument("--fixtures", action="append", metavar="DIR", help="offline replay from saved captures (repeatable)")
    return p


def main(argv: list[str] | None = None, client: api.Client | None = None, now: dt.datetime | None = None) -> int:
    args = parser().parse_args(argv)
    now = now or dt.datetime.now(dt.timezone.utc)
    try:
        if args.probe_only:
            client = client or build_client(args)
            plan = read_profile(load_json(args.profile, "invalid_profile"))["plan"] if args.profile else None
            summary = probe_summary(client.probe(probe_scopes(plan, args.read_attendees, client.config)))
            print(json.dumps(summary, sort_keys=True))
            return 0 if summary["status"] == "probe-ok" else 2
        missing = [n for n in ("profile", "window_start", "window_end", "out") if not getattr(args, n)]
        if missing:
            raise fail("missing_argument", "capture needs --" + ", --".join(m.replace("_", "-") for m in missing))
        if args.source == "api":
            client = client or build_client(args)
        receipt = capture(args, client if args.source == "api" else None, now)
        out = Path(args.out)
        write_private(out, json.dumps(receipt, indent=2, sort_keys=True) + "\n", args.force)
        print(
            json.dumps(
                {
                    "status": "captured",
                    "receipt": str(out),
                    "source": receipt["source"],
                    "plan": receipt["plan"]["plan"],
                    "meetings": len(receipt["meetings"]),
                    "collection_complete": receipt["collection_complete"],
                },
                sort_keys=True,
            )
        )
        return 0
    except api.GranolaApiError as exc:
        return api.emit_error(exc)


if __name__ == "__main__":
    sys.exit(main())
