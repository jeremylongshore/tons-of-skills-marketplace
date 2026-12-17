#!/usr/bin/env python3
"""Render the triage packet from a receipt: verdict, classes, evidence read and gaps.

Every number comes from ``classify_errors.py`` and ``window_stats.py`` run over the same receipt;
this script only lays them out. Markdown (default) or JSON (``--format json``). The packet holds
no prompt, completion, error message, status-page prose or key: only fixed class names, validated
model IDs, counts and times. Writes to ``--out`` (mode 0600, never overwritten without
``--force``) or stdout. No network calls. Exit 0 ok, 2 on a bad receipt or an existing output.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mistral_api as api  # noqa: E402
from capture_triage import write_private  # noqa: E402
from classify_errors import ReceiptError, classify, load_receipt  # noqa: E402
from window_stats import stats  # noqa: E402

READ_ONLY_NOTE = (
    "This packet changes nothing: no limit was raised, no credit added, no key rotated and no "
    "application traffic retried. Every next action is for a person to take."
)


def gaps(receipt: dict[str, Any], classes: dict[str, Any], numbers: dict[str, Any]) -> list[dict[str, str]]:
    """Fixed codes for what was not read or cannot be relied on, each with its consequence."""
    out: list[dict[str, str]] = []
    standard = (receipt.get("probe") or {}).get("standard") or {}
    state = standard.get("state")
    if state == "missing_api_key":
        out.append(
            {
                "code": "key_absent",
                "detail": "MISTRAL_API_KEY was not set, so the key's own state was not checked. "
                "Classes come from the supplied log and the public status JSON only.",
            }
        )
    elif state and state != "ok":
        out.append({"code": f"key_state_{state}", "detail": "the probe itself failed; see the key probe row."})
    if (standard.get("rate_limit") or {}).get("state") == "no_rate_limit_headers_observed":
        out.append(
            {
                "code": "no_rate_limit_headers_observed",
                "detail": "GET /v1/models returned no x-ratelimit-* headers (whether it ever does is an "
                "open question); the Free-mode check relies on headers in the supplied log.",
            }
        )
    status = receipt.get("status") or {}
    if not status.get("read"):
        out.append(
            {
                "code": "status_not_read",
                "detail": f"status JSON not read ({status.get('state')}); no class can be tied to an incident.",
            }
        )
    elif status.get("feed_covers_window") is False:
        out.append(
            {
                "code": "status_feed_may_miss_window",
                "detail": "incidents.json holds only the latest 50 incidents and the oldest starts after "
                "the window start; an older incident may be missing.",
            }
        )
    log = receipt.get("log") or {}
    if log.get("record_cap_hit"):
        out.append({"code": "log_record_cap_hit", "detail": "the log was cut at the record cap; counts are partial."})
    if log.get("lines_malformed"):
        out.append(
            {
                "code": "log_lines_malformed",
                "detail": f"{log['lines_malformed']} log entries had no usable time or status and were not counted.",
            }
        )
    mismatches = sum(c["type_mismatches"] for c in classes["classes"])
    if mismatches:
        out.append(
            {
                "code": "type_mismatch",
                "detail": f"{mismatches} errors carry a type that differs from the glossary for their code; "
                "classified by status and code.",
            }
        )
    ref = classes["reference_table"]
    if ref.get("stale"):
        out.append(
            {
                "code": "reference_table_stale",
                "detail": f"the error table was retrieved {ref['retrieved']} ({ref['age_days']} days before "
                "capture); re-check the error glossary.",
            }
        )
    if numbers["totals"]["errors"] == 0:
        out.append({"code": "no_errors_in_window", "detail": "no error responses in the window."})
    return out


def build(receipt: dict[str, Any]) -> dict[str, Any]:
    classes = classify(receipt)
    numbers = stats(receipt)
    standard = (receipt.get("probe") or {}).get("standard") or {}
    status = receipt.get("status") or {}
    capture = receipt.get("capture") or {}
    log = receipt.get("log") or {}
    by_class = {c["class"]: c for c in numbers["classes"]}
    rows = []
    for c in classes["classes"]:
        s = by_class[c["class"]]
        rows.append({**c, "in_incident": s["in_incident"], "peak_minute": s["peak_minute"], "last_at": s["last_at"]})
    confirmed = [r for r in rows if r["confirmed"]]
    inferred = [r for r in rows if not r["confirmed"]]
    return {
        "packet_kind": "mistral-failure-triage-packet",
        "synthetic": bool(receipt.get("synthetic")),
        "window": numbers["window"],
        "captured_at": capture.get("finished_at"),
        "capture_mode": capture.get("mode"),
        "offline_replay": bool(capture.get("offline_replay")),
        "verdict": numbers["verdict"],
        "evidence": {
            "key_probe": {
                "state": standard.get("state"),
                "rate_limit_headers": (standard.get("rate_limit") or {}).get("state"),
            },
            "status": {
                "read": bool(status.get("read")),
                "state": status.get("state"),
                "page_updated_at": status.get("page_updated_at"),
                "read_at": status.get("read_at"),
                "incidents_overlapping": numbers["incidents"]["overlapping"],
                "feed_covers_window": status.get("feed_covers_window"),
            },
            "log": {
                "records_in_window": log.get("records_in_window"),
                "records_outside_window": log.get("records_outside_window"),
                "lines_malformed": log.get("lines_malformed"),
                "collection_complete": receipt.get("collection_complete"),
            },
            "reference_table": classes["reference_table"],
        },
        "totals": numbers["totals"],
        "classes": rows,
        "confirmed": {"classes": len(confirmed), "errors": sum(r["count"] for r in confirmed)},
        "inferred": {"classes": len(inferred), "errors": sum(r["count"] for r in inferred)},
        "incidents": {
            **numbers["incidents"],
            "list": [
                {
                    k: inc.get(k)
                    for k in ("id", "impact", "started_at", "resolved_at", "components", "affected_statuses")
                }
                for inc in status.get("incidents") or []
            ],
        },
        "models": numbers["models"],
        "peak_error_minute": numbers["peak_error_minute"],
        "latency_ok_ms": numbers["latency_ok_ms"],
        "gaps": gaps(receipt, classes, numbers),
        "read_only": READ_ONLY_NOTE,
    }


def status_read_at(status: dict[str, Any], packet: dict[str, Any]) -> str:
    if status.get("read_at"):
        return status["read_at"]
    if status.get("read") and packet.get("offline_replay"):
        return "replayed from a saved capture (snapshot time is the page update time)"
    return "n/a"


def yes_no(value: Any) -> str:
    return {True: "yes", False: "no"}.get(value, "unknown")


def fmt_pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f}%"


def incident_sentence(v: dict[str, Any]) -> str:
    """The verdict's incident clause; never a negative finding the evidence does not support."""
    overlap, share = v.get("incident_overlap"), fmt_pct(v.get("primary_in_incident_pct"))
    if overlap == "unknown_status_not_read":
        return "Incident overlap unknown: status JSON not read, so no incident is confirmed or ruled out."
    if overlap == "none":
        return "None of it falls inside a status incident, so the incident does not explain it."
    if overlap == "coincident_own_class":
        return (
            f"{share} of it falls inside a status incident, but the class is our own, so the incident does not "
            "explain it: the overlap is coincident, not the cause."
        )
    explains = "likely explains" if v.get("incident_explains_primary") else "does not explain"
    return (
        f"{share} of it falls inside a status incident (time overlap only; incident components were not matched "
        f"to the failing endpoint or model), so the incident {explains} it."
    )


def show(value: Any) -> str:
    return "unknown" if value is None else str(value)


def markdown(packet: dict[str, Any]) -> str:
    w, v, e, t = packet["window"], packet["verdict"], packet["evidence"], packet["totals"]
    lines = ["# Mistral failure triage packet", ""]
    if packet["synthetic"]:
        lines += ["> SYNTHETIC data: built from fixtures, not from a real account.", ""]
    lines += [
        f"Window {w['start']} to {w['end']} ({w['minutes']} minutes). Captured {packet['captured_at']} "
        f"({packet['capture_mode']}).",
        "",
        "## Verdict",
        "",
    ]
    if v.get("primary_class"):
        lines.append(
            f"Primary cause: `{v['primary_class']}` (owner: **{v['primary_owner']}**), {v['primary_count']} of "
            f"{t['errors']} errors ({fmt_pct(v['primary_share_of_errors_pct'])}). {incident_sentence(v)}"
        )
    else:
        lines.append("No error responses in the window.")
    ref = e["reference_table"]
    lines += [
        "",
        "## Evidence read",
        "",
        "| Source | State | Detail |",
        "| ------ | ----- | ------ |",
        f"| Key probe `GET /v1/models` | {e['key_probe']['state']} | rate-limit headers: "
        f"{e['key_probe']['rate_limit_headers'] or 'n/a'} |",
        f"| Status JSON (status.mistral.ai) | {e['status']['state']} | page updated "
        f"{e['status']['page_updated_at'] or 'n/a'}; read {status_read_at(e['status'], packet)}; "
        f"{show(e['status']['incidents_overlapping'])} incident(s) overlap; feed covers window: "
        f"{yes_no(e['status']['feed_covers_window'])} |",
        f"| Application log | {e['log']['records_in_window']} records in window | "
        f"{e['log']['records_outside_window']} outside, {e['log']['lines_malformed']} malformed; collection "
        f"complete: {yes_no(e['log']['collection_complete'])} |",
        f"| Error table ({ref['source']}) | retrieved {ref['retrieved']} | age {ref['age_days']} days at capture; "
        f"stale: {yes_no(ref['stale'])} |",
        "",
        f"Totals: {t['records']} responses, {t['ok']} successful, {t['errors']} errors ({fmt_pct(t['error_pct'])}).",
        "",
        "## Error classes",
        "",
        "| Class | Owner | HTTP/code | Count | First seen | In incident | Basis | Next action |",
        "| ----- | ----- | --------- | ----- | ---------- | ----------- | ----- | ----------- |",
    ]
    for r in packet["classes"]:
        codes = ", ".join(f"{k} x{n}" for k, n in r["http_codes"].items())
        scope = f" (scope: {r['spend_limit_scope']})" if r.get("spend_limit_scope") else ""
        lines.append(
            f"| `{r['class']}`{scope} | {r['owner']} | {codes} | {r['count']} | {r['first_at']} | "
            f"{show(r['in_incident'])} | {r['basis']} | {r['next_action']} |"
        )
    c, i = packet["confirmed"], packet["inferred"]
    lines += [
        "",
        f"Confirmed (documented status and code): {c['classes']} classes, {c['errors']} errors. "
        f"Inferred (status only, or an undocumented code): {i['classes']} classes, {i['errors']} errors.",
        "",
        "## By model",
        "",
        "| Model | Errors by class |",
        "| ----- | --------------- |",
    ]
    for model, counts in packet["models"].items():
        lines.append(f"| `{model}` | " + ", ".join(f"`{k}` {n}" for k, n in counts.items()) + " |")
    inc = packet["incidents"]
    lines += [
        "",
        "## Status incidents overlapping the window",
        "",
    ]
    if not inc["status_read"]:
        lines.append("Incident overlap unknown: status JSON not read.")
    elif inc["list"]:
        lines += [
            f"{inc['errors_in_incident']} of {t['errors']} errors ({fmt_pct(inc['errors_in_incident_pct'])}) fall "
            "inside an incident (time overlap only; components not matched to the failing endpoint).",
            "",
            "| Incident ID | Impact | Started | Resolved | Components | Affected status |",
            "| ----------- | ------ | ------- | -------- | ---------- | --------------- |",
        ]
        for item in inc["list"]:
            lines.append(
                f"| {item['id']} | {item['impact']} | {item['started_at']} | {item['resolved_at'] or 'open'} | "
                f"{', '.join(item['components']) or 'n/a'} | {', '.join(item['affected_statuses']) or 'n/a'} |"
            )
    else:
        lines.append(f"None. 0 of {t['errors']} errors fall inside an incident.")
    peak, lat = packet["peak_error_minute"], packet["latency_ok_ms"]
    lines += [
        "",
        "## Rate and latency",
        "",
        f"Busiest error minute: {peak['minute'] or 'n/a'} with {peak['errors']} errors; average "
        f"{t['errors_per_minute_avg']} errors per minute.",
        f"Successful-response latency (n={lat['count']}): p50 {lat['p50']} ms, p95 {lat['p95']} ms, "
        f"max {lat['max']} ms.",
        "",
        "## Not read or not proven",
        "",
    ]
    lines += [f"- `{g['code']}`: {g['detail']}" for g in packet["gaps"]] or ["- Nothing outstanding."]
    lines += ["", READ_ONLY_NOTE, ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("receipt", help="receipt JSON written by capture_triage.py")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--out", help="packet path (mode 0600); stdout when omitted")
    parser.add_argument("--force", action="store_true", help="replace an existing packet")
    args = parser.parse_args(argv)
    try:
        receipt = load_receipt(args.receipt)
    except ReceiptError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    packet = build(receipt)
    text = markdown(packet) if args.format == "markdown" else json.dumps(packet, indent=2, sort_keys=True) + "\n"
    if not args.out:
        sys.stdout.write(text)
        return 0
    try:
        write_private(Path(args.out), text, args.force)
    except api.MistralApiError as exc:
        return api.emit_error(exc)
    print(json.dumps({"status": "packet-written", "out": args.out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
