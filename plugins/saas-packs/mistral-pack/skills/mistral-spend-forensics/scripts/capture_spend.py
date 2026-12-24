#!/usr/bin/env python3
"""Probe access and capture Mistral spend evidence for one closed calendar month (read-only).

Step 1 (probe): GET /v1/models with the standard key and, when an admin key is set, GET
/v1/admin/usage for the month. Stops with a fixed code when the evidence path cannot be read.
Step 2 (capture, Enterprise only): GET /v1/admin/usage for the Organization and for each
--workspace-id given, and GET /v1/admin/spend-limit. Without an admin key the receipt records the
non-Enterprise path (probe facts only); spend is then estimated from application logs.

Only GET requests are sent, through the bundled mistral_api client. Keys come from MISTRAL_API_KEY
and MISTRAL_ADMIN_API_KEY and are never printed or written. The receipt is written with mode 0600
and never overwrites an existing file unless --force is given.

--fixtures DIR replays captured responses offline (named by mistral_api.fixture_name); no key is
needed or sent.

Exit codes: 0 probe passed or receipt written (check collection_complete); 2 stopped, with a fixed
secret-free JSON code on stdout.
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

import mistral_api as api  # noqa: E402

USAGE_PATH = "/v1/admin/usage"
SPEND_LIMIT_PATH = "/v1/admin/spend-limit"
MAX_WORKSPACES = 50
WORKSPACE_PATTERN = re.compile(r"^[A-Za-z0-9._:\-]{1,80}$")
NOT_READ = [
    "beta billing reads /v1/billing/* (research question 2 open: not used as evidence)",
    "Studio console and Admin Panel views (UI only)",
]


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def month_bounds(year: int, month: int) -> tuple[dt.datetime, dt.datetime]:
    if not (1 <= month <= 12) or not (2000 <= year <= 2100):
        raise api.MistralApiError("invalid_period", "--month 1-12 and --year 2000-2100")
    start = dt.datetime(year, month, 1, tzinfo=dt.timezone.utc)
    end = dt.datetime(year + (month == 12), 1 if month == 12 else month + 1, 1, tzinfo=dt.timezone.utc)
    return start, end


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe-only", action="store_true", help="run the access probe and stop")
    parser.add_argument("--month", type=int, help="calendar month 1-12 (default for --probe-only: current month)")
    parser.add_argument("--year", type=int, help="four-digit year (default for --probe-only: current year)")
    parser.add_argument(
        "--workspace-id", action="append", default=[], help="also read usage for this Workspace (repeatable)"
    )
    parser.add_argument("--out", help="receipt path to write (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing --out file")
    parser.add_argument("--fixtures", help="offline: answer GETs from capture files in this directory")
    return parser


def write_private(path: Path, data: bytes, force: bool) -> None:
    if path.exists() or path.is_symlink():
        if not force:
            raise api.MistralApiError("output_exists", "choose a new --out path or pass --force")
        if path.is_symlink() or not path.is_file():
            raise api.MistralApiError("output_not_regular_file", "--out must be a regular file path")
        path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError as exc:
        raise api.MistralApiError("output_not_writable", type(exc).__name__) from None
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
    os.chmod(path, 0o600)


def evidence_path(client: api.Client, probe: dict[str, Any]) -> str:
    """Decide the path, or raise with the named missing piece."""
    admin = probe.get("admin") or {}
    admin_state = admin.get("state")
    admin_attempted = client.config.has_admin_key or (client.offline and admin_state not in (None, "fixture_missing"))
    if admin_attempted:
        if admin_state != "ok":
            raise api.MistralApiError(admin_state or "admin_probe_failed", "the admin key cannot read /v1/admin/usage")
        return "enterprise_admin"
    standard_state = (probe.get("standard") or {}).get("state")
    if standard_state != "ok":
        hint = "no key to probe; run render_report.py on application logs for estimates only"
        if standard_state != "missing_api_key":
            hint = "the standard key failed its probe; fix it, or run render_report.py on logs for estimates only"
        raise api.MistralApiError(standard_state or "probe_failed", hint)
    return "non_enterprise"


def main(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    transport: Callable | None = None,
    sleep: Callable[[float], None] | None = None,
    clock: Callable[[], dt.datetime] = utc_now,
) -> int:
    args = build_parser().parse_args(argv)
    try:
        now = clock()
        if args.fixtures:
            client = api.Client.from_fixtures(args.fixtures)
        else:
            kwargs: dict[str, Any] = {}
            if transport is not None:
                kwargs["transport"] = transport
            if sleep is not None:
                kwargs["sleep"] = sleep
            client = api.Client.from_env(env, **kwargs)
        year = args.year if args.year is not None else now.year
        month = args.month if args.month is not None else now.month
        start, end = month_bounds(year, month)
        params = {"month": month, "year": year}
        probe = client.probe(admin_path=USAGE_PATH, admin_params=params)
        if args.probe_only:
            path = evidence_path(client, probe)
            print(json.dumps({"probe": "ok", "path": path, "result": probe}, sort_keys=True))
            return 0
        if args.year is None or args.month is None:
            raise api.MistralApiError("period_missing", "give --month and --year for a capture")
        if end > now:
            raise api.MistralApiError("month_not_closed", "the month has not ended; its spend is not final")
        if not args.out:
            raise api.MistralApiError("output_missing", "give --out for the receipt")
        if len(args.workspace_id) > MAX_WORKSPACES:
            raise api.MistralApiError("too_many_workspaces", f"at most {MAX_WORKSPACES} --workspace-id values")
        workspaces = list(args.workspace_id)
        if not all(WORKSPACE_PATTERN.match(w) for w in workspaces):
            raise api.MistralApiError("invalid_workspace_id", "use the plain Workspace ID (letters, digits, . _ : -)")
        path = evidence_path(client, probe)
        started = clock()
        requests: list[dict[str, Any]] = [
            {"path": "/v1/models", "params": {}, "outcome": probe["standard"]["state"], "purpose": "probe"},
            {
                "path": USAGE_PATH,
                "params": params,
                "outcome": (probe.get("admin") or {}).get("state"),
                "purpose": "probe",
            },
        ]
        admin_usage: dict[str, Any] | None = None
        spend_limit: Any = None
        complete = True
        plan = ["probe GET /v1/models", f"probe GET {USAGE_PATH}"]
        if path == "enterprise_admin":
            plan += [f"GET {USAGE_PATH} organization"] + [f"GET {USAGE_PATH} workspace {w}" for w in workspaces]
            plan.append(f"GET {SPEND_LIMIT_PATH}")
            response = client.get_response(USAGE_PATH, params)
            requests.append({"path": USAGE_PATH, "params": params, "outcome": "ok", "rate_limit": response.rate_limit})
            admin_usage = {"organization": response.data, "workspaces": {}}
            for workspace in workspaces:
                ws_params = dict(params, workspace_id=workspace)
                try:
                    ws_response = client.get_response(USAGE_PATH, ws_params)
                    admin_usage["workspaces"][workspace] = ws_response.data
                    requests.append(
                        {"path": USAGE_PATH, "params": ws_params, "outcome": "ok", "rate_limit": ws_response.rate_limit}
                    )
                except api.MistralApiError as exc:
                    complete = False
                    requests.append(
                        {"path": USAGE_PATH, "params": ws_params, "outcome": exc.code, "status": exc.status}
                    )
            try:
                limit = client.get_response(SPEND_LIMIT_PATH)
                spend_limit = limit.data
                requests.append(
                    {"path": SPEND_LIMIT_PATH, "params": {}, "outcome": "ok", "rate_limit": limit.rate_limit}
                )
            except api.MistralApiError as exc:
                complete = False
                requests.append({"path": SPEND_LIMIT_PATH, "params": {}, "outcome": exc.code, "status": exc.status})
        finished = clock()
        receipt = {
            "schema_version": 1,
            "receipt_kind": "mistral-spend-capture",
            "context": {
                "host": api.base_host(client.config),
                "offline": client.offline,
                "year": year,
                "month": month,
                "window": {"start": iso(start), "end_exclusive": iso(end)},
                "path": path,
                "proven_live": False,
                "capture_plan": plan,
                "collection_started_at": iso(started),
                "collection_finished_at": iso(finished),
                "collection_complete": complete,
                "request_count": client.request_count,
            },
            "probe": probe,
            "requests": requests,
            "admin_usage": admin_usage,
            "admin_spend_limit": spend_limit,
            "not_read": NOT_READ,
        }
        data = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")
        write_private(Path(args.out), data, args.force)
    except api.MistralApiError as exc:
        return api.emit_error(exc)
    print(
        json.dumps(
            {
                "captured": True,
                "path": path,
                "collection_complete": complete,
                "requests": client.request_count,
                "out": Path(args.out).name,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
