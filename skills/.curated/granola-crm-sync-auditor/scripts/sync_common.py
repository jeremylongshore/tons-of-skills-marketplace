#!/usr/bin/env python3
"""Shared helpers for the granola-crm-sync-auditor scripts: dates, private files, fixed errors.

Standard library only. Nothing here reads the network or a CRM.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
RECEIPT_KIND = "granola-crm-sync-receipt"
RESULT_KIND = "granola-crm-sync-reconciliation"
SOURCES = ("api", "mcp")
SAFE_ID = re.compile(r"^[A-Za-z0-9._:\-]{1,120}$")
MAX_TITLE_CHARS = 200
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class InputError(Exception):
    """Invalid input: a fixed code and a short hint. Scripts print it and exit 2."""

    def __init__(self, code: str, hint: str = ""):
        super().__init__(code)
        self.code = code
        self.hint = hint

    def as_dict(self) -> dict[str, str]:
        out = {"error": self.code}
        if self.hint:
            out["hint"] = self.hint
        return out


def emit_input_error(exc: InputError) -> int:
    print(json.dumps(exc.as_dict(), sort_keys=True))
    return 2


def parse_day(value: Any) -> dt.date:
    """A calendar date from ``YYYY-MM-DD`` or an ISO-8601 timestamp (its UTC date)."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("empty date")
    text = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return dt.date.fromisoformat(text)
    moment = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("timestamp without a timezone")
    return moment.astimezone(dt.timezone.utc).date()


def safe_id(value: Any) -> str | None:
    """An identifier kept only if it is a short token; anything else is dropped."""
    if value is None:
        return None
    text = str(value).strip()
    return text if SAFE_ID.fullmatch(text) else None


def safe_title(value: Any) -> str:
    """A title as one bounded line of data (control characters removed). Never interpreted."""
    if not isinstance(value, str):
        return ""
    return _CONTROL.sub(" ", value).strip()[:MAX_TITLE_CHARS]


def write_private(path: Path, data: str, force: bool) -> None:
    """Write ``data`` to ``path`` with mode 0600; refuse to overwrite unless ``force``."""
    if path.exists() and not force:
        raise InputError("output-exists", f"{path.name} already exists; choose a new path or pass --force")
    if path.is_dir():
        raise InputError("output-is-directory", "give a file path")
    directory = path.parent if str(path.parent) else Path(".")
    if not directory.is_dir():
        raise InputError("output-dir-missing", "the output directory does not exist")
    handle, temp = tempfile.mkstemp(dir=directory, prefix=".crm-sync-", suffix=".tmp")
    try:
        os.fchmod(handle, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(data)
        os.replace(temp, path)
        os.chmod(path, 0o600)
    except BaseException:
        if os.path.exists(temp):
            os.unlink(temp)
        raise


def load_json(path: Path, kind: str, code: str) -> dict[str, Any]:
    """Load a JSON object of the given ``kind`` written by these scripts, or raise ``code``."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise InputError(code, f"{path.name} is not readable JSON") from None
    if not isinstance(data, dict) or data.get("kind") != kind or data.get("schema_version") != SCHEMA_VERSION:
        raise InputError(code, f"{path.name} is not a {kind} (schema {SCHEMA_VERSION})")
    return data
