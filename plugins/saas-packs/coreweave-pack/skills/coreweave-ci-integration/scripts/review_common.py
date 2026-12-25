"""Small offline evidence boundary shared by the standalone operator reviewers."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import stat


def instant(value):
    value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("timezone required")
    return value


def finite(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def finite_json_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("nonfinite JSON number")
    return result


def reject_json_constant(_):
    raise ValueError("nonfinite JSON constant")


class Report:
    def __init__(self):
        self.findings = []
        self.observations = {}

    def require(self, condition, code, message, unknown=False):
        if not condition:
            self.findings.append({"code": code, "severity": "unknown" if unknown else "blocker", "message": message})

    def result(self):
        status = (
            "blocked"
            if any(f["severity"] == "blocker" for f in self.findings)
            else ("incomplete" if self.findings else "reviewed")
        )
        return {
            "status": status,
            "findings": self.findings,
            "observations": self.observations,
            "evidence_boundary": "Supplied snapshot only; no account query, mutation, or authenticated approval.",
        }


def pairs(items):
    result = {}
    for k, v in items:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k] = v
    return result


def read_input(path, limit=4_000_000):
    """Read one bounded regular file, refusing special files and changed inputs."""
    initial = path.lstat()
    if not stat.S_ISREG(initial.st_mode) or initial.st_size > limit:
        raise ValueError("regular bounded input required")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_size > limit
            or (before.st_dev, before.st_ino) != (initial.st_dev, initial.st_ino)
        ):
            raise ValueError("regular bounded input required")
        chunks = []
        remaining = limit + 1
        while remaining:
            chunk = os.read(fd, min(remaining, 65536))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        after = os.fstat(fd)
        current = path.lstat()
        if (
            len(raw) > limit
            or len(raw) != before.st_size
            or before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns
            or before.st_ctime_ns != after.st_ctime_ns
            or not stat.S_ISREG(current.st_mode)
            or (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino)
        ):
            raise ValueError("input changed while reading")
        return raw
    finally:
        os.close(fd)


def run(analyze):
    parser = argparse.ArgumentParser(description="Review local evidence only; never contacts a CoreWeave account.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--as-of", help="Explicit time for fixture replay; defaults to current UTC time")
    args = parser.parse_args()
    report = Report()
    try:
        raw = read_input(args.input)
        data = json.loads(
            raw, object_pairs_hook=pairs, parse_constant=reject_json_constant, parse_float=finite_json_float
        )
        if not isinstance(data, dict) or data.get("schema") != "coreweave-evidence/v1":
            raise ValueError("unsupported schema")
        now = instant(args.as_of) if args.as_of else datetime.now(timezone.utc)
        captured = instant(data["captured_at"])
        age = (now - captured).total_seconds()
        report.require(
            0 <= age <= 300, "evidence-age", "Snapshot must be within the preceding five minutes.", unknown=True
        )
        for key in ("context", "namespace"):
            expected = data.get("expected_" + key)
            report.require(
                isinstance(expected, str) and bool(expected) and data.get(key) == expected,
                "scope-" + key,
                "Explicit intended and observed scope must agree.",
            )
        analyze(data, report)
        result = report.result()
        result.update(input_sha256=hashlib.sha256(raw).hexdigest(), evaluated_at=now.isoformat())
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OSError, RecursionError, OverflowError):
        result = {
            "status": "blocked",
            "findings": [
                {
                    "code": "invalid-input",
                    "severity": "blocker",
                    "message": "Malformed or incomplete evidence contract. No input content echoed.",
                }
            ],
            "observations": {},
        }
    print(json.dumps(result, indent=2, allow_nan=False))
    return {"reviewed": 0, "blocked": 2, "incomplete": 3}[result["status"]]
