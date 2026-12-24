#!/usr/bin/env python3
"""Capture a Langfuse observation boundary receipt with read-only public API calls.

Step 1 probes access (GET /api/public/projects) and stops with a fixed error code when the
key pair cannot read. Step 2 walks GET /api/public/v2/observations for one explicit time
window, keeps every page's request and native response, and writes the receipt that
``audit-boundary.py`` reads.

The receipt holds RAW observation payloads (input, output and metadata when those field groups
are requested). It is written with mode 0600 and never printed. Only counts reach stdout.

Exit codes: 0 receipt written (check ``collection_complete``) or probe passed; 2 error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

from langfuse_api import Client, Config, LangfuseApiError, emit_error  # noqa: E402

OBSERVATIONS_PATH = "/api/public/v2/observations"
PROJECTS_PATH = "/api/public/projects"
FIELD_GROUPS = {"core", "basic", "time", "io", "metadata", "model", "usage", "prompt", "metrics", "trace_context"}
DEFAULT_FIELDS = "core,basic,io,metadata"
COVERAGE_KEYS = ("access_permissions", "dataset_items", "audit_logs", "external_copies", "retention_execution")
POLICY_KEYS = {"project_id", "review_ref", "maximum_age_seconds", "maximum_retention_days", "allowed_field_paths"}
# Mirror audit-boundary.py's bounds so every written receipt can be audited.
RECEIPT_LIMIT_BYTES = 2 * 1024 * 1024
MAX_PAGES = 100
MAX_ROWS = 10000
MAX_LEAVES = 50000
MAX_WINDOW = dt.timedelta(days=90)
SIDE_FILE_LIMIT = 256 * 1024
RAW_WARNING = (
    "The receipt contains RAW Langfuse observation payloads (prompts, completions, metadata). "
    "Keep it private, do not commit or share it, and delete it when the review ends."
)


def fail(code: str, hint: str = "") -> int:
    return emit_error(LangfuseApiError(code, hint))


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def parse_time(value: str, name: str) -> dt.datetime:
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise LangfuseApiError("invalid-window", f"{name} must be ISO 8601, e.g. 2026-12-01T00:00:00Z") from None
    if parsed.tzinfo is None:
        raise LangfuseApiError("invalid-window", f"{name} needs a timezone, e.g. a trailing Z")
    return parsed


def read_json(path: str, code: str) -> Any:
    try:
        with open(path, "rb") as source:
            raw = source.read(SIDE_FILE_LIMIT + 1)
        if len(raw) > SIDE_FILE_LIMIT:
            raise LangfuseApiError(code, f"{path} is larger than {SIDE_FILE_LIMIT} bytes")
        return json.loads(raw)
    except (OSError, ValueError):
        raise LangfuseApiError(code, f"cannot read JSON from {path}") from None


def load_policy(path: str) -> dict[str, Any]:
    policy = read_json(path, "invalid-policy-file")
    if not isinstance(policy, dict) or not POLICY_KEYS <= set(policy):
        raise LangfuseApiError("invalid-policy-file", "policy needs " + ", ".join(sorted(POLICY_KEYS)))
    if not isinstance(policy["allowed_field_paths"], list) or not policy["allowed_field_paths"]:
        raise LangfuseApiError("invalid-policy-file", "allowed_field_paths must be a non-empty list")
    return policy


def load_coverage(path: str | None) -> dict[str, str]:
    if path is None:
        return {}
    reviews = read_json(path, "invalid-coverage-file")
    if not isinstance(reviews, dict) or not set(reviews) <= set(COVERAGE_KEYS):
        raise LangfuseApiError("invalid-coverage-file", "allowed keys: " + ", ".join(COVERAGE_KEYS))
    if not all(isinstance(v, str) and v.strip() for v in reviews.values()):
        raise LangfuseApiError("invalid-coverage-file", "each review reference must be a non-empty string")
    return reviews


def count_leaves(value: Any) -> int:
    if isinstance(value, dict) and value:
        return sum(count_leaves(item) for item in value.values())
    if isinstance(value, list) and value:
        return sum(count_leaves(item) for item in value)
    return 1


def serialize(receipt: dict[str, Any]) -> bytes:
    return json.dumps(receipt, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def write_private(path: Path, data: bytes, force: bool) -> None:
    flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | (os.O_TRUNC if force else os.O_EXCL)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise LangfuseApiError("output-exists", "pass --force to overwrite") from None
    except OSError:
        raise LangfuseApiError("output-unwritable", str(path)) from None
    with os.fdopen(descriptor, "wb") as target:
        os.fchmod(target.fileno(), 0o600)
        target.write(data)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe-only", action="store_true", help="run the access probe and stop")
    parser.add_argument("--from", dest="start", help="inclusive window start (ISO 8601 with timezone)")
    parser.add_argument("--to", dest="end", help="exclusive window end (ISO 8601, not in the future)")
    parser.add_argument("--policy", help="reviewed field policy JSON (see references/receipt-contract.md)")
    parser.add_argument("--coverage-reviews", help="optional JSON of private coverage review references")
    parser.add_argument("--trace-id", help="optional: restrict the selection to one trace")
    parser.add_argument("--fields", default=DEFAULT_FIELDS, help=f"field groups (default {DEFAULT_FIELDS})")
    parser.add_argument("--limit", type=int, default=100, help="rows per page, 1-1000 (default 100)")
    parser.add_argument("--max-pages", type=int, default=5, help=f"page cap, 1-{MAX_PAGES} (default 5)")
    parser.add_argument("--out", help="receipt path; written with mode 0600")
    parser.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    return parser.parse_args(argv)


def run(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    transport: Callable | None = None,
    sleep: Callable[[float], None] | None = None,
    now: Callable[[], dt.datetime] | None = None,
) -> int:
    args = parse_args(argv)
    clock = now or (lambda: dt.datetime.now(dt.timezone.utc))
    try:
        # Validate every local input before the first network call.
        start = end = groups = policy = coverage = out = None  # set below unless --probe-only
        if not args.probe_only:
            missing = [
                flag
                for flag, value in (
                    ("--from", args.start),
                    ("--to", args.end),
                    ("--policy", args.policy),
                    ("--out", args.out),
                )
                if not value
            ]
            if missing:
                raise LangfuseApiError("missing-argument", "capture needs " + ", ".join(missing))
            start, end = parse_time(args.start, "--from"), parse_time(args.end, "--to")
            if not start < end or end - start > MAX_WINDOW:
                raise LangfuseApiError("invalid-window", "need --from < --to and a window of at most 90 days")
            if end > clock():
                raise LangfuseApiError("invalid-window", "--to is in the future; pick a closed window")
            groups = [g.strip() for g in args.fields.split(",") if g.strip()]
            if "core" not in groups or not set(groups) <= FIELD_GROUPS:
                raise LangfuseApiError(
                    "invalid-fields", "include core; known groups: " + ",".join(sorted(FIELD_GROUPS))
                )
            if not 1 <= args.limit <= 1000 or not 1 <= args.max_pages <= MAX_PAGES:
                raise LangfuseApiError("invalid-paging", f"--limit 1-1000 and --max-pages 1-{MAX_PAGES}")
            policy = load_policy(args.policy)
            coverage = load_coverage(args.coverage_reviews)
            out = Path(args.out)
            if out.exists() and not args.force:
                raise LangfuseApiError("output-exists", "pass --force to overwrite")

        options = {}
        if transport is not None:
            options["transport"] = transport
        if sleep is not None:
            options["sleep"] = sleep
        client = Client(Config.from_env(env), **options)

        # Step 1: access probe. Stops with the exact failure code before any capture.
        probe = client.probe()
        if args.probe_only:
            print(
                json.dumps(
                    {
                        "status": "probe-ok",
                        "auth": probe["auth"],
                        "project_count": len(probe["projects"]),
                        "projects": probe["projects"],
                    },
                    sort_keys=True,
                )
            )
            return 0
        started = clock()
        project_lookup = client.get(PROJECTS_PATH)
        visible = project_lookup.get("data") if isinstance(project_lookup, dict) else None
        if not isinstance(visible, list) or len(visible) != 1 or not isinstance(visible[0], dict):
            raise LangfuseApiError(
                "ambiguous-project-lookup", "use a project-scoped API key that sees exactly one project"
            )
        project_id = visible[0].get("id")
        if project_id != policy["project_id"]:
            raise LangfuseApiError("policy-project-mismatch", "the key's project is not the policy's project_id")

        # Step 2: cursor walk over one fixed query.
        params: dict[str, Any] = {
            "fields": ",".join(groups),
            "limit": args.limit,
            "fromStartTime": iso(start),
            "toStartTime": iso(end),
        }
        if args.trace_id:
            params["traceId"] = args.trace_id
        receipt: dict[str, Any] = {
            "schema_version": 1,
            "receipt_kind": "observation-boundary-review",
            "context": {
                "project_id": project_id,
                "reviewed_at": "",
                "captured_at": iso(started),
                "from_start_time": iso(start),
                "to_start_time": iso(end),
                "collection_complete": False,
            },
            "policy": policy,
            "project_lookup": project_lookup,
            "coverage_reviews": coverage,
            "capture": {
                "tool": "capture-boundary.py",
                "base_url": client.config.base_url,
                "auth": client.auth_used,
                "contains_raw_payloads": True,
                "max_pages": args.max_pages,
                "stop_reason": "",
            },
            "pages": [],
        }
        rows = leaves = 0
        request = dict(params)
        stop_reason = "max-pages"
        for _ in range(args.max_pages):
            response = client.get(OBSERVATIONS_PATH, request)
            if not isinstance(response, dict) or not isinstance(response.get("data"), list):
                raise LangfuseApiError("unexpected-response-shape", OBSERVATIONS_PATH)
            page = {"request": dict(request), "response": response}
            receipt["pages"].append(page)
            rows += len(response["data"])
            leaves += count_leaves(response)
            if len(serialize(receipt)) > RECEIPT_LIMIT_BYTES - 4096 or rows > MAX_ROWS or leaves > MAX_LEAVES:
                receipt["pages"].pop()
                rows -= len(response["data"])
                if not receipt["pages"]:
                    raise LangfuseApiError("page-exceeds-receipt-limit", "lower --limit or drop the io/metadata groups")
                stop_reason = "receipt-bound"
                break
            cursor = (response.get("meta") or {}).get("cursor")
            if not cursor:
                stop_reason = "cursor-exhausted"
                break
            request = dict(params, cursor=cursor)

        finished = clock()
        complete = stop_reason == "cursor-exhausted"
        receipt["context"].update(reviewed_at=iso(finished), collection_complete=complete)
        receipt["capture"].update(
            stop_reason=stop_reason, finished_at=iso(finished), request_count=client.request_count
        )
        write_private(out, serialize(receipt), args.force)
    except LangfuseApiError as exc:
        return emit_error(exc)

    retention_present = "retentionDays" in visible[0]
    summary = {
        "status": "captured",
        "out": str(out),
        "page_count": len(receipt["pages"]),
        "observation_count": rows,
        "collection_complete": complete,
        "stop_reason": stop_reason,
        "fields": params["fields"],
        "retention_field_present": retention_present,
        "coverage_reviews_supplied": sorted(coverage),
        "warning": RAW_WARNING,
    }
    if not retention_present:
        summary["note"] = "projects response has no retentionDays; the audit reports retention as not established"
    print(json.dumps(summary, indent=2))
    return 0


def main() -> int:
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
