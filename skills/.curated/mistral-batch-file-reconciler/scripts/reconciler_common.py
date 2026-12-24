#!/usr/bin/env python3
"""Shared helpers for the Mistral batch and file reconciler scripts (standard library only).

Holds the dated reference facts the classifiers use, ID and time parsing, bounded JSON loading,
and receipt validation. Nothing here touches the network.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from typing import Any

RECEIPT_KIND = "mistral-batch-file-state"
RECEIPT_VERSION = 1
MAX_RECEIPT_BYTES = 16 * 1024 * 1024
MAX_LEDGER_BYTES = 4 * 1024 * 1024
MAX_LEDGER_ROWS = 50_000

# Dated reference facts (pack research 002 section 3). The report warns when they are older than
# STALE_AFTER_DAYS on the day it runs.
REFERENCE = {
    "retrieved": "2026-12-16",
    "sources": [
        "https://docs.mistral.ai/inference/batch-processing",
        "https://docs.mistral.ai/api/endpoint/batch",
        "https://docs.mistral.ai/api/endpoint/files",
        "https://docs.mistral.ai/resources/known-limitations",
        "https://docs.mistral.ai/admin/monitor-comply/zero-data-retention",
    ],
    "documented_default_timeout_hours": 24,
    "documented_timeout_ceiling_hours": 168,  # "below 7 days"
    "file_expiry_hours_range": [1, 336],
}
STALE_AFTER_DAYS = 30
ACTIVE_STATUSES = ("QUEUED", "RUNNING", "CANCELLATION_REQUESTED")
TERMINAL_STATUSES = ("SUCCESS", "FAILED", "TIMEOUT_EXCEEDED", "CANCELLED")
DOCUMENTED_STATUSES = ACTIVE_STATUSES + TERMINAL_STATUSES

_ID = re.compile(r"^[A-Za-z0-9._:\-]{1,128}$")
_STATUS = re.compile(r"^[A-Z_]{1,40}$")
_ENDPOINT = re.compile(r"^/v1/[a-z0-9/_\-]{1,80}$")
_WORD = re.compile(r"^[a-z0-9_\-]{1,40}$")


class ReconcilerError(Exception):
    """A fixed, secret-free failure code with a short hint."""

    def __init__(self, code: str, hint: str = ""):
        super().__init__(code)
        self.code = code
        self.hint = hint

    def as_dict(self) -> dict[str, str]:
        out = {"error": self.code}
        if self.hint:
            out["hint"] = self.hint
        return out


def emit(exc: ReconcilerError) -> int:
    print(json.dumps(exc.as_dict(), sort_keys=True))
    return 2


def safe_id(value: Any) -> str | None:
    """An ID taken from captured or supplied data, or None when it is not ID-shaped.

    Captured text is untrusted: anything that is not a plain identifier never reaches a report.
    """
    if isinstance(value, str) and _ID.match(value):
        return value
    return None


def safe_status(value: Any) -> str | None:
    if isinstance(value, str) and _STATUS.match(value.strip().upper()):
        return value.strip().upper()
    return None


def safe_endpoint(value: Any) -> str | None:
    return value if isinstance(value, str) and _ENDPOINT.match(value) else None


def safe_word(value: Any) -> str | None:
    if isinstance(value, str) and _WORD.match(value.strip().lower()):
        return value.strip().lower()
    return None


def safe_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def to_epoch(value: Any) -> int | None:
    """Unix seconds from an int/float timestamp or an ISO 8601 string with a timezone."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            parsed = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            return None
        return int(parsed.timestamp())
    return None


def iso(epoch: int) -> str:
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat().replace("+00:00", "Z")


def parse_iso(value: str, name: str) -> dt.datetime:
    try:
        parsed = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ReconcilerError("invalid_time", f"{name} must be ISO 8601, e.g. 2026-12-15T12:00:00Z") from None
    if parsed.tzinfo is None:
        raise ReconcilerError("invalid_time", f"{name} needs a timezone, e.g. a trailing Z")
    return parsed


def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def read_bounded(path: str | Path, limit: int, code: str) -> bytes:
    try:
        with open(path, "rb") as source:
            raw = source.read(limit + 1)
    except OSError:
        raise ReconcilerError(code, f"cannot read {path}") from None
    if len(raw) > limit:
        raise ReconcilerError(code, f"{path} is larger than {limit} bytes")
    return raw


def load_receipt(path: str | Path) -> tuple[dict[str, Any], str]:
    """Load and validate a capture receipt; return it and its SHA-256."""
    raw = read_bounded(path, MAX_RECEIPT_BYTES, "invalid_receipt")
    try:
        receipt = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ReconcilerError("invalid_receipt", "receipt is not JSON") from None
    if not isinstance(receipt, dict) or receipt.get("kind") != RECEIPT_KIND:
        raise ReconcilerError("invalid_receipt", f"receipt kind must be {RECEIPT_KIND}")
    if receipt.get("receipt_version") != RECEIPT_VERSION:
        raise ReconcilerError("invalid_receipt", f"receipt_version must be {RECEIPT_VERSION}")
    sections = receipt.get("sections")
    if not isinstance(sections, dict):
        raise ReconcilerError("invalid_receipt", "sections missing")
    for name in ("batch_jobs", "files"):
        section = sections.get(name)
        if not isinstance(section, dict) or not isinstance(section.get("items"), list):
            raise ReconcilerError("invalid_receipt", f"sections.{name}.items missing")
        if not isinstance(section.get("complete"), bool):
            raise ReconcilerError("invalid_receipt", f"sections.{name}.complete missing")
    if to_epoch((receipt.get("window") or {}).get("as_of")) is None:
        raise ReconcilerError("invalid_receipt", "window.as_of missing")
    return receipt, hashlib.sha256(raw).hexdigest()


def reference_staleness(today: dt.date) -> dict[str, Any]:
    retrieved = dt.date.fromisoformat(REFERENCE["retrieved"])
    age = (today - retrieved).days
    return {
        "retrieved": REFERENCE["retrieved"],
        "age_days": age,
        "stale": age > STALE_AFTER_DAYS,
    }
