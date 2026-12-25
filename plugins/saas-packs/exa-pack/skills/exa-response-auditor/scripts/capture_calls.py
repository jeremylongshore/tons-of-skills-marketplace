#!/usr/bin/env python3
"""Send a few Exa calls and save private receipts for audit_responses.py. This spends money.

REQUESTS is a JSON list: [{"endpoint": "/contents", "request": {"urls": ["https://..."], "text": true}}].
Without --max-usd it prints the price ceiling and sends nothing. Receipts hold lengths and hashes, never
page text or the query, and capture.json says whether every planned call was made. Needs EXA_API_KEY. Nothing is retried.
Exit codes: 0 plan printed or every call sent, 1 stopped early, 2 refused before any call.
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import exa_api

MAX_CALLS = 50


def _dollars(text: str) -> Decimal:
    try:
        amount = Decimal(text)
    except InvalidOperation:
        amount = Decimal(-1)
    if not amount.is_finite() or amount <= 0:
        raise argparse.ArgumentTypeError("use an amount above zero, for example 0.05")
    return amount


def load(path: Path) -> list[tuple[str, dict, Decimal]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_CALLS:
        raise exa_api.ExaError(f"give a list of 1 to {MAX_CALLS} requests")
    if not all(isinstance(row, dict) for row in rows):
        raise exa_api.ExaError("each request must be an object with endpoint and request")
    return [
        (row.get("endpoint"), row.get("request"), exa_api.ceiling(row.get("endpoint"), row.get("request")))
        for row in rows
    ]


def _capture(calls: list, out: Path, summary: dict, send: exa_api.Transport) -> int:
    for number, (endpoint, request, _) in enumerate(calls, 1):
        try:
            saved = exa_api.paid_call(endpoint, request, send)
            exa_api.save_private(out / f"call-{number:02d}.json", saved)
        except (exa_api.ExaError, OSError) as error:
            summary["stopped"] = reason = str(error) if isinstance(error, exa_api.ExaError) else type(error).__name__
            print(f"stopped at call {number} of {len(calls)}: {reason}", file=sys.stderr)
            return 1
        summary["saved_calls"] = number
        if saved["http_status"] in {401, 402, 403, 429}:
            summary["stopped"] = f"HTTP {saved['http_status']}"
            print(f"stopped at call {number} of {len(calls)}: HTTP {saved['http_status']}", file=sys.stderr)
            return 1
    summary["complete"] = True
    print(f"Saved {len(calls)} receipts in {out}.")
    return 0


def main(argv: list[str] | None = None, send: exa_api.Transport = exa_api._send) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("requests", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="new folder for the receipts")
    parser.add_argument("--max-usd", type=_dollars, help="spending ceiling; without it nothing is sent")
    args = parser.parse_args(argv)
    try:
        calls = load(args.requests)
        total = sum((price for _, _, price in calls), Decimal(0))
        print(f"{len(calls)} calls, at most ${total} at list price.")
        if args.max_usd is None:
            print("Nothing was sent. Add --max-usd to run them.")
            return 0
        if total > args.max_usd:
            raise exa_api.ExaError(f"the ceiling ${total} is above --max-usd ${args.max_usd}")
        exa_api._key("EXA_API_KEY")
        if args.out.exists():
            raise exa_api.ExaError("the output folder already exists")
        args.out.mkdir(parents=True, mode=0o700)
    except (exa_api.ExaError, OSError, ValueError) as error:
        print(f"refused: {error if isinstance(error, exa_api.ExaError) else type(error).__name__}", file=sys.stderr)
        return 2
    summary = {
        "receipt_kind": "exa-capture",
        "source": exa_api.API,
        "planned_calls": len(calls),
        "saved_calls": 0,
        "complete": False,
        "ceiling_usd": str(total),
        "stopped": None,
    }
    try:
        return _capture(calls, args.out, summary, send)
    finally:
        exa_api.save_private(args.out / "capture.json", summary)


if __name__ == "__main__":
    raise SystemExit(main())
