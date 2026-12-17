#!/usr/bin/env python3
"""Capture Mistral batch-job and file state into a private, allowlist-built receipt (read-only).

Step 1 probes the key with GET /v1/models and stops with the named missing piece. Step 2 walks
GET /v1/batch/jobs and GET /v1/files page by page (bounded), reads GET /v1/batch/jobs/{id} for
active jobs whose list entry carries no timeout_hours, optionally counts the beta conversations and
libraries lists, and writes the receipt that render_report.py reads.

The receipt keeps only allowlisted fields: no file names (hashed), no job metadata (presence only),
no file content, no key. It is written with mode 0600 and never printed; stdout carries counts.

Offline: --fixtures DIR replays captures named by mistral_api.fixture_name through the same client,
and --as-of pins the snapshot time (allowed only with --fixtures).

Exit codes: 0 receipt written (check collection_complete) or probe passed; 2 error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mistral_api as api  # noqa: E402
from reconciler_common import (  # noqa: E402
    ACTIVE_STATUSES,
    RECEIPT_KIND,
    RECEIPT_VERSION,
    ReconcilerError,
    emit,
    iso,
    parse_iso,
    safe_endpoint,
    safe_id,
    safe_int,
    safe_status,
    safe_word,
    short_hash,
    to_epoch,
)

JOBS_PATH = "/v1/batch/jobs"
FILES_PATH = "/v1/files"
BETA_PATHS = {"conversations": "/v1/conversations", "libraries": "/v1/libraries"}
MAX_PAGES = 100
MAX_PAGE_SIZE = 100
MAX_DETAIL_READS = 50
SCOPE_NOTE = "A Studio API key sees one Workspace: jobs and files in other Workspaces are not in this receipt."


def job_record(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict) or safe_id(raw.get("id")) is None:
        return None
    inputs = raw.get("input_files") if isinstance(raw.get("input_files"), list) else []
    return {
        "id": raw["id"],
        "status": safe_status(raw.get("status")),
        "model": safe_id(raw.get("model")),
        "endpoint": safe_endpoint(raw.get("endpoint")),
        "created_at": to_epoch(raw.get("created_at")),
        "started_at": to_epoch(raw.get("started_at")),
        "completed_at": to_epoch(raw.get("completed_at")),
        "total_requests": safe_int(raw.get("total_requests")),
        "succeeded_requests": safe_int(raw.get("succeeded_requests")),
        "failed_requests": safe_int(raw.get("failed_requests")),
        "completed_requests": safe_int(raw.get("completed_requests")),
        "input_files": [i for i in (safe_id(v) for v in inputs) if i],
        "output_file": safe_id(raw.get("output_file")),
        "error_file": safe_id(raw.get("error_file")),
        "timeout_hours": safe_int(raw.get("timeout_hours")),
        "metadata_present": bool(raw.get("metadata")),
    }


def file_record(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict) or safe_id(raw.get("id")) is None:
        return None
    size = safe_int(raw.get("bytes"))
    if size is None:
        size = safe_int(raw.get("size_bytes"))
    if "expiry" not in raw and "expires_at" not in raw:
        expiry_observed = "absent"
    elif raw.get("expiry") is None and raw.get("expires_at") is None:
        expiry_observed = "null"
    else:
        expiry_observed = "set"
    name = raw.get("filename")
    return {
        "id": raw["id"],
        "purpose": safe_word(raw.get("purpose")),
        "source": safe_word(raw.get("source")),
        "bytes": size,
        "created_at": to_epoch(raw.get("created_at")),
        "expiry_hours": safe_int(raw.get("expiry")),
        "expires_at": to_epoch(raw.get("expires_at")),
        "expiry_observed": expiry_observed,
        "visibility": safe_word(raw.get("visibility")),
        "filename_sha256_16": short_hash(name) if isinstance(name, str) else None,
    }


def walk(
    client: api.Client, path: str, params: dict[str, Any], max_pages: int, page_size: int, log: list[dict[str, Any]]
) -> tuple[list[Any], bool, int]:
    """Page through a list endpoint, logging each request; returns (items, complete, pages_read)."""
    items: list[Any] = []
    for page in range(max_pages):
        request = dict(params, page=page, page_size=page_size)
        try:
            response = client.get_response(path, request)
        except api.MistralApiError as exc:
            log.append(
                {"path": path, "params": request, "status": exc.status, "error": exc.code, "rate_limit": exc.rate_limit}
            )
            raise
        log.append({"path": path, "params": request, "status": response.status, "rate_limit": response.rate_limit})
        page_items = api.list_items(response.data)
        items.extend(page_items)
        total = _reported_total(response.data)
        short_of_total = total is not None and len(items) < total
        if short_of_total and page_items:
            # A short page is not the end while the server reports more items (it may cap page_size).
            continue
        if api._last_page(response.data, page_items, len(items), page_size, page, 0):
            return items, not short_of_total, page + 1
    return items, False, max_pages


def _reported_total(data: Any) -> int | None:
    """The list response's ``total`` when it is an integer, else None."""
    total = data.get("total") if isinstance(data, dict) else None
    return total if isinstance(total, int) and not isinstance(total, bool) else None


def serialize(receipt: dict[str, Any]) -> bytes:
    return json.dumps(receipt, separators=(",", ":"), sort_keys=True).encode("utf-8")


def write_private(path: Path, data: bytes, force: bool) -> None:
    flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | (os.O_TRUNC if force else os.O_EXCL)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise ReconcilerError("output_exists", "pass --force to overwrite") from None
    except OSError:
        raise ReconcilerError("output_unwritable", str(path)) from None
    with os.fdopen(descriptor, "wb") as target:
        os.fchmod(target.fileno(), 0o600)
        target.write(data)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe-only", action="store_true", help="run the key probe and stop")
    parser.add_argument("--out", help="receipt path; written with mode 0600")
    parser.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    parser.add_argument("--fixtures", help="offline: directory of captures named by mistral_api.fixture_name")
    parser.add_argument("--as-of", help="snapshot time for offline fixtures (ISO 8601 with timezone)")
    parser.add_argument("--created-after", help="only jobs created after this time (sent as created_after)")
    parser.add_argument("--max-pages", type=int, default=20, help=f"page cap per list, 1-{MAX_PAGES} (default 20)")
    parser.add_argument("--page-size", type=int, default=100, help=f"items per page, 1-{MAX_PAGE_SIZE} (default 100)")
    parser.add_argument(
        "--include-beta", action="store_true", help="also count the beta conversations and libraries lists"
    )
    parser.add_argument("--no-job-details", action="store_true", help="skip GET /v1/batch/jobs/{id} for active jobs")
    return parser.parse_args(argv)


def run(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    transport: Callable | None = None,
    sleep: Callable[[float], None] | None = None,
    now: Callable[[], dt.datetime] | None = None,
) -> int:
    clock = now or (lambda: dt.datetime.now(dt.timezone.utc))
    try:
        args = parse_args(argv)
        # Validate every local input before the first request.
        if not args.probe_only and not args.out:
            raise ReconcilerError("missing_argument", "capture needs --out (or pass --probe-only)")
        if not 1 <= args.max_pages <= MAX_PAGES or not 1 <= args.page_size <= MAX_PAGE_SIZE:
            raise ReconcilerError("invalid_paging", f"--max-pages 1-{MAX_PAGES} and --page-size 1-{MAX_PAGE_SIZE}")
        if args.as_of and not args.fixtures:
            raise ReconcilerError("as_of_needs_fixtures", "a live capture is stamped with its own collection time")
        as_of = parse_iso(args.as_of, "--as-of") if args.as_of else None
        if args.fixtures and as_of is None and not args.probe_only:
            raise ReconcilerError("missing_argument", "--fixtures needs --as-of so job ages are reproducible")
        created_after = parse_iso(args.created_after, "--created-after") if args.created_after else None
        out = Path(args.out) if args.out else None
        if out is not None and out.exists() and not args.force:
            raise ReconcilerError("output_exists", "pass --force to overwrite")

        if args.fixtures:
            client = api.Client.from_fixtures(args.fixtures)
        else:
            options: dict[str, Any] = {}
            if transport is not None:
                options["transport"] = transport
            if sleep is not None:
                options["sleep"] = sleep
            client = api.Client.from_env(env, **options)

        # Step 1: probe. Stop with the named missing piece.
        probe = client.probe()
        if not probe["ok"]:
            print(json.dumps({"status": "probe_failed", "probe": probe}, sort_keys=True))
            return 2
        if args.probe_only:
            print(json.dumps({"status": "probe_ok", "probe": probe}, sort_keys=True))
            return 0

        # Step 2: capture.
        started = clock()
        log: list[dict[str, Any]] = []
        job_params: dict[str, Any] = {}
        if created_after is not None:
            job_params["created_after"] = iso(int(created_after.timestamp()))
        raw_jobs, jobs_complete, jobs_pages = walk(client, JOBS_PATH, job_params, args.max_pages, args.page_size, log)
        raw_files, files_complete, files_pages = walk(client, FILES_PATH, {}, args.max_pages, args.page_size, log)
        jobs = [j for j in (job_record(r) for r in raw_jobs) if j]
        files = [f for f in (file_record(r) for r in raw_files) if f]

        details: dict[str, Any] = {}
        detail_errors: dict[str, str] = {}
        if not args.no_job_details:
            wanted = [j["id"] for j in jobs if j["status"] in ACTIVE_STATUSES and j["timeout_hours"] is None]
            for job_id in wanted[:MAX_DETAIL_READS]:
                path = f"{JOBS_PATH}/{api.path_segment(job_id)}"
                try:
                    response = client.get_response(path)
                    log.append(
                        {"path": path, "params": {}, "status": response.status, "rate_limit": response.rate_limit}
                    )
                    record = job_record(response.data)
                    if record:
                        details[job_id] = {"timeout_hours": record["timeout_hours"], "status": record["status"]}
                except api.MistralApiError as exc:
                    log.append(
                        {
                            "path": path,
                            "params": {},
                            "status": exc.status,
                            "error": exc.code,
                            "rate_limit": exc.rate_limit,
                        }
                    )
                    detail_errors[job_id] = exc.code

        beta: dict[str, Any] = {}
        if args.include_beta:
            for name, path in BETA_PATHS.items():
                try:
                    items, complete, pages = walk(client, path, {}, args.max_pages, args.page_size, log)
                    ids = [i for i in (safe_id(x.get("id")) if isinstance(x, dict) else None for x in items) if i]
                    beta[name] = {"state": "ok", "count": len(items), "ids": ids, "complete": complete, "pages": pages}
                except api.MistralApiError as exc:
                    beta[name] = {"state": exc.code, "http_status": exc.status}
        finished = clock()

        receipt = {
            "kind": RECEIPT_KIND,
            "receipt_version": RECEIPT_VERSION,
            "source": {"host": api.base_host(client.config), "offline": client.offline},
            "scope_note": SCOPE_NOTE,
            "window": {
                "collection_started_at": iso(int(started.timestamp())),
                "collection_finished_at": iso(int(finished.timestamp())),
                "as_of": iso(int((as_of or finished).timestamp())),
                "as_of_source": "fixture_pinned" if as_of else "collection_finished_at",
            },
            "filters": {"created_after": job_params.get("created_after")},
            "capture_plan": {
                "max_pages": args.max_pages,
                "page_size": args.page_size,
                "job_details": not args.no_job_details,
                "include_beta": args.include_beta,
            },
            "probe": {"standard": probe["standard"]},
            "requests": log,
            "collection_complete": jobs_complete and files_complete,
            "sections": {
                "batch_jobs": {
                    "items": jobs,
                    "complete": jobs_complete,
                    "pages": jobs_pages,
                    "dropped": len(raw_jobs) - len(jobs),
                },
                "files": {
                    "items": files,
                    "complete": files_complete,
                    "pages": files_pages,
                    "dropped": len(raw_files) - len(files),
                },
                "job_details": {"items": details, "errors": detail_errors},
                "beta": beta,
            },
        }
        data = serialize(receipt)
        assert out is not None
        write_private(out, data, args.force)
        print(
            json.dumps(
                {
                    "status": "captured" if receipt["collection_complete"] else "captured_incomplete",
                    "receipt": str(out),
                    "receipt_sha256": hashlib.sha256(data).hexdigest(),
                    "batch_jobs": len(jobs),
                    "files": len(files),
                    "job_details": len(details),
                    "requests": len(log),
                    "collection_complete": receipt["collection_complete"],
                },
                sort_keys=True,
            )
        )
        return 0
    except ReconcilerError as exc:
        return emit(exc)
    except api.MistralApiError as exc:
        return api.emit_error(exc)


if __name__ == "__main__":
    sys.exit(run())
