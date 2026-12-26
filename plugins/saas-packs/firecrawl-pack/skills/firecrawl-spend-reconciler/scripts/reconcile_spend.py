#!/usr/bin/env python3
"""Credits for a planned Firecrawl job, a finished job, or an account. Never starts a job.

  estimate PLAN.json     highest and expected credits for planned requests
  jobs FILE [FILE ...]   what finished crawls or batches should have cost, against what was reported
  usage [--saved FILE]   credits by API key and month; without --saved it reads the account (free)

Prices come from references/prices.json. Anything without a known price is refused, never guessed.
Exit codes: 0 done, 1 done with something to look at, 2 refused or unreadable.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

PRICES = Path(__file__).resolve().parents[1] / "references" / "prices.json"
STALE_DAYS = 90
ENDPOINTS = ("scrape", "batch", "crawl", "map", "search", "agent", "interact")


class Refused(Exception):
    """A message for the user."""


def whole(item: dict, name: str, default: int | None = None) -> int:
    value = item.get(name, default)
    if value is None:
        raise Refused(f"{name} is required")
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 1_000_000_000:
        raise Refused(f"{name} must be a whole number")
    return value


def per_page(request: dict, prices: dict) -> tuple[int, list[str]]:
    """Credits for one ordinary page, with the reasons."""
    options = request.get("scrapeOptions", request)
    if not isinstance(options, dict):
        raise Refused("scrapeOptions must be an object")
    credits, why = prices["page"], [f"page {prices['page']}"]
    for item in options.get("formats") or ["markdown"]:
        name = item.get("type") if isinstance(item, dict) else item
        if name in prices["format_extra"]:
            credits += prices["format_extra"][name]
            why.append(f"{name} +{prices['format_extra'][name]}")
        elif name not in prices["free_formats"]:
            raise Refused(f"no known price for the format {str(name)[:40]}")
    for name, extra in prices["option_extra"].items():
        if options.get(name) or request.get(name):
            credits += extra
            why.append(f"{name} +{extra}")
    return credits, why


def estimate_one(request: dict, prices: dict) -> dict:
    kind = request.get("endpoint")
    if kind not in ENDPOINTS:
        raise Refused(f"endpoint must be one of {', '.join(ENDPOINTS)}")
    runs, notes, why = whole(request, "runs", 1), [], []
    if kind == "map":
        expected = ceiling = prices["map_call"]
    elif kind == "agent":
        ceiling = whole(request, "maxCredits", prices["agent_default_max_credits"])
        expected = None
        notes.append("agent runs have no fixed price: only the cap is known")
        if "maxCredits" not in request:
            notes.append(f"maxCredits is not set, so the cap is {ceiling}")
    elif kind == "interact":
        rate = prices["interact_minute"]["prompt" if request.get("prompt") else "code"]
        rate += prices["interact_minute"]["zdr_extra"] if request.get("zeroDataRetention") else 0
        expected = ceiling = max(1, whole(request, "minutes")) * rate
    else:
        each, why = per_page(request, prices)
        if kind == "search":
            results = whole(request, "limit", 10)
            expected = -(-results // 10) * prices["search_per_10_results"]
            why = [f"search {expected}"]
            if request.get("scrapeOptions"):
                expected += results * each
                why.append(f"{results} results at {each}")
            ceiling = expected
        else:
            if kind == "crawl":
                cap = whole(request, "limit", prices["crawl_default_limit"])
                if "limit" not in request:
                    notes.append(f"limit is not set: this crawl can take {cap} pages")
            else:
                cap = whole(request, "pages", 1 if kind == "scrape" else None)
            likely = whole(request, "expected_pages", cap)
            ceiling, expected = cap * each, min(likely, cap) * each
        pdf = whole(request, "pdf_pages", 0)
        if pdf:
            extra = pdf * prices["pdf_page_extra"]
            options = request.get("scrapeOptions", request)
            # Redaction is already in the page price once; it is added again for every PDF page after the first.
            extra += (pdf - 1) * prices["pdf_page_redact_extra"] if options.get("redactPII") else 0
            ceiling, expected = ceiling + extra, expected + extra
            why.append(f"{pdf} PDF pages +{extra}")
        elif kind != "search":
            notes.append("PDFs cost extra for every PDF page, and no pdf_pages figure was given")
    return {"name": str(request.get("name") or kind)[:60], "endpoint": kind, "runs": runs, "why": why, "notes": notes,
            "expected": None if expected is None else expected * runs, "ceiling": ceiling * runs}  # fmt: skip


def audit_job(body: dict, prices: dict, request: dict) -> dict:
    """Credits a finished job should have used, as a range, against the figure Firecrawl reported."""
    job = body.get("job") if isinstance(body.get("job"), dict) else body
    if not isinstance(body.get("data"), list):
        raise Refused("not a crawl or batch result")
    each, _ = per_page(request, prices)
    redacted = bool(request.get("scrapeOptions", request).get("redactPII"))
    low = high = wasted = unpriced = 0
    for item in body["data"]:
        meta = item.get("metadata") if isinstance(item, dict) and isinstance(item.get("metadata"), dict) else {}
        host = (urlsplit(str(meta.get("sourceURL") or "")).hostname or "").removeprefix("www.")
        if any(host == h or host.endswith("." + h) for h in prices["provider_priced_hosts"]):
            unpriced += 1
            continue
        status = meta.get("statusCode")
        if status in prices["unbilled_status"]:
            continue
        pages = meta.get("numPages") if isinstance(meta.get("numPages"), int) else 0
        # The billing page says a PDF adds one credit per page; users report the first page is not extra.
        redact = max(0, pages - 1) * prices["pdf_page_redact_extra"] if redacted else 0
        cost_low, cost_high = each + max(0, pages - 1) + redact, each + pages + redact
        low, high = low + cost_low, high + cost_high
        if isinstance(status, int) and status >= 400:
            wasted += cost_low
    reported = job.get("creditsUsed")
    partial = bool(body.get("next")) or body.get("complete") is False or job.get("status") != "completed"
    if not isinstance(reported, int):
        result = "not reported"
    elif partial or unpriced:
        result = "not comparable"
    else:
        result = (
            "matches"
            if low <= reported <= high
            else "higher than expected"
            if reported > high
            else "lower than expected"
        )
    return {"expected_low": low, "expected_high": high, "reported": reported, "result": result,
            "on_error_pages": wasted, "unpriced_pages": unpriced}  # fmt: skip


def usage_report(periods: list, balance: dict | None) -> dict:
    rows = []
    for item in periods:
        if (
            not isinstance(item, dict)
            or isinstance(item.get("totalCredits"), bool)
            or not isinstance(item.get("totalCredits"), int)
        ):
            raise Refused("a usage row has no totalCredits")
        rows.append({"month": str(item.get("startDate"))[:10], "key": str(item.get("apiKey") or "all keys")[:60],
                     "credits": item["totalCredits"]})  # fmt: skip
    rows.sort(key=lambda r: (r["month"], r["credits"]), reverse=True)
    return {"rows": rows, "total": sum(r["credits"] for r in rows), "balance": balance}


def dollars(credits: int, plan: str | None, prices: dict) -> str:
    if plan is None:
        return ""
    if plan not in prices["usd_per_1000"]:
        raise Refused(f"plan must be one of {', '.join(prices['usd_per_1000'])}")
    return f" (${Decimal(credits) * Decimal(prices['usd_per_1000'][plan]) / 1000:.2f} at the {plan} top-up rate)"


def cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")


def read(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None, send=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, help=argparse.SUPPRESS)
    modes = parser.add_subparsers(dest="mode", required=True)
    mode = modes.add_parser("estimate")
    mode.add_argument("plan", type=Path)
    mode.add_argument("--rate", help="plan name, to show dollars at its top-up rate")
    mode = modes.add_parser("jobs")
    mode.add_argument("files", nargs="+", type=Path)
    mode.add_argument("--request", type=Path, help="the request the jobs were started with, for format prices")
    mode = modes.add_parser("usage")
    mode.add_argument("--saved", type=Path, help="a saved historical usage response")
    args = parser.parse_args(argv)
    try:
        prices = read(PRICES)
        today = args.today or dt.datetime.now(dt.timezone.utc).date()
        age = (today - dt.date.fromisoformat(prices["retrieved"])).days
        lines, attention = [], False
        if args.mode == "estimate":
            plan = read(args.plan)
            plan = plan if isinstance(plan, list) else [plan]
            if not plan or not all(isinstance(item, dict) for item in plan):
                raise Refused("the plan must be a request or a list of requests")
            rows = [estimate_one(item, prices) for item in plan]
            ceiling = sum(r["ceiling"] for r in rows)
            expected = None if any(r["expected"] is None for r in rows) else sum(r["expected"] for r in rows)
            data = {"rows": rows, "ceiling": ceiling, "expected": expected}
            attention = any("not set" in note for r in rows for note in r["notes"])
            lines = ["# Firecrawl credit estimate", "", f"**Most it can cost:** {ceiling} credits{dollars(ceiling, args.rate, prices)}.",
                     f"**Expected:** {'unknown: an agent run has no fixed price' if expected is None else f'{expected} credits'}.", "",
                     "| Request | Runs | Expected | At most | Made of |", "| --- | --- | --- | --- | --- |"]  # fmt: skip
            lines += [f"| {cell(r['name'])} | {r['runs']} | {'unknown' if r['expected'] is None else r['expected']} | {r['ceiling']} | "
                      f"{cell(', '.join(r['why']) or '-')} |" for r in rows]  # fmt: skip
            notes = [f"- {cell(r['name'])}: {note}." for r in rows for note in r["notes"]]
            lines += ["", "## Notes", "", *notes] if notes else []
        elif args.mode == "jobs":
            request = read(args.request) if args.request else {}
            rows = [{"file": f.name, **audit_job(read(f), prices, request)} for f in args.files]
            data = {"rows": rows, "formats_known": bool(args.request)}
            attention = any(r["result"] != "matches" or r["on_error_pages"] for r in rows)
            lines = [
                "# Firecrawl job credits",
                "",
                "| Job | Reported | Expected | Result | On error pages |",
                "| --- | --- | --- | --- | --- |",
            ]
            lines += [f"| {cell(r['file'])} | {r['reported']} | {r['expected_low']} to {r['expected_high']} | {r['result']} | "
                      f"{r['on_error_pages']} |" for r in rows]  # fmt: skip
            if not args.request:
                lines += [
                    "",
                    "No request was supplied, so every page is priced as plain Markdown. JSON and other extras would raise the expected figure.",
                ]
        else:
            if args.saved:
                body, balance = read(args.saved), None
                periods = body.get("periods") if isinstance(body, dict) else None
            else:
                import firecrawl_api as api

                transport = send or api._send
                try:
                    balance, periods = api.probe(transport), api.history(True, transport)
                except api.FirecrawlError as error:
                    raise Refused(str(error)) from None
            if not isinstance(periods, list):
                raise Refused("not a usage response")
            data = usage_report(periods, balance)
            lines = ["# Firecrawl usage by key", ""]
            if balance:
                lines += [
                    f"**Left this period:** {balance['remainingCredits']} credits. The period ends {str(balance['billingPeriodEnd'])[:10]}.",
                    "",
                ]
            lines += [
                f"**Total listed:** {data['total']} credits.",
                "",
                "| Month | Key | Credits |",
                "| --- | --- | --- |",
            ]
            lines += [f"| {r['month']} | {cell(r['key'])} | {r['credits']} |" for r in data["rows"]]
        stale = age > STALE_DAYS
        lines += [
            "",
            f"Prices read {prices['retrieved']}, {age} days ago{': STALE, check the billing page first' if stale else ''}.",
        ]
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"cannot run: {type(error).__name__}: {str(error)[:120]}", file=sys.stderr)
        return 2
    print(
        json.dumps({"mode": args.mode, "prices_age_days": age, "prices_stale": stale, **data}, indent=2)
        if args.json
        else "\n".join(lines)
    )
    return 1 if attention or stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
