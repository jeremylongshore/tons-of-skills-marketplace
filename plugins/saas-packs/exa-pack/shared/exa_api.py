#!/usr/bin/env python3
"""Exa client shared by the pack's operators. Canonical copy: shared/exa_api.py.

Skills that need it bundle a byte-identical copy; run ``python3 shared/sync_bundled.py --write``.

It can do three things and refuses everything else:
- POST /search and /contents, which cost money, and only under a ceiling the caller sets;
- GET one Agent run by ID (never start, stop or cancel one);
- GET one API key's usage by its public ID.

Keys come from EXA_API_KEY and EXA_SERVICE_KEY and never reach output. Redirects are refused, so a key
is never sent to another host. Nothing is retried, because a retry could be billed. Page text is reduced
to a length and a hash in memory before anything is written. Python 3.10+ standard library only.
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
from decimal import Decimal
from pathlib import Path

API, ADMIN = "https://api.exa.ai", "https://admin-api.exa.ai/team-management"
TIMEOUT_SECONDS = 60
MAX_BYTES = 50_000_000
RUN_ID = re.compile(r"^[A-Za-z0-9_:-][A-Za-z0-9_.:-]{0,199}$")
KEY_ID = re.compile(r"^key_[A-Za-z0-9]{4,80}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}Z)?$")

# Highest list price of one request, from https://exa.ai/docs/admin/pricing.md, read 2026-12-25.
SEARCH_BASE = {
    "lite": "0.004",
    "instant": "0.004",
    "auto": "0.007",
    "fast": "0.007",
    "deep-lite": "0.012",
    "deep": "0.012",
    "deep-reasoning": "0.015",
}
UNIT = Decimal("0.001")
VIEWS = ("text", "highlights", "summary")
# Only fields whose price is known. "subpages", for example, multiplies the cost of a request.
FIELDS = {
    "/search": {
        "query",
        "type",
        "numResults",
        "category",
        "includeDomains",
        "excludeDomains",
        "startPublishedDate",
        "endPublishedDate",
        "userLocation",
        "moderation",
        "contents",
    },
    "/contents": {"urls", "maxAgeHours", "livecrawlTimeout", *VIEWS},
}
CONTENTS_FIELDS = {"maxAgeHours", "livecrawlTimeout", *VIEWS}


class ExaError(Exception):
    """A fixed, secret-free message."""


Transport = Callable[[urllib.request.Request], tuple[int, bytes]]


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _send(request: urllib.request.Request) -> tuple[int, bytes]:
    try:
        with urllib.request.build_opener(_RefuseRedirects).open(request, timeout=TIMEOUT_SECONDS) as reply:
            body = reply.read(MAX_BYTES + 1)
            status = reply.status
    except urllib.error.HTTPError as error:
        if 300 <= error.code < 400:
            raise ExaError("redirect refused: the key is never sent to another address") from None
        return error.code, error.read(MAX_BYTES)
    except (urllib.error.URLError, OSError):
        raise ExaError("no response from Exa: the call may still have been billed") from None
    if len(body) > MAX_BYTES:
        raise ExaError("response too large")
    return status, body


def _key(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ExaError(f"{name} is not set")
    if not value.isascii() or not value.isprintable() or " " in value:
        raise ExaError(f"{name} is not a valid key")
    return value


def _call(method: str, url: str, key_name: str, body: dict | None, send: Transport) -> tuple[int, object]:
    """Return (status, decoded JSON), or (status, bytes) when the body is not JSON."""
    headers = {
        "x-api-key": _key(key_name),
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "tons-of-skills-exa-pack/2.0",
    }
    data = json.dumps(body).encode() if body is not None else None
    status, raw = send(urllib.request.Request(url, data=data, headers=headers, method=method))
    try:
        return status, json.loads(raw)
    except (ValueError, RecursionError):
        return status, raw


def _get(url: str, key_name: str, send: Transport) -> dict:
    status, body = _call("GET", url, key_name, None, send)
    if status != 200 or not isinstance(body, dict):
        tag = body.get("tag") if isinstance(body, dict) else None
        tag = tag if isinstance(tag, str) and re.fullmatch(r"[A-Z0-9_]{1,60}", tag) else "no tag"
        raise ExaError(f"Exa answered HTTP {status} ({tag})")
    return body


def get_run(run_id: str, send: Transport = _send) -> dict:
    if not RUN_ID.match(run_id):
        raise ExaError("that is not an Agent run ID")
    return _get(f"{API}/agent/runs/{run_id}", "EXA_API_KEY", send)


def get_usage(key_id: str, start: str | None = None, end: str | None = None, send: Transport = _send) -> dict:
    """Usage of one key. Exa puts the key itself in ``api_key_id``; it is dropped here."""
    if not KEY_ID.match(key_id):
        raise ExaError("use the key's publicId, which starts with key_; never pass the key itself")
    query = {name: value for name, value in (("start_date", start), ("end_date", end)) if value}
    if not all(DATE.match(value) for value in query.values()):
        raise ExaError("dates must look like 2026-12-01")
    url = f"{ADMIN}/api-keys/{key_id}/usage" + ("?" + urllib.parse.urlencode(query) if query else "")
    body = _get(url, "EXA_SERVICE_KEY", send)
    return {name: body[name] for name in ("total_cost_usd", "period", "cost_breakdown") if name in body}


def _whole(value: object, low: int, high: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ExaError(f"{name} must be a whole number from {low} to {high}")
    return value


def ceiling(endpoint: str, request: dict) -> Decimal:
    """Most this request can cost at list price. Refuses any field whose price is not known."""
    if endpoint not in FIELDS:
        raise ExaError(f"only {' and '.join(FIELDS)} can be captured")
    if not isinstance(request, dict):
        raise ExaError("request must be an object")
    contents = request.get("contents", {}) if endpoint == "/search" else {}
    if not isinstance(contents, dict):
        raise ExaError("contents must be an object")
    unknown = sorted(set(request) - FIELDS[endpoint]) + sorted(set(contents) - CONTENTS_FIELDS)
    if unknown:
        raise ExaError("price not known for: " + ", ".join(str(name)[:40] for name in unknown))
    if endpoint == "/contents":
        urls = request.get("urls")
        if not isinstance(urls, list) or not urls or not all(isinstance(url, str) for url in urls):
            raise ExaError("urls must be a list of addresses")
        return len(urls) * max(1, sum(bool(request.get(view)) for view in VIEWS)) * UNIT
    kind = request.get("type", "auto")
    if not isinstance(kind, str) or kind not in SEARCH_BASE:
        raise ExaError("search type has no known price")
    results = _whole(request.get("numResults", 10), 1, 100, "numResults")
    summaries = results if contents.get("summary") else 0
    return Decimal(SEARCH_BASE[kind]) + (max(0, results - 10) + summaries) * UNIT


def _mark(value: object) -> object:
    """Replace text by its length and hash. Empty stays empty, so an empty page is still visible."""
    if isinstance(value, list):
        return [_mark(item) for item in value]
    if isinstance(value, dict):
        value = json.dumps(value, sort_keys=True) if value else ""
    if not isinstance(value, str) or not value.strip():
        return "" if isinstance(value, str) else value if value is None else _mark(str(value))
    return f"[{len(value)} characters, sha256 {hashlib.sha256(value.encode()).hexdigest()[:16]}]"


def safe_url(url: object) -> str:
    """Drop credentials and fragment; replace the query by a hash, so different URLs stay different."""
    try:
        parts = urllib.parse.urlsplit(str(url))
        host = parts.hostname
    except ValueError:
        host = None
    if not host:
        return str(_mark(str(url)))
    query = "?sha256=" + hashlib.sha256(parts.query.encode()).hexdigest()[:16] if parts.query else ""
    return f"{parts.scheme}://{host}{parts.path}{query}"


def _items(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def receipt(endpoint: str, request: dict, status: int, body: object) -> dict:
    """The saved form of one call: an allowlist of fields, with text marked and URLs cleaned."""
    kept = {
        name: value
        for name, value in request.items()
        if name in {"type", "numResults", "maxAgeHours", "livecrawlTimeout", "category"}
    }
    options = request.get("contents", {}) if endpoint == "/search" else request
    views = {view: True for view in VIEWS if options.get(view)}
    if endpoint == "/search":
        kept["query"] = _mark(request.get("query"))
        kept["contents"] = views | {k: options[k] for k in ("maxAgeHours", "livecrawlTimeout") if k in options}
    else:
        kept |= views | {"urls": [safe_url(url) for url in request["urls"]]}
    call = {
        "endpoint": endpoint,
        "http_status": status,
        "request": kept,
        "captured_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if not isinstance(body, dict):
        text = body.decode("utf-8", "replace") if isinstance(body, bytes) else json.dumps(body)
        return call | {"body_text": _mark(text)}
    out: dict = {name: body[name] for name in ("requestId", "tag") if isinstance(body.get(name), str)}
    if isinstance(body.get("costDollars"), dict):
        out["costDollars"] = {"total": body["costDollars"].get("total")}
    if isinstance(body.get("results"), list):
        out["results"] = [
            {name: safe_url(item[name]) for name in ("id", "url") if name in item}
            | {view: _mark(item[view]) for view in VIEWS if view in item}
            for item in _items(body["results"])
        ]
    if isinstance(body.get("statuses"), list):
        out["statuses"] = [
            {"id": safe_url(item.get("id")), "status": item.get("status"), "source": item.get("source")}
            | (
                {"error": {name: item["error"].get(name) for name in ("tag", "httpStatusCode")}}
                if isinstance(item.get("error"), dict)
                else {}
            )
            for item in _items(body["statuses"])
        ]
    if isinstance(body.get("warnings"), list):
        out["warnings"] = [{name: item.get(name) for name in ("code", "path")} for item in _items(body["warnings"])]
    return call | {"response": out}


def paid_call(endpoint: str, request: dict, send: Transport = _send) -> dict:
    """Send one priced request and return its receipt. The caller must have checked the ceiling."""
    ceiling(endpoint, request)
    status, body = _call("POST", API + endpoint, "EXA_API_KEY", request, send)
    return receipt(endpoint, request, status, body)


def save_private(path: Path, data: object) -> None:
    """Write JSON readable only by its owner. Never overwrites."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        file.write(json.dumps(data, indent=2) + "\n")
