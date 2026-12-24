#!/usr/bin/env python3
"""Join a drift usage scan to the dated reference table and, when supplied, the live model list.

Deterministic: the same usages, table, live list and ``--as-of`` date always give the same
findings. Every day count and every status comes from this script, never from the model.

Each finding carries a ``certainty``:
  confirmed        backed by live GET /v1/models, or by a lockfile/manifest version fact
  reference_table  backed only by the dated reference table (not confirmed live)
  offline_replay   backed only by a --fixtures capture replay (synthetic or saved; never a live read)
  at_risk          an alias that may be repointed, or code that breaks only on an SDK upgrade

A capture receipt whose ``context.offline`` is true never yields ``confirmed`` or a "live"
source string: the model list was replayed from files, not read from Mistral.

Usage:
  python3 classify_drift.py --usages usages.json --as-of 2026-12-16 \
      [--models models-receipt.json] --out drift.json

Exit codes: 0 no findings; 1 findings present; 2 held input (unreadable or wrong-kind file).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_TABLE = Path(__file__).resolve().parents[1] / "references" / "drift-reference.json"
CERTAINTY_ORDER = {"confirmed": 0, "reference_table": 1, "offline_replay": 2, "at_risk": 3}
NO_REPLACEMENT = "no documented replacement"


class Held(Exception):
    """Input the script refuses to analyse; the message is a fixed code."""


def parse_day(value: str, what: str) -> dt.date:
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        raise Held(f"invalid_date:{what}") from None


def version_tuple(value: str | None) -> tuple[int, ...] | None:
    if not value:
        return None
    parts = re.findall(r"\d+", value.split("+", 1)[0].split("-", 1)[0])
    return tuple(int(p) for p in parts[:3]) if parts else None


def load_json(path: str, what: str) -> Any:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        raise Held(f"{what}_not_found") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise Held(f"{what}_unreadable") from None


def load_live(path: str | None) -> dict[str, Any]:
    """Index a models capture receipt, a bare /v1/models body or a bare list by ID and alias.

    The result carries where the list came from: ``offline`` (a --fixtures replay), the
    ``certainty`` a finding backed by this list may claim, and the ``source`` label to print.
    """
    if not path:
        return {
            "read": False,
            "offline": False,
            "index": {},
            "captured_at": None,
            "model_count": 0,
            "certainty": None,
            "source": None,
        }
    data = load_json(path, "models")
    captured_at = None
    offline = False
    kind = "body"
    if isinstance(data, dict) and data.get("receipt_kind") == "mistral-models":
        context = data.get("context") or {}
        captured_at = context.get("captured_at")
        offline = bool(context.get("offline")) or str(context.get("source_host", "")).startswith("fixtures")
        kind = "receipt"
        data = data.get("response")
    if isinstance(data, dict):
        data = data.get("data")
    if not isinstance(data, list):
        raise Held("models_not_a_model_list")
    index: dict[str, dict[str, Any]] = {}
    for model in data:
        if not isinstance(model, dict) or not isinstance(model.get("id"), str):
            continue
        index.setdefault(model["id"], model)
        for alias in model.get("aliases") or []:
            if isinstance(alias, str):
                index.setdefault(alias, model)
    if offline:
        source = "offline capture replay (synthetic, not live)"
    elif kind == "receipt":
        source = f"live GET /v1/models (captured {captured_at or 'time not recorded'})"
    else:
        source = "saved GET /v1/models body (capture time and host not recorded)"
    return {
        "read": True,
        "offline": offline,
        "index": index,
        "captured_at": captured_at,
        "model_count": len(data),
        "certainty": "offline_replay" if offline else "confirmed",
        "source": source,
    }


def resolve_sdk(pins: list[dict[str, Any]], package: str) -> dict[str, Any]:
    """Versions that decide version-dependent findings: lockfile facts first, then exact pins."""
    locked = sorted(
        {
            p["version"]
            for p in pins
            if p["package"] == package and p.get("source_kind") == "lockfile" and p.get("version")
        }
    )
    exact = sorted(
        {
            p["version"]
            for p in pins
            if p["package"] == package
            and p.get("source_kind") == "manifest"
            and p.get("operator") == "=="
            and p.get("version")
        }
    )
    versions = locked or exact
    return {"versions": versions, "basis": "lockfile" if locked else ("manifest" if exact else "none")}


def model_finding(
    usage: dict[str, Any], table: dict[str, Any], live: dict[str, Any], as_of: dt.date, meta: dict[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    """Return (finding, flag) or (None, flag) for one model ID usage.

    flag is ``"unclassified"`` (in neither source), ``"live_conflict"`` (the table flags it but
    the model list shows no deprecation; the table finding is kept) or None.
    """
    model_id = usage["value"]
    ref = table.get(model_id)
    sources = meta["sources"]
    live_entry = live["index"].get(model_id) if live["read"] else None
    list_word = "offline replay" if live["offline"] else "live"
    base = {k: usage[k] for k in ("file", "line", "kind", "value")}
    if usage.get("via"):
        base["via"] = usage["via"]
    notes: list[str] = []
    notes_offline = ["model list from an offline capture replay, not a live read"] if live["offline"] else []
    ref_date = parse_day(ref["retirement_date"], "table_retirement") if ref and ref.get("retirement_date") else None

    if live_entry is not None and live_entry.get("deprecation"):
        date = parse_day(live_entry["deprecation"], "live_deprecation")
        replacement = live_entry.get("deprecation_replacement_model")
        if as_of >= date:
            status, certainty = "retired", live["certainty"]
        elif ref and ref.get("status") == "alias-at-risk":
            status, certainty = "alias-at-risk", "at_risk"
        else:
            status, certainty = "retiring", live["certainty"]
        if ref_date and ref_date != date:
            notes.append(f"reference table says {ref_date.isoformat()}; the {list_word} model list wins")
        return (
            {
                **base,
                "status": status,
                "retirement_date": date.isoformat(),
                "replacement": replacement if replacement else (ref or {}).get("replacement_note", NO_REPLACEMENT),
                "certainty": certainty,
                "source": live["source"],
                "notes": notes + notes_offline,
            },
            None,
        )

    absent = live["read"] and live_entry is None
    if ref is None:
        if not absent:
            return None, "unclassified"
        return (
            {
                **base,
                "status": "absent-from-live-list",
                "retirement_date": None,
                "replacement": "not applicable: check the string is a model ID, then the key's Workspace, plan and region (--base-url)",
                "certainty": live["certainty"],
                "source": live["source"],
                "notes": [
                    f"not in the reference table and absent from the {list_word} model list; it may be retired, "
                    "unavailable to this key, or not a model ID"
                ]
                + notes_offline,
            },
            None,
        )

    status = ref.get("status")
    if status == "current":
        if absent:
            return (
                {
                    **base,
                    "status": "absent-from-live-list",
                    "retirement_date": None,
                    "replacement": "not applicable: check the key's Workspace, plan and region (--base-url)",
                    "certainty": live["certainty"],
                    "source": live["source"],
                    "notes": [
                        f"the reference table lists this model as current, but the {list_word} model list does not include it"
                    ]
                    + notes_offline,
                },
                None,
            )
        return None, None

    # A dated table entry (retiring or alias-at-risk) is retired once --as-of reaches its date.
    if ref_date and as_of >= ref_date and status in ("retiring", "alias-at-risk"):
        status = "retired"
    certainty = "at_risk" if status == "alias-at-risk" else "reference_table"
    source = f"reference table {meta['retrieved']} ({sources.get(ref.get('source', ''), ref.get('source'))})"
    flag = None
    if live_entry is not None:
        # Listed with no deprecation. The field names are doc-only, so the table finding is kept.
        flag = "live_conflict"
        if "deprecation" in live_entry:
            notes.append(
                f"the {list_word} model list shows this ID with deprecation null, which conflicts with the table; "
                "the table finding is kept"
            )
        else:
            notes.append(
                f"the {list_word} model list shows this ID with no deprecation field (the field name is doc-only, "
                "not confirmed live); the table finding is kept"
            )
    elif absent and status == "retired" and not live["offline"]:
        certainty = "confirmed"
        source += f" and its absence from {live['source']}"
        notes.append("absent from the live model list, which corroborates the retirement")
    elif absent:
        notes.append(f"absent from the {list_word} model list")
        if live["offline"] and status == "retired":
            notes.append("an offline replay does not corroborate a retirement")
    if ref.get("retirement_note"):
        notes.append(ref["retirement_note"])
    return (
        {
            **base,
            "status": status,
            "retirement_date": ref_date.isoformat() if ref_date else None,
            "replacement": ref.get("replacement") or ref.get("replacement_note", NO_REPLACEMENT),
            "certainty": certainty,
            "source": source,
            "notes": notes,
        },
        flag,
    )


def code_finding(
    usage: dict[str, Any], rule: dict[str, Any], sdk: dict[str, Any], meta: dict[str, Any]
) -> dict[str, Any]:
    finding = {k: usage[k] for k in ("file", "line", "kind", "value")}
    notes: list[str] = []
    certainty = "reference_table"
    breaks_from = version_tuple(rule.get("breaks_from"))
    if breaks_from:
        versions = sdk["versions"]
        if not versions:
            notes.append(f"applies on {rule['package']} >= {rule['breaks_from']}; no pin found in the repository")
        elif any((version_tuple(v) or ()) >= breaks_from for v in versions):
            certainty = "confirmed"
            notes.append(f"breaks on the {sdk['basis']} version {', '.join(versions)} (>= {rule['breaks_from']})")
        else:
            certainty = "at_risk"
            notes.append(
                f"works on {', '.join(versions)}; breaks on upgrade to {rule['package']} >= {rule['breaks_from']}"
            )
    finding.update(
        {
            "status": rule["status"],
            "retirement_date": None,
            "replacement": rule.get("replacement") or rule.get("replacement_note", NO_REPLACEMENT),
            "certainty": certainty,
            "source": f"reference table {meta['retrieved']} ({meta['sources'].get(rule['source'], rule['source'])})",
            "detail": rule["detail"],
            "notes": notes,
        }
    )
    return finding


def classify(
    usages_doc: dict[str, Any], table_doc: dict[str, Any], live: dict[str, Any], as_of: dt.date
) -> dict[str, Any]:
    if not isinstance(usages_doc, dict) or usages_doc.get("receipt_kind") != "mistral-drift-usages":
        raise Held("usages_wrong_kind")
    if not isinstance(table_doc, dict) or table_doc.get("table") != "mistral-model-sdk-drift-reference":
        raise Held("table_wrong_kind")
    retrieved = parse_day(table_doc["retrieved"], "table_retrieved")
    meta = {"retrieved": retrieved.isoformat(), "sources": dict(table_doc.get("sources") or {})}
    table = {m["id"]: m for m in table_doc.get("models", [])}
    patterns = table_doc.get("code_patterns", {})
    usages = usages_doc.get("usages") or []
    pins = usages_doc.get("sdk_pins") or []
    sdk = resolve_sdk(pins, "mistralai")

    findings: list[dict[str, Any]] = []
    unclassified: set[str] = set()
    live_conflicts: set[str] = set()
    current_notes: dict[str, str] = {}
    for usage in usages:
        if usage.get("kind") == "model_id":
            finding, flag = model_finding(usage, table, live, as_of, meta)
            ref = table.get(usage["value"])
            if finding:
                findings.append(finding)
            if flag == "unclassified":
                unclassified.add(usage["value"])
            elif flag == "live_conflict":
                live_conflicts.add(usage["value"])
            if ref and ref.get("stage_note"):
                current_notes[usage["value"]] = ref["stage_note"]
        elif usage.get("kind") in patterns:
            findings.append(code_finding(usage, patterns[usage["kind"]], sdk, meta))

    compromised = (table_doc.get("compromised_versions") or {}).get("versions", {})
    advisory = (table_doc.get("compromised_versions") or {}).get("advisory", "")
    for pin in pins:
        if pin.get("operator") == "==" and pin.get("version") in compromised.get(pin.get("package"), []):
            findings.append(
                {
                    "file": pin["file"],
                    "line": pin.get("line"),
                    "kind": "sdk_pin",
                    "value": f"{pin['package']} {pin['version']}",
                    "status": "compromised",
                    "retirement_date": None,
                    "replacement": "remove it from the lock and every image or cache; reinstall a clean release from a fresh lock",
                    "certainty": "confirmed",
                    "source": f"{advisory}, reference table {retrieved.isoformat()}",
                    "detail": (
                        f"{advisory} lists {pin['package']} {pin['version']} as compromised; it is pinned in a {pin.get('source_kind')}. "
                        "The advisory counts a version installed during the exposure window, or present in a lockfile, cache or image, as affected"
                    ),
                    "notes": [],
                }
            )

    for finding in findings:
        date = finding.get("retirement_date")
        finding["days_to_retirement"] = (parse_day(date, "finding") - as_of).days if date else None
    findings.sort(key=lambda f: (CERTAINTY_ORDER[f["certainty"]], f["file"], f.get("line") or 0, f["kind"], f["value"]))
    for number, finding in enumerate(findings, 1):
        finding["id"] = f"F{number:02d}"

    table_age = (as_of - retrieved).days
    stale_after = int(table_doc.get("stale_after_days", 30))
    warnings: list[str] = []
    if table_age > stale_after:
        warnings.append(
            f"reference_table_stale: retrieved {retrieved.isoformat()}, {table_age} days before --as-of (limit {stale_after})"
        )
    if table_age < 0:
        warnings.append("as_of_before_table_retrieval: statuses describe the table date, not --as-of")
    if not live["read"]:
        warnings.append("live_model_list_not_read: statuses come from the reference table only")
    elif live["offline"]:
        warnings.append("model_list_offline_replay: the model list is a fixture replay, not a live read")
    if not (usages_doc.get("context") or {}).get("collection_complete", False):
        warnings.append("scan_incomplete: some files were skipped (size, encoding or the file cap)")

    by_status: dict[str, int] = {}
    by_certainty: dict[str, int] = {}
    for finding in findings:
        by_status[finding["status"]] = by_status.get(finding["status"], 0) + 1
        by_certainty[finding["certainty"]] = by_certainty.get(finding["certainty"], 0) + 1

    sdk_versions = []
    packages = table_doc.get("sdk_packages", {})
    for package in sorted({p["package"] for p in pins}):
        entry = {
            "package": package,
            "pins": [
                {k: p.get(k) for k in ("file", "line", "operator", "version", "source_kind", "hash_locked")}
                for p in pins
                if p["package"] == package
            ],
            "latest_known": packages.get(package, {}).get("latest_known"),
        }
        exact = sorted(
            {p["version"] for p in pins if p["package"] == package and p.get("operator") == "==" and p.get("version")}
        )
        entry["versions_disagree"] = len(exact) > 1
        if packages.get(package, {}).get("majors_note"):
            entry["note"] = packages[package]["majors_note"]
        sdk_versions.append(entry)

    return {
        "schema_version": SCHEMA_VERSION,
        "receipt_kind": "mistral-drift-classification",
        "context": {
            "as_of": as_of.isoformat(),
            "repo_name": (usages_doc.get("context") or {}).get("repo_name"),
            "scanned_at": (usages_doc.get("context") or {}).get("scanned_at"),
            "scan_complete": bool((usages_doc.get("context") or {}).get("collection_complete")),
            "table_retrieved": retrieved.isoformat(),
            "table_age_days": table_age,
            "table_stale": table_age > stale_after,
            "live_models": {
                "read": live["read"],
                "offline": live["offline"],
                "source": live["source"],
                "captured_at": live["captured_at"],
                "model_count": live["model_count"],
            },
            "python_sdk_basis": sdk,
        },
        "findings": findings,
        "counts": {
            "total": len(findings),
            "by_status": dict(sorted(by_status.items())),
            "by_certainty": dict(sorted(by_certainty.items())),
        },
        "sdk_versions": sdk_versions,
        "current_model_notes": dict(sorted(current_notes.items())),
        "live_list_conflicts": sorted(live_conflicts),
        "unclassified_model_like_tokens": sorted(unclassified),
        "retired_model_outcomes": table_doc.get("retired_model_outcomes", []),
        "families_without_recorded_ids": (table_doc.get("families_without_recorded_ids") or {}).get("families", []),
        "warnings": warnings,
    }


def write_private(path: Path, data: str, force: bool) -> None:
    if path.exists() or path.is_symlink():
        if not force:
            raise FileExistsError(str(path))
        path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(data)
    os.chmod(path, 0o600)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Classify Mistral model and SDK drift.")
    parser.add_argument("--usages", required=True, help="output of scan_repo.py")
    parser.add_argument("--as-of", required=True, help="date the report is valid for (YYYY-MM-DD)")
    parser.add_argument("--models", help="capture_models.py receipt or a saved GET /v1/models body")
    parser.add_argument("--table", default=str(DEFAULT_TABLE), help="dated reference table (JSON)")
    parser.add_argument("--out", required=True, help="classification JSON to write (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing --out file")
    args = parser.parse_args(argv)
    try:
        as_of = parse_day(args.as_of, "as_of")
        result = classify(
            load_json(args.usages, "usages"), load_json(args.table, "table"), load_live(args.models), as_of
        )
        write_private(Path(args.out), json.dumps(result, indent=2, sort_keys=True) + "\n", args.force)
    except Held as exc:
        print(json.dumps({"error": "held", "reason": str(exc)}))
        return 2
    except FileExistsError:
        print(json.dumps({"error": "output_exists", "hint": "choose a new --out path or pass --force"}))
        return 2
    print(
        json.dumps(
            {
                "status": "classified",
                "out": args.out,
                "findings": result["counts"]["total"],
                "by_certainty": result["counts"]["by_certainty"],
                "warnings": result["warnings"],
            },
            sort_keys=True,
        )
    )
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
