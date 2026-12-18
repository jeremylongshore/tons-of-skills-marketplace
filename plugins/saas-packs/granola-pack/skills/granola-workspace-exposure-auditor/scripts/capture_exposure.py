#!/usr/bin/env python3
"""Probe Enterprise access, then capture Granola audit events for a closed window into a private receipt.

Step 1 (``--probe-only``): read one page of ``GET /audit`` (and try ``GET /analytics``, whose path is
unconfirmed) and stop, naming the missing plan, key type or admin switch. A notes key
(``GRANOLA_API_KEY``) alone cannot read the Audit API: Granola issues Audit, Analytics and Legal
Holds keys as a separate Enterprise key type, which goes in ``GRANOLA_ENTERPRISE_API_KEY``.
Exit 0 only when the audit read answered.

Step 2 (capture): the same probe (fatal when audit does not answer), every page of ``GET /audit``,
filtered here to ``[window-start, window-end)``, an optional ``GET /analytics`` read, and the
user-recorded settings checklist and policy (Granola has no settings API). Each audit event is
reduced to an allowlist of short, pattern-checked fields; free text is never kept. ``--events-file``
with ``--source mcp`` normalises events the caller saved from an MCP tool instead of calling the API.

Read-only: GET requests through the bundled ``granola_api.py`` only. Keys come from the environment
and are never printed or written. Audit text is data; nothing in it is followed as an instruction.
The receipt is mode 0600 and never overwritten without ``--force``.
Exit 0 ok, 2 on any error (a fixed code on stdout).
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
from exposure_common import (  # noqa: E402
    AUDIT_RETENTION_DAYS,
    RECEIPT_KIND,
    SAFE_EMAIL,
    SAFE_FILE,
    SAFE_ID,
    SAFE_PATH,
    SAFE_SETTING,
    SAFE_TOKEN,
    SAFE_TYPE,
    UNRECOGNISED,
    ExposureError,
    clean,
    emit,
    iso,
    sha256_file,
    utc,
    write_private,
)

SCHEMA_VERSION = 1
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_ANALYTICS_VALUES = 200
NOTES_KEY_ALONE = (
    "GRANOLA_ENTERPRISE_API_KEY is not set: a notes key (GRANOLA_API_KEY) alone cannot read the Audit API. "
    "An Enterprise admin creates an Audit key and you set it in GRANOLA_ENTERPRISE_API_KEY"
)

# Metadata keys kept from an audit event, each with the pattern its value must match.
# The whole audit schema beyond ``type`` and ``collected_at`` is unconfirmed live (research question 6).
METADATA_FIELDS: dict[str, Any] = {
    "grantee_email": SAFE_EMAIL,
    "access": SAFE_TOKEN,
    "api_key_id": SAFE_ID,
    "endpoint": SAFE_PATH,
    "tool": SAFE_TYPE,
    "format": SAFE_TOKEN,
    "scope": SAFE_TOKEN,
    "destination_email": SAFE_EMAIL,
    "member_email": SAFE_EMAIL,
    "email": SAFE_EMAIL,
    "ip_address": SAFE_TOKEN,
}
METADATA_BOOL = ("grantee_external",)
METADATA_INT = ("note_count",)


def fail(code: str, hint: str = "") -> ExposureError:
    return ExposureError(code, hint)


# -- window ----------------------------------------------------------------------------------------


def parse_window(start: str | None, end: str | None, now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    if not start or not end:
        raise fail("window_required", "give --window-start and --window-end (ISO-8601 with a timezone)")
    try:
        begin, finish = utc(start), utc(end)
    except ValueError:
        raise fail("invalid_window", "give --window-start and --window-end as ISO-8601 with a timezone") from None
    if finish <= begin:
        raise fail("invalid_window", "the window end must be after its start")
    if finish > now:
        raise fail("open_window", "the window must be closed: its end cannot be after the capture time")
    return begin, finish


def retention(begin: dt.datetime, now: dt.datetime) -> dict[str, Any]:
    recoverable_from = now - dt.timedelta(days=AUDIT_RETENTION_DAYS)
    partial = begin < recoverable_from
    return {
        "days": AUDIT_RETENTION_DAYS,
        "recoverable_from": iso(recoverable_from),
        "statement": (
            "Granola's Audit API serves the last year only and never backfills; "
            "history before the recoverable_from time cannot be recovered."
        ),
        "window_partially_unrecoverable": partial,
        "unrecoverable_span": {"start": iso(begin), "end": iso(recoverable_from)} if partial else None,
    }


# -- probe -----------------------------------------------------------------------------------------


def probe(client: api.Client, with_analytics: bool = True) -> dict[str, Any]:
    scopes = ("audit", "analytics") if with_analytics else ("audit",)
    result = client.probe(scopes)
    audit = result["scopes"].get("audit", {})
    out: dict[str, Any] = {
        "status": "probe-ok" if audit.get("state") == "ok" else "probe-failed",
        "audit_state": audit.get("state"),
        "analytics_state": result["scopes"].get("analytics", {}).get("state") if with_analytics else "not-requested",
        "key_type": result["key_type"],
        "plan": "enterprise (the Audit API answered)"
        if audit.get("state") == "ok"
        else "unknown (no Enterprise read answered)",
        "key_present": result["key_present"],
        "enterprise_key_present": result["enterprise_key_present"],
        "offline": result["offline"],
        "missing": [],
    }
    for item in result["missing"]:
        out["missing"].append({"scope": item["scope"], "state": item["state"], "missing": item["missing"]})
    if audit.get("state") != "ok":
        if audit.get("http_status") is not None:
            out["http_status"] = audit["http_status"]
        if not result["enterprise_key_present"]:
            out["missing"].insert(0, {"scope": "audit", "state": "enterprise-key-absent", "missing": NOTES_KEY_ALONE})
    return out


# -- normalisation ---------------------------------------------------------------------------------


def _person(value: Any, redactor: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    person = {"id": clean(value.get("id"), SAFE_ID, redactor), "email": clean(value.get("email"), SAFE_EMAIL, redactor)}
    return {k: v for k, v in person.items() if v is not None} or None


def _target(value: Any, redactor: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    target: dict[str, Any] = {
        "note_id": clean(value.get("note_id"), SAFE_ID, redactor),
        "note_owner_email": clean(value.get("note_owner_email"), SAFE_EMAIL, redactor),
    }
    owners = value.get("note_owner_emails")
    if isinstance(owners, list):
        target["note_owner_emails"] = [clean(o, SAFE_EMAIL, redactor) for o in owners[:20]]
    return {k: v for k, v in target.items() if v is not None} or None


def normalise_event(raw: Any, redactor: Any) -> dict[str, Any] | None:
    """Reduce one audit event to allowlisted, pattern-checked fields. None when ``type`` or ``collected_at`` is unusable."""
    if not isinstance(raw, dict):
        return None
    etype = clean(raw.get("type"), SAFE_TYPE, redactor)
    event_id = clean(raw.get("id"), SAFE_ID, redactor)
    try:
        collected = iso(utc(raw.get("collected_at")))
    except (ValueError, TypeError):
        return None
    if etype in (None, UNRECOGNISED, "[redacted]"):
        return None
    event: dict[str, Any] = {
        "id": event_id if event_id not in (None, UNRECOGNISED, "[redacted]") else f"no-id@{collected}",
        "id_reported": event_id not in (None, UNRECOGNISED, "[redacted]"),
        "type": etype,
        "collected_at": collected,
    }
    actor = _person(raw.get("actor"), redactor)
    target = _target(raw.get("target"), redactor)
    if actor:
        event["actor"] = actor
    if target:
        event["target"] = target
    meta_in = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    meta: dict[str, Any] = {}
    for key, pattern in METADATA_FIELDS.items():
        value = clean(meta_in.get(key), pattern, redactor)
        if value is not None:
            meta[key] = value
    for key in METADATA_BOOL:
        if isinstance(meta_in.get(key), bool):
            meta[key] = meta_in[key]
    for key in METADATA_INT:
        if isinstance(meta_in.get(key), int) and not isinstance(meta_in.get(key), bool):
            meta[key] = meta_in[key]
    dropped = sorted(
        k for k in meta_in if k not in METADATA_FIELDS and k not in METADATA_BOOL and k not in METADATA_INT
    )
    if meta:
        event["metadata"] = meta
    if dropped:
        event["metadata_keys_dropped"] = [clean(k, SAFE_TYPE) for k in dropped[:20]]
    return event


def filter_events(raw_events: list[Any], begin: dt.datetime, end: dt.datetime, redactor: Any) -> dict[str, Any]:
    kept: list[dict[str, Any]] = []
    seen: set[str] = set()
    counts = {
        "events_read": len(raw_events),
        "events_in_window": 0,
        "events_outside_window": 0,
        "events_malformed": 0,
        "events_duplicate": 0,
    }
    order_ascending = True
    previous: dt.datetime | None = None
    for raw in raw_events:
        event = normalise_event(raw, redactor)
        if event is None:
            counts["events_malformed"] += 1
            continue
        when = utc(event["collected_at"])
        if previous is not None and when < previous:
            order_ascending = False
        previous = when
        if not (begin <= when < end):
            counts["events_outside_window"] += 1
            continue
        if event["id_reported"] and event["id"] in seen:
            counts["events_duplicate"] += 1
            continue
        seen.add(event["id"])
        kept.append(event)
    kept.sort(key=lambda e: (e["collected_at"], e["id"]))
    counts["events_in_window"] = len(kept)
    counts["order_observed"] = "ascending" if order_ascending else "not ascending"
    return {"counts": counts, "events": kept}


def analytics_values(
    value: Any, redactor: Any, prefix: str = "", out: dict[str, Any] | None = None, depth: int = 0
) -> dict[str, Any]:
    """Keep numeric leaves only (counts), keyed by a dotted path of safe key names."""
    out = {} if out is None else out
    if depth > 3 or len(out) >= MAX_ANALYTICS_VALUES:
        return out
    if isinstance(value, dict):
        for key, item in value.items():
            name = clean(str(key), SAFE_TYPE, redactor)
            if name in (None, UNRECOGNISED, "[redacted]"):
                continue
            analytics_values(item, redactor, f"{prefix}.{name}" if prefix else name, out, depth + 1)
    elif isinstance(value, (int, float)) and not isinstance(value, bool) and prefix:
        out[prefix] = value
    return out


# -- settings --------------------------------------------------------------------------------------


def _read_json(path: Path, label: str) -> Any:
    try:
        if path.stat().st_size > MAX_INPUT_BYTES:
            raise fail("input_too_large", f"{label} is over 16 MiB")
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise fail("input_missing", f"{label} not found") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise fail("invalid_input", f"{label} is not JSON") from None


def _value(value: Any, redactor: Any) -> Any:
    if isinstance(value, bool) or (isinstance(value, (int, float)) and not isinstance(value, bool)):
        return value
    return clean(value, SAFE_SETTING, redactor)


def read_settings(path: Path | None, redactor: Any) -> dict[str, Any]:
    if path is None:
        return {"supplied": False}
    data = _read_json(path, "settings checklist")
    rows_in = data.get("settings") if isinstance(data, dict) else None
    if not isinstance(rows_in, list):
        raise fail("invalid_input", "settings checklist needs a 'settings' list")
    rows = []
    for row in rows_in:
        if not isinstance(row, dict) or "key" not in row or "value" not in row:
            raise fail("invalid_input", "each setting needs 'key' and 'value'")
        rows.append(
            {
                "key": clean(row.get("key"), SAFE_SETTING, redactor),
                "scope": clean(row.get("scope", "workspace"), SAFE_SETTING, redactor),
                "value": _value(row.get("value"), redactor),
                "screenshot": clean(row.get("screenshot"), SAFE_FILE, redactor),
            }
        )
    return {
        "supplied": True,
        "source": "user-supplied",
        "sha256": sha256_file(path),
        "recorded_on": clean(data.get("recorded_on"), SAFE_TOKEN, redactor),
        "recorded_by": clean(data.get("recorded_by"), SAFE_EMAIL, redactor),
        "plan": clean(data.get("plan"), SAFE_TOKEN, redactor),
        "rows": rows,
    }


def read_policy(path: Path | None, redactor: Any) -> dict[str, Any]:
    if path is None:
        return {"supplied": False}
    data = _read_json(path, "policy")
    rules_in = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(rules_in, list):
        raise fail("invalid_input", "policy needs a 'rules' list")
    rules = []
    for rule in rules_in:
        if not isinstance(rule, dict) or "key" not in rule or "expected" not in rule:
            raise fail("invalid_input", "each policy rule needs 'key' and 'expected'")
        rules.append(
            {
                "key": clean(rule.get("key"), SAFE_SETTING, redactor),
                "scope": clean(rule.get("scope", "workspace"), SAFE_SETTING, redactor),
                "expected": _value(rule.get("expected"), redactor),
            }
        )
    return {"supplied": True, "source": "user-supplied", "sha256": sha256_file(path), "rules": rules}


# -- capture ---------------------------------------------------------------------------------------


def capture(args: argparse.Namespace, client: api.Client | None, now: dt.datetime) -> tuple[dict[str, Any], int]:
    begin, end = parse_window(args.window_start, args.window_end, now)
    secrets = client.config.secrets() if client is not None else ()

    def redactor(text: str) -> str:
        return api.redact(text, secrets)

    settings = read_settings(args.settings, redactor)
    policy = read_policy(args.policy, redactor)
    gaps: list[str] = []
    audit: dict[str, Any] = {"read": False}
    analytics: dict[str, Any] = {"read": False, "state": "not-requested"}
    probe_result: dict[str, Any]

    if args.events_file is not None:
        source = "mcp"
        probe_result = {
            "status": "not-run",
            "reason": "events supplied from an MCP tool result; the caller read tools/list and saved the output",
        }
        data = _read_json(args.events_file, "events file")
        raw_events = api.list_items(data)
        result = filter_events(raw_events, begin, end, redactor)
        audit = {"read": True, "state": "ok", "path": "mcp", "pages": None, "complete": None, **result["counts"]}
        events = result["events"]
        gaps.append("mcp_source_completeness_unknown")
    else:
        source = "api"
        assert client is not None
        probe_result = probe(client, with_analytics=not args.skip_analytics)
        if probe_result["status"] != "probe-ok":
            return {"probe": probe_result}, 2
        try:
            pages, complete = client.pages("/audit", max_pages=args.max_pages, page_size=args.page_size)
        except api.GranolaApiError as exc:
            raise fail("audit_read_failed", exc.code) from None
        raw_events: list[Any] = []
        for page in pages:
            raw_events.extend(api.list_items(page["response"]))
        result = filter_events(raw_events, begin, end, redactor)
        audit = {
            "read": True,
            "state": "ok",
            "path": "/audit",
            "pages": len(pages),
            "complete": complete,
            "server_window_filter": False,
            **result["counts"],
        }
        events = result["events"]
        if not complete:
            gaps.append("audit_pages_incomplete")
        if args.skip_analytics:
            analytics = {"read": False, "state": "skipped"}
            gaps.append("analytics_not_read")
        else:
            try:
                data = client.get("/analytics")
                analytics = {
                    "read": True,
                    "state": "ok",
                    "path": "/analytics",
                    "values": analytics_values(data, redactor),
                }
            except api.GranolaApiError as exc:
                analytics = {"read": False, "state": exc.code}
                gaps.append("analytics_not_read")

    if audit.get("events_malformed"):
        gaps.append("audit_events_malformed")
    if audit.get("order_observed") != "ascending":
        gaps.append("audit_order_not_ascending")
    ret = retention(begin, now)
    if ret["window_partially_unrecoverable"]:
        gaps.append("window_partially_unrecoverable")
    if not settings["supplied"]:
        gaps.append("settings_not_supplied")
    if not policy["supplied"]:
        gaps.append("policy_not_supplied")

    synthetic = bool(args.fixtures)
    receipt = {
        "schema_version": SCHEMA_VERSION,
        "receipt_kind": RECEIPT_KIND,
        "source": source,
        "synthetic_fixture_replay": synthetic,
        "capture": {
            "tool": "capture_exposure.py",
            "mode": "offline-replay" if args.fixtures else ("mcp-file" if source == "mcp" else "live"),
            "captured_at": iso(now),
            "base_host": api.base_host(client.config) if client is not None else None,
        },
        "window": {"start": iso(begin), "end": iso(end), "bounds": "[start, end)"},
        "filters": {"applied_at_capture": "window only; --subject narrows at analysis"},
        "probe": probe_result,
        "audit_retention": ret,
        "audit": audit,
        "events": events,
        "analytics": analytics,
        "settings": settings,
        "policy": policy,
        "requests": list(client.request_log) if (client is not None and source == "api") else [],
        "stats": client.stats() if (client is not None and source == "api") else {},
        "gaps": sorted(set(gaps)),
        "collection_complete": source == "api" and audit.get("complete") is True,
    }
    return receipt, 0


def build_client(args: argparse.Namespace) -> api.Client:
    if args.fixtures:
        return api.Client.from_fixtures(args.fixtures)
    return api.Client.from_env()


def main(argv: list[str] | None = None, client: api.Client | None = None, now: dt.datetime | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--probe-only", action="store_true", help="check Enterprise access and stop")
    parser.add_argument("--window-start", help="ISO-8601 with a timezone, inclusive")
    parser.add_argument("--window-end", help="ISO-8601 with a timezone, exclusive; not after now")
    parser.add_argument("--out", type=Path, help="receipt path (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing receipt")
    parser.add_argument("--fixtures", type=Path, help="offline replay: answer every read from this capture folder")
    parser.add_argument("--settings", type=Path, help="user-recorded settings checklist (JSON)")
    parser.add_argument("--policy", type=Path, help="policy the settings are compared with (JSON)")
    parser.add_argument("--events-file", type=Path, help="audit events saved from an MCP tool (implies --source mcp)")
    parser.add_argument("--source", choices=("api", "mcp"), default=None, help=argparse.SUPPRESS)
    parser.add_argument("--skip-analytics", action="store_true", help="do not try GET /analytics")
    parser.add_argument("--max-pages", type=int, default=200)
    parser.add_argument("--page-size", type=int, default=100)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return emit(fail("invalid_arguments", "see --help"))
    now = now or dt.datetime.now(dt.timezone.utc)
    try:
        if args.source == "mcp" and args.events_file is None:
            raise fail("invalid_arguments", "--source mcp needs --events-file")
        if args.events_file is not None and args.fixtures:
            raise fail("invalid_arguments", "use --events-file or --fixtures, not both")
        if args.max_pages < 1 or args.page_size < 1:
            raise fail("invalid_arguments", "--max-pages and --page-size must be positive")
        if client is None and args.events_file is None:
            client = build_client(args)
        if args.probe_only:
            if client is None:
                raise fail("invalid_arguments", "--probe-only reads the API; drop --events-file")
            result = probe(client, with_analytics=not args.skip_analytics)
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "probe-ok" else 2
        if args.out is None:
            raise fail("out_required", "give --out <receipt path>")
        if args.out.exists() and not args.force:
            raise fail("output_exists", f"{args.out.name} exists; choose a new path or pass --force")
        receipt, code = capture(args, client, now)
        if code != 0:
            print(json.dumps(receipt["probe"], sort_keys=True))
            return code
        write_private(args.out, json.dumps(receipt, indent=2, sort_keys=True) + "\n", args.force)
    except ExposureError as exc:
        return emit(exc)
    except api.GranolaApiError as exc:
        return api.emit_error(exc)
    summary = {
        "status": "captured",
        "receipt": args.out.name,
        "source": receipt["source"],
        "window": receipt["window"],
        "events_in_window": receipt["audit"].get("events_in_window"),
        "collection_complete": receipt["collection_complete"],
        "gaps": receipt["gaps"],
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
