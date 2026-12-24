#!/usr/bin/env python3
"""Reconcile the provider's batch jobs with the application's own job ledger.

Ledger: CSV with a ``job_id`` header column, or JSON (a list, or ``{"jobs": [...]}``) of objects
with ``job_id`` (or ``id``). Optional ``status`` and ``created_at`` columns are read; every other
column (notes, prompts, anything) is ignored and never echoed: ledger text is untrusted.

Classes:
- ``unknown_to_app``: at the provider, not in the ledger (provider fact; that the app lost track
  of it is the inference).
- ``missing_at_provider``: in the ledger, not in a COMPLETE capture of the key's Workspace.
  When the job list was truncated the same IDs go to ``missing_at_provider_unconfirmed``; when the
  ledger row predates a ``created_after`` filter they go to ``outside_capture_filter``. Under a
  ``created_after`` filter a row with no ``created_at`` cannot be placed inside the window, so it
  also goes to ``missing_at_provider_unconfirmed``.
- ``status_mismatch``: in both, the ledger's status differs from the provider's.

Usage: reconcile_ledger.py RECEIPT LEDGER  (prints JSON; exit 0, or 2 on invalid input)
"""

from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reconciler_common import (  # noqa: E402
    MAX_LEDGER_BYTES,
    MAX_LEDGER_ROWS,
    ReconcilerError,
    emit,
    load_receipt,
    read_bounded,
    safe_id,
    safe_status,
    to_epoch,
)


def load_ledger(path: str | Path) -> dict[str, Any]:
    """Return {"rows": [{job_id, status, created_at}], "invalid_rows": n, "duplicate_ids": [...]}."""
    raw = read_bounded(path, MAX_LEDGER_BYTES, "invalid_ledger")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ReconcilerError("invalid_ledger", "ledger must be UTF-8") from None
    records: list[Any]
    if text.lstrip().startswith(("[", "{")):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            raise ReconcilerError("invalid_ledger", "ledger JSON does not parse") from None
        records = data.get("jobs") if isinstance(data, dict) else data
        if not isinstance(records, list):
            raise ReconcilerError("invalid_ledger", 'JSON ledger must be a list or {"jobs": [...]}')
    else:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "job_id" not in [f.strip() for f in reader.fieldnames]:
            raise ReconcilerError("invalid_ledger", "CSV ledger needs a job_id header column")
        records = [{(k or "").strip(): v for k, v in row.items()} for row in reader]
    if len(records) > MAX_LEDGER_ROWS:
        raise ReconcilerError("invalid_ledger", f"more than {MAX_LEDGER_ROWS} ledger rows")
    rows: list[dict[str, Any]] = []
    invalid = 0
    seen: set[str] = set()
    duplicates: set[str] = set()
    for record in records:
        if not isinstance(record, dict):
            invalid += 1
            continue
        raw_id = record.get("job_id") or record.get("id")
        job_id = safe_id(raw_id.strip()) if isinstance(raw_id, str) else None
        if job_id is None:
            invalid += 1
            continue
        if job_id in seen:
            duplicates.add(job_id)
            continue
        seen.add(job_id)
        rows.append(
            {
                "job_id": job_id,
                "status": safe_status(record.get("status")) if record.get("status") else None,
                "created_at": to_epoch(record.get("created_at")) if record.get("created_at") else None,
            }
        )
    return {"rows": rows, "invalid_rows": invalid, "duplicate_ids": sorted(duplicates)}


def reconcile(receipt: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    section = receipt["sections"]["batch_jobs"]
    provider = {j["id"]: j for j in section["items"] if isinstance(j, dict) and isinstance(j.get("id"), str)}
    rows = {r["job_id"]: r for r in ledger["rows"]}
    complete = bool(section["complete"])
    created_after = to_epoch((receipt.get("filters") or {}).get("created_after"))

    unknown_to_app = sorted(set(provider) - set(rows))
    missing, unconfirmed, outside = [], [], []
    for job_id in sorted(set(rows) - set(provider)):
        created = rows[job_id]["created_at"]
        if created_after is not None and created is not None and created <= created_after:
            outside.append(job_id)
        elif not complete or (created_after is not None and created is None):
            unconfirmed.append(job_id)
        else:
            missing.append(job_id)
    mismatches = []
    for job_id in sorted(set(rows) & set(provider)):
        claimed = rows[job_id]["status"]
        actual = provider[job_id].get("status")
        if claimed is not None and claimed != actual:
            mismatches.append({"id": job_id, "ledger_status": claimed, "provider_status": actual})
    return {
        "ledger_rows": len(rows),
        "ledger_invalid_rows": ledger["invalid_rows"],
        "ledger_duplicate_ids": ledger["duplicate_ids"],
        "provider_jobs": len(provider),
        "capture_complete": complete,
        "counts": {
            "unknown_to_app": len(unknown_to_app),
            "missing_at_provider": len(missing),
            "missing_at_provider_unconfirmed": len(unconfirmed),
            "outside_capture_filter": len(outside),
            "status_mismatch": len(mismatches),
        },
        "unknown_to_app": unknown_to_app,
        "missing_at_provider": missing,
        "missing_at_provider_unconfirmed": unconfirmed,
        "outside_capture_filter": outside,
        "status_mismatch": mismatches,
        "basis": {
            "unknown_to_app": "provider fact (job exists); inferred: the application lost track of it",
            "missing_at_provider": "ledger claim not found in a complete capture of the key's one Workspace",
            "status_mismatch": "provider fact versus ledger claim",
        },
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        return emit(ReconcilerError("usage", "reconcile_ledger.py RECEIPT LEDGER"))
    try:
        receipt, _ = load_receipt(argv[0])
        ledger = load_ledger(argv[1])
    except ReconcilerError as exc:
        return emit(exc)
    print(json.dumps(reconcile(receipt, ledger), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
