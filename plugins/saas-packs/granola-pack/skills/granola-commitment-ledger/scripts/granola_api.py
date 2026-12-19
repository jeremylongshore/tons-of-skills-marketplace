#!/usr/bin/env python3
"""Read-only Granola API client shared by the Granola pack's operator scripts.

Canonical copy: ``shared/granola_api.py``. Each operator skill bundles a byte-identical copy at
``scripts/granola_api.py`` so it works without the rest of the pack; regenerate the copies with
``python3 shared/sync_bundled.py --write`` and check them with ``--check`` (the default).

Scope and guarantees:
- GET requests, plus POST to exactly two documented search endpoints (notes search and transcript
  search). Every other method is refused in code before a request is built, and the transport
  refuses it again. Nothing here can delete, import, create or change anything.
- HTTPS only, to ``public-api.granola.ai``, and only to allowlisted paths. Paths are written
  relative to the base URL (``/notes``, not ``/v1/notes``).
- The key comes from the environment and is never printed, logged or written to output. Error text
  returned by the service is redacted before it leaves this module.
- Redirects are never followed, so the Authorization header cannot travel to another URL.
- Requests are throttled to 5 per second with a burst of 25. HTTP 429 honours ``Retry-After``
  (finite, non-negative, capped) with at most 3 retries, then fails as ``rate-limited``.
- Signed attachment URLs in responses are replaced by a "seen" marker and counted. They are never
  handed to callers, so no operator can store one.
- Offline mode reads JSON captures from a directory instead of the network, through the same
  status, error and pagination handling.
- Python 3.10+ standard library only.

Environment:
  GRANOLA_API_KEY   personal, workspace or Enterprise key, sent as ``Authorization: Bearer``.
  GRANOLA_ENTERPRISE_API_KEY  optional Audit, Analytics or Legal Holds key. Granola issues those as
                    separate key types that cannot read notes, so an operator that needs notes and
                    Enterprise data needs both. When set, it is sent only to ``/audit``, ``/analytics``
                    and ``/legal-holds``; ``GRANOLA_API_KEY`` is never sent there while it is set.
  GRANOLA_BASE_URL  optional; must still be https://public-api.granola.ai/v1.

Fields marked "unconfirmed" below are shaped from the research record, not from a live account.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

DEFAULT_BASE_URL = "https://public-api.granola.ai/v1"
ALLOWED_HOSTS = ("public-api.granola.ai",)
BASE_PATH = "/v1"
USER_AGENT = "tons-of-skills-granola-pack/2.0"

MAX_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_ERROR_BODY_BYTES = 64 * 1024
MAX_REQUEST_BODY_BYTES = 64 * 1024
MAX_PATH_CHARS = 512
MAX_MESSAGE_CHARS = 240
MAX_RETRY_AFTER_SECONDS = 60
MAX_RETRIES = 3
MAX_LOG_ENTRIES = 10_000
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_PAGE_SIZE = 30  # unconfirmed
RATE_LIMIT_PER_SECOND = 5.0
RATE_LIMIT_BURST = 25

ATTACHMENT_URL_SEEN = "[attachment-url-seen]"

_SEG = r"[A-Za-z0-9._:\-]+"
# Read paths, relative to the base URL. ``/analytics`` and ``/legal-holds/{id}/custodians`` are
# named in the research record but their exact paths are unconfirmed.
GET_PATHS = tuple(
    re.compile(pattern)
    for pattern in (
        r"^/notes$",
        rf"^/notes/{_SEG}$",
        rf"^/notes/{_SEG}/transcript$",
        r"^/folders$",
        r"^/spaces$",
        r"^/audit$",
        r"^/analytics$",
        r"^/legal-holds$",
        rf"^/legal-holds/{_SEG}$",
        rf"^/legal-holds/{_SEG}/custodians$",
    )
)
# The only POST paths: documented search endpoints (research section 2). They read; they change nothing.
POST_SEARCH_PATHS = ("/notes/search", "/notes/transcripts/search")

# TODO(PRD section 5.5): the retention desk's gated execute step (delete note or transcript, legal-hold
# create or change) needs its own, separately named function with plan-hash and drift checks. It is
# deliberately NOT implemented here: this module cannot write.

TRANSCRIPT_PATHS = ("/notes/transcripts/search",)

ERROR_HINTS: dict[str, str] = {
    "unauthorized": "key missing, wrong or revoked: create a personal or workspace key (Business or Enterprise plan)",
    "forbidden": "the key is valid but cannot read this resource",
    "not-found": "endpoint or resource absent (wrong ID, or the plan or workspace does not expose it)",
    "plan-required": "the plan does not include this API",
    "rate-limited": "Granola allows 5 requests per second with a burst of 25; personal and workspace keys share it",
    "transcript-too-large": "the transcript is over the size the API will return; read it from the note's summary or search spans",
    "http-error": "unexpected HTTP status",
}

PLAN_WORDS = re.compile(r"(?i)\b(plan|upgrade|subscription)\b")

_REDACTIONS = (
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-~+/=]+"), "Bearer [REDACTED]"),
    (
        re.compile(
            r"(?i)([?&](?:x-amz-[a-z-]+|x-goog-[a-z-]+|signature|sig|expires|token|policy|key-pair-id)=)[^&\s\"']+"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)(x-api-key|api[_-]?key|authorization|token|secret|signature|x-amz-credential)"
            r"(\"?\s*[:=]\s*\"?)[^\s\"',;}]+"
        ),
        r"\1\2[REDACTED]",
    ),
    (re.compile(r"SYNTHETIC-KEY-[A-Za-z0-9._\-]*"), "[REDACTED]"),
    (re.compile(r"\bgrn_[A-Za-z0-9_\-]{4,}"), "[REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9]{32,}\b"), "[REDACTED]"),
)
_URL_RE = re.compile(r"^https?://", re.IGNORECASE)
_SIGNED_QUERY_RE = re.compile(
    r"(?i)[?&](x-amz-[a-z-]+|x-goog-[a-z-]+|signature|sig|se|sp|sv|expires|token|policy|key-pair-id)="
)
_ATTACHMENT_KEYS = frozenset({"attachments", "screenshots", "images", "files"})
_KEY_CHARS = re.compile(r"^[\x21-\x7e]+$")

LIST_KEYS = ("notes", "events", "folders", "spaces", "legal_holds", "holds", "results", "data", "items")


class GranolaApiError(Exception):
    """A fixed, secret-free failure code, the parsed service error (redacted) and a hint."""

    def __init__(
        self,
        code: str,
        hint: str = "",
        status: int | None = None,
        error: dict[str, Any] | None = None,
        rate_limit: dict[str, Any] | None = None,
    ):
        super().__init__(code)
        self.code = code
        self.hint = hint
        self.status = status
        self.error = error
        self.rate_limit = rate_limit

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"error": self.code}
        if self.status is not None:
            out["http_status"] = self.status
        if self.error:
            out["api_error"] = dict(self.error)
        if self.hint:
            out["hint"] = self.hint
        if self.rate_limit is not None:
            out["rate_limit"] = self.rate_limit
        return out


# -- redaction and receipts ----------------------------------------------------------------------


def redact(text: Any, secrets: tuple[str, ...] = ()) -> str:
    """Strip key values and key-shaped strings from text, then bound its length."""
    if text is None:
        return ""
    out = str(text)
    for secret in secrets:
        if secret and len(secret) >= 4:
            out = out.replace(secret, "[REDACTED]")
    for pattern, replacement in _REDACTIONS:
        out = pattern.sub(replacement, out)
    if len(out) > MAX_MESSAGE_CHARS:
        out = out[:MAX_MESSAGE_CHARS] + "...[truncated]"
    return out


def redact_obj(value: Any, secrets: tuple[str, ...] = ()) -> Any:
    """Apply ``redact`` to every string in a JSON-like structure (for receipts and logs)."""
    if isinstance(value, str):
        return redact(value, secrets)
    if isinstance(value, list):
        return [redact_obj(item, secrets) for item in value]
    if isinstance(value, dict):
        return {str(k): redact_obj(v, secrets) for k, v in value.items()}
    return value


def scrub_attachment_urls(value: Any, in_attachment: bool = False) -> tuple[Any, int]:
    """Replace signed or attachment URLs with a "seen" marker; return (clean value, count).

    Attachment URLs are signed and short-lived. They are recorded as seen and never stored.
    """
    if isinstance(value, str):
        if _URL_RE.match(value) and (in_attachment or _SIGNED_QUERY_RE.search(value)):
            return ATTACHMENT_URL_SEEN, 1
        return value, 0
    if isinstance(value, list):
        items, total = [], 0
        for item in value:
            clean, count = scrub_attachment_urls(item, in_attachment)
            items.append(clean)
            total += count
        return items, total
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        total = 0
        for key, item in value.items():
            flag = in_attachment or str(key).lower() in _ATTACHMENT_KEYS
            clean, count = scrub_attachment_urls(item, flag)
            out[key] = clean
            total += count
        return out, total
    return value, 0


def parse_error(status: int, body: Any, secrets: tuple[str, ...] = ()) -> dict[str, Any]:
    """Parse an error body into {status, code, type, message} (shape unconfirmed). Message is redacted."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = json.loads(bytes(body[:MAX_ERROR_BODY_BYTES]).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            body = bytes(body[:MAX_ERROR_BODY_BYTES]).decode("utf-8", "replace")
    code: Any = None
    etype: Any = None
    message: Any = None
    if isinstance(body, dict):
        inner = body.get("error") if isinstance(body.get("error"), dict) else body
        code = inner.get("code")
        etype = inner.get("type")
        message = inner.get("message")
        if message is None and "detail" in body:
            message = body["detail"]
        if message is None and isinstance(body.get("error"), str):
            message = body["error"]
    elif isinstance(body, str):
        message = body
    if isinstance(code, bool):
        code = None
    if isinstance(code, (int, float)):
        code = str(int(code))
    elif code is not None:
        code = str(code).strip() or None
    return {
        "status": int(status),
        "code": redact(code, secrets) if code is not None else None,
        "type": redact(etype, secrets) if etype is not None else None,
        "message": redact(message, secrets) if message is not None else None,
    }


def rate_limit_observation(headers: dict[str, str] | None, secrets: tuple[str, ...] = ()) -> dict[str, Any]:
    """Keep Retry-After and x-ratelimit-* headers; name the state when none came back."""
    kept = {
        k.lower(): redact(v, secrets)
        for k, v in (headers or {}).items()
        if k.lower().startswith("x-ratelimit-") or k.lower() == "retry-after"
    }
    if not kept:
        return {"state": "no_rate_limit_headers_observed", "headers": {}}
    return {"state": "observed", "headers": dict(sorted(kept.items()))}


# -- configuration ---------------------------------------------------------------------------------


@dataclass
class Config:
    base_url: str = DEFAULT_BASE_URL
    api_key: str = ""
    enterprise_api_key: str = ""

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Config":
        names = ("GRANOLA_API_KEY", "GRANOLA_ENTERPRISE_API_KEY", "GRANOLA_BASE_URL")
        if env is None:
            env = {name: os.environ.get(name, "") for name in names}
        base = (env.get("GRANOLA_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")
        validate_base_url(base)
        key = (env.get("GRANOLA_API_KEY") or "").strip()
        enterprise = (env.get("GRANOLA_ENTERPRISE_API_KEY") or "").strip()
        for value in (key, enterprise):
            if value and not _KEY_CHARS.match(value):
                raise GranolaApiError("invalid-api-key", "the key contains characters that a key never has")
        return cls(base_url=base, api_key=key, enterprise_api_key=enterprise)

    @property
    def has_api_key(self) -> bool:
        return bool(self.api_key)

    @property
    def has_enterprise_key(self) -> bool:
        return bool(self.enterprise_api_key)

    def key_for(self, path: str) -> str:
        """The key a request to ``path`` carries: the Enterprise key on Enterprise paths when set."""
        if self.enterprise_api_key and is_enterprise_path(path):
            return self.enterprise_api_key
        return self.api_key

    def secrets(self) -> tuple[str, ...]:
        return tuple(value for value in (self.api_key, self.enterprise_api_key) if value)

    def __repr__(self) -> str:  # never show a key value
        return (
            f"Config(base_url={self.base_url!r}, api_key={'set' if self.api_key else 'absent'}, "
            f"enterprise_api_key={'set' if self.enterprise_api_key else 'absent'})"
        )


ENTERPRISE_PATH_PREFIXES = ("/audit", "/analytics", "/legal-holds")


def is_enterprise_path(path: str) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in ENTERPRISE_PATH_PREFIXES)


def validate_base_url(base: str) -> None:
    """Accept only https://public-api.granola.ai/v1. Every failure is ``invalid-base-url``."""
    hint = f"use {DEFAULT_BASE_URL}"
    try:
        parsed = urllib.parse.urlsplit(base)
        port = parsed.port
    except ValueError:
        raise GranolaApiError("invalid-base-url", hint) from None
    if parsed.scheme != "https":
        raise GranolaApiError("invalid-base-url", "only https is used; " + hint)
    # Credentials in a URL always sit before an "@" in the netloc; checking that never reads them.
    if "@" in parsed.netloc or parsed.query or parsed.fragment:
        raise GranolaApiError("invalid-base-url", "no credentials, query or fragment in the base URL; " + hint)
    if parsed.hostname not in ALLOWED_HOSTS or port not in (None, 443):
        raise GranolaApiError("invalid-base-url", "allowed host: " + ", ".join(ALLOWED_HOSTS))
    if parsed.path.rstrip("/") != BASE_PATH:
        raise GranolaApiError("invalid-base-url", hint)


# -- request rules ---------------------------------------------------------------------------------


def _verb(method: Any) -> str:
    verb = method.upper() if isinstance(method, str) else ""
    if verb not in ("GET", "POST"):
        raise GranolaApiError("method-not-allowed", "this client sends GET, and POST to the two search endpoints only")
    return verb


def check_request(method: str, path: str) -> str:
    """Refuse anything that is not an allowlisted GET path or a search POST. Returns the verb."""
    verb = _verb(method)
    if (
        not isinstance(path, str)
        or not path.startswith("/")
        or len(path) > MAX_PATH_CHARS
        or any(ch in path for ch in "?#%\\")
        or "//" in path
        or any(segment in (".", "..") for segment in path.split("/")[1:])
    ):
        raise GranolaApiError("path-not-allowed", "only allowlisted paths, relative to the base URL, are requested")
    if verb == "GET":
        if path in POST_SEARCH_PATHS:
            raise GranolaApiError("method-not-allowed", "that endpoint is POST-only")
        if any(pattern.match(path) for pattern in GET_PATHS):
            return verb
        raise GranolaApiError("path-not-allowed", "only allowlisted read paths are requested")
    if path in POST_SEARCH_PATHS:
        return verb
    raise GranolaApiError("path-not-allowed", "POST is allowed only for notes search and transcript search")


def path_segment(value: str) -> str:
    """Percent-encode one path segment (an ID taken from a capture)."""
    return urllib.parse.quote(str(value), safe="")


def _relative_path(url_path: str) -> str:
    return url_path[len(BASE_PATH) :] if url_path.startswith(BASE_PATH + "/") else url_path


def _is_transcript_request(path: str, params: dict[str, Any] | None) -> bool:
    include = (params or {}).get("include")
    return path.endswith("/transcript") or path in TRANSCRIPT_PATHS or str(include) == "transcript"


def _admin_switch_hint(path: str, params: dict[str, Any] | None) -> str:
    if _is_transcript_request(path, params):
        return "a workspace admin can switch off transcript reading for API keys: ask them to enable it"
    if path in ("/audit", "/analytics") or path.startswith("/legal-holds"):
        return (
            "Audit, Analytics and Legal Holds need an Enterprise plan and their own key type "
            "(it cannot read notes); an Enterprise admin creates it"
        )
    if path.startswith("/notes"):
        return "a workspace admin may have disabled API access or personal-note access, or the key lacks this scope"
    return ERROR_HINTS["forbidden"]


def classify_error(status: int, path: str, params: dict[str, Any] | None, message: str | None) -> tuple[str, str]:
    """Map an HTTP status to (named error, hint). Never raises. Status mapping beyond 401/404/413/429 is unconfirmed."""
    if status == 401:
        return "unauthorized", ERROR_HINTS["unauthorized"]
    if status == 402 or (status == 403 and message and PLAN_WORDS.search(message)):
        return (
            "plan-required",
            "the REST API needs Business or Enterprise; Audit, Analytics and Legal Holds need Enterprise; "
            "on Basic use the hosted MCP path (30 days, no transcripts)",
        )
    if status == 403:
        return "forbidden", _admin_switch_hint(path, params)
    if status == 404:
        return "not-found", ERROR_HINTS["not-found"]
    if status == 413 and _is_transcript_request(path, params):
        return "transcript-too-large", ERROR_HINTS["transcript-too-large"]
    if status == 429:
        return "rate-limited", ERROR_HINTS["rate-limited"]
    return "http-error", ERROR_HINTS["http-error"]


# -- fixture names ---------------------------------------------------------------------------------


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def fixture_name(
    path: str, params: dict[str, Any] | None = None, method: str = "GET", body: dict[str, Any] | None = None
) -> str:
    """File name an offline capture must have.

    ``GET /notes`` with ``{"cursor": "c2"}`` -> ``notes@cursor=c2.json``; without params ``notes.json``.
    ``GET /notes/not_1/transcript`` -> ``notes__not_1__transcript.json``.
    ``POST /notes/search`` with ``{"query": "Pilot plan"}`` -> ``post__notes__search@query=pilot-plan.json``.
    """
    stem = path.strip("/").replace("/", "__")
    if method.upper() == "POST":
        query = body.get("query") if isinstance(body, dict) else None
        suffix = f"@query={_slug(query)}" if isinstance(query, str) and _slug(query) else ""
        return f"post__{stem}{suffix}.json"
    query_string = _encode_query(params)
    return f"{stem}@{query_string}.json" if query_string else f"{stem}.json"


def fixture_candidates(
    path: str, params: dict[str, Any] | None = None, method: str = "GET", body: dict[str, Any] | None = None
) -> list[str]:
    """Capture names to try, most specific first: full params, cursor only, bare."""
    names = [fixture_name(path, params, method, body)]
    if method.upper() == "POST":
        names.append(fixture_name(path, None, method, None))
    else:
        if params and "cursor" in params:
            names.append(fixture_name(path, {"cursor": params["cursor"]}))
        if params:
            names.append(fixture_name(path))
    return list(dict.fromkeys(names))


# -- transports ------------------------------------------------------------------------------------

Transport = Callable[[urllib.request.Request, float], tuple[int, dict[str, str], bytes]]


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: urllib would resend the Authorization header to the new URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        return None


_OPENER = urllib.request.build_opener(_RefuseRedirects)


def _refuse_unless_allowed(request: urllib.request.Request) -> None:
    method = request.get_method()
    if method == "GET":
        return
    if method == "POST" and _relative_path(urllib.parse.urlsplit(request.full_url).path) in POST_SEARCH_PATHS:
        return
    raise GranolaApiError("method-not-allowed", "this client sends GET, and POST to the two search endpoints only")


def urllib_transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, str], bytes]:
    _refuse_unless_allowed(request)
    try:
        with _OPENER.open(request, timeout=timeout) as response:  # noqa: S310 (https, allowlisted host)
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return response.status, {k.lower(): v for k, v in response.headers.items()}, body
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise GranolaApiError(
                "redirect-refused", "the API answered with a redirect; keys are never sent to another URL", exc.code
            ) from None
        body = exc.read(MAX_ERROR_BODY_BYTES) if exc.fp else b""
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, body
    except TimeoutError:
        raise GranolaApiError("timeout", "no response within the timeout") from None
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, TimeoutError):
            raise GranolaApiError("timeout", "no response within the timeout") from None
        raise GranolaApiError("network-unreachable", type(exc).__name__) from None


def fixture_transport(directory: str | os.PathLike[str]) -> Transport:
    """A transport that answers from JSON captures in ``directory``; never touches the network.

    A capture file holds either the bare response body (served as HTTP 200 with no headers) or an
    envelope ``{"__capture__": {"status": 429, "headers": {...}, "body": {...}}}``.
    """
    root = Path(directory)

    def transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, str], bytes]:
        _refuse_unless_allowed(request)
        parts = urllib.parse.urlsplit(request.full_url)
        path = _relative_path(parts.path)
        params = dict(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
        body: dict[str, Any] | None = None
        if request.data:
            try:
                decoded = json.loads(bytes(request.data).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                decoded = None
            body = decoded if isinstance(decoded, dict) else None
        candidates = fixture_candidates(path, params, request.get_method(), body)
        for name in candidates:
            file = root / name
            if file.is_file():
                try:
                    data = json.loads(file.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise GranolaApiError("fixture-invalid-json", name) from None
                if isinstance(data, dict) and isinstance(data.get("__capture__"), dict):
                    capture = data["__capture__"]
                    headers = {str(k).lower(): str(v) for k, v in (capture.get("headers") or {}).items()}
                    payload = capture.get("body")
                    raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
                    return int(capture.get("status", 200)), headers, raw
                return 200, {}, json.dumps(data).encode("utf-8")
        raise GranolaApiError("fixture-missing", candidates[0])

    return transport


# -- throttle --------------------------------------------------------------------------------------


@dataclass
class Throttle:
    """Token bucket: ``rate`` requests per second with a burst of ``burst``. Records every wait."""

    rate: float = RATE_LIMIT_PER_SECOND
    burst: int = RATE_LIMIT_BURST
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    enabled: bool = True
    waits: int = 0
    waited_seconds: float = 0.0
    _tokens: float = field(default=-1.0, init=False)
    _last: float = field(default=0.0, init=False)

    def acquire(self) -> float:
        """Take one token, sleeping first if the bucket is empty. Returns the seconds waited."""
        if not self.enabled:
            return 0.0
        now = self.clock()
        if self._tokens < 0:
            self._tokens = float(self.burst)
            self._last = now
        elapsed = max(0.0, now - self._last)
        self._tokens = min(float(self.burst), self._tokens + elapsed * self.rate)
        self._last = max(self._last, now)
        if self._tokens >= 1.0:
            self._tokens -= 1.0
            return 0.0
        wait = (1.0 - self._tokens) / self.rate
        self.sleep(wait)
        self._tokens = 0.0
        self._last += wait
        self.waits += 1
        self.waited_seconds += wait
        return wait


# -- client ----------------------------------------------------------------------------------------


@dataclass
class ApiResponse:
    status: int
    data: Any
    rate_limit: dict[str, Any]
    path: str
    params: dict[str, Any]


@dataclass
class Client:
    config: Config = field(default_factory=Config)
    transport: Transport = urllib_transport
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    timeout: float = DEFAULT_TIMEOUT_SECONDS
    offline: bool = False
    throttle: Throttle | None = None
    request_count: int = 0
    rate_limited_responses: int = 0
    attachment_urls_seen: int = 0
    retry_waits: list[float] = field(default_factory=list)
    request_log: list[dict[str, Any]] = field(default_factory=list)
    log_dropped: int = 0
    last_rate_limit: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        validate_base_url(self.config.base_url)
        if self.throttle is None:
            self.throttle = Throttle(clock=self.clock, sleep=self.sleep, enabled=not self.offline)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, **kwargs: Any) -> "Client":
        return cls(Config.from_env(env), **kwargs)

    @classmethod
    def from_fixtures(cls, directory: str | os.PathLike[str], config: Config | None = None) -> "Client":
        """Offline client: reads captures from ``directory``; no key is needed or sent."""
        root = Path(directory)
        if not root.is_dir():
            raise GranolaApiError("fixture-dir-missing", str(root))
        return cls(config or Config(), transport=fixture_transport(root), sleep=lambda _s: None, offline=True)

    # -- requests ----------------------------------------------------------------------------------

    def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
    ) -> ApiResponse:
        """The only entry point that accepts a method name, so that it can refuse all but GET and search POST."""
        verb = check_request(method, path)
        data: bytes | None = None
        if verb == "GET":
            if body is not None:
                raise GranolaApiError("invalid-request-body", "GET takes no body")
        else:
            data = _encode_body(body)
        return self._fetch(verb, path, params or {}, self._headers(verb, path), data, body)

    def get_response(self, path: str, params: dict[str, Any] | None = None) -> ApiResponse:
        """GET an allowlisted path; return status, decoded JSON and the rate-limit observation."""
        return self.request("GET", path, params)

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET an allowlisted path and return decoded JSON."""
        return self.request("GET", path, params).data

    def search_notes(self, body: dict[str, Any]) -> Any:
        """POST /notes/search (documented search endpoint; request body shape unconfirmed)."""
        return self.request("POST", "/notes/search", body=body).data

    def search_transcripts(self, body: dict[str, Any]) -> Any:
        """POST /notes/transcripts/search (documented search endpoint; request body shape unconfirmed)."""
        return self.request("POST", "/notes/transcripts/search", body=body).data

    def _headers(self, verb: str, path: str) -> dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if verb == "POST":
            headers["Content-Type"] = "application/json"
        key = self.config.key_for(path)
        if key:
            headers["Authorization"] = "Bearer " + key
        elif not self.offline:
            raise GranolaApiError("missing-api-key", "set GRANOLA_API_KEY")
        return headers

    def _fetch(
        self,
        verb: str,
        path: str,
        params: dict[str, Any],
        headers: dict[str, str],
        data: bytes | None,
        body: dict[str, Any] | None,
    ) -> ApiResponse:
        query = _encode_query(params)
        url = self.config.base_url + path + ("?" + query if query else "")
        if not self.offline and not url.startswith("https://"):
            raise GranolaApiError("invalid-base-url", "only https is used")
        status, resp_headers, raw, note = self._send(verb, url, headers, data, path, params, body)
        observed = rate_limit_observation(resp_headers, self.config.secrets())
        self.last_rate_limit = observed
        if 300 <= status < 400:
            raise GranolaApiError(
                "redirect-refused", "the API answered with a redirect; keys are never sent to another URL", status
            )
        if status >= 400:
            raise self._error(status, path, params, raw, observed, note)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise GranolaApiError("response-too-large", "narrow the request (window, filters, page size)", status)
        try:
            decoded = json.loads(raw.decode("utf-8")) if raw else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GranolaApiError("invalid-json-response", "", status) from None
        clean, seen = scrub_attachment_urls(decoded)
        self.attachment_urls_seen += seen
        return ApiResponse(status, clean, observed, path, dict(params))

    def _send(
        self,
        verb: str,
        url: str,
        headers: dict[str, str],
        data: bytes | None,
        path: str,
        params: dict[str, Any],
        body: dict[str, Any] | None,
    ) -> tuple[int, dict[str, str], bytes, str]:
        """Throttled request with bounded 429 retries. Returns (status, headers, body, why a 429 stopped)."""
        assert self.throttle is not None
        attempt = 0
        while True:
            waited = self.throttle.acquire()
            request = urllib.request.Request(url, data=data, headers=headers, method=verb)
            if request.get_method() not in ("GET", "POST"):  # defence in depth
                raise GranolaApiError("method-not-allowed", "this client sends GET and search POST only")
            self.request_count += 1
            status, resp_headers, raw = self.transport(request, self.timeout)
            resp_headers = {k.lower(): v for k, v in (resp_headers or {}).items()}
            self._log(verb, path, params, body, status, attempt, waited)
            if status != 429:
                return status, resp_headers, raw, ""
            self.rate_limited_responses += 1
            if attempt >= MAX_RETRIES:
                return status, resp_headers, raw, f"gave up after {MAX_RETRIES} retries"
            wait, reason = _retry_after(resp_headers.get("retry-after"), attempt)
            if wait is None:
                return status, resp_headers, raw, reason
            self.sleep(wait)
            self.retry_waits.append(wait)
            attempt += 1

    def _log(
        self,
        verb: str,
        path: str,
        params: dict[str, Any],
        body: dict[str, Any] | None,
        status: int,
        attempt: int,
        waited: float,
    ) -> None:
        if len(self.request_log) >= MAX_LOG_ENTRIES:
            self.log_dropped += 1
            return
        secrets = self.config.secrets()
        entry: dict[str, Any] = {
            "seq": self.request_count,
            "method": verb,
            "path": path,
            "params": redact_obj(params, secrets),
            "status": status,
            "attempt": attempt,
            "throttle_wait_s": round(waited, 3),
        }
        if body is not None:
            entry["body"] = redact_obj(body, secrets)
        self.request_log.append(entry)

    def _error(
        self,
        status: int,
        path: str,
        params: dict[str, Any],
        raw: bytes,
        observed: dict[str, Any],
        note: str,
    ) -> GranolaApiError:
        parsed = parse_error(status, raw, self.config.secrets())
        name, hint = classify_error(status, path, params, parsed["message"])
        if note:
            hint = f"{hint} ({note})"
        return GranolaApiError(name, hint, status, parsed, observed)

    def stats(self) -> dict[str, Any]:
        """Counters for receipts: requests, waits, 429s, attachment URLs seen (never stored)."""
        assert self.throttle is not None
        return {
            "offline": self.offline,
            "requests": self.request_count,
            "throttle_waits": self.throttle.waits,
            "throttle_wait_seconds": round(self.throttle.waited_seconds, 3),
            "rate_limited_responses": self.rate_limited_responses,
            "retry_wait_seconds": round(sum(self.retry_waits), 3),
            "attachment_urls_seen": self.attachment_urls_seen,
            "log_entries_dropped": self.log_dropped,
        }

    # -- probe -------------------------------------------------------------------------------------

    def probe(self, scopes: tuple[str, ...] | None = None) -> dict[str, Any]:
        """Step 1 of every operator. Never raises for API failures: names what is missing.

        Reads one small page from each scope's list endpoint. Returns key presence, a key-type guess
        from which scopes answered, and a named missing piece for each scope that did not.
        """
        chosen = scopes or tuple(PROBE_SCOPES)
        unknown = [name for name in chosen if name not in PROBE_SCOPES]
        if unknown:
            raise GranolaApiError("path-not-allowed", "unknown probe scope: " + ", ".join(unknown))
        result: dict[str, Any] = {
            "ok": False,
            "offline": self.offline,
            "key_present": self.config.has_api_key,
            "enterprise_key_present": self.config.has_enterprise_key,
            "scopes": {},
            "answered": [],
            "missing": [],
        }
        for name in chosen:
            path, params = PROBE_SCOPES[name]
            try:
                response = self.get_response(path, params)
                result["scopes"][name] = {"state": "ok", "path": path, "rate_limit": response.rate_limit}
                result["answered"].append(name)
            except GranolaApiError as exc:
                entry = {"state": exc.code, "path": path, **exc.as_dict()}
                entry["missing"] = missing_piece(name, exc)
                result["scopes"][name] = entry
                result["missing"].append({"scope": name, "state": exc.code, "missing": entry["missing"]})
        result["key_type"] = key_type(result["answered"])
        result["ok"] = bool(result["answered"])
        result["stats"] = self.stats()
        return result

    # -- pagination --------------------------------------------------------------------------------

    def pages(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = 50,
        page_size: int | None = None,
    ) -> tuple[list[dict[str, Any]], bool]:
        """Walk a cursor-paged list endpoint and keep each page's request and response.

        The cursor convention (``cursor`` or ``next_cursor`` in the response, ``hasMore`` or ``has_more``)
        is unconfirmed. Returns (pages, complete); ``complete`` is False when ``max_pages`` stopped the walk,
        or when the service said there was more but gave no usable cursor.
        """
        base = dict(params or {})
        if page_size is not None:
            base["page_size"] = page_size
        pages: list[dict[str, Any]] = []
        request = dict(base)
        seen_cursors: set[str] = set()
        for _ in range(max_pages):
            response = self.get(path, request)
            pages.append({"request": dict(request), "response": response})
            more, cursor = next_cursor(response)
            if not more:
                return pages, True
            if not cursor or cursor in seen_cursors:
                return pages, False
            seen_cursors.add(cursor)
            request = dict(base, cursor=cursor)
        return pages, False

    def list_all(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = 50,
        page_size: int | None = None,
    ) -> tuple[list[Any], bool]:
        """All items from a cursor-paged list endpoint, plus whether the walk was complete."""
        pages, complete = self.pages(path, params, max_pages=max_pages, page_size=page_size)
        items: list[Any] = []
        for page in pages:
            items.extend(list_items(page["response"]))
        return items, complete


PROBE_SCOPES: dict[str, tuple[str, dict[str, Any]]] = {
    "notes": ("/notes", {"page_size": 1}),
    "folders": ("/folders", {}),
    "spaces": ("/spaces", {}),
    "audit": ("/audit", {"page_size": 1}),
    "analytics": ("/analytics", {}),
    "legal-holds": ("/legal-holds", {"page_size": 1}),
}
ENTERPRISE_SCOPES = ("audit", "analytics", "legal-holds")
NOTES_SCOPES = ("notes", "folders", "spaces")


def key_type(answered: list[str]) -> str:
    """Guess the key type from the scopes that answered (personal vs workspace is not visible to the API)."""
    notes = any(name in answered for name in NOTES_SCOPES)
    enterprise = any(name in answered for name in ENTERPRISE_SCOPES)
    if notes and enterprise:
        return "notes+enterprise-admin"
    if notes:
        return "notes (personal or workspace; the API does not say which)"
    if enterprise:
        return "enterprise-admin (cannot read notes)"
    return "none-answered"


def missing_piece(scope: str, exc: GranolaApiError) -> str:
    """Name the missing plan, key type, scope or admin switch for a failed probe scope."""
    enterprise = scope in ENTERPRISE_SCOPES
    if exc.code == "missing-api-key":
        return "no key: set GRANOLA_API_KEY"
    if exc.code == "unauthorized":
        return "key missing, wrong or revoked: create a key (Business or Enterprise plan) and set GRANOLA_API_KEY"
    if exc.code == "plan-required":
        if enterprise:
            return "needs an Enterprise plan and an Audit, Analytics or Legal Holds key in GRANOLA_ENTERPRISE_API_KEY"
        return "the REST API needs a Business or Enterprise plan; on Basic use the hosted MCP path (30 days, no transcripts)"
    if exc.code == "forbidden":
        if enterprise:
            return (
                "needs an Enterprise plan and its own key type (Audit, Analytics or Legal Holds) in "
                "GRANOLA_ENTERPRISE_API_KEY; notes keys cannot read it"
            )
        return "a workspace admin may have disabled API access, or this key type lacks the scope"
    if exc.code == "not-found":
        return "endpoint absent for this plan or workspace" + (" (Enterprise only)" if enterprise else "")
    if exc.code in ("rate-limited", "network-unreachable", "timeout"):
        return "could not be checked: " + exc.code
    return exc.hint or exc.code


def next_cursor(response: Any) -> tuple[bool, str]:
    """(more pages?, cursor) from a list response. Field names unconfirmed; both spellings are read."""
    if not isinstance(response, dict):
        return False, ""
    more = response.get("hasMore", response.get("has_more"))
    cursor = response.get("cursor") or response.get("next_cursor") or ""
    if more is False or (more is None and not cursor):
        return False, ""
    return True, str(cursor)


def list_items(response: Any) -> list[Any]:
    """The item list of a list response (first list under a known key, or a bare list)."""
    if isinstance(response, list):
        return response
    if isinstance(response, dict):
        for key in LIST_KEYS:
            if isinstance(response.get(key), list):
                return response[key]
    return []


def base_host(config: Config) -> str:
    """Host name of the configured base URL, for receipts that must not echo credentials."""
    return urllib.parse.urlsplit(config.base_url).hostname or ""


def _encode_body(body: Any) -> bytes:
    if not isinstance(body, dict):
        raise GranolaApiError("invalid-request-body", "a search body is a JSON object")
    try:
        data = json.dumps(body, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError):
        raise GranolaApiError("invalid-request-body", "the body must be plain JSON") from None
    if len(data) > MAX_REQUEST_BODY_BYTES:
        raise GranolaApiError("invalid-request-body", "search body too large")
    return data


def _encode_query(params: dict[str, Any] | None) -> str:
    if not params:
        return ""
    pairs = sorted((str(k), _query_value(v)) for k, v in params.items() if v is not None)
    return urllib.parse.urlencode(pairs)


def _query_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"), sort_keys=True)
    return str(value)


def _retry_after(value: str | None, attempt: int) -> tuple[float | None, str]:
    """(seconds to wait before retry ``attempt``, reason). None means give up (bad or over-long value)."""
    if value is None:
        return float(min(2**attempt, MAX_RETRY_AFTER_SECONDS)), ""
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None, "Retry-After is not a number of seconds"
    if not math.isfinite(seconds) or seconds < 0:
        return None, "Retry-After is not a finite, non-negative number"
    if seconds > MAX_RETRY_AFTER_SECONDS:
        return None, f"Retry-After is over the {MAX_RETRY_AFTER_SECONDS} s cap"
    return seconds, ""


def emit_error(exc: GranolaApiError) -> int:
    """Print a secret-free error object to stdout and return exit code 2."""
    print(json.dumps(exc.as_dict(), sort_keys=True))
    return 2
