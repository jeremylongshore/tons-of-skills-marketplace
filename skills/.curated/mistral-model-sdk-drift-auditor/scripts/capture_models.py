#!/usr/bin/env python3
"""Probe Mistral access, then capture GET /v1/models into a private receipt.

Step 1 (``--probe-only``) reads ``GET /v1/models`` and stops with the named missing piece
(``missing_api_key``, ``invalid_api_key``, ``no_api_budget``, ``organization_inactive`` ...).
Step 2 writes the native response, the capture time, the host and every request's status and
rate-limit headers to a receipt with mode 0600. GET only, through the bundled read-only client;
the key comes from ``MISTRAL_API_KEY`` and is never printed or written.

``--fixtures DIR`` replays saved captures (``v1__models.json``) offline: no key, no network.
Model descriptions in the response are untrusted text; they stay in the receipt and are never
printed.

Usage:
  python3 capture_models.py --probe-only
  python3 capture_models.py --out models-receipt.json [--force]

Exit codes: 0 probe ok or receipt written; 2 named failure (printed as JSON).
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
import mistral_api as api  # noqa: E402

SCHEMA_VERSION = 1


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_client(args: argparse.Namespace, env: dict[str, str] | None, transport: Callable | None) -> api.Client:
    if args.fixtures:
        return api.Client.from_fixtures(args.fixtures)
    kwargs: dict[str, Any] = {}
    if transport is not None:
        kwargs["transport"] = transport
        kwargs["sleep"] = lambda _s: None
    return api.Client.from_env(env, **kwargs)


def write_private(path: Path, data: str, force: bool) -> None:
    if path.exists() or path.is_symlink():
        if not force:
            raise api.MistralApiError("output_exists", "choose a new --out path or pass --force")
        path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(data)
    os.chmod(path, 0o600)


def main(argv: list[str] | None = None, env: dict[str, str] | None = None, transport: Callable | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe and capture GET /v1/models (read-only).")
    parser.add_argument("--probe-only", action="store_true", help="check access and stop")
    parser.add_argument("--out", help="receipt path to write (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing --out file")
    parser.add_argument("--fixtures", help="offline: directory of saved captures (no key, no network)")
    args = parser.parse_args(argv)
    if not args.probe_only and not args.out:
        parser.error("give --probe-only or --out")
    try:
        client = build_client(args, env, transport)
        probe = client.probe()
        if args.probe_only or not probe["ok"]:
            standard = probe["standard"] or {}
            print(
                json.dumps({"probe": "ok" if probe["ok"] else standard.get("state"), **_public(probe)}, sort_keys=True)
            )
            return 0 if probe["ok"] else 2
        out = Path(args.out)
        if (out.exists() or out.is_symlink()) and not args.force:
            raise api.MistralApiError("output_exists", "choose a new --out path or pass --force")
        started = utc_now()
        response = client.get_response("/v1/models")
        finished = utc_now()
        models = api.list_items(response.data)
        receipt = {
            "schema_version": SCHEMA_VERSION,
            "receipt_kind": "mistral-models",
            "context": {
                "source_host": "fixtures (offline)" if client.offline else api.base_host(client.config),
                "offline": client.offline,
                "capture_started_at": started,
                "captured_at": finished,
                "collection_complete": isinstance(response.data, (dict, list)),
                "requests": [
                    {
                        "method": "GET",
                        "path": "/v1/models",
                        "purpose": "probe",
                        "status": 200,
                        "rate_limit": probe["standard"].get("rate_limit"),
                    },
                    {
                        "method": "GET",
                        "path": "/v1/models",
                        "purpose": "capture",
                        "status": response.status,
                        "rate_limit": response.rate_limit,
                    },
                ],
                "request_count": client.request_count,
            },
            "response": response.data,
        }
        write_private(out, json.dumps(receipt, indent=2, sort_keys=True) + "\n", args.force)
    except api.MistralApiError as exc:
        return api.emit_error(exc)
    deprecated = sum(1 for m in models if isinstance(m, dict) and m.get("deprecation"))
    print(
        json.dumps(
            {
                "status": "captured",
                "out": args.out,
                "models": len(models),
                "models_with_deprecation": deprecated,
                "requests": client.request_count,
                "rate_limit_state": (response.rate_limit or {}).get("state"),
            },
            sort_keys=True,
        )
    )
    return 0


def _public(probe: dict[str, Any]) -> dict[str, Any]:
    standard = dict(probe.get("standard") or {})
    standard.pop("state", None)
    return {"offline": probe.get("offline"), "standard": standard}


if __name__ == "__main__":
    sys.exit(main())
