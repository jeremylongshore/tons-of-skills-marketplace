#!/usr/bin/env python3
"""Count a triage receipt's error classes over its window and test them against status incidents.

Computes, from the receipt alone (no network):

- totals: records, successes, errors and the error share;
- per class: count, first and last occurrence, peak minute, how many fall inside a status incident;
- per model: count of each class;
- the busiest error minute, and the share of all errors that overlap a status incident;
- latency of successful responses (nearest-rank p50 and p95, and the maximum) when logged;
- the verdict: the largest error class (ties broken by name), whose it is (``ours``, ``mistral``
  or ``unknown``) and whether a status incident overlaps most of it.

An incident's span is [started_at, resolved_at]; an unresolved incident runs to the window end.
When the status JSON was not read, every incident figure is ``None`` (unknown), never a measured
zero, and ``incident_explains_primary`` is ``None``. The overlap test is by time only: incident
components are not matched to the failing endpoint or model. A class whose owner is ``ours`` (our
own limit, budget or request) is never explained by an incident, whatever the overlap.
Output is JSON on stdout. Exit 0 ok, 2 on a bad receipt.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from classify_errors import ReceiptError, classify, classify_record, load_receipt, utc  # noqa: E402


def pct(part: int, whole: int) -> float | None:
    return None if whole == 0 else round(100.0 * part / whole, 1)


def nearest_rank(values: list[int], q: int) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(1, math.ceil(q / 100 * len(ordered))) - 1]


def incident_spans(receipt: dict[str, Any]) -> list[tuple[dt.datetime, dt.datetime]]:
    status = receipt.get("status") or {}
    window_end = utc(receipt["window"]["end"])
    spans = []
    for inc in status.get("incidents") or []:
        try:
            start = utc(inc["started_at"])
            end = utc(inc["resolved_at"]) if inc.get("resolved_at") else window_end
        except (KeyError, ValueError, TypeError):
            continue
        spans.append((start, end))
    return spans


def minute(ts: str) -> str:
    return utc(ts).strftime("%Y-%m-%dT%H:%MZ")


def stats(receipt: dict[str, Any]) -> dict[str, Any]:
    status = receipt.get("status") or {}
    status_read = bool(status.get("read"))
    spans = incident_spans(receipt) if status_read else []
    per_class: dict[str, dict[str, Any]] = {}
    per_model: dict[str, dict[str, int]] = {}
    per_minute: dict[str, int] = {}
    latencies: list[int] = []
    errors = in_incident = 0
    records = sorted(receipt["records"], key=lambda r: utc(r["ts"]))
    for record in records:
        verdict = classify_record(record)
        name = verdict["class"]
        if name == "ok":
            if record.get("latency_ms") is not None:
                latencies.append(record["latency_ms"])
            continue
        errors += 1
        moment = utc(record["ts"])
        inside = any(start <= moment <= end for start, end in spans)
        in_incident += int(inside)
        entry = per_class.setdefault(
            name,
            {"count": 0, "first_at": record["ts"], "last_at": record["ts"], "in_incident": 0, "minutes": {}},
        )
        entry["count"] += 1
        entry["last_at"] = record["ts"]
        entry["in_incident"] += int(inside)
        bucket = minute(record["ts"])
        entry["minutes"][bucket] = entry["minutes"].get(bucket, 0) + 1
        per_minute[bucket] = per_minute.get(bucket, 0) + 1
        model = record.get("model") or "[not logged]"
        per_model.setdefault(model, {})
        per_model[model][name] = per_model[model].get(name, 0) + 1
    classes = []
    for name, entry in per_class.items():
        peak_minute, peak_count = min(entry.pop("minutes").items(), key=lambda kv: (-kv[1], kv[0]))
        if not status_read:
            entry["in_incident"] = None
        classes.append(
            {
                "class": name,
                **entry,
                "in_incident_pct": pct(entry["in_incident"], entry["count"]) if status_read else None,
                "peak_minute": peak_minute,
                "peak_minute_count": peak_count,
            }
        )
    classes.sort(key=lambda c: (-c["count"], c["class"]))
    peak = min(per_minute.items(), key=lambda kv: (-kv[1], kv[0])) if per_minute else (None, 0)
    window = receipt["window"]
    minutes = max(1, math.ceil((utc(window["end"]) - utc(window["start"])).total_seconds() / 60))
    summary = classify(receipt)
    owners = {c["class"]: c["owner"] for c in summary["classes"]}
    verdict: dict[str, Any] = {"primary_class": None}
    if classes:
        top = classes[0]
        owner = owners.get(top["class"], "unknown")
        if not status_read:
            overlap, explains = "unknown_status_not_read", None
        elif not top["in_incident"]:
            overlap, explains = "none", False
        elif owner == "ours":
            # Our own limit, budget or request: an incident in the same minutes is coincident, not the cause.
            overlap, explains = "coincident_own_class", False
        else:
            overlap, explains = "time_overlap_only", top["in_incident"] * 2 > top["count"]
        verdict = {
            "primary_class": top["class"],
            "primary_owner": owner,
            "primary_count": top["count"],
            "primary_share_of_errors_pct": pct(top["count"], errors),
            "primary_in_incident_pct": top["in_incident_pct"],
            "incident_overlap": overlap,
            "incident_explains_primary": explains,
        }
    return {
        "window": {"start": window["start"], "end": window["end"], "minutes": minutes},
        "totals": {
            "records": len(records),
            "ok": len(records) - errors,
            "errors": errors,
            "error_pct": pct(errors, len(records)),
            "errors_per_minute_avg": round(errors / minutes, 2),
        },
        "peak_error_minute": {"minute": peak[0], "errors": peak[1]},
        "incidents": {
            "status_read": status_read,
            "overlapping": len(spans) if status_read else None,
            "feed_covers_window": status.get("feed_covers_window"),
            "errors_in_incident": in_incident if status_read else None,
            "errors_in_incident_pct": pct(in_incident, errors) if status_read else None,
        },
        "classes": classes,
        "models": {m: dict(sorted(c.items())) for m, c in sorted(per_model.items())},
        "latency_ok_ms": {
            "count": len(latencies),
            "p50": nearest_rank(latencies, 50),
            "p95": nearest_rank(latencies, 95),
            "max": max(latencies) if latencies else None,
        },
        "verdict": verdict,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("receipt", help="receipt JSON written by capture_triage.py")
    args = parser.parse_args(argv)
    try:
        receipt = load_receipt(args.receipt)
    except ReceiptError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(stats(receipt), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
