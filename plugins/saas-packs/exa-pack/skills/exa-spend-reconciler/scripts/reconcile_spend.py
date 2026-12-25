#!/usr/bin/env python3
"""Add up Exa spend from saved calls, keeping list price, response estimate and billed usage apart.

Inputs are saved calls (JSON, a folder, or JSON Lines), each
  {"endpoint": "/search", "http_status": 200, "request": {...}, "response": {...}}
and optionally billed usage: --usage reads a saved response, --fetch-usage gets it from Exa (free, needs
EXA_SERVICE_KEY) and keeps it in memory. Exa puts the live key in ``api_key_id``; that field is never used.
Exit codes: 0 done, 1 done with calls that could not be priced or estimated, 2 nothing to add up.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import exa_api

PRICES = Path(__file__).resolve().parents[1] / "references" / "prices.json"
STALE_DAYS = 90
VIEWS = ("text", "highlights", "summary")
CENT = Decimal("0.0001")


def money(value: object) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return amount if amount.is_finite() and amount >= 0 else None


def list_price(call: dict, prices: dict) -> Decimal | None:
    """Published price of one successful call, or None when the table cannot price it."""
    endpoint, request, response = call["endpoint"], call["request"], call["response"]
    results = response.get("results") if isinstance(response.get("results"), list) else []
    if endpoint == "/search":
        base = prices["search"].get(request.get("type") or "auto")
        if base is None:
            return None
        options = request.get("contents") if isinstance(request.get("contents"), dict) else request
        extra = max(0, len(results) - prices["search_included_results"])
        summaries = len(results) if options.get("summary") else 0
        return Decimal(base) + extra * Decimal(prices["extra_result"]) + summaries * Decimal(prices["summary_page"])
    if endpoint == "/contents":
        types = sum(bool(request.get(view)) for view in VIEWS)
        return len(results) * types * Decimal(prices["contents_page_per_type"]) if types else None
    if endpoint == "/answer":
        return Decimal(prices["answer"])
    if endpoint == "/agent/runs":
        fixed = prices["agent_fixed"].get(request.get("effort"))
        usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
        extras = usage.get("emails") or usage.get("phoneNumbers") or usage.get("dataSources")
        return Decimal(fixed) if fixed and not extras else None
    return None


def group_name(call: dict) -> str:
    request = call["request"]
    if call["endpoint"] == "/search":
        return f"/search {request.get('type') or 'auto (default)'}"
    if call["endpoint"] == "/agent/runs":
        return f"/agent/runs {request.get('effort') or 'auto (default)'}"
    return call["endpoint"]


def load(paths: list[Path]):
    """Yield (name, call or None)."""
    for path in paths:
        files = sorted(p for p in path.rglob("*") if p.suffix in {".json", ".jsonl"}) if path.is_dir() else [path]
        for file in files:
            text = file.read_text(encoding="utf-8")
            chunks = [c for c in text.splitlines() if c.strip()] if file.suffix == ".jsonl" else [text]
            for number, chunk in enumerate(chunks, 1):
                name = f"{file.name}:{number}" if file.suffix == ".jsonl" else file.name
                try:
                    call = json.loads(chunk)
                except ValueError:
                    call = None
                if isinstance(call, dict) and call.get("receipt_kind") == "exa-capture":
                    continue
                valid = (
                    isinstance(call, dict)
                    and isinstance(call.get("endpoint"), str)
                    and type(call.get("http_status")) is int
                )
                if valid:
                    call["request"] = call.get("request") if isinstance(call.get("request"), dict) else {}
                    call["response"] = call.get("response") if isinstance(call.get("response"), dict) else {}
                yield name, call if valid else None


def read_usage(data: dict) -> dict:
    """Keep the total, period and price lines. The key secret in api_key_id is never touched."""
    total = money(data.get("total_cost_usd"))
    if total is None:
        raise ValueError("usage file has no total_cost_usd")
    period = data.get("period") if isinstance(data.get("period"), dict) else {}
    lines = [
        {"name": str(line.get("price_name"))[:80], "billed": amount}
        for line in data.get("cost_breakdown") or []
        if isinstance(line, dict) and (amount := money(line.get("amount_usd"))) is not None
    ]
    return {"total": total, "start": str(period.get("start"))[:25], "end": str(period.get("end"))[:25], "lines": lines}


def run(paths: list[Path], prices: dict, usage: dict | None, monthly: int | None, today: dt.date) -> dict:
    groups: dict[str, dict] = {}
    failed, invalid, unpriced, unestimated = [], [], [], []
    for name, call in load(paths):
        if call is None:
            invalid.append(name)
            continue
        if call["http_status"] >= 400:
            failed.append(name)
            continue
        group = groups.setdefault(
            group_name(call), {"calls": 0, "list": Decimal(0), "priced": 0, "estimate": Decimal(0), "estimated": 0}
        )
        group["calls"] += 1
        price = list_price(call, prices)
        cost = call["response"].get("costDollars")
        estimate = money(cost.get("total")) if isinstance(cost, dict) else None
        for value, total, count, gap in (
            (price, "list", "priced", unpriced),
            (estimate, "estimate", "estimated", unestimated),
        ):
            if value is None:
                gap.append(name)
            else:
                group[total] += value
                group[count] += 1
    calls = sum(g["calls"] for g in groups.values())
    estimated = sum(g["estimated"] for g in groups.values())
    estimate = sum((g["estimate"] for g in groups.values()), Decimal(0))
    forecast = None
    if monthly is not None and estimated:
        forecast = {"calls": monthly, "per_call": estimate / estimated, "total": estimate / estimated * monthly}
    age = (today - dt.date.fromisoformat(prices["retrieved"])).days
    return {
        "calls": calls,
        "groups": groups,
        "list": sum((g["list"] for g in groups.values()), Decimal(0)),
        "estimate": estimate,
        "failed": failed,
        "invalid": invalid,
        "unpriced": unpriced,
        "unestimated": unestimated,
        "usage": usage,
        "forecast": forecast,
        "prices": {"retrieved": prices["retrieved"], "age_days": age, "stale": age > STALE_DAYS},
    }


def usd(value: Decimal) -> str:
    return f"${value.quantize(CENT)}"


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")

    prices, usage = report["prices"], report["usage"]
    lines = [
        "# Exa spend report",
        "",
        f"**Successful calls:** {report['calls']}.",
        f"**List price:** {usd(report['list'])} for the {report['calls'] - len(report['unpriced'])} calls the "
        f"price table covers (prices read {prices['retrieved']}, {prices['age_days']} days ago"
        f"{', STALE' if prices['stale'] else ''}).",
        f"**Exa's estimate:** {usd(report['estimate'])} from the {report['calls'] - len(report['unestimated'])} "
        "calls that carried a cost. Exa says this is not an invoice record.",
    ]
    if usage:
        lines.append(
            f"**Billed usage:** {usd(usage['total'])} for one key, {cell(usage['start'])} to "
            f"{cell(usage['end'])}. It covers every call that key made in the period, not only the calls above."
        )
    else:
        lines.append("**Billed usage:** not reconciled to billing. That needs a usage export made with a service key.")
    lines += [
        "",
        "| Endpoint and type | Calls | List price | Exa's estimate | No list price | No estimate |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, g in sorted(report["groups"].items(), key=lambda i: (-i[1]["estimate"], i[0])):
        lines.append(
            f"| {cell(name)} | {g['calls']} | {usd(g['list']) if g['priced'] else '-'} | {usd(g['estimate']) if g['estimated'] else '-'} | "
            f"{g['calls'] - g['priced']} | {g['calls'] - g['estimated']} |"
        )
    if usage and usage["lines"]:
        lines += ["", "| Billed line | Amount |", "| --- | --- |"]
        lines += [f"| {cell(line['name'])} | {usd(line['billed'])} |" for line in usage["lines"]]
    if report["forecast"]:
        f = report["forecast"]
        lines += [
            "",
            f"**Forecast:** {f['calls']} calls would cost about {usd(f['total'])}, at the sample's average "
            f"estimate of {usd(f['per_call'])} a call. This assumes the same mix of types, results and content.",
        ]
    for title, key in (
        ("Failed calls, not priced (whether Exa bills them is not confirmed)", "failed"),
        ("No list price", "unpriced"),
        ("No estimate in the response", "unestimated"),
        ("Not a saved call", "invalid"),
    ):
        if report[key]:
            lines += ["", f"**{title}:** " + ", ".join(cell(n) for n in report[key])]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--usage", type=Path, help="saved usage response, for billed totals")
    parser.add_argument("--fetch-usage", metavar="KEY_ID", help="publicId of a key, starting with key_")
    parser.add_argument("--start", help="first day for --fetch-usage, for example 2026-12-01")
    parser.add_argument("--end", help="last day for --fetch-usage")
    parser.add_argument("--forecast-calls", type=int, help="number of calls to forecast from this sample")
    parser.add_argument("--prices", type=Path, default=PRICES)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.forecast_calls is not None and args.forecast_calls < 0:
        parser.error("--forecast-calls must not be negative")
    if args.usage and args.fetch_usage:
        parser.error("use --usage or --fetch-usage, not both")
    try:
        usage = None
        if args.usage:
            usage = read_usage(json.loads(args.usage.read_text(encoding="utf-8")))
        elif args.fetch_usage:
            usage = read_usage(exa_api.get_usage(args.fetch_usage, args.start, args.end))
        prices = json.loads(args.prices.read_text(encoding="utf-8"))
        report = run(args.paths, prices, usage, args.forecast_calls, args.today or dt.date.today())
    except exa_api.ExaError as error:
        print(f"cannot run: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, AttributeError) as error:
        print(f"cannot run: {type(error).__name__}", file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, indent=2, default=str) + "\n" if args.json else markdown(report))
    if not report["calls"]:
        return 2
    return 1 if report["unpriced"] or report["unestimated"] or report["invalid"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
