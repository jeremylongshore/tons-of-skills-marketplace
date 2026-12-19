#!/usr/bin/env python3
"""Render the workspace exposure report (Markdown, mode 0600) from a receipt. Offline, stdlib only.

Every number comes from ``exposure_findings.analyse`` and ``settings_drift.compare``; this script
only lays them out. The report states the one-year audit window, cites event IDs and
``collected_at`` for every finding, separates stated from inferred, and lists what was not read.
It holds member email addresses: keep it private. Stdout carries a count summary only.

Exit 0 nothing to act on, 1 findings or settings differences, 2 invalid input (a fixed code on stdout).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from exposure_common import ExposureError, emit, load_receipt, write_private  # noqa: E402
from exposure_findings import ORDER, RISK, analyse, has_findings  # noqa: E402
from settings_drift import compare  # noqa: E402

TITLES = {
    "external_access_grant": "External access grants",
    "notes_transfer_out": "Notes transferred out (`notes.transfer_out`)",
    "data_export": "Data exports",
    "transcript_view_non_owner": "Transcript views by someone other than the note's owner",
    "failed_login": "Failed logins",
    "api_key_use": "Public API key use, by key",
    "mcp_use": "MCP use, by actor (MCP is OAuth: there is no key)",
}
GAP_TEXT = {
    "analytics_not_read": "Analytics API not read (its path is unconfirmed, or the key or plan does not include it).",
    "audit_pages_incomplete": "Audit paging stopped before the last page: counts are lower bounds.",
    "audit_events_malformed": "Some audit events lacked a usable `type` or `collected_at` and were dropped.",
    "audit_order_not_ascending": "Audit events did not arrive in `collected_at` order (the order is unconfirmed live).",
    "events_unclassified": "Some events could not be classified because a field they need was not reported.",
    "mcp_source_completeness_unknown": "Events came from an MCP tool result: completeness and the 30-day Basic cap cannot be checked.",
    "policy_not_supplied": "No policy supplied: settings were not compared.",
    "settings_not_supplied": "No settings checklist supplied: settings were not compared.",
    "subject_view_excludes_workspace_settings": "Subject view: workspace settings are not attributed to one member and are left out.",
    "unknown_event_types": "Event types this operator does not know were counted but not classified.",
    "window_partially_unrecoverable": "The window starts more than a year back: the part before the audit window cannot be recovered.",
}


def _cell(value: Any) -> str:
    if value is None:
        return "not reported"
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) or "none"
    return str(value).replace("|", "/")


def render(receipt: dict[str, Any], result: dict[str, Any], drift: dict[str, Any] | None) -> str:
    window = result["window"]
    ret = result.get("audit_retention") or {}
    lines = [
        "# Granola workspace exposure report",
        "",
        "Enterprise only. Not proven live; Enterprise paths ship offline-only. Evidence, not a verdict: a person decides what to do.",
        "",
        "## Scope",
        "",
        f"- Window: {window['start']} to {window['end']} (end excluded). Source: `{result['source']}`.",
        f"- Audit events in the window: {result['events_in_receipt']}; considered: {result['events_considered']}"
        + (" (narrowed to one subject)." if result["subject"] else "."),
        "- Audit window: Granola's Audit API serves the last year only and never backfills; "
        f"history before {ret.get('recoverable_from', 'one year ago')} cannot be recovered.",
    ]
    if ret.get("window_partially_unrecoverable"):
        span = ret.get("unrecoverable_span") or {}
        lines.append(
            f"- **Partially unrecoverable:** {span.get('start')} to {span.get('end')} is older than one year and cannot be recovered."
        )
    lines.append(
        f"- Workspace domains: {', '.join(result['workspace_domains']['domains']) or 'none'} ({result['workspace_domains']['basis']})."
    )
    lines += ["", "## Findings by risk", ""]
    totals = result["totals"]
    lines += [
        "| Risk | Finding | Count |",
        "| --- | --- | --- |",
        f"| high | External access grants | {totals['external_access_grants']} |",
        f"| high | Notes transferred out | {totals['notes_transfer_out']} |",
        f"| high | Data exports | {totals['data_exports']} |",
        f"| medium | Transcript views by non-owners | {totals['transcript_views_by_non_owners']} |",
        f"| medium | Failed logins | {totals['failed_logins']} |",
        f"| review | API keys used | {totals['api_keys_used']} keys, {totals['api_key_use_events']} events |",
        f"| review | MCP actors | {totals['mcp_actors']} actors, {totals['mcp_use_events']} events |",
    ]
    if drift is not None and drift.get("compared"):
        lines.append(f"| medium | Settings that differ from policy | {len(drift['differences'])} |")
    for name in ORDER:
        rows = result["findings"][name]
        lines += ["", f"### {TITLES[name]} ({RISK[name]})", ""]
        if not rows:
            lines.append("None in the window.")
            continue
        if name in ("api_key_use", "mcp_use"):
            label = "api_key_id" if name == "api_key_use" else "actor"
            extra = "actors" if name == "api_key_use" else "tools"
            lines += [
                f"| {label} | Events | First | Last | {extra} | Event IDs |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
            for row in rows:
                ids = ", ".join(c["event_id"] for c in row["citations"])
                lines.append(
                    f"| {_cell(row[label])} | {row['events']} | {row['first_collected_at']} | {row['last_collected_at']} | {_cell(row[extra])} | {ids} |"
                )
            continue
        lines += ["| Event ID | collected_at | Actor | Detail | Basis |", "| --- | --- | --- | --- | --- |"]
        for row in rows:
            lines.append(
                f"| {row['event_id']} | {row['collected_at']} | {_cell(row.get('actor'))} | {_detail(name, row)} | {row['basis']} |"
            )
    if drift is not None:
        lines += ["", "## Settings compared with policy", ""]
        if not drift.get("compared"):
            lines.append("Not compared: " + ", ".join(drift.get("not_supplied", [])) + " not supplied.")
        else:
            lines.append(
                f"{drift['settings_recorded']} settings recorded on {drift.get('recorded_on')} by {drift.get('recorded_by')} "
                f"(user-supplied; Granola has no settings API); {len(drift['differences'])} differ from the policy."
            )
            if drift["differences"]:
                lines += ["", "| Setting | Scope | Policy | Recorded | Screenshot |", "| --- | --- | --- | --- | --- |"]
                for row in drift["differences"]:
                    lines.append(
                        f"| {row['key']} | {row['scope']} | {_cell(row['policy'])} | {_cell(row['recorded'])} | {_cell(row['screenshot'])} |"
                    )
            if drift["rules_without_recorded_setting"]:
                lines.append("")
                lines.append(
                    "Policy rules with no recorded setting: "
                    + ", ".join(f"{r['key']} ({r['scope']})" for r in drift["rules_without_recorded_setting"])
                    + "."
                )
    lines += ["", "## Coverage and what was not read", ""]
    lines.append(
        "Audit fields beyond `type` and `collected_at` are unconfirmed live, so each is optional. Present / applicable events:"
    )
    lines.append("")
    for name, cov in sorted(result["field_coverage"].items()):
        lines.append(f"- `{name}`: {cov['present']} of {cov['of']}")
    if result["unclassified"]:
        lines.append("")
        lines.append(
            "Unclassified events: "
            + ", ".join(f"{u['event_id']} ({u['reason']})" for u in result["unclassified"])
            + "."
        )
    if result["unknown_event_types"]:
        lines.append("Unknown event types: " + ", ".join(result["unknown_event_types"]) + ".")
    analytics = receipt.get("analytics") or {}
    lines.append(
        f"- Analytics: {'read' if analytics.get('read') else 'not read (' + str(analytics.get('state')) + ')'}."
    )
    lines.append(f"- Collection complete: {'yes' if receipt.get('collection_complete') else 'no'}.")
    for gap in result["gaps"]:
        lines.append(f"- `{gap}`: {GAP_TEXT.get(gap, 'see the receipt contract')}")
    lines.append("")
    return "\n".join(lines)


def _detail(name: str, row: dict[str, Any]) -> str:
    if name == "external_access_grant":
        return f"note {_cell(row.get('note_id'))} to {_cell(row.get('grantee'))} ({_cell(row.get('access'))})"
    if name == "transcript_view_non_owner":
        return f"note {_cell(row.get('note_id'))}, owner {_cell(row.get('note_owners'))}"
    if name == "data_export":
        return f"format {_cell(row.get('format'))}, scope {_cell(row.get('scope'))}"
    if name == "notes_transfer_out":
        text = f"{_cell(row.get('note_count'))} notes to {_cell(row.get('destination'))}"
        for link in row.get("linked_exports", []):
            text += f"; {link['hours_after_export']} h after export {link['event_id']} ({row.get('link_basis')})"
        return text
    if name == "failed_login":
        return f"from {_cell(row.get('ip_address'))}" + (
            f", attempted {row['attempted_email']}" if row.get("attempted_email") else ""
        )
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--out", type=Path, required=False)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--subject", help="member ID, email, or SHA-256 hex of the email (offboarding view)")
    parser.add_argument("--workspace-domain", action="append", default=[])
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return emit(ExposureError("invalid_arguments", "see --help"))
    try:
        if args.out is None:
            raise ExposureError("out_required", "give --out <report.md>")
        receipt = load_receipt(args.receipt)
        result = analyse(receipt, args.subject, args.workspace_domain)
        drift = None if result["subject"] else compare(receipt.get("settings") or {}, receipt.get("policy") or {})
        write_private(args.out, render(receipt, result, drift), args.force)
    except ExposureError as exc:
        return emit(exc)
    except (KeyError, TypeError):
        return emit(ExposureError("invalid_receipt", "a receipt block is malformed"))
    differences = len(drift["differences"]) if drift else 0
    summary = {
        "status": "rendered",
        "report": args.out.name,
        "totals": result["totals"],
        "settings_differences": differences,
        "gaps": result["gaps"],
    }
    print(json.dumps(summary, sort_keys=True))
    return 1 if (has_findings(result) or differences) else 0


if __name__ == "__main__":
    sys.exit(main())
