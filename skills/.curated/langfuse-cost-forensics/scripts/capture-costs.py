#!/usr/bin/env python3
"""Capture a Langfuse Observations API v2 cost receipt for inspect-costs.py (read-only).

Runs an access probe (GET /api/public/projects) first and stops with a fixed error code if the
key cannot read. Then walks GET /api/public/v2/observations for one explicit, closed, past time
window and writes the receipt described in references/receipt-contract.md to --out (mode 0600).

Only GET requests are sent. Credentials come from LANGFUSE_BASE_URL, LANGFUSE_PUBLIC_KEY and
LANGFUSE_SECRET_KEY and are never printed or written. The Metrics API is not called.

Exit codes: 0 captured (or probe passed), 2 error (a fixed, secret-free JSON code on stdout).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

from langfuse_api import Client, Config, LangfuseApiError, emit_error  # noqa: E402

OBSERVATIONS_PATH = "/api/public/v2/observations"
# core: id, traceId, projectId, startTime, endTime, type; model: model name;
# usage: totalCost, usageDetails, costDetails. io and metadata are deliberately not fetched.
FIELD_GROUPS = "core,basic,model,usage"
MAX_WINDOW = dt.timedelta(days=366)
# inspect-costs.py accepts at most 100 pages, 1,000 rows per page, 10,000 rows and 2 MiB.
ANALYZER_MAX_PAGES = 100
ANALYZER_MAX_ROWS = 10_000
ANALYZER_MAX_BYTES = 2 * 1024 * 1024
TYPE_PATTERN = re.compile(r"[A-Z][A-Z_]{1,31}")


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_instant(value: str, flag: str) -> dt.datetime:
    try:
        parsed = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise LangfuseApiError("invalid-window", f"{flag} must be ISO-8601, e.g. 2026-11-01T00:00:00Z") from None
    if parsed.tzinfo is None:
        raise LangfuseApiError("invalid-window", f"{flag} needs a timezone (Z or +hh:mm)")
    return parsed.astimezone(dt.timezone.utc)


def check_window(start: dt.datetime, end: dt.datetime, now: dt.datetime) -> None:
    if start >= end:
        raise LangfuseApiError("invalid-window", "--from must be earlier than --to")
    if end - start > MAX_WINDOW:
        raise LangfuseApiError("invalid-window", "the window may span at most 366 days")
    if end > now:
        raise LangfuseApiError("future-window", "--to is in the future; recorded cost for it is not final")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe-only", action="store_true", help="run the access probe and stop")
    parser.add_argument("--from", dest="start", help="window start, inclusive (ISO-8601 with timezone)")
    parser.add_argument("--to", dest="end", help="window end, exclusive (ISO-8601 with timezone, not in the future)")
    parser.add_argument("--out", help="receipt path to write (created with mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing --out file")
    parser.add_argument("--environment", help="only this Langfuse environment")
    parser.add_argument("--name", help="only observations with this name")
    parser.add_argument("--type", dest="obs_type", help="only this observation type, e.g. GENERATION")
    parser.add_argument("--user-id", help="only this userId")
    parser.add_argument("--session-id", help="only this sessionId")
    parser.add_argument("--limit", type=int, default=100, help="rows per page, 1-1000 (default 100)")
    parser.add_argument("--max-pages", type=int, default=20, help="page budget, 1-100 (default 20)")
    return parser


def resolve_project(probe: dict[str, Any], configured: str) -> str:
    ids = [p["id"] for p in probe["projects"] if isinstance(p.get("id"), str) and p["id"]]
    if configured:
        if configured not in ids:
            raise LangfuseApiError("project-not-visible", "LANGFUSE_PROJECT_ID is not a project this key can read")
        return configured
    if len(ids) != 1:
        raise LangfuseApiError(
            "ambiguous-project", f"the key sees {len(ids)} projects; set LANGFUSE_PROJECT_ID to the one to audit"
        )
    return ids[0]


def write_private(path: Path, data: bytes, force: bool) -> None:
    if path.exists() or path.is_symlink():
        if not force:
            raise LangfuseApiError("output-exists", "choose a new --out path or pass --force")
        if not path.is_file() or path.is_symlink():
            raise LangfuseApiError("output-not-regular-file", "--out must be a regular file path")
        path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError as exc:
        raise LangfuseApiError("output-not-writable", type(exc).__name__) from None
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
    os.chmod(path, 0o600)


def main(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    transport: Callable | None = None,
    sleep: Callable[[float], None] | None = None,
    clock: Callable[[], dt.datetime] = utc_now,
) -> int:
    args = build_parser().parse_args(argv)
    try:
        start = end = out = None  # set below unless --probe-only
        if not args.probe_only:
            if not args.start or not args.end:
                raise LangfuseApiError("open-window", "--from and --to are both required")
            if not args.out:
                raise LangfuseApiError("missing-output", "--out is required")
            start = parse_instant(args.start, "--from")
            end = parse_instant(args.end, "--to")
            check_window(start, end, clock())
            if not 1 <= args.limit <= 1000:
                raise LangfuseApiError("invalid-limit", "--limit must be 1-1000")
            if not 1 <= args.max_pages <= ANALYZER_MAX_PAGES:
                raise LangfuseApiError("invalid-max-pages", "--max-pages must be 1-100")
            if args.limit * args.max_pages > ANALYZER_MAX_ROWS:
                raise LangfuseApiError("page-budget-too-large", "--limit x --max-pages may not exceed 10000 rows")
            if args.obs_type is not None and not TYPE_PATTERN.fullmatch(args.obs_type):
                raise LangfuseApiError("invalid-type", "use an observation type such as GENERATION or EMBEDDING")
            out = Path(args.out)
            if out.exists() and not args.force:
                raise LangfuseApiError("output-exists", "choose a new --out path or pass --force")

        config = Config.from_env(env)
        kwargs: dict[str, Any] = {}
        if transport is not None:
            kwargs["transport"] = transport
        if sleep is not None:
            kwargs["sleep"] = sleep
        client = Client(config, **kwargs)

        collection_started = clock()
        probe = client.probe()
        project_id = resolve_project(probe, config.project_id)
        if args.probe_only:
            print(
                json.dumps(
                    {
                        "probe": "ok",
                        "auth": probe["auth"],
                        "projects_visible": len(probe["projects"]),
                        "project_id": project_id,
                    },
                    sort_keys=True,
                )
            )
            return 0

        params: dict[str, Any] = {
            "fields": FIELD_GROUPS,
            "limit": args.limit,
            "fromStartTime": iso(start),
            "toStartTime": iso(end),
        }
        for key, value in (
            ("environment", args.environment),
            ("name", args.name),
            ("type", args.obs_type),
            ("userId", args.user_id),
            ("sessionId", args.session_id),
        ):
            if value is not None:
                params[key] = value
        pages, complete = client.cursor_pages(OBSERVATIONS_PATH, params, args.max_pages)
        collection_finished = clock()
        for page in pages:
            response = page["response"]
            if (
                not isinstance(response, dict)
                or not isinstance(response.get("data"), list)
                or not isinstance(response.get("meta"), dict)
            ):
                raise LangfuseApiError("unexpected-response-shape", OBSERVATIONS_PATH)

        receipt = {
            "schema_version": 1,
            "receipt_kind": "observations-v2",
            "context": {
                "project_id": project_id,
                "from_start_time": iso(start),
                "to_start_time": iso(end),
                "collection_started_at": iso(collection_started),
                "collection_finished_at": iso(collection_finished),
                "collection_complete": complete,
            },
            "capture": {
                "script": "capture-costs.py",
                "host": config.base_url.split("://", 1)[-1].split("/", 1)[0],
                "auth": client.auth_used,
                "requests": client.request_count,
                "max_pages": args.max_pages,
                "truncated_by_max_pages": not complete,
            },
            "pages": pages,
        }
        data = (json.dumps(receipt, indent=1, sort_keys=False) + "\n").encode("utf-8")
        write_private(Path(args.out), data, args.force)
    except LangfuseApiError as exc:
        return emit_error(exc)

    rows = sum(len(page["response"]["data"]) for page in pages)
    print(
        json.dumps(
            {
                "status": "captured" if complete else "captured-incomplete",
                "out": str(args.out),
                "pages": len(pages),
                "rows": rows,
                "collection_complete": complete,
                "requests": client.request_count,
                "receipt_bytes": len(data),
                "fits_analyzer_input_limit": len(data) <= ANALYZER_MAX_BYTES,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
