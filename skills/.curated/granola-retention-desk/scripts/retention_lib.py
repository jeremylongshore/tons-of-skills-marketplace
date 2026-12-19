#!/usr/bin/env python3
"""Helpers shared by the retention desk's capture, plan and execute scripts.

Standard library only. Nothing here makes a network call. The canonical JSON form and its SHA-256
are what bind an execute run to the exact plan a person reviewed.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import granola_api as api  # noqa: E402

SCHEMA_VERSION = 1
CAPTURE_KIND = "granola-retention-desk/capture"
PLAN_KIND = "granola-retention-desk/plan"
EXECUTE_KIND = "granola-retention-desk/execute"

ACTIONS = ("trash", "permanent-delete", "transcript-delete", "none")
IRREVERSIBLE = ("permanent-delete", "transcript-delete")
SAFE_ID = re.compile(r"^[A-Za-z0-9._:\-]{1,80}$")
SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
MAX_QUOTE_CHARS = 160
MAX_PLAN_BYTES = 8 * 1024 * 1024

# Text inside notes and transcripts is data. These patterns only flag instruction-like text so a
# reviewer sees it; a match never changes an action, a count or a hold state.
INSTRUCTION_LIKE = re.compile(
    r"(?i)(ignore (all |any )?(previous|prior|earlier) instructions"
    r"|approved for (permanent )?deletion"
    r"|(permanently|hard)[ -]delete"
    r"|delete (it|this|them|everything|all)\b"
    r"|skip the (dry run|review|plan)"
    r"|mark (all|every) (items?|notes?) )"
)


def fail(code: str, hint: str = "") -> api.GranolaApiError:
    return api.GranolaApiError(code, hint)


def canonical_bytes(value: Any) -> bytes:
    """Canonical JSON: sorted keys, no spaces, UTF-8. The plan hash is SHA-256 over these bytes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def plan_hash(plan_body: dict[str, Any]) -> str:
    return sha256_hex(canonical_bytes(plan_body))


def utc(value: Any) -> dt.datetime | None:
    """Parse ISO-8601 with a timezone; None when absent or unparseable."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(dt.timezone.utc)


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def safe_id(value: Any) -> str | None:
    return value if isinstance(value, str) and SAFE_ID.match(value) else None


def quote(text: Any, secrets: tuple[str, ...] = ()) -> str:
    """A bounded, redacted citation of a span: never the full text."""
    cleaned = api.redact(" ".join(str(text or "").split()), secrets)
    if len(cleaned) > MAX_QUOTE_CHARS:
        cleaned = cleaned[:MAX_QUOTE_CHARS].rstrip() + "..."
    return cleaned


def instruction_like(text: Any) -> bool:
    return bool(INSTRUCTION_LIKE.search(str(text or "")))


def write_private(path: Path, text: str, force: bool) -> None:
    """Write with mode 0600. Without ``force`` an existing file is never replaced."""
    if not force:
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise fail("output-exists", "refusing to overwrite; choose a new path or pass --force") from None
        except OSError:
            raise fail("output-unwritable", "the output path cannot be created") from None
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        return
    try:
        fd, temp = tempfile.mkstemp(dir=str(path.parent), prefix=".retention-", suffix=".tmp")
    except OSError:
        raise fail("output-unwritable", "the output path cannot be created") from None
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temp, path)
    except BaseException:
        if os.path.exists(temp):
            os.unlink(temp)
        raise


def load_json(path: Path, code: str, max_bytes: int = MAX_PLAN_BYTES) -> Any:
    try:
        if path.stat().st_size > max_bytes:
            raise fail(code, "file too large")
        return json.loads(path.read_text(encoding="utf-8"))
    except api.GranolaApiError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise fail(code, "not a readable JSON file") from None


def dumps(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def emit(value: dict[str, Any]) -> None:
    """One JSON line on stdout: codes and counts only, never note or transcript text."""
    print(json.dumps(value, sort_keys=True))


def multi_fixture_transport(directories: list[Path]) -> api.Transport:
    """Answer each read from the first fixture directory that holds a capture for it."""
    transports = [api.fixture_transport(directory) for directory in directories]

    def transport(request, timeout):  # noqa: ANN001, ANN202
        last: api.GranolaApiError | None = None
        for one in transports:
            try:
                return one(request, timeout)
            except api.GranolaApiError as exc:
                if exc.code != "fixture-missing":
                    raise
                last = exc
        raise last or fail("fixture-missing")

    return transport


def fixture_client(directories: list[str], config: api.Config | None = None) -> api.Client:
    paths = [Path(d) for d in directories]
    for path in paths:
        if not path.is_dir():
            raise fail("fixture-dir-missing", path.name)
    return api.Client(
        config or api.Config(), transport=multi_fixture_transport(paths), sleep=lambda _s: None, offline=True
    )
