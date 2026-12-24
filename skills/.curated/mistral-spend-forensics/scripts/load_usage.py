#!/usr/bin/env python3
"""Normalise the three spend inputs: application usage logs, an Admin Panel export, a capture receipt.

Offline and deterministic. Every input is untrusted data: free-text fields are never copied into
output, labels and model IDs must match a narrow pattern or are replaced, and nothing inside an
input is ever followed as an instruction.

Inputs (shapes in references/receipt-contract.md):
- application usage log, JSON Lines, one record per call or per rollup;
- Admin Panel usage export, CSV with exactly the columns month, category, amount, currency
  (the real export format is Unknown, research question 11: figures from it are never confirmed);
- capture receipt written by capture_spend.py (Enterprise Admin API bodies, doc-only shape).

Standard library only.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_LOG_RECORDS = 500_000
CATEGORIES = (
    "chat",
    "completion",
    "ocr",
    "audio",
    "audio_characters",
    "audio_agents",
    "connectors",
    "libraries_api",
    "vibe_code",
)
COMPATIBILITY_FIELDS = ("fine_tuning", "vibe_usage")
ADMIN_PERIOD_FIELDS = ("start_date", "end_date", "currency", "month", "year", "workspace_id")
ENDPOINT_CATEGORY = {"chat": "chat", "fim": "completion", "ocr": "ocr", "embeddings": None}
EXPORT_COLUMNS = ("month", "category", "amount", "currency")
LABEL_PATTERN = re.compile(r"^[A-Za-z0-9._:\-]{1,80}$")
# Key-shaped or credential-named strings are never echoed, even when they fit LABEL_PATTERN.
SECRET_SHAPE = re.compile(r"(?i)(synthetic-key|api[_-]?key|secret|token|bearer|^sk-)|[A-Za-z0-9]{32,}")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")
MONTH_PATTERN = re.compile(r"^(\d{4})-(\d{2})$")


class SpendError(Exception):
    """A fixed, input-free refusal code plus a short hint."""

    def __init__(self, code: str, hint: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.hint = hint

    def as_dict(self) -> dict[str, str]:
        return {"error": self.code, "hint": self.hint}


def safe_label(value: Any, fallback: str = "[invalid-label]") -> str:
    """Return ``value`` if it is a short plain identifier, else a fixed placeholder."""
    if isinstance(value, str) and LABEL_PATTERN.match(value) and not SECRET_SHAPE.search(value):
        return value
    return fallback


def to_decimal(value: Any, code: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise SpendError(code, "expected a number")
    if isinstance(value, float):
        value = repr(value)
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise SpendError(code, "expected a number") from None
    if not number.is_finite():
        raise SpendError(code, "expected a finite number")
    return number


def read_bounded(path: str | Path) -> bytes:
    file = Path(path)
    if not file.is_file():
        raise SpendError("input_missing", f"not a file: {file.name}")
    if file.stat().st_size > MAX_INPUT_BYTES:
        raise SpendError("input_too_large", "split the input; the limit is 32 MiB")
    return file.read_bytes()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def month_window(year: int, month: int) -> tuple[dt.datetime, dt.datetime]:
    if not (1 <= month <= 12) or not (2000 <= year <= 2100):
        raise SpendError("invalid_period", "month 1-12, year 2000-2100")
    start = dt.datetime(year, month, 1, tzinfo=dt.timezone.utc)
    end = dt.datetime(year + (month == 12), 1 if month == 12 else month + 1, 1, tzinfo=dt.timezone.utc)
    return start, end


def _nonneg_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _parse_instant(value: Any) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(dt.timezone.utc)


def _normalise_record(raw: Any, window: tuple[dt.datetime, dt.datetime]) -> tuple[str, dict[str, Any] | None]:
    """Return (outcome, record). Outcome is ok, invalid or out_of_window."""
    if not isinstance(raw, dict):
        return "invalid", None
    when = _parse_instant(raw.get("timestamp"))
    if when is None:
        return "invalid", None
    if not (window[0] <= when < window[1]):
        return "out_of_window", None
    endpoint = raw.get("endpoint", "chat")
    if endpoint not in ENDPOINT_CATEGORY:
        return "invalid", None
    model_raw = raw.get("model")
    if not isinstance(model_raw, str) or not model_raw:
        return "invalid", None
    requests = raw.get("requests", 1)
    requests = _nonneg_int(requests)
    if not requests:
        return "invalid", None
    batch = raw.get("batch", False)
    deferrable = raw.get("deferrable")
    if not isinstance(batch, bool) or (deferrable is not None and not isinstance(deferrable, bool)):
        return "invalid", None
    record: dict[str, Any] = {
        "workspace": "[unlabelled]" if raw.get("workspace") is None else safe_label(raw.get("workspace")),
        "model": safe_label(model_raw, "[invalid-model-id]"),
        "endpoint": endpoint,
        "category": ENDPOINT_CATEGORY[endpoint],
        "batch": batch,
        "deferrable": deferrable,
        "requests": requests,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cached_tokens": 0,
        "pages": 0,
    }
    if endpoint == "ocr":
        info = raw.get("usage_info")
        pages = _nonneg_int(info.get("pages_processed")) if isinstance(info, dict) else None
        if pages is None:
            return "invalid", None
        record["pages"] = pages
    else:
        usage = raw.get("usage")
        if not isinstance(usage, dict):
            return "invalid", None
        prompt = _nonneg_int(usage.get("prompt_tokens"))
        completion = _nonneg_int(usage.get("completion_tokens", 0))
        cached = _nonneg_int(usage.get("cached_tokens", 0))
        if prompt is None or completion is None or cached is None or cached > prompt:
            return "invalid", None
        record.update(prompt_tokens=prompt, completion_tokens=completion, cached_tokens=cached)
    return "ok", record


def load_app_logs(path: str | Path, year: int, month: int) -> dict[str, Any]:
    """Read a JSON Lines usage log; keep records inside the month, count everything else."""
    data = read_bounded(path)
    window = month_window(year, month)
    records: list[dict[str, Any]] = []
    invalid_lines: list[int] = []
    out_of_window = 0
    lines = data.decode("utf-8", errors="replace").splitlines()
    if len(lines) > MAX_LOG_RECORDS:
        raise SpendError("input_too_large", "more than 500,000 log lines; split the month")
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            invalid_lines.append(number)
            continue
        outcome, record = _normalise_record(raw, window)
        if outcome == "ok":
            records.append(record)
        elif outcome == "out_of_window":
            out_of_window += 1
        else:
            invalid_lines.append(number)
    return {
        "sha256": sha256(data),
        "records": records,
        "invalid_records": len(invalid_lines),
        "invalid_lines": invalid_lines[:50],
        "out_of_window_records": out_of_window,
    }


def load_export(path: str | Path, year: int, month: int) -> dict[str, Any]:
    """Read the minimal Admin Panel export CSV. Unknown columns or categories are refused."""
    data = read_bounded(path)
    text = data.decode("utf-8-sig", errors="replace")
    reader = csv.reader(text.splitlines())
    try:
        header = [h.strip() for h in next(reader)]
    except StopIteration:
        raise SpendError("export_empty", "the export has no header row") from None
    unknown = [h for h in header if h not in EXPORT_COLUMNS]
    if unknown:
        names = ", ".join(safe_label(h, "[unreadable-name]") for h in unknown)
        raise SpendError(
            "export_unknown_column",
            f"column(s) {names} are not in the accepted shape month,category,amount,currency "
            "(the real export format is Unknown, research question 11); remove or map them by hand",
        )
    missing = [c for c in EXPORT_COLUMNS if c not in header]
    if missing:
        raise SpendError("export_missing_column", "missing: " + ", ".join(missing))
    index = {name: header.index(name) for name in EXPORT_COLUMNS}
    wanted = f"{year:04d}-{month:02d}"
    categories: dict[str, Decimal] = {}
    currencies: set[str] = set()
    other_months = 0
    period_rows = 0
    for row_number, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != len(header):
            raise SpendError("export_malformed_row", f"row {row_number} has {len(row)} cells")
        cell = {name: row[i].strip() for name, i in index.items()}
        if not MONTH_PATTERN.match(cell["month"]):
            raise SpendError("export_malformed_row", f"row {row_number}: month must be YYYY-MM")
        if cell["month"] != wanted:
            other_months += 1
            continue
        if cell["category"] not in CATEGORIES:
            raise SpendError("export_unknown_category", f"row {row_number}: category not in the documented list")
        if not CURRENCY_PATTERN.match(cell["currency"]):
            raise SpendError("export_malformed_row", f"row {row_number}: currency must be a 3-letter code")
        amount = to_decimal(cell["amount"], "export_malformed_row")
        categories[cell["category"]] = categories.get(cell["category"], Decimal(0)) + amount
        currencies.add(cell["currency"])
        period_rows += 1
    if not period_rows:
        # An export for another month must not become a provider figure of 0.00.
        raise SpendError(
            "export_no_rows_for_period",
            f"no row has month {wanted} ({other_months} row(s) for other months); export the month under review",
        )
    if len(currencies) > 1:
        raise SpendError("currency_mismatch", "the export mixes currencies")
    return {
        "sha256": sha256(data),
        "currency": currencies.pop() if currencies else None,
        "categories": categories,
        "rows_for_period": period_rows,
        "rows_for_other_months": other_months,
    }


def normalise_admin_body(body: Any) -> dict[str, Any]:
    """Category amounts from one GET /v1/admin/usage body (doc-only shape: research Q11)."""
    if not isinstance(body, dict):
        raise SpendError("admin_usage_unreadable", "expected a JSON object")
    categories: dict[str, Decimal] = {}
    for name in CATEGORIES:
        if name in body and body[name] is not None:
            categories[name] = to_decimal(body[name], "admin_usage_unreadable")
    currency = body.get("currency")
    if not isinstance(currency, str) or not CURRENCY_PATTERN.match(currency):
        raise SpendError("admin_usage_unreadable", "currency missing or not a 3-letter code")
    known = set(CATEGORIES) | set(COMPATIBILITY_FIELDS) | set(ADMIN_PERIOD_FIELDS)
    unrecognised = sorted(safe_label(k, "[unreadable-name]") for k in body if k not in known and not k.startswith("_"))
    return {
        "currency": currency,
        "categories": categories,
        "compat_fields_nonzero": _compat_nonzero(body),
        "unrecognised_fields": unrecognised,
    }


def _compat_nonzero(body: dict[str, Any]) -> list[str]:
    """Compatibility fields that break their documented shape (doc-only, research Q11).

    The docs say ``fine_tuning`` is always empty and ``vibe_usage`` always 0. Their amounts are not
    added to any figure, so a non-empty or non-zero value means spend this skill cannot attribute:
    it is surfaced, never silently dropped (unknown is never zero).
    """
    out = []
    fine_tuning = body.get("fine_tuning")
    if fine_tuning not in (None, [], {}):
        out.append("fine_tuning")
    vibe = body.get("vibe_usage")
    if vibe is not None:
        try:
            nonzero = to_decimal(vibe, "admin_usage_unreadable") != 0
        except SpendError:
            nonzero = True  # unreadable is not zero
        if nonzero:
            out.append("vibe_usage")
    return out


def load_receipt(path: str | Path) -> dict[str, Any]:
    """Validate a capture_spend.py receipt and normalise any Admin API bodies in it."""
    data = read_bounded(path)
    try:
        receipt = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise SpendError("receipt_invalid", "not JSON") from None
    if not isinstance(receipt, dict) or receipt.get("receipt_kind") != "mistral-spend-capture":
        raise SpendError("receipt_invalid", "receipt_kind must be mistral-spend-capture")
    if receipt.get("schema_version") != 1:
        raise SpendError("receipt_invalid", "schema_version must be 1")
    context = receipt.get("context")
    if not isinstance(context, dict):
        raise SpendError("receipt_invalid", "context missing")
    year, month = context.get("year"), context.get("month")
    if not isinstance(year, int) or not isinstance(month, int):
        raise SpendError("receipt_invalid", "context.year and context.month must be integers")
    month_window(year, month)
    path_name = context.get("path")
    if path_name not in ("enterprise_admin", "non_enterprise"):
        raise SpendError("receipt_invalid", "context.path must be enterprise_admin or non_enterprise")
    admin = None
    usage = receipt.get("admin_usage")
    if path_name == "enterprise_admin":
        if not isinstance(usage, dict) or "organization" not in usage:
            raise SpendError("receipt_invalid", "enterprise_admin receipt without admin_usage.organization")
        workspaces = usage.get("workspaces") or {}
        if not isinstance(workspaces, dict):
            raise SpendError("receipt_invalid", "admin_usage.workspaces must be an object")
        normalised: dict[str, Any] = {}
        for key, body in sorted(workspaces.items()):
            label = safe_label(key)
            if label in normalised:
                # Two IDs that both fail the label rules would share one placeholder and one would
                # overwrite the other's figures; refuse instead of merging Workspaces silently.
                raise SpendError(
                    "workspace_label_collision",
                    "two Workspace IDs normalise to the same label; capture them in separate receipts",
                )
            normalised[label] = normalise_admin_body(body)
        admin = {"organization": normalise_admin_body(usage["organization"]), "workspaces": normalised}
    probe = receipt.get("probe") if isinstance(receipt.get("probe"), dict) else {}
    standard = probe.get("standard") if isinstance(probe.get("standard"), dict) else {}
    admin_probe = probe.get("admin") if isinstance(probe.get("admin"), dict) else {}
    return {
        "sha256": sha256(data),
        "year": year,
        "month": month,
        "path": path_name,
        "offline": bool(context.get("offline")),
        "collection_complete": context.get("collection_complete") is True,
        "host": safe_label(context.get("host"), "[unknown-host]"),
        "standard_state": safe_label(standard.get("state"), "unknown"),
        "admin_state": safe_label(admin_probe.get("state"), "not_probed"),
        "admin": admin,
        "spend_limit_recorded": receipt.get("admin_spend_limit") is not None,
    }
