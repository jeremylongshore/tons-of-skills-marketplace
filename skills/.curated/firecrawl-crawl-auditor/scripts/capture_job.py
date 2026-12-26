#!/usr/bin/env python3
"""Save a private receipt of one finished Firecrawl crawl or batch scrape. Read-only; costs no credits.

Run it within 24 hours: Firecrawl then deletes the results. Page content is stored as a size and a hash.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import firecrawl_api as api


def main(argv: list[str] | None = None, send: api.Transport = api._send) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=sorted(api.JOBS))
    parser.add_argument("job_id")
    parser.add_argument("--out", type=Path, required=True, help="new file for the receipt")
    args = parser.parse_args(argv)
    try:
        api.job_id(args.job_id)
        api.probe(send)
        receipt = api.capture_job(args.kind, args.job_id, send)
        api.save_private(args.out, receipt)
    except api.FirecrawlError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"refused: cannot write the receipt ({type(error).__name__})", file=sys.stderr)
        return 2
    state = "complete" if receipt["complete"] else f"INCOMPLETE: {receipt['note']}"
    print(f"saved {args.out}: {len(receipt['data'])} documents, {len(receipt['errors'])} errors, {state}")
    return 0 if receipt["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
