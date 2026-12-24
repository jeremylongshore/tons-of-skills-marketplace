#!/usr/bin/env python3
"""Shared helpers for the workspace exposure auditor: receipt constants, time parsing, safe values, private writes.

Standard library only. Nothing here touches the network.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

RECEIPT_KIND = "granola-workspace-exposure"
SCHEMA_VERSION = 1
AUDIT_RETENTION_DAYS = 365  # Granola's Audit API serves the last year only and never backfills.

SAFE_ID = re.compile(r"^[A-Za-z0-9._:\-]{1,128}$")
SAFE_TYPE = re.compile(r"^[a-z0-9_.\-]{1,64}$")
SAFE_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,253}$")
SAFE_TOKEN = re.compile(r"^[A-Za-z0-9 ._:/\-]{1,64}$")
SAFE_PATH = re.compile(r"^/[A-Za-z0-9._/\-]{0,120}$")
SAFE_SETTING = re.compile(r"^[A-Za-z0-9 ._:*\-]{1,80}$")
SAFE_FILE = re.compile(r"^[A-Za-z0-9 ._/\-]{1,200}$")

UNRECOGNISED = "[unrecognised]"
REDACTED = "[redacted]"


class ExposureError(Exception):
    """A fixed, secret-free error code plus a hint. Scripts print it and exit 2."""

    def __init__(self, code: str, hint: str = ""):
        super().__init__(code)
        self.code = code
        self.hint = hint

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"error": self.code}
        if self.hint:
            out["hint"] = self.hint
        return out


def emit(exc: ExposureError) -> int:
    print(json.dumps(exc.as_dict(), sort_keys=True))
    return 2


def utc(text: Any) -> dt.datetime:
    """Parse ISO-8601 with a timezone into an aware UTC datetime. Raises ValueError otherwise."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("not a time")
    value = dt.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("no timezone")
    return value.astimezone(dt.timezone.utc)


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(value: Any, pattern: re.Pattern[str], redactor: Any = None) -> str | None:
    """Keep a short token only if it matches ``pattern`` and the redactor leaves it unchanged."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return UNRECOGNISED
    text = str(value)
    if redactor is not None and redactor(text) != text:
        return REDACTED
    return text if pattern.fullmatch(text) else UNRECOGNISED


def email_hash(email: str) -> str:
    """SHA-256 hex of the lower-cased, trimmed address: how an offboarding subject can be named."""
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_private(path: Path, text: str, force: bool) -> None:
    """Write ``text`` with mode 0600. Refuse to replace an existing file unless ``force``."""
    if path.exists() and not force:
        raise ExposureError("output_exists", f"{path.name} exists; choose a new path or pass --force")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def load_receipt(path: Path) -> dict[str, Any]:
    """Read and shape-check a receipt written by capture_exposure.py."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ExposureError("receipt_missing", str(Path(path).name)) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ExposureError("invalid_receipt", "not JSON") from None
    if not isinstance(data, dict) or data.get("receipt_kind") != RECEIPT_KIND:
        raise ExposureError("invalid_receipt", "not a workspace exposure receipt")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ExposureError("invalid_receipt", "unsupported schema_version")
    if not isinstance(data.get("events"), list) or not isinstance(data.get("window"), dict):
        raise ExposureError("invalid_receipt", "events or window missing")
    for event in data["events"]:
        if (
            not isinstance(event, dict)
            or not isinstance(event.get("id"), str)
            or not isinstance(event.get("type"), str)
        ):
            raise ExposureError("invalid_receipt", "an event lacks id or type")
        try:
            utc(event.get("collected_at"))
        except ValueError:
            raise ExposureError("invalid_receipt", "an event lacks a valid collected_at") from None
    try:
        utc(data["window"].get("start"))
        utc(data["window"].get("end"))
    except ValueError:
        raise ExposureError("invalid_receipt", "window is not two ISO-8601 times") from None
    return data
