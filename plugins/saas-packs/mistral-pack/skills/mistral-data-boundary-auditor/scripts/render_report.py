#!/usr/bin/env python3
"""Build the Mistral data-boundary report from the code scan, the requirements and the receipt.

Every number in the report is computed here (or in ``classify_zdr.py`` and ``region_check.py``,
which this script calls): call paths per ZDR class, region mismatches, files at rest with no
expiry or Workspace-wide visibility, and, for Enterprise, organization admins with no recent
activity. Documented classes are kept apart from account state the skill cannot see (whether
Mistral approved ZDR, the default retention period), which is listed as open items.

The report never echoes source lines, file names, e-mail addresses or keys: it names call paths
by file and line, files and users by ID.

Read-only and offline. Exit codes: 0 no findings; 1 findings to review; 2 held (fixed code).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import boundary_tables as tables  # noqa: E402
import region_check  # noqa: E402
from classify_zdr import InputError, check_requirements, check_scan, classify, load_json  # noqa: E402

ENTERPRISE_LABEL = "Enterprise only; fixture-tested, not proven live"


def sha256_file(path: str | None) -> str | None:
    if path is None:
        return None
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_receipt(receipt: Any) -> dict[str, Any] | None:
    if receipt is None:
        return None
    if not isinstance(receipt, dict) or receipt.get("receipt_kind") != "mistral-data-boundary-capture":
        raise InputError("invalid_receipt", "expected the receipt written by capture_boundary.py")
    return receipt


def parse_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise InputError("invalid_as_of", "give --as-of as YYYY-MM-DD") from None


def parse_instant(value: Any) -> dt.datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


def files_at_rest(receipt: dict[str, Any] | None) -> dict[str, Any]:
    if receipt is None:
        return {"state": "not_read", "reason": "no capture receipt supplied"}
    files = receipt.get("files") or {}
    if files.get("state") != "captured":
        return {"state": "not_read", "reason": files.get("state", "absent")}
    items = [f for f in files.get("items", []) if isinstance(f, dict)]
    no_expiry = [f for f in items if "expiry" in f and f["expiry"] is None]
    expiry_absent = [f for f in items if "expiry" not in f]
    by_purpose: dict[str, int] = {}
    for f in items:
        key = str(f.get("purpose") or "unknown")
        by_purpose[key] = by_purpose.get(key, 0) + 1
    visibility = [f.get("visibility") for f in items]
    return {
        "state": "captured",
        "complete": files.get("complete") is True,
        "total": len(items),
        "total_bytes": sum(f.get("bytes") or 0 for f in items if isinstance(f.get("bytes"), int)),
        "no_expiry": len(no_expiry),
        "no_expiry_ids": sorted(str(f.get("id")) for f in no_expiry),
        "no_expiry_bytes": sum(f.get("bytes") or 0 for f in no_expiry if isinstance(f.get("bytes"), int)),
        "expiry_not_returned": len(expiry_absent),
        "workspace_visible": sum(1 for v in visibility if v == "workspace"),
        "workspace_visible_ids": sorted(str(f.get("id")) for f in items if f.get("visibility") == "workspace"),
        "user_visible": sum(1 for v in visibility if v == "user"),
        "visibility_not_returned": sum(1 for f in items if "visibility" not in f),
        "by_purpose": dict(sorted(by_purpose.items())),
        "zdr_note": "every stored file is outside ZDR (/v1/files and batch files are not covered)",
    }


def user_roles(user: dict[str, Any]) -> list[str]:
    roles = []
    if isinstance(user.get("role"), str):
        roles.append(user["role"])
    if isinstance(user.get("roles"), list):
        roles.extend(r for r in user["roles"] if isinstance(r, str))
    return sorted(set(roles))


def enterprise_access(receipt: dict[str, Any] | None, as_of: dt.date, inactive_days: int) -> dict[str, Any]:
    if receipt is None:
        return {"state": "not_read", "reason": "no capture receipt supplied", "label": ENTERPRISE_LABEL}
    admin = receipt.get("admin") or {}
    if admin.get("state") != "captured":
        return {"state": "not_read", "reason": admin.get("state", "absent"), "label": ENTERPRISE_LABEL}
    users_part = admin.get("users") or {}
    roles_part = admin.get("roles") or {}
    out: dict[str, Any] = {"state": "captured", "label": ENTERPRISE_LABEL, "inactive_after_days": inactive_days}
    if users_part.get("state") != "captured":
        out["users_state"] = users_part.get("state", "absent")
        return out
    users = [u for u in users_part.get("items", []) if isinstance(u, dict)]
    cutoff = dt.datetime.combine(as_of, dt.time(), dt.timezone.utc) - dt.timedelta(days=inactive_days)
    by_role: dict[str, int] = {}
    admins, inactive, no_activity = [], [], []
    for user in users:
        roles = user_roles(user)
        for role in roles or ["unknown"]:
            by_role[role] = by_role.get(role, 0) + 1
        if "organization_admin" in roles:
            admins.append(str(user.get("id")))
            seen = parse_instant(user.get("last_activity_at"))
            if seen is None:
                no_activity.append(str(user.get("id")))
            elif seen < cutoff:
                inactive.append(str(user.get("id")))
    out.update(
        {
            "users_total": len(users),
            "by_role": dict(sorted(by_role.items())),
            "organization_admins": len(admins),
            "inactive_organization_admin_ids": sorted(inactive),
            "organization_admins_without_activity_field": sorted(no_activity),
            "roles_defined": len(roles_part.get("items", [])) if roles_part.get("state") == "captured" else None,
        }
    )
    return out


def build_report(
    scan: dict[str, Any],
    requirements: dict[str, Any],
    receipt: dict[str, Any] | None,
    as_of: dt.date,
    inactive_days: int = 90,
    input_hashes: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    zdr = classify(scan, requirements, receipt)
    region = region_check.check(scan, requirements)
    files = files_at_rest(receipt)
    enterprise = enterprise_access(receipt, as_of, inactive_days)
    findings: list[dict[str, Any]] = []

    not_met = [r for r in zdr["call_paths"] if r["zdr_requirement_met"] is False]
    if not_met:
        findings.append(
            {
                "code": "zdr_required_path_not_covered",
                "count": len(not_met),
                "call_paths": [f"{r['file']}:{r['line']} {r['surface']} {r['zdr_class']}" for r in not_met],
            }
        )
    unverified_required = [r for r in zdr["call_paths"] if r["zdr_requirement_unverified"]]
    if unverified_required:
        findings.append(
            {
                "code": "zdr_required_path_model_stage_unknown",
                "count": len(unverified_required),
                "call_paths": [
                    f"{r['file']}:{r['line']} {r['surface']} {r['model_stage']}" for r in unverified_required
                ],
            }
        )
    if region["requirement_not_met"]:
        findings.append(
            {
                "code": "region_requirement_not_met",
                "count": region["requirement_not_met"],
                "required_region": region["required_region"],
                "observed_hosts": region["observed_hosts"],
            }
        )
    if region["region_unknown"]:
        findings.append({"code": "region_unknown_host_ambiguous", "count": region["region_unknown"]})
    if region["model_unavailable_in_region"]:
        findings.append({"code": "model_unavailable_in_region", "count": region["model_unavailable_in_region"]})
    if files["state"] == "captured" and files["no_expiry"]:
        findings.append({"code": "files_without_expiry", "count": files["no_expiry"], "ids": files["no_expiry_ids"]})
    if files["state"] == "captured" and files["workspace_visible"]:
        findings.append(
            {
                "code": "files_workspace_visible",
                "count": files["workspace_visible"],
                "ids": files["workspace_visible_ids"],
            }
        )
    if enterprise.get("inactive_organization_admin_ids"):
        findings.append(
            {
                "code": "inactive_organization_admin",
                "count": len(enterprise["inactive_organization_admin_ids"]),
                "ids": enterprise["inactive_organization_admin_ids"],
                "label": ENTERPRISE_LABEL,
            }
        )
    if zdr["models_not_visible_to_key"]:
        findings.append(
            {
                "code": "model_not_visible_to_key",
                "count": len(zdr["models_not_visible_to_key"]),
                "models": zdr["models_not_visible_to_key"],
            }
        )

    open_items = [
        {
            "code": "zdr_approval_not_visible",
            "detail": "whether Mistral approved ZDR for this account is shown only in the Admin Panel; confirm it",
        },
        {
            "code": "default_retention_unknown",
            "detail": "the default retention period for non-ZDR API data is not stated in the docs read (research Q12)",
        },
        {
            "code": "training_opt_out_separate",
            "detail": "training opt-out is a separate control from ZDR and does not apply to Public Preview models",
        },
    ]
    if any(r["model"] == "mistral-large-latest" for r in zdr["call_paths"]):
        open_items.append(
            {
                "code": "large_4_stage_unknown",
                "detail": "Large 4 stage is Unknown (research Q8); treated as Public Preview",
            }
        )
    if any(
        r["model_stage"] == "public_preview" and (r["model"] or "").startswith("voxtral-") for r in zdr["call_paths"]
    ):
        open_items.append(
            {
                "code": "voxtral_stage_by_prefix",
                "detail": "every voxtral-* ID is treated as Public Preview (Voxtral 3 family, exact IDs not "
                "recorded); confirm each ID's stage on the models page",
            }
        )
    unverified = sorted({r["model"] for r in zdr["call_paths"] if r["model_stage"] == "not_in_table" and r["model"]})
    if unverified:
        open_items.append({"code": "model_stage_not_in_table", "models": unverified})
    warnings = []
    stale = tables.stale_warning(as_of)
    if stale:
        warnings.append(stale)
    if not scan.get("scan_complete", False):
        warnings.append("code scan incomplete: some files were unreadable, too large or over the file cap")
    if receipt is not None and receipt.get("collection_complete") is not True:
        warnings.append("API capture incomplete: collection_complete is false")
    if files["state"] == "captured" and files["expiry_not_returned"]:
        warnings.append(
            f"doc-only field expiry not returned for {files['expiry_not_returned']} file(s); "
            "the no-expiry check could not run for them"
        )
    if files["state"] == "captured" and files["visibility_not_returned"]:
        warnings.append(
            f"doc-only field visibility not returned for {files['visibility_not_returned']} file(s); "
            "the Workspace-visibility check could not run for them"
        )
    if enterprise.get("organization_admins_without_activity_field"):
        warnings.append(
            f"doc-only field last_activity_at not returned for "
            f"{len(enterprise['organization_admins_without_activity_field'])} organization admin(s); "
            "the inactivity check could not run for them"
        )

    api_state = "not_read"
    if receipt is not None:
        api_state = "captured_offline_fixtures" if receipt.get("offline_fixtures") else "captured"
    return {
        "schema_version": 1,
        "report_kind": "mistral-data-boundary-report",
        "as_of": as_of.isoformat(),
        "inputs": dict(input_hashes or {}),
        "reference_tables": tables.table_age(as_of),
        "evidence": {
            "code_scan": {
                "files_read": scan.get("files_read"),
                "scan_complete": scan.get("scan_complete"),
                "tree_sha256": scan.get("tree_sha256"),
            },
            "api": {
                "state": api_state,
                "source_host": (receipt or {}).get("source_host"),
                "window": (receipt or {}).get("window"),
                "collection_complete": (receipt or {}).get("collection_complete"),
                "requests": len((receipt or {}).get("requests", [])),
            },
        },
        "summary": {
            "call_paths": zdr["counts"]["total"],
            "zdr_eligible": zdr["counts"]["zdr_eligible"],
            "zdr_excluded": zdr["counts"]["zdr_excluded"],
            "zdr_excluded_public_preview": zdr["counts"]["zdr_excluded_public_preview"],
            "by_surface": zdr["by_surface"],
            "zdr_required_not_met": zdr["zdr_required_not_met"],
            "zdr_required_unverified": zdr["zdr_required_unverified"],
            "region_requirement_not_met": region["requirement_not_met"],
        },
        "call_paths": [
            dict(row, region=reg["region"], region_requirement_met=reg["requirement_met"])
            for row, reg in zip(zdr["call_paths"], region["rows"])
        ],
        "region": {
            k: region[k] for k in ("required_region", "observed_hosts", "requirement_not_met", "region_unknown")
        },
        "files_at_rest": files,
        "enterprise_access": enterprise,
        "findings": findings,
        "open_items": open_items,
        "warnings": warnings,
    }


def _cell(value: Any) -> str:
    return "n/a" if value is None else str(value).replace("|", "/")


def to_markdown(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        f"# Mistral data-boundary report ({report['as_of']})",
        "",
        f"Reference tables retrieved {report['reference_tables']['retrieved']} "
        f"({report['reference_tables']['age_days']} days old). API evidence: {report['evidence']['api']['state']}.",
        "",
        "## Summary",
        "",
        f"- Call paths that send data to Mistral: {s['call_paths']}",
        f"- ZDR-eligible endpoints (if ZDR is approved for the account): {s['zdr_eligible']}",
        f"- ZDR-excluded endpoints or stores: {s['zdr_excluded']}",
        f"- Excluded because the model is Public Preview: {s['zdr_excluded_public_preview']}",
        f"- ZDR-required paths not covered: {s['zdr_required_not_met']}",
        f"- ZDR-required paths unverified (model stage unknown): {s['zdr_required_unverified']}",
        f"- Call paths outside the required region: {s['region_requirement_not_met']}",
        "",
        "## Call paths",
        "",
        "| File:line | Surface | Model | ZDR class | Host | Region met |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in report["call_paths"]:
        lines.append(
            f"| {_cell(row['file'])}:{row['line']} | {row['surface']} | {_cell(row['model'])} | {row['zdr_class']} "
            f"| {_cell(row['host'])} | {_cell(row['region_requirement_met'])} |"
        )
    files = report["files_at_rest"]
    lines += ["", "## Files at rest", ""]
    if files["state"] == "captured":
        lines += [
            f"- Files: {files['total']} ({files['total_bytes']} bytes); all outside ZDR",
            f"- No expiry: {files['no_expiry']} ({files['no_expiry_bytes']} bytes): {', '.join(files['no_expiry_ids'])}",
            f"- Workspace-wide visibility: {files['workspace_visible']}",
            f"- Expiry not returned: {files['expiry_not_returned']}; visibility not returned: "
            f"{files['visibility_not_returned']}",
        ]
    else:
        lines.append(f"- Not read: {files['reason']}")
    ent = report["enterprise_access"]
    lines += ["", f"## Enterprise access ({ent['label']})", ""]
    if ent["state"] == "captured" and "users_total" in ent:
        lines += [
            f"- Users: {ent['users_total']}; organization admins: {ent['organization_admins']}",
            f"- Admins with no activity in {ent['inactive_after_days']} days: "
            f"{', '.join(ent['inactive_organization_admin_ids']) or 'none'}",
            f"- Admins with no activity field returned (inactivity check did not run): "
            f"{', '.join(ent['organization_admins_without_activity_field']) or 'none'}",
        ]
    else:
        lines.append(f"- Not read: {ent.get('reason') or ent.get('users_state')}")
    lines += ["", "## Findings", ""]
    lines += [f"- `{f['code']}`: {f['count']}" for f in report["findings"]] or ["- none"]
    lines += ["", "## Open items for the reviewer to confirm with Mistral", ""]
    lines += [f"- `{o['code']}`: {o.get('detail') or ', '.join(o.get('models', []))}" for o in report["open_items"]]
    if report["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in report["warnings"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scan", required=True, help="JSON written by scan_endpoints.py")
    parser.add_argument("--requirements", help="reviewer requirements JSON")
    parser.add_argument("--receipt", help="capture receipt from capture_boundary.py (omit when no key)")
    parser.add_argument("--as-of", default=dt.datetime.now(dt.timezone.utc).date().isoformat(), help="YYYY-MM-DD")
    parser.add_argument("--inactive-days", type=int, default=90, help="admin inactivity threshold (default 90)")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    try:
        scan = check_scan(load_json(args.scan, "invalid_scan"))
        requirements = check_requirements(load_json(args.requirements, "invalid_requirements"))
        receipt = check_receipt(load_json(args.receipt, "invalid_receipt"))
        if args.inactive_days < 1:
            raise InputError("invalid_inactive_days", "give a positive number of days")
        hashes = {
            "scan_sha256": sha256_file(args.scan),
            "requirements_sha256": sha256_file(args.requirements),
            "receipt_sha256": sha256_file(args.receipt),
        }
        report = build_report(scan, requirements, receipt, parse_date(args.as_of), args.inactive_days, hashes)
    except InputError as exc:
        print(json.dumps({"error": exc.code, "hint": exc.hint}, sort_keys=True))
        return 2
    if args.format == "markdown":
        sys.stdout.write(to_markdown(report))
    else:
        print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
