#!/usr/bin/env python3
"""Compare the user-recorded settings checklist in a receipt with the supplied policy. Offline, stdlib only.

Granola has no settings API, so both inputs are user-supplied. A policy rule matches a recorded
setting with the same ``key`` and the same ``scope``; a rule scope ending in ``*`` (``team:*``)
matches every recorded scope with that prefix, so Heads Up off for one team is one difference, not
one per team. Values compare as lower-cased text, so ``"on"`` and ``"On"`` are equal and ``365`` and
``"365"`` are equal. Each difference cites the checklist row (scope, recorded value, screenshot path
and the date it was recorded). Recorded settings with no rule, and rules with no recorded setting,
are reported as coverage, never as differences.

Exit 0 no differences, 1 differences, 2 invalid input or nothing to compare (a fixed code on stdout).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from exposure_common import ExposureError, emit, load_receipt  # noqa: E402


def _norm(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip().lower()


def _scope_match(rule_scope: str, scope: str) -> bool:
    if rule_scope.endswith("*"):
        return scope.startswith(rule_scope[:-1])
    return rule_scope == scope


def compare(settings: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any]:
    if not settings.get("supplied") or not policy.get("supplied"):
        missing = [name for name, block in (("settings", settings), ("policy", policy)) if not block.get("supplied")]
        return {
            "compared": False,
            "not_supplied": missing,
            "differences": [],
            "settings_recorded": len(settings.get("rows", [])),
        }
    rows = settings["rows"]
    rules = policy["rules"]
    differences, matching, no_rule = [], [], []
    used = set()
    for row in rows:
        candidates = [
            (i, r)
            for i, r in enumerate(rules)
            if r["key"] == row["key"] and _scope_match(str(r["scope"]), str(row["scope"]))
        ]
        if not candidates:
            no_rule.append({"key": row["key"], "scope": row["scope"]})
            continue
        exact = [c for c in candidates if c[1]["scope"] == row["scope"]]
        index, rule = (exact or candidates)[0]
        used.add(index)
        cite = {
            "key": row["key"],
            "scope": row["scope"],
            "policy": rule["expected"],
            "recorded": row["value"],
            "policy_scope": rule["scope"],
            "screenshot": row.get("screenshot"),
            "recorded_on": settings.get("recorded_on"),
            "basis": "stated (user-recorded checklist; no settings API)",
        }
        (matching if _norm(row["value"]) == _norm(rule["expected"]) else differences).append(cite)
    unrecorded = [{"key": r["key"], "scope": r["scope"]} for i, r in enumerate(rules) if i not in used]
    return {
        "compared": True,
        "settings_recorded": len(rows),
        "policy_rules": len(rules),
        "differences": differences,
        "matching": len(matching),
        "recorded_without_rule": no_rule,
        "rules_without_recorded_setting": unrecorded,
        "recorded_on": settings.get("recorded_on"),
        "recorded_by": settings.get("recorded_by"),
        "settings_sha256": settings.get("sha256"),
        "policy_sha256": policy.get("sha256"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("receipt", type=Path)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return emit(ExposureError("invalid_arguments", "see --help"))
    try:
        receipt = load_receipt(args.receipt)
        result = compare(receipt.get("settings") or {}, receipt.get("policy") or {})
    except ExposureError as exc:
        return emit(exc)
    except (KeyError, TypeError):
        return emit(ExposureError("invalid_receipt", "settings or policy block is malformed"))
    if not result["compared"]:
        return emit(ExposureError("settings_not_supplied", "capture again with --settings and --policy"))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if result["differences"] else 0


if __name__ == "__main__":
    sys.exit(main())
