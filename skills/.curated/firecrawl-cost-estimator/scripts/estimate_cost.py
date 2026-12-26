#!/usr/bin/env python3
"""What planned Firecrawl work can cost, before it runs. Reads files only; never starts a job.

PLAN is one request or a list: the request body plus "endpoint". With --budget it also gives the limit that
keeps a single scrape batch, crawl or agent run inside that many credits. --out saves the estimate.
Prices come from references/prices.json. An unknown price is refused, never guessed.
Exit codes: 0 done, 1 done with something to look at, 2 refused or unreadable.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

PRICES = Path(__file__).resolve().parents[1] / "references" / "prices.json"
STALE_DAYS = 90
ENDPOINTS = ("scrape", "batch", "crawl", "map", "search", "agent", "interact")
PLAN_FIELDS = {"endpoint", "name", "runs", "pages", "expectedPages", "pdfPages", "pdfFiles", "minutes"}
# Request fields that do not change the price.
FREE_FIELDS = set(
    """url urls webhook maxConcurrency ignoreInvalidURLs prompt excludePaths includePaths maxDiscoveryDepth sitemap
    ignoreQueryParameters regexOnFullURL crawlEntireDomain allowExternalLinks allowSubdomains ignoreRobotsTxt
    robotsUserAgent delay onlyMainContent onlyCleanContent includeTags excludeTags maxAge minAge headers waitFor mobile
    viewport colorScheme dismissCookies dismissPopups includeFrames skipTlsVerification timeout timeoutBehavior actions
    location removeBase64Images blockAds storeInCache webBotAuth auditMetadata query tbs country includeDomains
    excludeDomains schema model origin integration search includeSubdomains language code strictConstrainToURLs
    proxy""".split()
)
PRICED_FIELDS = {"limit", "maxCredits", "scrapeOptions", "formats", "parsers", "sources"}


class Refused(Exception):
    """A message for the user."""


def camel(item: dict) -> dict:
    """Plans are often copied from Python code, where names are snake_case."""

    def name(key: str) -> str:
        head, *rest = key.split("_")
        return head + "".join({"url": "URL", "urls": "URLs", "pii": "PII"}.get(p, p.capitalize()) for p in rest)

    return {name(str(key)): value for key, value in item.items()}


def whole(item: dict, name: str, default: int | None = None) -> int:
    value = item.get(name, default)
    if value is None:
        raise Refused(f"{name} is required")
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 1_000_000_000:
        raise Refused(f"{name} must be a whole number")
    return value


def per_page(options: dict, prices: dict) -> tuple[int, list[str]]:
    """Credits for one ordinary page, with the reasons."""
    credits, why = prices["page"], [f"page {prices['page']}"]
    formats = options.get("formats") or ["markdown"]
    names = [item.get("type") if isinstance(item, dict) else item for item in formats]
    for item, name in zip(formats, names):
        extra = prices["format_extra"].get(name, 0)
        if name == "changeTracking":
            modes = item.get("modes") or [] if isinstance(item, dict) else []
            extra = prices["change_tracking_json_extra"] if "json" in modes and "json" not in names else 0
        elif name not in prices["format_extra"] and name not in prices["free_formats"]:
            raise Refused(f"no known price for the format {str(name)[:40]}")
        if extra:
            credits += extra
            why.append(f"{name} +{extra}")
    for name, extra in prices["option_extra"].items():
        if options.get(name):
            credits += extra
            why.append(f"{name} +{extra}")
    return credits, why


def pdf_cap(options: dict) -> int | None:
    """The most PDF pages one URL can add a charge for, or None when nothing caps it."""
    parsers = options.get("parsers")
    if parsers == []:
        return 1  # Not parsed. A file over 10 MB is still billed per page: see raw_pdf.
    for parser in parsers or []:
        if isinstance(parser, dict) and parser.get("type") == "pdf" and isinstance(parser.get("maxPages"), int):
            return max(1, parser["maxPages"])
    return None


def raw_pdf(options: dict) -> bool:
    """True when PDFs come back unparsed. Firecrawl bills those per page only when the file is over 10 MB."""
    names = [item.get("type") if isinstance(item, dict) else item for item in options.get("formats") or []]
    return options.get("parsers") == [] or "rawBase64" in names


def fit(field: str, budget: int, runs: int, each: int, fixed: int = 0) -> str:
    """The largest value of a limit that keeps every run inside the budget."""
    room = (budget // max(1, runs) - fixed) // each
    if room > 0:
        return f"{field}: {room}"
    return f"nothing: {'the further PDF pages leave no room' if fixed else 'one page costs more than the budget'}"


def estimate_one(request: dict, prices: dict, budget: int | None = None) -> dict:
    request = camel(request)
    kind = request.get("endpoint")
    if kind not in ENDPOINTS:
        raise Refused(f"endpoint must be one of {', '.join(ENDPOINTS)}")
    options = request.get("scrapeOptions", request.get("options", request))
    if not isinstance(options, dict):
        raise Refused("scrapeOptions must be an object")
    options = camel(options)
    # A zero data retention flag on the job applies to every page.
    options |= {k: request[k] for k in prices["option_extra"] if request.get(k)}
    known = PLAN_FIELDS | FREE_FIELDS | PRICED_FIELDS | set(prices["option_extra"]) | {"options"}
    unknown = sorted((set(request) | set(options)) - known)
    addresses = [request.get("url"), *(request.get("urls") or [])]
    for address in addresses:
        host = re.match(r"https?://(?:[^/@]*@)?([^/:?#]+)", str(address or ""), re.I)
        if host and any(f".{host[1].lower()}".endswith(f".{h}") for h in prices["provider_priced_hosts"]):
            raise Refused(f"{host[1][:60]} has its own price: see the billing page")
    runs, notes, why, open_pdf, fits = whole(request, "runs", 1), [], [], "", None
    look = bool(unknown)
    if unknown:
        notes.append(f"NOT PRICED, so the cost may be higher: {', '.join(unknown)[:200]}")
    if kind == "map":
        expected = ceiling = prices["map_call"]
    elif kind == "agent":
        ceiling, expected = whole(request, "maxCredits", prices["agent_default_max_credits"]), None
        notes.append("an agent run has no fixed price: only its cap is known")
        if "maxCredits" not in request:
            notes.append(f"maxCredits is not set, so the cap is {ceiling}")
            look = True
        fits = None if budget is None else fit("maxCredits", budget, runs, 1)
    elif kind == "interact":
        rate = prices["interact_minute"]["prompt" if request.get("prompt") else "code"]
        rate += prices["interact_minute"]["zdr_extra"] if request.get("zeroDataRetention") else 0
        expected = ceiling = max(1, whole(request, "minutes")) * rate
    else:
        each, why = per_page(options, prices)
        cap_pdf = pdf_cap(options)
        pdf_each = prices["pdf_page_extra"] + (prices["pdf_page_redact_extra"] if options.get("redactPII") else 0)
        if kind == "search":
            sources = request.get("sources")
            # The limit applies to each source. Paper records are free.
            names = [s.get("type") if isinstance(s, dict) else s for s in sources] if isinstance(sources, list) else []
            billed = len([n for n in names if n != "papers"]) if names else 1
            results = whole(request, "limit", 10) * billed
            expected = -(-results // 10) * prices["search_per_10_results"]
            why = [f"search {expected}"]
            scraped = results if request.get("scrapeOptions") else 0
            if scraped:
                expected += scraped * each
                why.append(f"{scraped} results at {each}")
            cap = scraped
            ceiling = expected
        else:
            if kind == "crawl":
                cap = whole(request, "limit", prices["crawl_default_limit"])
                if "limit" not in request:
                    notes.append(f"limit is not set: this crawl can take {cap} pages")
                    look = True
            else:
                urls = request.get("urls")
                known_pages = len(urls) if isinstance(urls, list) else 1 if kind == "scrape" else None
                cap = whole(request, "pages", known_pages)
            ceiling, expected = cap * each, min(whole(request, "expectedPages", cap), cap) * each
        extra = 0
        if "pdfPages" in request:
            # A PDF's first page is the page already counted; each further page is extra.
            extra = max(0, whole(request, "pdfPages") - whole(request, "pdfFiles", 1)) * pdf_each
            ceiling, expected = ceiling + extra, expected + extra
            why.append(f"further PDF pages +{extra}")
        elif cap and cap_pdf is None:
            open_pdf = ", plus every PDF page after the first"
            notes.append(
                f"each PDF page after the first costs {pdf_each} more, and nothing caps them: set maxPages on the pdf parser"
            )
        elif cap and cap_pdf and cap_pdf > 1:
            ceiling += cap * (cap_pdf - 1) * pdf_each
            why.append(f"up to {cap_pdf} pages in every PDF")
        if cap and "pdfPages" not in request and raw_pdf(options):
            open_pdf = open_pdf or ", plus every further page of a PDF over 10 MB"
            notes.append("a PDF that is not parsed is still billed per page when the file is over 10 MB")
        if budget is not None and kind in {"crawl", "batch"}:
            worst = each if "pdfPages" in request else each + ((cap_pdf or 1) - 1) * pdf_each
            fits = fit("limit" if kind == "crawl" else "URLs per batch", budget, runs, worst, extra)
    return {"name": str(request.get("name") or kind)[:60], "endpoint": kind, "runs": runs, "why": why, "notes": notes,
            "expected": None if expected is None else expected * runs, "ceiling": ceiling * runs,
            "pdf_pages_uncapped": bool(open_pdf), "pdf_note": open_pdf, "fits_budget": fits, "look": look}  # fmt: skip


def cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")


def markdown(report: dict, prices: dict) -> str:
    rate, ceiling, expected = report["rate"], report["ceiling"], report["expected"]
    money = ""
    if rate:
        money = f" (${Decimal(ceiling) * Decimal(prices['usd_per_1000'][rate]) / 1000:.2f} at the {rate} top-up rate)"
    pdf = report["pdf_note"]
    lines = [
        "# Firecrawl credit estimate", "",
        f"**Most it can cost:** {ceiling} credits{money}{pdf}.",
        f"**Expected:** {'unknown: an agent run has no fixed price' if expected is None else f'{expected} credits'}.",
        f"**Checked:** {report['checked_at']}.",
    ]  # fmt: skip
    if report["budget"] is not None:
        row = report["rows"][0]
        inside = "already fits. The most that fits is" if ceiling <= report["budget"] else "does not fit. What fits is"
        lines.append(f"**Budget:** {report['budget']} credits. This plan {inside} {row['fits_budget']}{pdf}.")
    lines += ["", "| Request | Runs | Expected | At most | Made of |", "| --- | --- | --- | --- | --- |"]
    lines += [
        f"| {cell(r['name'])} | {r['runs']} | {'unknown' if r['expected'] is None else r['expected']} | {r['ceiling']} | "
        f"{cell(', '.join(r['why']) or '-')} |"
        for r in report["rows"]
    ]
    notes = [f"- {cell(r['name'])}: {cell(note)}." for r in report["rows"] for note in r["notes"]]
    if notes:
        lines += ["", "## Notes", "", *notes]
    stale = ": STALE, check the billing page first" if report["prices_stale"] else ""
    lines += ["", f"Prices read {prices['retrieved']}, {report['prices_age_days']} days ago{stale}."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--budget", type=int, help="credits this one request may use")
    parser.add_argument("--rate", help="plan name, to show dollars at its top-up rate")
    parser.add_argument("--out", type=Path, help="also save the estimate in this new file")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        prices = json.loads(PRICES.read_text(encoding="utf-8"))
        now = dt.datetime.now(dt.timezone.utc)
        age = ((args.today or now.date()) - dt.date.fromisoformat(prices["retrieved"])).days
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        plan = plan if isinstance(plan, list) else [plan]
        if not plan or not all(isinstance(item, dict) for item in plan):
            raise Refused("the plan must be a request or a list of requests")
        if args.rate and args.rate not in prices["usd_per_1000"]:
            raise Refused(f"rate must be one of {', '.join(prices['usd_per_1000'])}")
        if args.budget is not None and (args.budget < 1 or len(plan) != 1):
            raise Refused("--budget needs a positive number and a plan with one request")
        rows = [estimate_one(item, prices, args.budget) for item in plan]
        if args.budget is not None and rows[0]["fits_budget"] is None:
            raise Refused("--budget works for a crawl, batch or agent run")
        report = {
            "rows": rows,
            "ceiling": sum(r["ceiling"] for r in rows),
            "expected": None if any(r["expected"] is None for r in rows) else sum(r["expected"] for r in rows),
            "pdf_pages_uncapped": any(r["pdf_pages_uncapped"] for r in rows),
            "pdf_note": max((r["pdf_note"] for r in rows), key=lambda text: ("every PDF" in text, text)),
            "budget": args.budget,
            "rate": args.rate,
            "checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "prices_age_days": age,
            "prices_stale": age > STALE_DAYS,
        }
        text = json.dumps(report, indent=2) + "\n" if args.json else markdown(report, prices)
        if args.out:
            with args.out.open("x", encoding="utf-8") as file:
                file.write(text)
    except Refused as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"cannot run: {type(error).__name__}: {str(error)[:120]}", file=sys.stderr)
        return 2
    sys.stdout.write(text)
    over = args.budget is not None and report["ceiling"] > args.budget
    return 1 if over or report["prices_stale"] or any(r["look"] for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
