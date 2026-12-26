#!/usr/bin/env python3
"""Read-only Firecrawl client shared by the pack. Canonical copy: shared/firecrawl_api.py.

Skills that need it bundle a byte-identical copy; run ``python3 shared/sync_bundled.py --write``.

It sends GET requests to a fixed list of v2 status and usage routes, which cost no credits. It cannot
scrape, crawl, start, cancel or change anything. The key comes from FIRECRAWL_API_KEY and never reaches
output. Redirects are refused, and a ``next`` link is followed only within the same job on the same host,
so the key is never sent elsewhere. Page content becomes a length and a hash in memory before anything is
written. Python 3.10+ standard library only.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

HOST = "api.firecrawl.dev"
API = f"https://{HOST}/v2"
TIMEOUT_SECONDS = 60
MAX_BYTES = 50_000_000
MAX_PAGES = 500
JOB_ID = re.compile(r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
JOBS = {"crawl": "/crawl/", "batch": "/batch/scrape/"}
CONTENT = ("markdown", "html", "rawHtml", "json", "summary", "answer", "highlights", "links", "screenshot")
METADATA = (
    "statusCode", "contentType", "numPages", "totalPages", "cacheState", "cachedAt", "creditsUsed",
    "concurrencyLimited", "proxyUsed",
)  # fmt: skip


class FirecrawlError(Exception):
    """A fixed, secret-free message."""


Transport = Callable[[urllib.request.Request], tuple[int, bytes]]


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _send(request: urllib.request.Request) -> tuple[int, bytes]:
    try:
        with urllib.request.build_opener(_RefuseRedirects).open(request, timeout=TIMEOUT_SECONDS) as reply:
            status, body = reply.status, reply.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        if 300 <= error.code < 400:
            raise FirecrawlError("redirect refused: the key is never sent to another address") from None
        return error.code, b""
    except (urllib.error.URLError, OSError):
        raise FirecrawlError("no response from Firecrawl") from None
    if len(body) > MAX_BYTES:
        raise FirecrawlError("response too large")
    return status, body


MEANING = {
    401: "the key is missing, wrong or revoked",
    402: "out of credits, or this key's spend limit is reached",
    403: "this key may not use this route",
    404: "no such job for this team; results are kept for 24 hours",
    410: "this route or result is gone",
    429: "rate limited: wait, then run again",
}


def _get(url: str, send: Transport) -> dict:
    key = os.environ.get("FIRECRAWL_API_KEY", "").strip()
    if not key:
        raise FirecrawlError("FIRECRAWL_API_KEY is not set")
    if not key.isascii() or not key.isprintable() or " " in key:
        raise FirecrawlError("FIRECRAWL_API_KEY is not a valid key")
    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "User-Agent": "tons-of-skills-firecrawl-pack/2.0",
    }
    status, raw = send(urllib.request.Request(url, headers=headers, method="GET"))
    if status != 200:
        raise FirecrawlError(f"HTTP {status}: {MEANING.get(status, 'see the Firecrawl error table')}")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise FirecrawlError("HTTP 200, but the body is not JSON") from None
    if not isinstance(body, dict):
        raise FirecrawlError("HTTP 200, but the body is not a JSON object")
    return body


def job_id(value: str) -> str:
    if not JOB_ID.match(value):
        raise FirecrawlError("that is not a job ID")
    return value


def probe(send: Transport = _send) -> dict:
    """Cheapest check that the key works. Returns the credit balance."""
    data = _get(f"{API}/team/credit-usage", send).get("data")
    if not isinstance(data, dict):
        raise FirecrawlError("the credit response has no data field")
    return {k: data.get(k) for k in ("remainingCredits", "planCredits", "billingPeriodStart", "billingPeriodEnd")}


def history(by_key: bool, send: Transport = _send) -> list[dict]:
    periods = _get(f"{API}/team/credit-usage/historical?byApiKey={str(by_key).lower()}", send).get("periods")
    if not isinstance(periods, list):
        raise FirecrawlError("the usage history has no periods field")
    kept = ("startDate", "endDate", "apiKey", "totalCredits")
    return [{k: p.get(k) for k in kept} for p in periods if isinstance(p, dict)]


def agent(run: str, send: Transport = _send) -> dict:
    return _get(f"{API}/agent/{job_id(run)}", send)


def mark(value: object) -> object:
    """Replace content by its size and hash. Empty stays visible as zero characters."""
    if value is None:
        return None
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True) if value else ""
    text = text.strip()
    return {"chars": len(text), "sha256": hashlib.sha256(text.encode()).hexdigest()[:16] if text else ""}


def safe_url(url: object) -> str:
    """Drop credentials and fragment; replace the query by a hash, so different URLs stay different."""
    try:
        parts = urllib.parse.urlsplit(str(url))
        host = parts.hostname
    except ValueError:
        host = None
    if not host:
        return "(unreadable URL)"
    query = "?sha256=" + hashlib.sha256(parts.query.encode()).hexdigest()[:12] if parts.query else ""
    return f"{parts.scheme}://{host}{parts.path}{query}"


def _document(item: dict) -> dict:
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    kept = {k: meta[k] for k in METADATA if k in meta}
    kept |= {k: safe_url(meta[k]) for k in ("sourceURL", "url") if meta.get(k)}
    if meta.get("error"):
        kept["error"] = True
    return {k: mark(item[k]) for k in CONTENT if k in item} | {"metadata": kept}


def capture_job(kind: str, identifier: str, send: Transport = _send) -> dict:
    """Fetch every result page and the error list of one job. Costs no credits."""
    base = f"{API}{JOBS[kind]}{job_id(identifier)}"
    first = _get(base, send)
    data, body, seen, complete, note = [], first, {base}, True, ""
    while True:
        page = [item for item in body.get("data") or [] if isinstance(item, dict)]
        data += [_document(item) for item in page]
        link = body.get("next")
        # Firecrawl sends "next" on failed and cancelled jobs for ever: an empty page ends the loop.
        if not link or not page:
            break
        parts = urllib.parse.urlsplit(str(link))
        if parts.hostname != HOST or parts.path != urllib.parse.urlsplit(base).path:
            complete, note = False, "a next link pointed outside this job and was not followed"
            break
        link = urllib.parse.urlunsplit(("https", HOST, parts.path, parts.query, ""))
        if link in seen or len(seen) >= MAX_PAGES:
            complete, note = False, "paging stopped early"
            break
        seen.add(link)
        body = _get(link, send)
    errors = _get(f"{base}/errors", send)
    listed = [e for e in errors.get("errors") or [] if isinstance(e, dict)]
    if first.get("status") == "scraping":
        complete, note = False, "the job was still running"
    return {
        "receipt_kind": f"firecrawl-{kind}",
        "captured_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "complete": complete,
        "note": note,
        "requests_sent": len(seen) + 1,
        "job": {k: first.get(k) for k in (
            "status", "total", "completed", "creditsUsed", "createdAt", "completedAt", "expiresAt")},
        "data": data,
        "errors": [{"url": safe_url(e.get("url")), "code": str(e.get("code") or "")[:60]} for e in listed],
        "robotsBlocked": [safe_url(u) for u in errors.get("robotsBlocked") or []],
    }  # fmt: skip


def save_private(path: Path, data: object) -> None:
    """Write JSON readable only by its owner. Never overwrites."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        file.write(json.dumps(data, indent=2) + "\n")
