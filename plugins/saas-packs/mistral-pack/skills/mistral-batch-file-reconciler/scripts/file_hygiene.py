#!/usr/bin/env python3
"""Report stored-file hygiene from a capture receipt: no expiry, Workspace visibility, orphans, bytes.

- ``no_expiry``: no ``expiry`` and no ``expires_at`` (documented: kept until deleted).
- ``workspace_visibility``: ``visibility`` is ``workspace`` (the documented default; ``user``
  restricts). A file with no visibility field goes to ``visibility_unknown``.
- Orphaned batch files: ``purpose`` ``batch`` and referenced by no captured job (as an input,
  output or error file). ``source`` ``mistral`` marks an output, anything else an input. When the
  job list is incomplete, or was filtered with ``created_after``, orphans are reported as
  unconfirmed: a referencing job may be unread (an older job's output or error file can be
  created after the filter, so no file is exempt).

Offline and deterministic. Never reads file content.
Usage: file_hygiene.py RECEIPT  (prints JSON; exit 0, or 2 on an invalid receipt)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reconciler_common import ReconcilerError, emit, load_receipt  # noqa: E402


def _bytes(files: list[dict[str, Any]]) -> int:
    return sum(f["bytes"] for f in files if isinstance(f.get("bytes"), int))


def analyse(receipt: dict[str, Any]) -> dict[str, Any]:
    sections = receipt["sections"]
    files = sorted(
        (f for f in sections["files"]["items"] if isinstance(f, dict) and isinstance(f.get("id"), str)),
        key=lambda f: f["id"],
    )
    jobs = [j for j in sections["batch_jobs"]["items"] if isinstance(j, dict)]
    referenced: set[str] = set()
    for job in jobs:
        referenced.update(i for i in job.get("input_files") or [] if isinstance(i, str))
        referenced.update(job[k] for k in ("output_file", "error_file") if isinstance(job.get(k), str))
    jobs_complete = bool(sections["batch_jobs"]["complete"])
    jobs_filtered = bool((receipt.get("filters") or {}).get("created_after"))
    orphans_confirmed = jobs_complete and not jobs_filtered

    no_expiry = [f for f in files if f.get("expiry_hours") is None and f.get("expires_at") is None]
    workspace = [f for f in files if f.get("visibility") == "workspace"]
    visibility_unknown = [f for f in files if f.get("visibility") is None]
    orphans = [f for f in files if f.get("purpose") == "batch" and f["id"] not in referenced]
    orphan_inputs = [f for f in orphans if f.get("source") != "mistral"]
    orphan_outputs = [f for f in orphans if f.get("source") == "mistral"]
    purposes: dict[str, int] = {}
    for f in files:
        key = f.get("purpose") or "unknown"
        purposes[key] = purposes.get(key, 0) + 1

    def ids(group: list[dict[str, Any]]) -> list[str]:
        return [f["id"] for f in group]

    orphan_block = {
        "orphaned_batch_inputs": ids(orphan_inputs),
        "orphaned_batch_inputs_bytes": _bytes(orphan_inputs),
        "orphaned_batch_outputs": ids(orphan_outputs),
        "orphaned_batch_outputs_bytes": _bytes(orphan_outputs),
    }
    return {
        "capture_complete": bool(sections["files"]["complete"]),
        "jobs_capture_complete": jobs_complete,
        "jobs_capture_filtered": jobs_filtered,
        "total_files": len(files),
        "total_bytes": _bytes(files),
        "files_without_size": sum(1 for f in files if not isinstance(f.get("bytes"), int)),
        "purpose_counts": dict(sorted(purposes.items())),
        "no_expiry_count": len(no_expiry),
        "no_expiry_bytes": _bytes(no_expiry),
        "no_expiry": ids(no_expiry),
        "workspace_visibility": ids(workspace),
        "workspace_visibility_bytes": _bytes(workspace),
        "visibility_unknown": ids(visibility_unknown),
        "orphans_confirmed": orphans_confirmed,
        **(
            orphan_block
            if orphans_confirmed
            else {
                "orphaned_batch_inputs": [],
                "orphaned_batch_inputs_bytes": 0,
                "orphaned_batch_outputs": [],
                "orphaned_batch_outputs_bytes": 0,
                "orphaned_batch_files_unconfirmed": ids(orphans),
            }
        ),
        "basis": {
            "no_expiry": "provider fact (doc-only field name)",
            "workspace_visibility": "provider fact (doc-only field name)",
            "orphans": "inferred: no captured job in this Workspace references the file",
        },
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        return emit(ReconcilerError("usage", "file_hygiene.py RECEIPT"))
    try:
        receipt, _ = load_receipt(argv[0])
    except ReconcilerError as exc:
        return emit(exc)
    print(json.dumps(analyse(receipt), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
