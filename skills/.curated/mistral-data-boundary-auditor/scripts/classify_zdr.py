#!/usr/bin/env python3
"""Classify each Mistral call path against the dated zero-data-retention (ZDR) table.

Input: the JSON from ``scan_endpoints.py``; optionally the reviewer's requirements file (which
paths must be ZDR-covered) and the capture receipt (to check each model ID against the models the
key can see). Output: one row per call path with its ZDR class:

- ``zdr_eligible``: an endpoint ZDR covers, with a model not known to be Labs or Public Preview.
  Eligible is not the same as covered: whether Mistral approved ZDR for this account is account
  state this skill cannot see.
- ``zdr_excluded``: an endpoint or store ZDR does not cover (agents, conversations, libraries,
  batch, /v1/files, Observability traces).
- ``zdr_excluded_public_preview``: a covered endpoint called with a Public Preview model.

On a ZDR-required path, ``zdr_requirement_met`` is True only for an eligible endpoint whose model
stage the dated table records. When the model is not in the table, or no model literal was found
near the call, it is None (unverified), never True.

Read-only and offline. Exit codes: 0 written; 2 error (fixed code on stdout).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import boundary_tables as tables  # noqa: E402

SIDE_FILE_LIMIT = 4 * 1024 * 1024
# Model stages that cannot show a ZDR-required path is covered.
UNVERIFIED_STAGES = ("not_in_table", "no_model_literal_found")


class InputError(Exception):
    def __init__(self, code: str, hint: str = ""):
        super().__init__(code)
        self.code = code
        self.hint = hint


def load_json(path: str | None, code: str) -> Any:
    if path is None:
        return None
    try:
        with open(path, "rb") as source:
            raw = source.read(SIDE_FILE_LIMIT + 1)
    except OSError:
        raise InputError(code, f"cannot read {path}") from None
    if len(raw) > SIDE_FILE_LIMIT:
        raise InputError(code, f"{path} is larger than {SIDE_FILE_LIMIT} bytes")
    try:
        return json.loads(raw)
    except ValueError:
        raise InputError(code, f"{path} is not JSON") from None


def check_scan(scan: Any) -> dict[str, Any]:
    if not isinstance(scan, dict) or scan.get("scan_kind") != "mistral-endpoint-scan":
        raise InputError("invalid_scan", "expected the JSON written by scan_endpoints.py")
    if not isinstance(scan.get("call_paths"), list):
        raise InputError("invalid_scan", "call_paths must be a list")
    return scan


def check_requirements(requirements: Any) -> dict[str, Any]:
    if requirements is None:
        return {}
    if not isinstance(requirements, dict):
        raise InputError("invalid_requirements", "requirements must be a JSON object")
    region = requirements.get("required_region")
    if region is not None and region not in ("eu", "us", "global"):
        raise InputError("invalid_requirements", "required_region is eu, us, global or absent")
    paths = requirements.get("zdr_required_paths", [])
    if not isinstance(paths, list) or not all(isinstance(p, str) and p for p in paths):
        raise InputError("invalid_requirements", "zdr_required_paths must be a list of glob strings")
    return requirements


def model_stage(model: str | None) -> str:
    if model is None:
        return "no_model_literal_found"
    if tables.public_preview_reason(model) is not None:
        return "public_preview"
    if model in tables.LISTED_WITHOUT_PREVIEW_LABEL:
        return "listed_without_preview_label"
    return "not_in_table"


def visible_models(receipt: Any) -> set[str] | None:
    """Model IDs (and aliases) the key could see, or None when no model list was captured."""
    if not isinstance(receipt, dict):
        return None
    models = receipt.get("models")
    if not isinstance(models, dict) or models.get("state") != "captured":
        return None
    seen: set[str] = set()
    for item in models.get("items", []):
        if isinstance(item, dict):
            if isinstance(item.get("id"), str):
                seen.add(item["id"])
            for alias in item.get("aliases") or []:
                if isinstance(alias, str):
                    seen.add(alias)
    return seen


def classify_call(call: dict[str, Any], zdr_globs: list[str], visible: set[str] | None) -> dict[str, Any]:
    surface = call.get("surface")
    if surface not in tables.SURFACE_ZDR:
        raise InputError("invalid_scan", "unknown surface in scan")
    scope, reason = tables.SURFACE_ZDR[surface]
    model = call.get("model")
    stage = model_stage(model)
    if scope == "excluded":
        zdr_class = "zdr_excluded"
    elif stage == "public_preview":
        zdr_class = "zdr_excluded_public_preview"
        reason = "Labs and Public Preview models are excluded from ZDR: " + str(tables.public_preview_reason(model))
    else:
        zdr_class = "zdr_eligible"
    required = any(fnmatch.fnmatchcase(call.get("file", ""), pattern) for pattern in zdr_globs)
    if not required:
        met: bool | None = None
    elif zdr_class != "zdr_eligible":
        met = False
    elif stage in UNVERIFIED_STAGES:
        met = None  # an eligible endpoint, but the model's stage is unknown: unverified, not met
    else:
        met = True
    row = {
        "file": call.get("file"),
        "line": call.get("line"),
        "surface": surface,
        "model": model,
        "model_stage": stage,
        "model_visible_to_key": None if visible is None or model is None else model in visible,
        "host": call.get("host"),
        "host_source": call.get("host_source"),
        "zdr_class": zdr_class,
        "reason": reason,
        "zdr_required": required,
        "zdr_requirement_met": met,
        "zdr_requirement_unverified": required and met is None,
    }
    return row


def classify(scan: dict[str, Any], requirements: dict[str, Any], receipt: Any = None) -> dict[str, Any]:
    globs = list(requirements.get("zdr_required_paths", []))
    visible = visible_models(receipt)
    rows = [classify_call(call, globs, visible) for call in scan["call_paths"]]
    counts = {name: 0 for name in ("zdr_eligible", "zdr_excluded", "zdr_excluded_public_preview")}
    by_surface: dict[str, int] = {}
    for row in rows:
        counts[row["zdr_class"]] += 1
        by_surface[row["surface"]] = by_surface.get(row["surface"], 0) + 1
    return {
        "call_paths": rows,
        "counts": dict(counts, total=len(rows)),
        "by_surface": dict(sorted(by_surface.items())),
        "zdr_required_not_met": sum(1 for r in rows if r["zdr_requirement_met"] is False),
        "zdr_required_unverified": sum(1 for r in rows if r["zdr_requirement_unverified"]),
        "models_not_visible_to_key": sorted(
            {r["model"] for r in rows if r["model_visible_to_key"] is False and r["model"]}
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scan", help="JSON written by scan_endpoints.py")
    parser.add_argument("--requirements", help="reviewer requirements JSON (see references/receipt-contract.md)")
    parser.add_argument("--receipt", help="capture receipt from capture_boundary.py (optional)")
    args = parser.parse_args(argv)
    try:
        scan = check_scan(load_json(args.scan, "invalid_scan"))
        requirements = check_requirements(load_json(args.requirements, "invalid_requirements"))
        receipt = load_json(args.receipt, "invalid_receipt")
        result = classify(scan, requirements, receipt)
    except InputError as exc:
        print(json.dumps({"error": exc.code, "hint": exc.hint}, sort_keys=True))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
