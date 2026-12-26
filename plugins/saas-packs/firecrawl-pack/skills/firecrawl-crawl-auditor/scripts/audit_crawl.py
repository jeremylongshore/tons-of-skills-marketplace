#!/usr/bin/env python3
"""Decide which pages of a finished Firecrawl crawl, batch or scrape can be used. Reads files only; no network.

Input: a receipt from capture_job.py, a saved v2 crawl, batch or scrape response, a list of page objects, or
the same saved from the Python SDK. --out-dir leaves pages.csv (every URL with keep, drop, retry or check),
audit.md, and with --request also retry-request.json.
Exit codes: 0 every page usable, 1 something needs attention, 2 nothing could be audited.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

NOT_CONTENT = {"metadata", "warning", "changeTracking", "title", "description", "url"}
ACTION = {
    "usable": "keep", "duplicate": "drop", "error-page": "drop", "blocked": "drop", "robots": "drop",
    "skipped": "drop", "temporary": "retry", "failed": "retry", "missing": "retry", "empty": "check",
    "truncated": "check", "suspect": "check", "repeated": "check",
}  # fmt: skip
# Our thresholds, not Firecrawl's. A login wall, cookie notice or bot check is usually this short.
SHORT_CHARS = 200
THIN_PDF_CHARS = 200
REPEATED_URLS, REPEATED_SHARE = 3, 0.10
ROWS_SHOWN = 10
# Fields that start or steer a crawl. A batch scrape does not take them.
NOT_FOR_BATCH = set(
    """url urls webhook endpoint name limit prompt includePaths excludePaths maxDiscoveryDepth sitemap delay
    ignoreQueryParameters regexOnFullURL crawlEntireDomain allowExternalLinks allowSubdomains ignoreRobotsTxt
    robotsUserAgent scrapeOptions""".split()
)
MAX_BYTES = 200_000_000


def camel(item: dict) -> dict:
    """Rename the Python SDK's snake_case fields. Only this level: content is left alone."""

    def name(key: str) -> str:
        head, *rest = key.split("_")
        return (
            head + "".join({"url": "URL", "urls": "URLs", "pii": "PII"}.get(p, p.capitalize()) for p in rest)
            if head
            else key
        )

    return {name(str(key)): value for key, value in item.items()}


def full_url(url: object) -> str:
    """The exact URL without credentials or fragment, or an empty string."""
    try:
        parts = urlsplit(str(url))
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return ""
        port = f":{parts.port}" if parts.port else ""
        return f"{parts.scheme}://{parts.hostname}{port}{parts.path}" + (f"?{parts.query}" if parts.query else "")
    except ValueError:
        return ""


def shown(url: str) -> str:
    """For the report: a query can hold a token, so only the CSV has it."""
    return url.split("?")[0] + ("?..." if "?" in url else "") if url else "(no URL)"


def scrub(text: object) -> str:
    """A message from Firecrawl can quote a URL, and its query can hold a token."""
    return re.sub(r"https?://[^\s\"'<>]+", lambda m: shown(full_url(m[0])), str(text), flags=re.I)


def same(url: str) -> str:
    """full_url has already lowercased the scheme and host. Paths are case-sensitive."""
    return url.rstrip("/")


def blank(value: object) -> bool:
    if isinstance(value, dict):
        return all(blank(child) for child in value.values())
    if isinstance(value, list):
        return all(blank(child) for child in value)
    return value is None or (isinstance(value, str) and not value.strip())


def size(value: object) -> tuple[int, str]:
    """(characters, hash) of raw content or of a receipt mark."""
    if isinstance(value, dict) and set(value) == {"chars", "sha256"}:
        return int(value["chars"]), str(value["sha256"])
    text = "" if blank(value) else value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    text = text.strip()
    return len(text), hashlib.sha256(text.encode()).hexdigest()[:16] if text else ""


def judge(meta: dict, sizes: dict) -> tuple[str, str]:
    status, pages, total = meta.get("statusCode"), meta.get("numPages"), meta.get("totalPages")
    text = sizes.get("markdown", (None,))[0]
    if isinstance(status, int) and (status in {408, 429} or status >= 500):
        return "temporary", f"the site answered {status}: worth another try"
    if status in {401, 403}:
        return "blocked", f"the site answered {status}; not billed"
    if isinstance(status, int) and status >= 400:
        return "error-page", f"the site answered {status}; billed, and the text is an error page"
    if not any(chars for chars, _ in sizes.values()):
        return "empty", "no content in any returned format"
    if text == 0:
        return "empty", "the Markdown is empty, though another format is not"
    if sizes.get("json", (1,))[0] == 0:
        return "empty", "the JSON has no values in it"
    if isinstance(pages, int) and isinstance(total, int) and total > pages:
        return "truncated", f"{pages} of {total} PDF pages parsed"
    if meta.get("partial") or meta.get("error"):
        return "suspect", "Firecrawl marked this page as partial or in error"
    if text is not None and isinstance(pages, int) and pages >= 3 and text < pages * THIN_PDF_CHARS:
        return "suspect", f"{text} characters from {pages} PDF pages"
    if text is not None and text < SHORT_CHARS:
        return "suspect", f"only {text} characters: may be a login, cookie, bot-check or not-found page"
    if not isinstance(status, int):
        return "suspect", "no status code reported"
    return "usable", ""


def audit_page(item: dict) -> dict:
    item = camel(item)
    meta = camel(item["metadata"]) if isinstance(item.get("metadata"), dict) else {}
    # The Python SDK writes null for formats nobody asked for, so null is not the same as empty.
    sizes = {k: size(v) for k, v in item.items() if k not in NOT_CONTENT and v is not None}
    state, detail = judge(meta, sizes)
    source, final = full_url(meta.get("sourceURL") or meta.get("url")), full_url(meta.get("url"))
    text = next((sizes[k] for k in ("markdown", "html", "rawHtml") if sizes.get(k, (0,))[0]), (0, ""))
    # Without text, compare what did come back, except what differs on every page by design.
    other = {k: v[1] for k, v in sorted(sizes.items()) if v[0] and k not in {"screenshot", "links", "images"}}
    credits = meta.get("creditsUsed")
    return {
        "url": source, "final": final, "state": state, "detail": detail, "hash": text[1],
        "other": "" if text[0] else json.dumps(other) if other else "", "chars": text[0] or sum(v[0] for v in sizes.values()),
        "credits": credits if isinstance(credits, (int, float)) and credits >= 0 else None,
        "cached": str(meta.get("cachedAt") or "")[:20] if meta.get("cacheState") == "hit" else None,
    }  # fmt: skip


def mark_copies(rows: list[dict]) -> None:
    """One text on many URLs is probably a wall. A few copies are ordinary duplicates."""
    good = [row for row in rows if row["state"] in {"usable", "suspect"}]
    many = max(REPEATED_URLS, int(len(rows) * REPEATED_SHARE) + 1)
    half = max(REPEATED_URLS, len(rows) // 2 + 1)  # Short extracted values repeat honestly, so ask for more.
    for key, what, enough in (
        ("hash", "the same text", many), ("final", "a redirect to the same page", many), ("other", "the same extracted content", half),
    ):  # fmt: skip
        groups = defaultdict(list)
        for row in good:
            if row[key] and (key != "final" or same(row["final"]) != same(row["url"])):
                groups[row[key]].append(row)
        for group in groups.values():
            if len({same(row["url"]) for row in group}) >= enough:
                for row in group:
                    row |= {
                        "state": "repeated",
                        "detail": f"{what} on {len(group)} URLs: "
                        + (
                            "may be a login page, or an honest repeat"
                            if key == "other"
                            else "probably a login or error page"
                        ),
                    }
    first: dict[str, str] = {}
    for row in good:
        if row["state"] == "usable" and row["hash"]:
            if row["hash"] in first:
                row |= {"state": "duplicate", "detail": f"same content as {shown(first[row['hash']])}"}
            else:
                first[row["hash"]] = row["url"]


def load(body: object, errors_file: object) -> tuple[dict, list, dict | None, str]:
    """(job fields, pages, error list, kind) from any supported file."""
    if errors_file is not None:
        if not isinstance(errors_file, dict) or not isinstance(errors_file.get("errors"), list):
            raise ValueError("the --errors file holds no error list: save the job's /errors response again")
        errors_file = camel(errors_file)
    if isinstance(body, list):
        return {}, body, errors_file, "pages"
    if not isinstance(body, dict):
        raise ValueError("expected a saved Firecrawl response")
    body = camel(body)
    if str(body.get("receiptKind") or body.get("receipt_kind") or "").startswith("firecrawl-"):
        return body["job"] | {"capture": body}, body["data"], body, "receipt"
    if "status" in body and isinstance(body.get("data"), list):
        listed = errors_file or body.get("errorsResponse")
        return body, body["data"], camel(listed) if isinstance(listed, dict) and "errors" in listed else None, "job"
    page = body.get("data") if isinstance(body.get("data"), dict) else body
    if isinstance(page.get("metadata"), dict):
        return {"warning": body.get("warning")}, [page], {}, "scrape"
    raise ValueError("this is not a saved crawl, batch or scrape result")


def audit(
    body: object, limit: int | None = None, expected: list[str] | None = None, errors_file: object = None
) -> dict:
    job, data, listed, kind = load(body, errors_file)
    rows = [audit_page(item) for item in data if isinstance(item, dict)]
    returned, status, completed = len(rows), job.get("status"), job.get("completed")
    mark_copies(rows)
    warnings, errors = [], [e for e in (listed or {}).get("errors") or [] if isinstance(e, dict)]
    for error in errors:
        code = re.sub(r"[^\w .:-]", "", scrub(error.get("code") or ""))[:60]
        # Firecrawl lists external homepages it skipped on purpose next to real failures.
        state = "skipped" if code == "EXTERNAL_LINK" else "failed"
        detail = "external link, skipped on purpose" if state == "skipped" else code or "Firecrawl could not fetch it"
        rows.append({"url": full_url(error.get("url")), "state": state, "detail": detail})
    for url in (listed or {}).get("robotsBlocked") or []:
        rows.append({"url": full_url(url), "state": "robots", "detail": "robots.txt does not allow it"})
    if expected is not None:
        seen = {same(row.get(key) or "") for row in rows for key in ("url", "final")}
        rows += [
            {"url": url, "state": "missing", "detail": "on your list, and not in the result at all"}
            for url in dict.fromkeys(expected)
            if same(url) not in seen
        ]
    capture = job.get("capture") or {}
    if kind in {"job", "receipt"}:
        if status != "completed":
            warnings.append(f"The job is {str(status)[:20]}, not completed: this is a partial result.")
        if capture and capture.get("complete") is not True:
            warnings.append(f"The capture is incomplete: {scrub(capture.get('note') or 'no reason saved')[:120]}.")
        if job.get("next"):
            warnings.append("The response has a next link: more results may exist and are not in this file.")
        if isinstance(completed, int) and completed > returned:
            warnings.append(f"Firecrawl reports {completed} completed pages; this file holds {returned}.")
        if returned == 0 and status == "completed":
            warnings.append("No pages came back. Check the path filters, depth and sitemap settings.")
        elif returned == 1 and not errors and capture.get("receiptKind") != "firecrawl-batch":
            warnings.append("Only one page came back. If this was a crawl, check its path filters, depth and sitemap.")
    if listed is None:
        warnings.append("No error list was supplied. Failed pages are not counted in total, so losses would not show.")
    if kind == "pages":
        warnings.append("This is a bare list of pages: the job's status and counters are not in it.")
    if limit is not None and returned + len(errors) >= limit:
        warnings.append(f"The crawl reached its limit of {limit}: the site may have more pages.")
    if job.get("warning"):
        warnings.append(f"Firecrawl's own warning: {scrub(job['warning'])[:200]}")
    for row in rows:
        row["action"] = ACTION[row["state"]]
    states = Counter(row["state"] for row in rows)
    clean = rows and not warnings and set(states) <= {"usable", "duplicate", "skipped"}
    lost = [row for row in rows if row["state"] not in {"usable", "duplicate"} and row.get("credits")]
    cached = [row["cached"] for row in rows if row.get("cached") is not None]
    used = job.get("creditsUsed")
    return {
        "verdict": "usable" if clean else "nothing-to-audit" if not rows and not warnings else "attention",
        "kind": kind,
        "job": {
            "status": status, "total": job.get("total"), "completed": completed,
            "creditsUsed": used if isinstance(used, (int, float)) and used >= 0 else None,
        },
        "pages": len(rows),
        "states": dict(states),
        "actions": dict(Counter(row["action"] for row in rows)),
        "credits_on_unusable_pages": sum(row["credits"] for row in lost),
        "from_cache": {"pages": len(cached), "oldest": min(filter(None, cached), default=None)},
        "warnings": warnings,
        "rows": [{k: row[k] for k in ("url", "action", "state", "detail")} | {"chars": row.get("chars", "")} for row in rows],
    }  # fmt: skip


def cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")


def tally(counts: dict) -> str:
    return ", ".join(f"{n} {name}" for name, n in sorted(counts.items(), key=lambda i: (-i[1], i[0]))) or "none"


def markdown(report: dict) -> str:
    job, none = report["job"], "not reported"
    lines = ["# Firecrawl crawl audit", "", f"**Verdict:** {report['verdict']}."]
    if report["kind"] in {"job", "receipt"}:
        said = [none if job[k] is None else job[k] for k in ("completed", "total", "creditsUsed")]
        lines.append(f"**Firecrawl says:** {cell(job['status'])}, {said[0]} of {said[1]} pages, credits {said[2]}.")
    lines += [
        f"**This audit found:** {report['pages']} URLs ({tally(report['states'])}).",
        f"**What to do:** {tally(report['actions'])}.",
        f"**Checked:** {cell(report['input'])}, sha256 {report['input_sha256']}, at {report['checked_at']}.",
    ]
    if report["credits_on_unusable_pages"]:
        lines.append(f"**Credits spent on pages that are not usable:** {report['credits_on_unusable_pages']}.")
    if report["from_cache"]["pages"]:
        cache = report["from_cache"]
        lines.append(
            f"**From Firecrawl's cache:** {cache['pages']} pages, the oldest from {cell(cache['oldest'] or none)}."
        )
    if report["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {cell(w)}" for w in report["warnings"]]
    rows = [row for row in report["rows"] if row["state"] != "usable"]
    if rows:
        lines += ["", "## Pages that need attention", "", "| URL | Do | State | Detail |", "| --- | --- | --- | --- |"]
        count, hidden = Counter(), Counter()
        for row in rows:
            count[row["state"]] += 1
            if count[row["state"]] > ROWS_SHOWN:
                hidden[row["state"]] += 1
            else:
                lines.append(
                    f"| {cell(shown(row['url']))} | {row['action']} | {row['state']} | {cell(row['detail'])} |"
                )
        if hidden:
            lines += ["", f"Not shown: {tally(hidden)}. Use --out-dir for every row."]
    lines += ["", "Firecrawl says its error list may leave out some failures, so this is not proof that nothing else was lost."]  # fmt: skip
    return "\n".join(lines) + "\n"


def retry_request(report: dict, request: dict) -> dict | None:
    """A batch scrape body for the pages worth another try, with the settings of the original job."""
    urls = [row["url"] for row in report["rows"] if row["action"] == "retry" and row["url"]]
    request = camel(request)
    nested = request.get("scrapeOptions")
    options = camel(nested) if isinstance(nested, dict) else request
    if request.get("zeroDataRetention"):
        options = {**options, "zeroDataRetention": True}
    return {"urls": urls, **{k: v for k, v in options.items() if k not in NOT_FOR_BATCH}} if urls else None


def write_files(folder: Path, report: dict, request: dict | None) -> list[Path]:
    table = io.StringIO()
    writer = csv.DictWriter(table, ("url", "action", "state", "detail", "chars"), lineterminator="\n")
    writer.writeheader()
    writer.writerows(report["rows"])
    files = {"pages.csv": table.getvalue(), "audit.md": markdown(report)}
    body = retry_request(report, request) if request is not None else None
    if body:
        files["retry-request.json"] = json.dumps(body, indent=2) + "\n"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    taken = [name for name in files if (folder / name).exists()]
    if taken:
        raise ValueError(f"{', '.join(taken)} already exists in that folder: choose a new one")
    for name, text in files.items():
        with os.fdopen(
            os.open(folder / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8"
        ) as file:
            file.write(text)
    return [folder / name for name in files]


def expected_urls(path: Path) -> list[str]:
    """URLs from a sitemap, a saved map response, or a text file with one URL per line."""
    text = path.read_text(encoding="utf-8-sig").strip()
    if text.startswith("<"):
        if "<sitemapindex" in text:
            raise ValueError("this is a sitemap index: give one of the sitemaps it lists")
        text = re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda m: html.escape(m[1]), text, flags=re.S)
        found = [html.unescape(url.strip()) for url in re.findall(r"<loc>(.*?)</loc>", text, re.S)]
    elif text.startswith(("{", "[")):
        body = json.loads(text)
        links = body.get("links") if isinstance(body, dict) else body
        found = [link.get("url") if isinstance(link, dict) else link for link in links or []]
    else:
        found = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    urls = [full_url(str(item).strip()) for item in found]
    if "" in urls:
        raise ValueError(
            f"{urls.count('')} entries in the expected list are not full URLs, first entry {urls.index('') + 1}"
        )
    if not urls:
        raise ValueError("the expected list holds no URLs")
    return urls


def read(path: Path) -> object:
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("over 200 MB: capture the job by ID instead, which stores sizes and not text")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--errors", type=Path, help="the saved /errors response of the same job")
    parser.add_argument("--limit", type=int, help="the limit the crawl was started with")
    parser.add_argument("--expected", type=Path, help="sitemap, saved map response, or one URL per line")
    parser.add_argument("--request", type=Path, help="the request the job was started with, to build a retry")
    parser.add_argument("--out-dir", type=Path, help="write pages.csv, audit.md and any retry here")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    try:
        body = read(args.file)
        report = audit(
            body,
            args.limit,
            expected_urls(args.expected) if args.expected else None,
            read(args.errors) if args.errors else None,
        )
        report |= {
            "input": args.file.name,
            "input_sha256": hashlib.sha256(args.file.read_bytes()).hexdigest()[:16],
            "checked_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        request = read(args.request) if args.request else None
        if request is not None and not isinstance(request, dict):
            raise ValueError("the request file must hold one JSON object")
        written = write_files(args.out_dir, report, request) if args.out_dir else []
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
        reason = (
            str(error)[:160] if type(error) is ValueError else f"{type(error).__name__}: not a readable result file"
        )
        print(f"cannot audit: {reason}", file=sys.stderr)
        return 2
    if args.json:
        rows = [row | {"url": shown(row["url"])} for row in report["rows"]]
        print(json.dumps(report | {"rows": rows}, indent=2))
    else:
        sys.stdout.write(markdown(report))
    for path in written:
        print(f"wrote {path}", file=sys.stderr)
    return {"usable": 0, "attention": 1, "nothing-to-audit": 2}[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
