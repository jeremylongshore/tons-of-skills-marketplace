#!/usr/bin/env python3
"""Probe Mistral access, then capture the data-boundary evidence with GET requests only.

Step 1 (``--probe-only`` stops here) calls ``GET /v1/models`` with the standard key and
``GET /v1/admin/users`` with the admin key, and names what is missing: ``missing_api_key``,
``invalid_api_key``, ``no_api_budget``, ``organization_inactive``, ``enterprise_admin_key_absent``
or ``admin_key_without_access``. Step 2 reads ``GET /v1/models``, every page of ``GET /v1/files``
and, only when the admin probe passed, ``GET /v1/admin/users`` and ``GET /v1/admin/roles``.

The receipt keeps only allowlisted fields. File names and user e-mail addresses are customer
content: the receipt stores their SHA-256, never the text. Keys are never printed or written.
The receipt is written with mode 0600 and refused if it exists (unless ``--force``); only counts
reach standard output.

``--fixtures DIR`` runs offline against captured JSON (same code paths, no key, no network).

Exit codes: 0 probe passed or receipt written (check ``collection_complete``); 2 probe failed or
error (fixed code on stdout, no file written).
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

ADMIN_PROBE_PATH = "/v1/admin/users"
MODEL_FIELDS = ("id", "aliases", "deprecation", "deprecation_replacement_model")
# expiry and visibility are documented field names not yet confirmed by a live capture.
FILE_FIELDS = ("id", "bytes", "created_at", "purpose", "expiry", "visibility", "source")
USER_FIELDS = ("id", "role", "roles", "status", "created_at", "last_activity_at")
ROLE_FIELDS = ("id", "name")
HASHED_FIELDS = {"filename": "filename_sha256", "email": "email_sha256"}
MAX_PAGES_CAP = 50


def sha256_text(value: Any) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def keep(item: Any, fields: tuple[str, ...]) -> dict[str, Any]:
    """Allowlisted fields only; named free-text fields become hashes; everything else is dropped."""
    if not isinstance(item, dict):
        return {"unparsed_item": True}
    out = {name: item[name] for name in fields if name in item}
    for name, hashed in HASHED_FIELDS.items():
        if name in item and item[name] is not None:
            out[hashed] = sha256_text(item[name])
    dropped = sorted(k for k in item if k not in fields and k not in HASHED_FIELDS)
    if dropped:
        out["dropped_field_count"] = len(dropped)
    for name in fields:
        if isinstance(out.get(name), str):
            out[name] = api.redact(out[name])
    return out


def now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Recorder:
    """Wraps the client so every request is logged with its status and rate-limit headers."""

    def __init__(self, client: api.Client):
        self.client = client
        self.requests: list[dict[str, Any]] = []

    def get(self, path: str, params: dict[str, Any] | None = None) -> api.ApiResponse:
        try:
            response = self.client.get_response(path, params)
        except api.MistralApiError as exc:
            self.requests.append(
                {
                    "path": path,
                    "params": dict(params or {}),
                    "status": exc.status,
                    "error": exc.code,
                    "rate_limit": exc.rate_limit or self.client.last_rate_limit,
                }
            )
            raise
        self.requests.append(
            {"path": path, "params": dict(params or {}), "status": response.status, "rate_limit": response.rate_limit}
        )
        return response


def capture_models(rec: Recorder) -> dict[str, Any]:
    try:
        response = rec.get("/v1/models")
    except api.MistralApiError as exc:
        return {"state": exc.code}
    items = api.list_items(response.data)
    return {"state": "captured", "complete": True, "items": [keep(m, MODEL_FIELDS) for m in items]}


def capture_files(rec: Recorder, max_pages: int, page_size: int) -> dict[str, Any]:
    items: list[Any] = []
    seen = 0
    for page in range(max_pages):
        params = {"page": page, "page_size": page_size}
        try:
            response = rec.get("/v1/files", params)
        except api.MistralApiError as exc:
            return {"state": exc.code, "complete": False, "pages": page, "items": [keep(f, FILE_FIELDS) for f in items]}
        page_items = api.list_items(response.data)
        items.extend(page_items)
        seen += len(page_items)
        if api._last_page(response.data, page_items, seen, page_size, page, 0):
            return {
                "state": "captured",
                "complete": True,
                "pages": page + 1,
                "items": [keep(f, FILE_FIELDS) for f in items],
            }
    return {
        "state": "captured",
        "complete": False,
        "stop_reason": "max_pages",
        "pages": max_pages,
        "items": [keep(f, FILE_FIELDS) for f in items],
    }


def capture_admin(rec: Recorder, probe_admin: dict[str, Any] | None) -> dict[str, Any]:
    state = (probe_admin or {}).get("state", "enterprise_admin_key_absent")
    out: dict[str, Any] = {"state": state, "label": "Enterprise only; fixture-tested, not proven live"}
    if state != "ok":
        return out
    for name, path, fields in (("users", "/v1/admin/users", USER_FIELDS), ("roles", "/v1/admin/roles", ROLE_FIELDS)):
        try:
            response = rec.get(path)
        except api.MistralApiError as exc:
            out[name] = {"state": exc.code}
            continue
        out[name] = {"state": "captured", "items": [keep(i, fields) for i in api.list_items(response.data)]}
    out["state"] = "captured"
    return out


def write_private(path: Path, data: bytes, force: bool) -> None:
    flags = os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | (os.O_TRUNC if force else os.O_EXCL)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise api.MistralApiError("output_exists", "pass --force to overwrite") from None
    except OSError:
        raise api.MistralApiError("output_unwritable", "choose a writable private path") from None
    with os.fdopen(descriptor, "wb") as target:
        os.fchmod(target.fileno(), 0o600)
        target.write(data)


def build_client(fixtures: str | None, env: dict[str, str] | None) -> api.Client:
    if fixtures:
        return api.Client.from_fixtures(fixtures)
    return api.Client.from_env(env)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe-only", action="store_true", help="run the access probe and stop")
    parser.add_argument("--fixtures", help="offline: answer GETs from JSON captures in this directory")
    parser.add_argument("--out", help="receipt path (private, mode 0600, outside the repository)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    parser.add_argument("--max-pages", type=int, default=10, help=f"file-list page cap, 1-{MAX_PAGES_CAP} (default 10)")
    parser.add_argument("--page-size", type=int, default=100, help="files per page, 1-100 (default 100)")
    return parser.parse_args(argv)


def run(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    client_factory: Callable[..., api.Client] | None = None,
    clock: Callable[[], dt.datetime] = now_utc,
) -> int:
    args = parse_args(argv)
    try:
        if not args.probe_only and not args.out:
            raise api.MistralApiError("missing_out", "give --out for the private receipt")
        if not 1 <= args.max_pages <= MAX_PAGES_CAP or not 1 <= args.page_size <= 100:
            raise api.MistralApiError("invalid_bounds", f"--max-pages 1-{MAX_PAGES_CAP}, --page-size 1-100")
        client = (client_factory or build_client)(args.fixtures, env)
        probe = client.probe(admin_path=ADMIN_PROBE_PATH)
        if args.probe_only or not probe["ok"]:
            print(json.dumps({"probe": probe}, sort_keys=True))
            return 0 if probe["ok"] else 2
        started = clock()
        rec = Recorder(client)
        models = capture_models(rec)
        files = capture_files(rec, args.max_pages, args.page_size)
        admin = capture_admin(rec, probe.get("admin"))
        complete = (
            models["state"] == "captured"
            and files["state"] == "captured"
            and files.get("complete") is True
            and all(
                admin.get(part, {}).get("state") == "captured"
                for part in ("users", "roles")
                if admin["state"] == "captured"
            )
        )
        receipt = {
            "schema_version": 1,
            "receipt_kind": "mistral-data-boundary-capture",
            "offline_fixtures": bool(args.fixtures),
            "source_host": api.base_host(client.config),
            "window": {"kind": "snapshot", "started_at": iso(started), "ended_at": iso(clock())},
            "capture_plan": ["GET /v1/models", "GET /v1/files (paged)", "GET /v1/admin/users", "GET /v1/admin/roles"],
            "filters": {"page_size": args.page_size, "max_pages": args.max_pages},
            "probe": probe,
            "requests": rec.requests,
            "models": models,
            "files": files,
            "admin": admin,
            "collection_complete": complete,
        }
        data = json.dumps(receipt, indent=2, sort_keys=True).encode("utf-8")
        for secret in client.config.secrets():
            if secret.encode("utf-8") in data:
                raise api.MistralApiError("secret_in_receipt", "refusing to write a receipt that contains a key")
        write_private(Path(args.out), data, args.force)
    except api.MistralApiError as exc:
        return api.emit_error(exc)
    summary = {
        "status": "captured",
        "models": len(models.get("items", [])),
        "files": len(files.get("items", [])),
        "admin_state": admin["state"],
        "requests": len(rec.requests),
        "collection_complete": complete,
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


def main() -> int:
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
