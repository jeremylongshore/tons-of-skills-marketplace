#!/usr/bin/env python3
"""Render a classify_drift.py result as a Markdown drift report.

Pure formatting: every count, date and day number is copied from the classification, never
recomputed or estimated here. Confirmed, reference-table, offline-replay and at-risk findings are
kept in separate sections; an offline fixture replay is never described as a live read.

Usage:
  python3 render_report.py drift.json [--out drift-report.md]

Exit codes: 0 rendered; 2 held input.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SECTIONS = (
    ("confirmed", "Confirmed (live /v1/models or a lockfile/manifest fact)"),
    ("reference_table", "Documented in the reference table (not confirmed live)"),
    ("offline_replay", "From an offline capture replay (fixtures; not a live read)"),
    ("at_risk", "At risk (an alias that may move, or code that breaks on an SDK upgrade)"),
)


def cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ")


def when(finding: dict[str, Any]) -> str:
    date = finding.get("retirement_date")
    days = finding.get("days_to_retirement")
    if not date:
        return "n/a"
    if days is None:
        return date
    if days >= 0:
        return f"{date} (in {days} days)"
    return f"{date} ({-days} days ago)"


def model_list_line(live: dict[str, Any]) -> str:
    if not live["read"]:
        return "not read; statuses come from the reference table only"
    if live.get("offline"):
        return f"offline replay of {live['model_count']} models from fixtures; not a live read, so no model finding is confirmed from it"
    source = live.get("source") or f"live GET /v1/models (captured {live.get('captured_at') or 'time not recorded'})"
    return f"read, {live['model_count']} models, {cell(source)}"


def render(result: dict[str, Any]) -> str:
    if result.get("receipt_kind") != "mistral-drift-classification":
        raise ValueError("not_a_drift_classification")
    ctx = result["context"]
    live = ctx["live_models"]
    counts = result["counts"]
    lines = [
        f"# Mistral model and SDK drift report: {cell(ctx.get('repo_name'))}",
        "",
        f"- **As of:** {ctx['as_of']}",
        f"- **Repository scanned:** {cell(ctx.get('scanned_at'))} (scan complete: {'yes' if ctx['scan_complete'] else 'no'})",
        f"- **Reference table:** retrieved {ctx['table_retrieved']}, {ctx['table_age_days']} days before the as-of date"
        + (" (**stale**: re-check the sources before acting)" if ctx["table_stale"] else ""),
        "- **Model list:** " + model_list_line(live),
        f"- **Findings:** {counts['total']} ("
        + ", ".join(f"{k}: {v}" for k, v in counts["by_certainty"].items())
        + ")",
        "",
    ]
    if result.get("warnings"):
        lines += ["## Warnings", ""] + [f"- {cell(w)}" for w in result["warnings"]] + [""]
    for key, title in SECTIONS:
        rows = [f for f in result["findings"] if f["certainty"] == key]
        lines += [f"## {title}", ""]
        if not rows:
            lines += ["None.", ""]
            continue
        lines += [
            "| ID | Where | Current value | Status | Retires | Replacement | Source |",
            "| -- | ----- | ------------- | ------ | ------- | ----------- | ------ |",
        ]
        for f in rows:
            where = f"`{cell(f['file'])}:{f['line']}`" if f.get("line") else f"`{cell(f['file'])}`"
            value = f"`{cell(f['value'])}`" + (" (via OpenAI-compatible client)" if f.get("via") else "")
            lines.append(
                f"| {f['id']} | {where} | {value} | {cell(f['status'])} | {cell(when(f))} | {cell(f['replacement'])} | {cell(f['source'])} |"
            )
        lines.append("")
        notes = [(f["id"], n) for f in rows for n in ([f["detail"]] if f.get("detail") else []) + f.get("notes", [])]
        if notes:
            lines += [f"- {fid}: {cell(n)}" for fid, n in notes] + [""]
    if any(f["status"] == "retired" for f in result["findings"]):
        lines += ["## What a retired ID does", "", "Mistral documents two outcomes after retirement:", ""]
        lines += [f"- {cell(o)}" for o in result.get("retired_model_outcomes", [])] + [""]
        lines += ["This report never calls a retired model to find out which applies.", ""]
    if result.get("sdk_versions"):
        lines += [
            "## SDK versions found",
            "",
            "| Package | File | Pin | Kind | Hash-locked | Latest known |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for entry in result["sdk_versions"]:
            for pin in entry["pins"]:
                pin_text = f"{pin['operator']} {pin['version']}" if pin.get("version") else cell(pin["operator"])
                where = f"{pin['file']}:{pin['line']}" if pin.get("line") else pin["file"]
                lines.append(
                    f"| `{cell(entry['package'])}` | `{cell(where)}` | {cell(pin_text)} | {cell(pin['source_kind'])} | "
                    f"{'yes' if pin['hash_locked'] else 'no'} | {cell(entry.get('latest_known') or 'not recorded')} |"
                )
        lines.append("")
        for entry in result["sdk_versions"]:
            if entry.get("versions_disagree"):
                lines.append(
                    f"- `{cell(entry['package'])}`: exact versions disagree across files; the lockfile decides what installs."
                )
            if entry.get("note"):
                lines.append(f"- `{cell(entry['package'])}`: {cell(entry['note'])}")
        lines.append("")
    if result.get("current_model_notes"):
        lines += ["## Current models with an open question", ""]
        lines += [f"- `{cell(k)}`: {cell(v)}" for k, v in result["current_model_notes"].items()] + [""]
    if result.get("live_list_conflicts"):
        lines += ["## Model list conflicts with the table", ""]
        lines += [
            f"- `{cell(m)}`: the reference table flags it, but the model list shows no deprecation for it; "
            "the table finding is kept because the deprecation field names are not confirmed live."
            for m in result["live_list_conflicts"]
        ] + [""]
    if result.get("unclassified_model_like_tokens"):
        lines += ["## Model-like strings not in the table (no model list to check them against)", ""]
        lines += ["Listed for a human check; not findings.", ""]
        lines += [f"- `{cell(t)}`" for t in result["unclassified_model_like_tokens"]] + [""]
    if result.get("families_without_recorded_ids"):
        lines += ["## Retiring or retired families with no ID in the table", ""]
        lines += [
            "A string from these families is caught only by the model list (absent-from-live-list) or by a human check.",
            "",
        ]
        lines += [
            f"- {cell(f.get('family'))}: {cell(f.get('status'))}"
            + (f" ({cell(f['retirement_date'])})" if f.get("retirement_date") else " (date not recorded)")
            for f in result["families_without_recorded_ids"]
        ] + [""]
    lines += [
        "## Not read",
        "",
        "- Model IDs built at run time (string concatenation, environment variables, remote config) are not visible to a static scan.",
        "- `.env` files are never read.",
        "- No retired or retiring model was called; reroute versus `invalid_model` behaviour is not tested.",
        "",
        "Read-only: this report changed no code, dependency or Mistral setting.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a Mistral drift report.")
    parser.add_argument("classification", help="output of classify_drift.py")
    parser.add_argument("--out", help="write the Markdown here instead of standard output")
    args = parser.parse_args(argv)
    try:
        with open(args.classification, encoding="utf-8") as handle:
            text = render(json.load(handle))
    except (OSError, ValueError, KeyError, TypeError):
        print(json.dumps({"error": "held", "reason": "classification_unreadable"}))
        return 2
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(json.dumps({"status": "rendered", "out": args.out}))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
