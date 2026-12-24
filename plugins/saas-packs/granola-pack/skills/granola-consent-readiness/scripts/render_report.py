#!/usr/bin/env python3
"""Render the "Evidence for your counsel" report from a consent-readiness receipt.

Every number comes from ``analyse_consent.analyse``. The report states facts, their basis and the
gaps. It gives no verdict, ranks no jurisdiction and never says a meeting was allowed. Quoted source
text is set as Markdown block quotes so it stays separate from the report's own words.

Exit codes: 0 no findings, 1 findings, 2 invalid receipt or output path (fixed error code on stdout).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyse_consent as analysis  # noqa: E402
from capture_consent import write_private  # noqa: E402

import granola_api as api  # noqa: E402

GAP_TEXT = {
    "audit_unavailable_on_plan": "Audit `transcription.started` events: unavailable on this plan (Audit API is Enterprise-only). "
    "The meeting list comes from the notes list or the supplied file instead.",
    "audit_not_read": "Audit events were not read for this run.",
    "heads_up_unavailable_on_plan": "Heads Up notice pages: unavailable on this plan (Enterprise-only, off until an admin enables them).",
    "notice_log_not_supplied": "No notice log was supplied. Granola does not record notice steps, so no meeting shows one.",
    "attendees_unknown": "Some captured meetings have no attendee data. Whether Get Note returns attendees is not confirmed (research open question 2).",
    "phone_calls_not_identifiable": "Phone-call notes: not identifiable. The API is not known to mark them (research open question 11) "
    "and the profile lists none. A phone-call note always has an external party and no Heads Up step.",
    "retention_not_recorded": "Retention setting: not recorded in the supplied settings.",
    "capture_incomplete": "The capture did not finish every page; counts may be low.",
    "mcp_source": "Meetings were read through the hosted MCP; tool names were read from tools/list at run time.",
    "basic_30_day_cap": "Basic plan: the MCP returns the last 30 days only; older meetings are not counted.",
}


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f} percent"


def heads_up_line(state: dict[str, Any]) -> str:
    if state["state"] == "unavailable-on-plan":
        return "unavailable on this plan (Enterprise-only)"
    if state["state"] == "not-recorded":
        return "not recorded in the supplied settings"
    scopes = ", ".join(f"{r['scope']}: {r['value']}" for r in state["rows"])
    return f"{state['state']} ({scopes})"


def render(result: dict[str, Any]) -> str:
    m = result["meetings"]
    t = result["training"]
    tools = result["notice_tools"]
    window = result.get("window") or {}
    out: list[str] = []
    add = out.append
    add("# Evidence for your counsel")
    add("")
    add("Granola consent readiness. This report lists facts, where each came from, and what could not be")
    add("checked. It gives no legal opinion, reaches no conclusion about any meeting and does not compare")
    add("jurisdictions. Take it to your counsel.")
    add("")
    add(f"- Team: {result.get('team') or 'not stated'}")
    add(f"- Plan (from your profile): {result['plan']}")
    add(f"- Window: {window.get('start')} to {window.get('end')} (end excluded)")
    add(f"- Evidence source: {result.get('source')}; meeting list from: {result.get('meeting_list_source')}")
    regions = ", ".join(result["regions_as_supplied"]) or "none supplied"
    add(f"- Regions in the profile, in the order supplied (not compared): {regions}")
    add("")
    add("## Notice tools")
    add("")
    add("| Tool | State | Basis |")
    add("| --- | --- | --- |")
    add(
        f"| Heads Up notice page | {heads_up_line(tools['heads_up'])} | Granola Heads Up page; settings as recorded by you |"
    )
    log = tools["notice_log"]
    log_state = (
        f"supplied; entries: {log['entries']}; matching a captured meeting: {log['matched_captured_meetings']}"
        if log["supplied"]
        else "not supplied"
    )
    add(f"| Your notice log | {log_state} | user-supplied; Granola does not hold it |")
    add("")
    add("## Meetings with external participants")
    add("")
    add(f"- Captured meetings in the window: {m['captured']}")
    add(f"- With attendee data: {m['with_attendee_data']} of {m['captured']}")
    claimed = m["claimed_external_share"]
    claimed_text = f"; your profile states {pct(claimed)}" if claimed is not None else ""
    add(f"- With an external participant: {m['external']} ({pct(m['external_share'])} of captured{claimed_text})")
    add(f"- External meetings with a recorded notice step: {m['external_with_recorded_notice']}")
    add(f"- External meetings with no recorded notice step: {len(m['external_without_recorded_notice'])}")
    if m["outside_window"]:
        add(f"- Items outside the window, not counted: {m['outside_window']}")
    add("")
    without = [r for r in m["rows"] if r["external"] and not r["notice_recorded"]]
    if without:
        add("### External participants, no recorded notice step")
        add("")
        add("| Note ID | Date | Title | External domains | Basis | Phone call | Audit events |")
        add("| --- | --- | --- | --- | --- | --- | --- |")
        for r in without:
            domains = ", ".join(r["external_domains"]) or "none listed"
            events = ", ".join(r["event_ids"]) or "none read"
            call = (
                "yes (stated by you)"
                if r["phone_call"]
                else "no"
                if result["phone_calls"]["identifiable"]
                else "not identifiable"
            )
            add(
                f"| `{r['note_id']}` | {r['date']} | `{r['title']}` | {domains} | {r['external_basis']} | {call} | {events} |"
            )
        add("")
    if m["attendees_unknown"]:
        add("Captured meetings with no attendee data (external participation unknown): ")
        add(", ".join(f"`{n}`" for n in m["attendees_unknown"]))
        add("")
    add("## Phone calls")
    add("")
    phone = result["phone_calls"]
    if phone["identifiable"]:
        ids = ", ".join(f"`{n}`" for n in phone["note_ids"]) or "none in the window"
        add(f"Phone-call notes listed in your profile and captured in the window: {ids}. Each is counted as a")
        add("capture with an external party; it has no meeting page or Heads Up step, so it shows a notice")
        add("step only when your notice log records one.")
    else:
        add("Not identifiable from this evidence. The API is not known to mark phone-call notes (research")
        add("open question 11) and your profile lists none. If your team uses Granola's iPhone calling, list")
        add("those note IDs as `phone_call_note_ids` in the profile and run again.")
    add("")
    add("## Plan-level facts")
    add("")
    add(f"- {t['plan_fact']} Source: {t['source']}")
    add(f"- Users on the profile: {t['users']}")
    if result["plan"] in ("basic", "business"):
        missing = ", ".join(t["missing_opt_out"]) or "none"
        add(f"- Users recorded as not opted out of training: {len(t['missing_opt_out'])} ({missing})")
        if t["opt_out_not_recorded"]:
            add(f"- Users whose opt-out state is not recorded: {', '.join(t['opt_out_not_recorded'])}")
    retention = ", ".join(f"{r['scope']}: {r['value']}" for r in result["retention"]) or "not recorded"
    add(f"- Retention setting: {retention}")
    add("")
    add("## What Granola says")
    add("")
    add("Recording is bot-free and local: the user starts it. Granola's own statement, quoted:")
    add("")
    add(f'> The user "{result["granola_statement"]["quote"]}."')
    add("")
    add(f"Source: {result['granola_statement']['source']} (retrieved 2026-12-15).")
    add("")
    add("## Context only: open litigation")
    add("")
    add(f"{result['litigation_context']['text']} Named here as context only; this report draws no")
    add(f"conclusion from it. Source (secondary): {result['litigation_context']['source']}")
    add("")
    add("## Not read or not proven")
    add("")
    for gap in result["coverage_gaps"]:
        add(f"- {GAP_TEXT.get(gap, gap)}")
    add("- Attendee data, the audit event schema and phone-call marking are not confirmed against a live account.")
    add("")
    add("## Finding codes")
    add("")
    if result["findings"]:
        for code, ids in sorted(result["findings"].items()):
            add(f"- `{code}` ({len(ids)}): {analysis.FINDING_CODES[code]}")
    else:
        add("- none")
    add("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("receipt", help="receipt written by capture_consent.py")
    p.add_argument("--out", required=True, help="report path (Markdown, mode 0600)")
    p.add_argument("--force", action="store_true", help="replace an existing report")
    args = p.parse_args(argv)
    try:
        result = analysis.analyse(analysis.load_receipt(args.receipt))
        write_private(Path(args.out), render(result), args.force)
    except analysis.ReceiptError as exc:
        print(json.dumps({"error": exc.code, "hint": exc.hint}, sort_keys=True))
        return 2
    except api.GranolaApiError as exc:
        return api.emit_error(exc)
    summary = analysis.stdout_summary(result)
    summary["report"] = args.out
    print(json.dumps(summary, sort_keys=True))
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
