#!/usr/bin/env python3
"""Classify captured Mistral batch jobs: past their own timeout, timeout unknown, partial failure.

Rules (documented facts from pack research 002 section 3, retrieved 2026-12-16):
- A job's timeout is its own ``timeout_hours`` (documented default 24, below 7 days). The script
  reads it from the list entry, else from the detail read; it never assumes the default.
- An active job (QUEUED, RUNNING, CANCELLATION_REQUESTED) whose age exceeds its own timeout is
  ``past_own_timeout``. With no ``timeout_hours`` it is ``timeout_unknown``, never stuck.
- A finished job with ``failed_requests > 0`` is a partial failure; without an ``error_file`` it is
  ``partial_failure_error_file_missing``.

Age is measured from ``created_at`` to the receipt's ``as_of``. Offline and deterministic.
Usage: classify_jobs.py RECEIPT  (prints JSON; exit 0, or 2 on an invalid receipt)
"""

from __future__ import annotations

import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reconciler_common import (  # noqa: E402
    ACTIVE_STATUSES,
    REFERENCE,
    ReconcilerError,
    emit,
    load_receipt,
    to_epoch,
)

CLASSES = (
    "past_own_timeout",
    "active_within_timeout",
    "timeout_unknown",
    "partial_failure",
    "partial_failure_error_file_missing",
    "failed",
    "timeout_exceeded",
    "cancelled",
    "clean_success",
    "status_unrecognised",
)
TWO_PLACES = Decimal("0.01")


def hours(seconds: int) -> str:
    return str((Decimal(seconds) / Decimal(3600)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP))


def percent(part: int, whole: int) -> str | None:
    if not whole:
        return None
    return str((Decimal(part) * 100 / Decimal(whole)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP))


def classify_job(job: dict[str, Any], as_of: int, detail: dict[str, Any] | None) -> dict[str, Any]:
    status = job.get("status")
    timeout = job.get("timeout_hours")
    timeout_source = "list" if timeout is not None else None
    if timeout is None and detail and detail.get("timeout_hours") is not None:
        timeout, timeout_source = detail["timeout_hours"], "detail"
    created = to_epoch(job.get("created_at"))
    elapsed = as_of - created if created is not None else None
    failed = job.get("failed_requests") or 0
    total = job.get("total_requests")
    row: dict[str, Any] = {
        "id": job["id"],
        "status": status,
        "elapsed_hours": hours(elapsed) if elapsed is not None else None,
        "timeout_hours": timeout,
        "timeout_source": timeout_source,
        "failed_requests": job.get("failed_requests"),
        "total_requests": total,
        "basis": "provider_fact",
    }
    if status in ACTIVE_STATUSES:
        if timeout is None:
            row["class"] = "timeout_unknown"
            if elapsed is not None:
                # Inference only: true if the job had been created with the documented default.
                row["older_than_documented_default"] = elapsed > REFERENCE["documented_default_timeout_hours"] * 3600
                row["basis"] = "provider_fact; timeout not in capture"
        elif elapsed is None:
            row["class"] = "timeout_unknown"
            row["basis"] = "provider_fact; created_at not in capture"
        elif elapsed > timeout * 3600:
            row["class"] = "past_own_timeout"
        else:
            row["class"] = "active_within_timeout"
        if timeout is not None and not 0 < timeout < REFERENCE["documented_timeout_ceiling_hours"]:
            row["timeout_outside_documented_range"] = True
    elif status == "SUCCESS" and failed > 0:
        row["class"] = "partial_failure" if job.get("error_file") else "partial_failure_error_file_missing"
        row["error_file"] = job.get("error_file")
        row["failure_rate_pct"] = percent(failed, total or 0)
    elif status == "SUCCESS":
        row["class"] = "clean_success"
    elif status == "FAILED":
        row["class"] = "failed"
    elif status == "TIMEOUT_EXCEEDED":
        row["class"] = "timeout_exceeded"
    elif status == "CANCELLED":
        row["class"] = "cancelled"
    else:
        row["class"] = "status_unrecognised"
    return row


def classify(receipt: dict[str, Any]) -> dict[str, Any]:
    as_of = to_epoch(receipt["window"]["as_of"])
    assert as_of is not None
    details = (receipt["sections"].get("job_details") or {}).get("items") or {}
    rows = [
        classify_job(job, as_of, details.get(job["id"]))
        for job in receipt["sections"]["batch_jobs"]["items"]
        if isinstance(job, dict) and isinstance(job.get("id"), str)
    ]
    rows.sort(key=lambda r: r["id"])
    classes = {name: [r["id"] for r in rows if r["class"] == name] for name in CLASSES}
    return {
        "as_of": receipt["window"]["as_of"],
        "capture_complete": receipt["sections"]["batch_jobs"]["complete"],
        "job_count": len(rows),
        "counts": {name: len(ids) for name, ids in classes.items()},
        "classes": classes,
        "jobs": rows,
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        return emit(ReconcilerError("usage", "classify_jobs.py RECEIPT"))
    try:
        receipt, _ = load_receipt(argv[0])
    except ReconcilerError as exc:
        return emit(exc)
    print(json.dumps(classify(receipt), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
