#!/usr/bin/env python3
"""Decide whether a finished Firecrawl crawl or batch scrape can be trusted. Reads files only; no network.

Input: a receipt from capture_job.py, or a saved GET /v2/crawl/{id} or /v2/batch/scrape/{id} response.
A saved response may carry the /errors response under "errors_response".
Exit codes: 0 every page usable, 1 something needs attention, 2 nothing could be audited.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

CONTENT = ("markdown", "html", "rawHtml", "json", "summary", "answer", "highlights", "links", "screenshot")
BLOCKED = {401, 403, 429}
# A text page of a PDF rarely has fewer characters. Below this, headers alone may have been extracted.
THIN_PDF_CHARS = 200
MAX_BYTES = 200_000_000


def shown(url: object) -> str:
    try:
        parts = urlsplit(str(url))
        if not parts.hostname:
            return "(no URL)"
        query = "?" + parts.query if parts.query.startswith("sha256=") else "?..." if parts.query else ""
        return f"{parts.scheme}://{parts.hostname}{parts.path}{query}"
    except ValueError:
        return "(no URL)"


def size(value: object) -> tuple[int, str]:
    """(characters, hash) of raw content or of a receipt mark."""
    if isinstance(value, dict) and set(value) == {"chars", "sha256"}:
        return int(value["chars"]), str(value["sha256"])
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True) if value else ""
    text = text.strip()
    return len(text), hashlib.sha256(text.encode()).hexdigest()[:16] if text else ""


def audit_page(item: dict) -> dict:
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    status = meta.get("statusCode")
    sizes = {name: size(item[name]) for name in CONTENT if name in item}
    filled = {name: s for name, s in sizes.items() if s[0]}
    row = {"url": shown(meta.get("sourceURL") or meta.get("url")), "state": "usable", "detail": "",
           "hash": (filled.get("markdown") or next(iter(filled.values()), (0, "")))[1]}  # fmt: skip
    pages, total = meta.get("numPages"), meta.get("totalPages")
    if isinstance(status, int) and status in BLOCKED:
        return row | {"state": "blocked", "detail": f"the site answered {status}; not billed"}
    if isinstance(status, int) and status >= 400:
        return row | {
            "state": "error-page",
            "detail": f"the site answered {status}; billed, and the text is an error page",
        }
    if not filled:
        return row | {"state": "empty", "detail": "no content in any returned format"}
    if isinstance(pages, int) and isinstance(total, int) and total > pages:
        return row | {"state": "truncated", "detail": f"{pages} of {total} PDF pages parsed"}
    if (
        isinstance(pages, int)
        and pages >= 3
        and "markdown" in filled
        and filled["markdown"][0] < pages * THIN_PDF_CHARS
    ):
        return row | {"state": "suspect", "detail": f"{filled['markdown'][0]} characters from {pages} PDF pages"}
    if not isinstance(status, int):
        return row | {"state": "suspect", "detail": "no status code reported"}
    return row


def audit(body: dict, limit: int | None) -> dict:
    job = body.get("job") if isinstance(body.get("job"), dict) else body
    if not isinstance(body.get("data"), list) or "status" not in job:
        raise ValueError("not a crawl or batch result")
    is_receipt = str(body.get("receipt_kind", "")).startswith("firecrawl-")
    listed = body if is_receipt else body.get("errors_response")
    errors = (listed or {}).get("errors") if isinstance(listed, dict) else None
    robots = (listed or {}).get("robotsBlocked") if isinstance(listed, dict) else None
    rows = [audit_page(item) for item in body["data"] if isinstance(item, dict)]
    first: dict[str, str] = {}
    for row in rows:
        if row["state"] == "usable" and row["hash"]:
            if row["hash"] in first:
                row |= {"state": "duplicate", "detail": f"same content as {first[row['hash']]}"}
            else:
                first[row["hash"]] = row["url"]
    for error in errors or []:
        if isinstance(error, dict):
            code = str(error.get("code") or "")[:60]
            # Firecrawl lists external homepages it skipped on purpose next to real failures.
            state = "skipped" if code == "EXTERNAL_LINK" else "failed"
            detail = (
                "external link, skipped on purpose" if state == "skipped" else code or "Firecrawl could not fetch it"
            )
            rows.append({"url": shown(error.get("url")), "state": state, "detail": detail})
    rows += [{"url": shown(u), "state": "robots", "detail": "robots.txt does not allow it"} for u in robots or []]
    warnings = []
    status = job.get("status")
    if status != "completed":
        warnings.append(f"The job is {str(status)[:20]}, not completed: this is a partial result.")
    if is_receipt and body.get("complete") is not True:
        warnings.append(f"The capture is incomplete: {str(body.get('note') or 'no reason saved')[:120]}.")
    if not is_receipt and body.get("next"):
        warnings.append("The response has a next link: more results may exist and are not in this file.")
    if errors is None:
        warnings.append("No error list was supplied. Failed pages are not counted in total, so losses would not show.")
    returned, completed = len(body["data"]), job.get("completed")
    if isinstance(completed, int) and completed > returned:
        warnings.append(f"Firecrawl reports {completed} completed pages; this file holds {returned}.")
    if limit is not None and returned + len(errors or []) >= limit:
        warnings.append(f"The crawl reached its limit of {limit}: the site may have more pages.")
    states = Counter(row["state"] for row in rows)
    clean = rows and states["usable"] + states["duplicate"] + states["skipped"] == len(rows) and not warnings
    return {
        "verdict": "usable" if clean else "nothing-to-audit" if not rows and status == "scraping" else "attention",
        "job": {
            "status": status,
            "total": job.get("total"),
            "completed": completed,
            "creditsUsed": job.get("creditsUsed"),
        },
        "pages": len(rows),
        "states": dict(states),
        "warnings": warnings,
        "rows": [{k: row[k] for k in ("url", "state", "detail")} for row in rows],
    }


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")

    job = report["job"]
    tally = ", ".join(f"{n} {s}" for s, n in sorted(report["states"].items(), key=lambda i: (-i[1], i[0]))) or "none"
    lines = [
        "# Firecrawl crawl audit",
        "",
        f"**Verdict:** {report['verdict']}.",
        f"**Firecrawl says:** {cell(job['status'])}, {job['completed']} of {job['total']} pages, {job['creditsUsed']} credits.",
        f"**This audit found:** {report['pages']} URLs ({tally}).",
    ]
    if report["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {cell(w)}" for w in report["warnings"]]
    rows = [r for r in report["rows"] if r["state"] != "usable"]
    if rows:
        lines += ["", "## Pages that need attention", "", "| URL | State | Detail |", "| --- | --- | --- |"]
        lines += [f"| {cell(r['url'])} | {r['state']} | {cell(r['detail'])} |" for r in rows]
    lines += [
        "",
        "Firecrawl says its error list may leave out some failures, so this is not proof that nothing else was lost.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--limit", type=int, help="the limit the crawl was started with")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    try:
        if args.file.stat().st_size > MAX_BYTES:
            raise ValueError("file too large")
        report = audit(json.loads(args.file.read_text(encoding="utf-8")), args.limit)
    except (OSError, ValueError, TypeError, AttributeError, RecursionError) as error:
        print(f"cannot audit: {type(error).__name__}: {str(error)[:120]}", file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, indent=2) + "\n" if args.json else markdown(report))
    return {"usable": 0, "attention": 1, "nothing-to-audit": 2}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
