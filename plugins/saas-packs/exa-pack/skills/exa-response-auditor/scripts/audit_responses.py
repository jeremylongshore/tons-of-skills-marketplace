#!/usr/bin/env python3
"""Decide whether saved Exa calls returned content that can be used. Reads files only; no network.

Each input is a JSON file (or a folder of them) holding one call:
  {"endpoint": "/contents", "http_status": 200, "request": {...}, "response": {...}}
Use "body_text" instead of "response" when the body was not JSON.
Exit codes: 0 every result usable, 1 something needs attention, 2 nothing could be audited.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

# Tag -> (retry?, what to do). From https://exa.ai/docs/admin/error-codes.md, read 2026-12-25.
FIXES = {
    "INVALID_API_KEY": (False, "check the key"),
    "NO_MORE_CREDITS": (False, "add credits"),
    "API_KEY_BUDGET_EXCEEDED": (False, "raise this key's budget"),
    "TEAM_BUDGET_EXCEEDED": (False, "raise the team budget"),
    "X402_PAYMENT_REQUIRED": (False, "no key was sent: set the header"),
    "FEATURE_DISABLED": (False, "the plan or host does not include this feature"),
    "REGION_UNAVAILABLE": (False, "use the API host for the team's region"),
    "PROHIBITED_CONTENT": (False, "do not resend: the request was rejected by policy"),
    "TEAM_BLOCKED": (False, "contact Exa support"),
    "RATE_LIMIT_EXCEEDED": (True, "slow down; honour Retry-After"),
    "CONCURRENCY_LIMIT_REACHED": (True, "run fewer calls at once"),
    "SERVICE_OVERLOADED": (True, "back off; Exa did not process or bill it"),
}
BY_STATUS = {
    400: (False, "fix the request"),
    401: (False, "check the key"),
    402: (False, "billing or missing key: read the error tag"),
    403: (False, "access or policy: do not retry unchanged"),
    429: (True, "slow down; honour Retry-After"),
    500: (True, "retry after a short delay"),
    503: (True, "back off"),
    504: (True, "retry with a smaller request"),
}
THROTTLE = re.compile(r"rate limit|too many requests|free (?:mcp )?(?:tier|limit)", re.I)
VIEWS = ("text", "highlights", "summary")
MAX_BYTES = 50_000_000


def shown(url: object) -> str:
    """Drop credentials, query and fragment: they can hold secrets."""
    try:
        parts = urlsplit(str(url))
        if not parts.hostname:
            return str(url)[:200]
        return f"{parts.scheme}://{parts.hostname}{parts.path}" + ("?…" if parts.query else "")
    except ValueError:
        return "(unreadable URL)"


def _filled(value: object) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return any(_filled(item) for item in value)
    return bool(value)


def _views(request: dict) -> list[str]:
    options = request.get("contents") if isinstance(request.get("contents"), dict) else request
    return [view for view in VIEWS if options.get(view)]


def _freshness(max_age: object, source: object) -> str:
    if source == "crawled":
        return "live"
    if source != "cached":
        return "not reported"
    if max_age is None or max_age == -1:
        return "cached, any age"
    # Exa returns the old copy when a refetch fails, and marks both cases "cached".
    return "unconfirmed"


def audit_contents(request: dict, response: dict) -> list[dict]:
    wanted = request.get("urls") or request.get("ids") or []
    statuses = {s.get("id"): s for s in response.get("statuses") or [] if isinstance(s, dict)}
    results: dict[object, dict] = {}
    for result in response.get("results") or []:
        if isinstance(result, dict):
            results.setdefault(result.get("url"), result)
            if result.get("id"):
                results[result["id"]] = result
    views, rows = _views(request), []
    for item in dict.fromkeys(wanted):
        status, result = statuses.get(item), results.get(item)
        row = {"url": shown(item), "state": "usable", "detail": "", "freshness": "not applicable"}
        if status and status.get("status") == "error":
            error = status.get("error") or {}
            row |= {"state": "failed", "detail": str(error.get("tag") or "no tag")[:80]}
        elif not status and not result:
            row |= {"state": "missing", "detail": "requested but absent from the response"}
        elif not result:
            row |= {"state": "empty", "detail": "reported success with no result"}
        elif views and not any(_filled(result.get(view)) for view in views):
            row |= {"state": "empty", "detail": "no " + " or ".join(views) + " returned"}
        else:
            row["freshness"] = _freshness(request.get("maxAgeHours"), (status or {}).get("source"))
        rows.append(row)
    return rows


def audit_search(request: dict, response: dict) -> list[dict]:
    views, rows = _views(request), []
    for result in response["results"]:
        row = {"url": shown(result.get("url")), "state": "usable", "detail": "", "freshness": "not reported"}
        if views and not any(_filled(result.get(view)) for view in views):
            row |= {"state": "empty", "detail": "no " + " or ".join(views) + " returned"}
        rows.append(row)
    return rows


def audit_call(call: dict) -> dict:
    """Outcome: ok, no-results, failed, false-success or unreadable."""
    status, response = call.get("http_status"), call.get("response")
    request = call.get("request") if isinstance(call.get("request"), dict) else {}
    endpoint = str(call.get("endpoint", ""))
    out = {
        "endpoint": endpoint,
        "http_status": status,
        "outcome": "ok",
        "detail": "",
        "retry": None,
        "warnings": [],
        "rows": [],
    }
    if isinstance(status, bool) or not isinstance(status, int):
        return out | {"outcome": "unreadable", "detail": "http_status is missing"}
    if status >= 400:
        tag = response.get("tag") if isinstance(response, dict) else None
        retry, fix = FIXES.get(tag) or BY_STATUS.get(status, (None, "unknown error: read the response"))
        return out | {"outcome": "failed", "detail": f"{str(tag or 'no tag')[:60]}: {fix}", "retry": retry}
    if not isinstance(response, dict):
        return out | {"outcome": "false-success", "detail": "HTTP success, but the body is not a JSON object"}
    if not isinstance(response.get("results"), list):
        texts = [b.get("text", "") for b in response.get("content") or [] if isinstance(b, dict)]
        if any(isinstance(text, str) and THROTTLE.search(text) for text in texts):
            return out | {"outcome": "false-success", "detail": "throttle notice returned as content", "retry": True}
        if endpoint in {"/search", "/contents"}:
            return out | {"outcome": "false-success", "detail": "HTTP success, but no results field"}
        return out | {"outcome": "unreadable", "detail": f"{endpoint or 'this endpoint'} is not covered"}
    out["warnings"] = [
        f"{str(w.get('code'))[:40]} at {str(w.get('path'))[:80]}"
        for w in response.get("warnings") or []
        if isinstance(w, dict)
    ]
    out["rows"] = (audit_contents if endpoint == "/contents" else audit_search)(request, response)
    if not out["rows"]:
        out |= {"outcome": "no-results", "detail": "a valid response with nothing in it"}
    return out


def run(paths: list[Path]) -> dict:
    files = [f for path in paths for f in (sorted(path.rglob("*.json")) if path.is_dir() else [path])]
    calls, incomplete = [], []
    for file in files:
        try:
            if file.stat().st_size > MAX_BYTES:
                raise ValueError("over 50 MB")
            data = json.loads(file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("receipt_kind") == "exa-capture":
                if data.get("complete") is not True:
                    saved, planned = data.get("saved_calls"), data.get("planned_calls")
                    incomplete.append(f"{file.parent.name}: {saved} of {planned} planned calls saved"[:200])
                continue
            if not isinstance(data, dict) or "endpoint" not in data:
                raise ValueError("not a saved call")
            result = audit_call(data)
        except (OSError, ValueError, TypeError, AttributeError, RecursionError) as error:
            result = {
                "endpoint": "",
                "http_status": None,
                "outcome": "unreadable",
                "retry": None,
                "detail": type(error).__name__,
                "warnings": [],
                "rows": [],
            }
        calls.append({"file": file.name, **result})
    rows = [row for call in calls for row in call["rows"]]
    states = Counter(row["state"] for row in rows)
    fresh = Counter(row["freshness"] for row in rows if row["state"] == "usable")
    outcomes = Counter(call["outcome"] for call in calls)
    if not calls or outcomes["unreadable"] == len(calls):
        verdict = "nothing-to-audit"
    elif (
        outcomes["ok"] + outcomes["no-results"] < len(calls)
        or states["usable"] < len(rows)
        or fresh["unconfirmed"]
        or incomplete
    ):
        verdict = "attention"
    else:
        verdict = "usable"
    return {
        "verdict": verdict,
        "calls": calls,
        "outcomes": dict(outcomes),
        "states": dict(states),
        "freshness": dict(fresh),
        "urls": len(rows),
        "incomplete_captures": incomplete,
    }


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")

    def tally(counts):
        return ", ".join(f"{n} {name}" for name, n in sorted(counts.items(), key=lambda i: (-i[1], i[0]))) or "none"

    lines = [
        "# Exa response audit",
        "",
        f"**Verdict:** {report['verdict']}.",
        f"**Calls:** {len(report['calls'])} ({tally(report['outcomes'])}).",
        f"**URLs:** {report['urls']} ({tally(report['states'])}).",
        f"**Freshness of usable content:** {tally(report['freshness'])}.",
    ]
    lines += [f"**Incomplete capture:** {cell(note)}." for note in report["incomplete_captures"]]
    bad = [c for c in report["calls"] if c["outcome"] != "ok"]
    if bad:
        lines += ["", "## Calls", "", "| File | HTTP | Outcome | Detail | Retry |", "| --- | --- | --- | --- | --- |"]
        lines += [
            f"| {cell(c['file'])} | {c['http_status']} | {c['outcome']} | {cell(c['detail'])} | "
            f"{ {True: 'yes', False: 'no', None: '-'}[c['retry']] } |"
            for c in bad
        ]
    rows = [
        (c["file"], r)
        for c in report["calls"]
        for r in c["rows"]
        if r["state"] != "usable" or r["freshness"] == "unconfirmed"
    ]
    if rows:
        lines += ["", "## URLs", "", "| File | URL | State | Detail |", "| --- | --- | --- | --- |"]
        lines += [
            f"| {cell(f)} | {cell(r['url'])} | {r['state']} | {cell(r['detail'] or 'cached copy, age not confirmed')} |"
            for f, r in rows
        ]
    warnings = [(c["file"], w) for c in report["calls"] for w in c["warnings"]]
    if warnings:
        lines += ["", "## Warnings from Exa", ""] + [f"- {cell(f)}: {cell(w)}" for f, w in warnings]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    report = run(args.paths)
    sys.stdout.write(json.dumps(report, indent=2) + "\n" if args.json else markdown(report))
    return {"usable": 0, "attention": 1, "nothing-to-audit": 2}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
