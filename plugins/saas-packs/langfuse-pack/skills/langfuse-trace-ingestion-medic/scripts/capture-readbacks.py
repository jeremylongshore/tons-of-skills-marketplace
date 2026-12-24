#!/usr/bin/env python3
"""Capture Langfuse Observations v2 readbacks for one OTLP JSON export batch.

Reads a local OTLP JSON ``ExportTraceServiceRequest`` (written by the application's own
exporter, not by Langfuse), derives its trace IDs and a covering start-time window per trace,
probes the Langfuse credentials, then walks ``GET /api/public/v2/observations`` for each trace
with only ``traceId``, ``fields=core,basic,time``, ``fromStartTime``, ``toStartTime``, ``limit``
and ``cursor``. Writes the ``otlp-v2-readback`` receipt that ``inspect-ingestion.py`` analyses.

GET requests only. Nothing is replayed, exported, flushed or retried against the application.
Credentials come from LANGFUSE_BASE_URL (or LANGFUSE_HOST), LANGFUSE_PUBLIC_KEY and
LANGFUSE_SECRET_KEY and are never printed or written. Exit 0 ok, 2 on any error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

from langfuse_api import Client, Config, LangfuseApiError, emit_error  # noqa: E402

OBSERVATIONS_PATH = "/api/public/v2/observations"
FIELDS = "core,basic,time"
INPUT_LIMIT = 2 * 1024 * 1024  # the analyzer's own receipt bound
MAX_TRACES = 100  # the analyzer's trace bound
MAX_PAGES_CEILING = 100  # the analyzer's pages-per-trace bound
MAX_WINDOW_NS = 90 * 86400 * 10**9  # the analyzer's local window bound
NS_PER_MS = 10**6


def _fail(code: str, hint: str = "") -> LangfuseApiError:
    return LangfuseApiError(code, hint)


def iso_from_ns(value: int) -> str:
    """Render integer nanoseconds as an ISO-8601 UTC string with millisecond precision."""
    millis = value // NS_PER_MS
    moment = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(milliseconds=millis)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{millis % 1000:03d}Z"


def ns_from_datetime(moment: dt.datetime) -> int:
    delta = moment.astimezone(dt.timezone.utc) - dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 10**9 + delta.microseconds * 1000


def parse_instant(value: str) -> int:
    try:
        moment = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise _fail("invalid-export-finished-at", "use an ISO-8601 time with a timezone") from None
    if moment.tzinfo is None:
        raise _fail("invalid-export-finished-at", "use an ISO-8601 time with a timezone")
    return ns_from_datetime(moment)


def read_json(path: Path, code: str) -> Any:
    try:
        with path.open("rb") as handle:
            raw = handle.read(INPUT_LIMIT + 1)
    except OSError:
        raise _fail(code, "file not readable") from None
    if len(raw) > INPUT_LIMIT:
        raise _fail(code, "file exceeds 2 MiB; split the batch")
    try:
        return json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _fail(code, "not JSON (binary protobuf and console text are not supported)") from None


def batch_spans(batch: Any) -> dict[str, list[int]]:
    """Return {traceId(lowercase hex): [startTimeUnixNano, ...]} from a native OTLP JSON batch."""
    if not isinstance(batch, dict) or not isinstance(batch.get("resourceSpans", []), list):
        raise _fail("invalid-otlp-batch", "expected an ExportTraceServiceRequest with resourceSpans")
    traces: dict[str, list[int]] = {}
    for resource in batch.get("resourceSpans", []):
        scopes = resource.get("scopeSpans", []) if isinstance(resource, dict) else None
        if not isinstance(scopes, list):
            raise _fail("invalid-otlp-batch", "resourceSpans[].scopeSpans must be a list")
        for scope in scopes:
            spans = scope.get("spans", []) if isinstance(scope, dict) else None
            if not isinstance(spans, list):
                raise _fail("invalid-otlp-batch", "scopeSpans[].spans must be a list")
            for span in spans:
                if not isinstance(span, dict):
                    raise _fail("invalid-otlp-batch", "span must be an object")
                trace = span.get("traceId")
                if not isinstance(trace, str) or not re.fullmatch(r"[0-9a-fA-F]{32}", trace) or int(trace, 16) == 0:
                    raise _fail("invalid-otlp-batch", "traceId must be 32 hex characters (base64 IDs unsupported)")
                start = span.get("startTimeUnixNano")
                if type(start) is not int and not (isinstance(start, str) and re.fullmatch(r"[0-9]{1,20}", start)):
                    raise _fail("invalid-otlp-batch", "startTimeUnixNano must be an unsigned integer")
                start = int(start)
                if start <= 0:
                    raise _fail("invalid-otlp-batch", "a span has no start time")
                traces.setdefault(trace.lower(), []).append(start)
    if len(traces) > MAX_TRACES:
        raise _fail("too-many-traces", f"the analyzer accepts at most {MAX_TRACES} traces; split the batch")
    return traces


def trace_window(starts: list[int], margin_ns: int, now_ns: int) -> tuple[str, str]:
    """Inclusive-from / exclusive-to window covering every start, closed no later than now."""
    earliest, latest = min(starts), max(starts)
    if latest >= now_ns:
        raise _fail("span-start-in-future", "a span starts after the capture time; check clock skew")
    start_ms = max(0, earliest - margin_ns) // NS_PER_MS
    end_ms = min(now_ns, latest + margin_ns) // NS_PER_MS
    end_ms = max(end_ms, latest // NS_PER_MS + 1)  # strictly later than the latest start
    if end_ms * NS_PER_MS > now_ns:
        raise _fail("span-start-in-future", "the window cannot close before the capture time")
    if (end_ms - start_ms) * NS_PER_MS > MAX_WINDOW_NS:
        raise _fail("window-too-long", "one trace spans more than 90 days; split the batch")
    return iso_from_ns(start_ms * NS_PER_MS), iso_from_ns(end_ms * NS_PER_MS)


def choose_project(probe: dict[str, Any], wanted: str) -> str:
    ids = [p.get("id") for p in probe.get("projects", []) if isinstance(p.get("id"), str) and p.get("id")]
    if wanted:
        if wanted not in ids:
            raise _fail("project-not-visible", "LANGFUSE_PROJECT_ID is not a project this key can read")
        return wanted
    if len(ids) != 1:
        raise _fail("ambiguous-project", "the key sees zero or several projects; set LANGFUSE_PROJECT_ID")
    return ids[0]


def write_private(path: Path, text: str, force: bool) -> None:
    """Write with mode 0600. Without ``force`` an existing file is never replaced."""
    if not force:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise _fail("output-exists", "refusing to overwrite; pass --force") from None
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


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("batch", nargs="?", help="local OTLP JSON ExportTraceServiceRequest file")
    parser.add_argument("--out", help="receipt path to create (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing --out file")
    parser.add_argument("--export-http", help="optional JSON file {status, response} for the same batch")
    parser.add_argument("--export-finished-at", help="ISO-8601 time the export finished (default: batch file mtime)")
    parser.add_argument("--max-pages", type=int, default=20, help="pages per trace before stopping (1-100)")
    parser.add_argument("--limit", type=int, default=100, help="observations per page (1-1000)")
    parser.add_argument("--window-margin-seconds", type=int, default=60, help="padding around span starts")
    parser.add_argument("--probe-only", action="store_true", help="check access and exit")
    return parser.parse_args(argv)


def run(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    client_factory: Callable[[Config], Client] = Client,
    now: Callable[[], dt.datetime] = utc_now,
) -> int:
    args = parse_args(argv)
    try:
        config = Config.from_env(env)
        if args.probe_only:
            client = client_factory(config)
            probe = client.probe()
            print(json.dumps({"status": "probe-ok", "auth": probe["auth"], "projects_visible": len(probe["projects"])}))
            return 0
        if not args.batch or not args.out:
            raise _fail("missing-argument", "give the batch file and --out (or --probe-only)")
        if not 1 <= args.max_pages <= MAX_PAGES_CEILING:
            raise _fail("invalid-max-pages", f"use 1 to {MAX_PAGES_CEILING}")
        if not 1 <= args.limit <= 1000:
            raise _fail("invalid-limit", "use 1 to 1000")
        if not 0 <= args.window_margin_seconds <= 86400:
            raise _fail("invalid-window-margin", "use 0 to 86400 seconds")
        out = Path(args.out)
        if out.exists() and not args.force:
            raise _fail("output-exists", "refusing to overwrite; pass --force")
        if not out.parent.is_dir():
            raise _fail("output-directory-missing", "create the directory first")
        batch_path = Path(args.batch)
        batch = read_json(batch_path, "invalid-otlp-batch")
        traces = batch_spans(batch)
        export_http = None
        if args.export_http:
            export_http = read_json(Path(args.export_http), "invalid-export-http")
            if not isinstance(export_http, dict) or type(export_http.get("status")) is not int:
                raise _fail("invalid-export-http", 'expected {"status": <int>, "response": {...}}')
            export_http.setdefault("response", {})
        if args.export_finished_at:
            exported_ns, exported_source = parse_instant(args.export_finished_at), "argument"
        else:
            exported_ns, exported_source = batch_path.stat().st_mtime_ns, "batch-file-mtime"

        client = client_factory(config)
        probe = client.probe()  # stop here on 401/403/404 before touching observations
        project_id = choose_project(probe, config.project_id)

        started_ns = ns_from_datetime(now())
        if exported_ns > started_ns:
            raise _fail("export-after-capture", "--export-finished-at is later than now")
        margin_ns = args.window_margin_seconds * 10**9
        readbacks, complete, page_count = [], True, 0
        for trace_id in sorted(traces):
            start, end = trace_window(traces[trace_id], margin_ns, started_ns)
            params = {
                "traceId": trace_id,
                "fields": FIELDS,
                "fromStartTime": start,
                "toStartTime": end,
                "limit": args.limit,
            }
            pages, walked_all = client.cursor_pages(OBSERVATIONS_PATH, params, args.max_pages)
            complete = complete and walked_all
            page_count += len(pages)
            readbacks.append({"trace_id": trace_id, "pages": pages})
        finished = now()

        receipt = {
            "schema_version": 1,
            "receipt_kind": "otlp-v2-readback",
            "context": {
                "project_id": project_id,
                "export_finished_at": iso_from_ns(-(-exported_ns // NS_PER_MS) * NS_PER_MS),
                "readback_finished_at": iso_from_ns(ns_from_datetime(finished)),
                "capture_complete": complete,
            },
            "capture": {
                "tool": "capture-readbacks.py",
                "readback_started_at": iso_from_ns(started_ns),
                "export_finished_at_source": exported_source,
                "auth": probe["auth"],
                "max_pages": args.max_pages,
                "http_requests": client.request_count,
            },
            "otlp_request": batch,
            "readbacks": readbacks,
        }
        if export_http is not None:
            receipt["export_http"] = export_http
        text = json.dumps(receipt, indent=2, sort_keys=False) + "\n"
        write_private(out, text, args.force)
    except LangfuseApiError as exc:
        return emit_error(exc)
    summary = {
        "status": "captured",
        "out": str(out),
        "traces": len(traces),
        "pages": page_count,
        "http_requests": client.request_count,
        "capture_complete": complete,
        "export_http": "included" if export_http is not None else "absent",
    }
    if len(text.encode("utf-8")) > INPUT_LIMIT:
        summary["warning"] = "receipt-exceeds-analyzer-2MiB-limit; split the batch"
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
