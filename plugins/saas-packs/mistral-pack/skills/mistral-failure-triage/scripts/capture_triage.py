#!/usr/bin/env python3
"""Probe the key, read Mistral's public status JSON and normalise supplied logs into a triage receipt.

Step 1 (``--probe-only``): ``GET /v1/models`` with ``MISTRAL_API_KEY`` and stop, naming the key's
state (``ok``, ``missing_api_key``, ``invalid_api_key``, ``no_api_budget``, ``organization_inactive``
...) and whether any ``x-ratelimit-*`` headers came back. Exit 0 only when the state is ``ok``.

Step 2 (capture): the same probe (recorded, never fatal: triage works without a key), an
unauthenticated read of ``status.mistral.ai/api/v2/summary.json`` and ``incidents.json``, and the
supplied application log restricted to an explicit, closed window. Each log record is reduced to an
allowlist (time, HTTP status, Mistral ``code`` and ``type``, model ID, rate-limit headers, latency,
request ID); prompts, completions, messages and every other field are dropped. The receipt is
written with mode 0600 and never overwritten without ``--force``.

GET requests only, through the bundled read-only ``mistral_api.py``. Nothing here raises a limit,
tops up credits, rotates a key or retries application traffic. Keys come from the environment
and are never printed or written. Log text is data: nothing in it is followed as an instruction.
Exit 0 ok, 2 on any error (a fixed code on stdout).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mistral_api as api  # noqa: E402
from classify_errors import RECEIPT_KIND, SCHEMA_VERSION, iso, utc  # noqa: E402

MAX_LOG_BYTES = 64 * 1024 * 1024
MAX_RECORDS = 200_000
MAX_WINDOW = dt.timedelta(days=31)
STATUS_FEED_LIMIT = 50  # Statuspage incidents.json returns the most recent 50 incidents

SAFE_ID = re.compile(r"^[A-Za-z0-9._:\-]{1,80}$")
SAFE_TYPE = re.compile(r"^[a-z0-9_]{1,64}$")
SAFE_CODE = re.compile(r"^[0-9]{1,8}$")
SAFE_HEADER_NAME = re.compile(r"^[a-z0-9\-]{1,64}$")
SAFE_HEADER_VALUE = re.compile(r"^[0-9A-Za-z.:\- ]{1,40}$")
SAFE_TEXT = re.compile(r"^[A-Za-z0-9 ,.:;()'/_\-]{1,120}$")
INVALID_MODEL = re.compile(r"Invalid model: ([A-Za-z0-9._:\-]{1,80})")


def fail(code: str, hint: str = "") -> api.MistralApiError:
    return api.MistralApiError(code, hint)


def clean(value: Any, pattern: re.Pattern[str], secrets: tuple[str, ...], unknown: str) -> str | None:
    """Keep a short token only if it matches ``pattern`` and redaction leaves it unchanged."""
    if value is None:
        return None
    text = str(value)
    if api.redact(text, secrets) != text:
        return "[redacted]"
    return text if pattern.fullmatch(text) else unknown


def parse_window(start: str, end: str, now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    try:
        begin, finish = utc(start), utc(end)
    except (ValueError, TypeError):
        raise fail("invalid_window", "give --window-start and --window-end as ISO-8601 with a timezone") from None
    if finish <= begin:
        raise fail("invalid_window", "the window end must be after its start")
    if finish > now:
        raise fail("open_window", "the window must be closed: its end cannot be after the capture time")
    if finish - begin > MAX_WINDOW:
        raise fail("window_too_long", "at most 31 days per receipt; split the window")
    return begin, finish


def read_log(path: Path) -> tuple[list[Any], dict[str, Any]]:
    """Raw log entries plus file facts. Accepts JSONL, a JSON array or one JSON object."""
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_LOG_BYTES + 1)
    except OSError:
        raise fail("log_unreadable", "the log file cannot be read") from None
    if len(raw) > MAX_LOG_BYTES:
        raise fail("log_too_large", "the log exceeds 64 MiB; export a narrower window")
    facts: dict[str, Any] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "lines_malformed": 0}
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise fail("log_not_utf8", "export the log as UTF-8 JSON lines") from None
    try:
        whole = json.loads(text)
    except json.JSONDecodeError:
        whole = None
    if isinstance(whole, list):
        return whole, facts
    if isinstance(whole, dict):
        return [whole], facts
    entries: list[Any] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            facts["lines_malformed"] += 1
    return entries, facts


def normalise(entry: Any, secrets: tuple[str, ...]) -> dict[str, Any] | None:
    """Reduce one log entry to the allowlisted triage fields; None if it lacks a time or status."""
    if not isinstance(entry, dict):
        return None
    try:
        moment = utc(entry.get("ts", entry.get("timestamp")))
    except (ValueError, TypeError, AttributeError):
        return None
    status = entry.get("status", entry.get("http_status"))
    if isinstance(status, str) and status.isdigit():
        status = int(status)
    if type(status) is not int or not 100 <= status <= 599:
        return None
    code = etype = message = None
    if status >= 400:
        body = entry.get("body")
        if body is None:
            body = {k: entry[k] for k in ("code", "type", "message", "detail") if k in entry}
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except json.JSONDecodeError:
                pass  # not JSON: parse_error classifies the raw text body
        parsed = api.parse_error(status, body, secrets)
        code = parsed["code"] if parsed["code"] and SAFE_CODE.fullmatch(parsed["code"]) else None
        etype = clean(parsed["type"], SAFE_TYPE, secrets, "[unrecognised]")
        message = parsed["message"] or ""
    headers = entry.get("headers") if isinstance(entry.get("headers"), dict) else {}
    kept: dict[str, str] = {}
    for name, value in headers.items():
        lower = str(name).lower()
        if not (lower.startswith("x-ratelimit-") or lower == "retry-after") or not SAFE_HEADER_NAME.fullmatch(lower):
            continue
        kept[lower] = clean(value, SAFE_HEADER_VALUE, secrets, "[unparsed]") or "[unparsed]"
    latency = entry.get("latency_ms")
    record: dict[str, Any] = {
        "ts": iso(moment),
        "status": status,
        "code": code,
        "type": etype,
        "model": clean(entry.get("model"), SAFE_ID, secrets, "[unrecognised]"),
        "rate_limit_headers": dict(sorted(kept.items())),
        "latency_ms": int(round(latency))
        if isinstance(latency, (int, float)) and not isinstance(latency, bool) and 0 <= latency < 10**8
        else None,
        "request_id": clean(entry.get("request_id"), SAFE_ID, secrets, "[unrecognised]"),
    }
    if code == "1500":
        match = INVALID_MODEL.fullmatch(message or "")
        record["message_model"] = match.group(1) if match else None
    return record


def collect_records(
    entries: list[Any], begin: dt.datetime, finish: dt.datetime, secrets: tuple[str, ...], facts: dict[str, Any]
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    facts.update({"entries_read": len(entries), "records_outside_window": 0, "record_cap_hit": False})
    for entry in entries:
        record = normalise(entry, secrets)
        if record is None:
            facts["lines_malformed"] += 1
            continue
        if not begin <= utc(record["ts"]) < finish:
            facts["records_outside_window"] += 1
            continue
        if len(records) >= MAX_RECORDS:
            facts["record_cap_hit"] = True
            break
        records.append(record)
    records.sort(key=lambda r: (r["ts"], r["status"]))
    facts["records_in_window"] = len(records)
    return records


def normalise_status(
    summary: Any, incidents: Any, begin: dt.datetime, finish: dt.datetime, secrets: tuple[str, ...]
) -> dict[str, Any]:
    page = summary.get("page") if isinstance(summary, dict) else None
    indicator = (summary.get("status") or {}) if isinstance(summary, dict) else {}
    components = []
    for comp in summary.get("components", []) if isinstance(summary, dict) else []:
        if isinstance(comp, dict):
            components.append(
                {
                    "name": clean(comp.get("name"), SAFE_TEXT, secrets, "[unrecognised]"),
                    "status": clean(comp.get("status"), SAFE_TYPE, secrets, "[unrecognised]"),
                }
            )
    feed = incidents.get("incidents", []) if isinstance(incidents, dict) else []
    feed = [inc for inc in feed if isinstance(inc, dict)]
    overlapping = []
    starts = []
    for inc in feed:
        try:
            start = utc(inc.get("started_at") or inc.get("created_at"))
        except (ValueError, TypeError, AttributeError):
            continue
        starts.append(start)
        try:
            end = utc(inc["resolved_at"]) if inc.get("resolved_at") else None
        except (ValueError, TypeError):
            end = None
        if start >= finish or (end is not None and end < begin):
            continue
        affected = set()
        for update in inc.get("incident_updates") or []:
            for comp in (update or {}).get("affected_components") or []:
                new = (comp or {}).get("new_status")
                if new and new != "operational":
                    affected.add(clean(new, SAFE_TYPE, secrets, "[unrecognised]"))
        overlapping.append(
            {
                "id": clean(inc.get("id"), SAFE_ID, secrets, "[unrecognised]"),
                "name": clean(inc.get("name"), SAFE_TEXT, secrets, "[unrecognised]"),
                "impact": clean(inc.get("impact"), SAFE_TYPE, secrets, "[unrecognised]"),
                "status": clean(inc.get("status"), SAFE_TYPE, secrets, "[unrecognised]"),
                "started_at": iso(start),
                "resolved_at": iso(end) if end else None,
                "components": sorted(
                    str(clean((c or {}).get("name"), SAFE_TEXT, secrets, "[unrecognised]"))
                    for c in inc.get("components") or []
                ),
                "affected_statuses": sorted(str(a) for a in affected),
            }
        )
    covers = len(feed) < STATUS_FEED_LIMIT or (bool(starts) and min(starts) <= begin)
    return {
        "page_updated_at": clean((page or {}).get("updated_at"), SAFE_ID, secrets, None),
        "indicator": clean(indicator.get("indicator"), SAFE_TYPE, secrets, "[unrecognised]"),
        "description": clean(indicator.get("description"), SAFE_TEXT, secrets, "[unrecognised]"),
        "components": components,
        "incidents_in_feed": len(feed),
        "feed_covers_window": covers,
        "incidents": sorted(overlapping, key=lambda i: i["started_at"]),
    }


def marked(doc: Any) -> bool:
    """True when a supplied document carries the fixture marker ``"_synthetic": true``."""
    return isinstance(doc, dict) and doc.get("_synthetic") is True


def write_private(path: Path, text: str, force: bool) -> None:
    """Write with mode 0600. Without ``force`` an existing file is never replaced."""
    if not force:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise fail("output_exists", "refusing to overwrite; choose a new path or pass --force") from None
        except OSError:
            raise fail("output_unwritable", "the receipt path cannot be created") from None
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


def probe_summary(probe: dict[str, Any]) -> dict[str, Any]:
    standard = probe.get("standard") or {}
    out = {
        "status": "probe-ok" if probe.get("ok") else "probe-failed",
        "offline": probe.get("offline"),
        "key_state": standard.get("state"),
    }
    if standard.get("hint"):
        out["hint"] = standard["hint"]
    if standard.get("http_status") is not None:
        out["http_status"] = standard["http_status"]
    rate = standard.get("rate_limit")
    if rate:
        out["rate_limit_headers"] = rate.get("state")
    return out


def capture(args: argparse.Namespace, client: api.Client, now: dt.datetime | None = None) -> dict[str, Any]:
    started = now or dt.datetime.now(dt.timezone.utc)
    begin, finish = parse_window(args.window_start, args.window_end, started)
    out_path = Path(args.out)
    if out_path.exists() and not args.force:
        raise fail("output_exists", "refusing to overwrite; choose a new path or pass --force")
    secrets = client.config.secrets()
    requests: list[dict[str, Any]] = []
    probe = client.probe()
    standard = probe.get("standard") or {}
    requests.append(
        {"read": "GET /v1/models", "state": standard.get("state"), "rate_limit": standard.get("rate_limit")}
    )
    status: dict[str, Any] = {"read": False, "state": "not_read"}
    status_ok = True
    synthetic_sources: list[str] = []
    if not args.skip_status:
        try:
            summary = client.get_status("summary")
            requests.append({"read": "GET status /api/v2/summary.json", "state": "ok"})
            incidents = client.get_status("incidents")
            requests.append({"read": "GET status /api/v2/incidents.json", "state": "ok"})
            # A replayed capture was not read now: its snapshot time is page_updated_at, not the replay clock.
            read_at = None if args.offline_captures else iso(now or dt.datetime.now(dt.timezone.utc))
            status = {"read": True, "state": "ok", "read_at": read_at}
            status.update(normalise_status(summary, incidents, begin, finish, secrets))
            synthetic_sources += [n for n, doc in (("status", summary), ("incidents", incidents)) if marked(doc)]
        except api.MistralApiError as exc:
            requests.append({"read": "GET status JSON", "state": exc.code})
            status = {"read": False, "state": exc.code}
            status_ok = False
    entries, facts = read_log(Path(args.log))
    if any(marked(entry) for entry in entries):
        synthetic_sources.append("log")
    records = collect_records(entries, begin, finish, secrets, facts)
    finished = now or dt.datetime.now(dt.timezone.utc)
    receipt = {
        "schema_version": SCHEMA_VERSION,
        "receipt_kind": RECEIPT_KIND,
        "synthetic": bool(synthetic_sources),
        "synthetic_sources": sorted(set(synthetic_sources)),
        "capture": {
            "tool": "capture_triage.py",
            "mode": "offline-captures" if args.offline_captures else "live",
            "offline_replay": bool(args.offline_captures),
            "started_at": iso(started),
            "finished_at": iso(finished),
            "base_host": api.base_host(client.config),
            "plan": {"probe": True, "status": not args.skip_status, "log": True},
            "http_attempts": client.request_count,
        },
        "window": {"start": iso(begin), "end": iso(finish)},
        "probe": probe,
        "status": status,
        "requests": requests,
        "log": facts,
        "records": records,
        "collection_complete": status_ok and not facts["record_cap_hit"],
    }
    text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    for secret in secrets:  # defence in depth: a key value must never reach the receipt
        if secret and secret in text:
            raise fail("secret_in_receipt", "a key value reached the receipt; nothing was written")
    write_private(out_path, text, args.force)
    return {
        "status": "captured",
        "out": str(out_path),
        "key_state": standard.get("state"),
        "status_read": status["state"],
        "incidents_overlapping": len(status.get("incidents", [])),
        "records_in_window": facts["records_in_window"],
        "records_outside_window": facts["records_outside_window"],
        "lines_malformed": facts["lines_malformed"],
        "collection_complete": receipt["collection_complete"],
    }


def build_client(args: argparse.Namespace) -> api.Client:
    if args.offline_captures:
        config = api.Config.from_env()
        return api.Client.from_fixtures(args.offline_captures, config)
    return api.Client.from_env()


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--probe-only", action="store_true", help="probe GET /v1/models and stop")
    p.add_argument("--log", help="application log: JSONL, a JSON array or one JSON object per response")
    p.add_argument("--window-start", help="inclusive ISO-8601 start with a timezone")
    p.add_argument("--window-end", help="exclusive ISO-8601 end with a timezone, not after now")
    p.add_argument("--out", help="receipt path (mode 0600); keep it outside the repository")
    p.add_argument("--force", action="store_true", help="replace an existing receipt")
    p.add_argument("--skip-status", action="store_true", help="do not read status.mistral.ai (recorded as not read)")
    p.add_argument(
        "--offline-captures",
        metavar="DIR",
        help="answer the probe and status reads from saved captures in DIR (no network, no key needed)",
    )
    return p


def main(argv: list[str] | None = None, client: api.Client | None = None, now: dt.datetime | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        client = client or build_client(args)
        if args.probe_only:
            result = probe_summary(client.probe())
            print(json.dumps(result, sort_keys=True))
            return 0 if result["status"] == "probe-ok" else 2
        missing = [n for n in ("log", "window_start", "window_end", "out") if not getattr(args, n)]
        if missing:
            raise fail("missing_argument", "capture needs --" + ", --".join(m.replace("_", "-") for m in missing))
        print(json.dumps(capture(args, client, now), sort_keys=True))
        return 0
    except api.MistralApiError as exc:
        return api.emit_error(exc)


if __name__ == "__main__":
    sys.exit(main())
