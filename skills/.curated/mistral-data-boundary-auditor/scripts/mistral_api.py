#!/usr/bin/env python3
"""Read-only Mistral API client shared by the Mistral pack's operator scripts.

Canonical copy: ``shared/mistral_api.py``. Each operator skill bundles a byte-identical copy at
``scripts/mistral_api.py`` so it works without the rest of the pack; regenerate the copies with
``python3 shared/sync_bundled.py --write`` and check them with ``--check`` (the default).

Scope and guarantees:
- GET requests only. Any other method is refused in code before a request is built, and the
  transport refuses it again.
- HTTPS only, to an allowlisted host (``api.mistral.ai``, ``api.eu.mistral.ai``,
  ``api.us.mistral.ai``; the public status JSON on ``status.mistral.ai``), and only to allowlisted
  read paths. Nothing here can create, cancel, upload, delete, revoke or run inference.
- Keys come from the environment and are never printed, logged or written to output. Error text
  returned by the service is redacted before it leaves this module.
- HTTP 429 and transient 5xx honour ``Retry-After`` within a bound; a Free-mode 429 (limit 0) is
  not retried. Errors become fixed, secret-free codes that name the missing piece.
- Offline mode reads JSON captures from a directory instead of the network, through the same
  status, error and pagination handling.
- Python 3.10+ standard library only.

Environment:
  MISTRAL_API_KEY        standard (Studio) key, sent as ``Authorization: Bearer``.
  MISTRAL_ADMIN_API_KEY  optional Enterprise admin key, sent as ``x-api-key`` to /v1/admin/* only.
  MISTRAL_BASE_URL       optional; one of https://api.mistral.ai (default), https://api.eu.mistral.ai,
                         https://api.us.mistral.ai.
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

DEFAULT_BASE_URL = "https://api.mistral.ai"
ALLOWED_API_HOSTS = ("api.mistral.ai", "api.eu.mistral.ai", "api.us.mistral.ai")
STATUS_BASE_URL = "https://status.mistral.ai"
STATUS_PATHS = {"summary": "/api/v2/summary.json", "incidents": "/api/v2/incidents.json"}
USER_AGENT = "tons-of-skills-mistral-pack/2.0"

MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_ERROR_BODY_BYTES = 64 * 1024
MAX_MESSAGE_CHARS = 240
MAX_RETRY_AFTER_SECONDS = 60
MAX_RETRIES = 3
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_PAGE_SIZE = 100
RETRYABLE_STATUSES = (429, 500, 502, 503, 504)

_SEG = r"[A-Za-z0-9._:\-]+"
STANDARD_PATHS = tuple(
    re.compile(pattern)
    for pattern in (
        r"^/v1/models$",
        rf"^/v1/models/{_SEG}$",
        r"^/v1/batch/jobs$",
        rf"^/v1/batch/jobs/{_SEG}$",
        r"^/v1/files$",
        rf"^/v1/files/{_SEG}$",
        r"^/v1/billing/subscription$",
        r"^/v1/billing/budget$",
        r"^/v1/billing/spending-limits/me$",
        # Beta read paths (research section 2): agents, conversations, libraries.
        r"^/v1/agents$",
        rf"^/v1/agents/{_SEG}$",
        rf"^/v1/agents/{_SEG}/versions$",
        rf"^/v1/agents/{_SEG}/versions/{_SEG}$",
        rf"^/v1/agents/{_SEG}/aliases$",
        r"^/v1/conversations$",
        rf"^/v1/conversations/{_SEG}$",
        rf"^/v1/conversations/{_SEG}/history$",
        rf"^/v1/conversations/{_SEG}/messages$",
        r"^/v1/libraries$",
        rf"^/v1/libraries/{_SEG}$",
        rf"^/v1/libraries/{_SEG}/share$",
        rf"^/v1/libraries/{_SEG}/documents$",
        rf"^/v1/libraries/{_SEG}/documents/{_SEG}$",
        rf"^/v1/libraries/{_SEG}/documents/{_SEG}/status$",
    )
)
ADMIN_PATHS = (
    "/v1/admin/usage",
    "/v1/admin/spend-limit",
    "/v1/admin/rate-limit",
    "/v1/admin/users",
    "/v1/admin/roles",
)

# (HTTP status, Mistral code) -> (named missing piece, plain meaning). Source: Mistral error
# glossary, retrieved 2026-12-16 (pack research 002, section 3). Codes are four-digit strings.
ERROR_TABLE: dict[tuple[int, str], tuple[str, str]] = {
    (400, "1500"): ("invalid_model", "unknown, misspelled or retired model ID, or missing model"),
    (400, "3730"): ("ocr_too_many_pages", "OCR document has too many pages (over 1,000 for a PDF)"),
    (402, "2300"): ("monthly_spending_limit_reached", "monthly overage spending cap reached"),
    (402, "2302"): ("payment_failure", "a recent invoice payment failed"),
    (402, "2303"): ("api_budget_exhausted", "included API budget exhausted; pay-as-you-go not enabled"),
    (402, "2304"): ("vibe_budget_exhausted", "Vibe Code budget included in the plan exhausted"),
    (402, "2306"): ("organization_has_no_plan", "non-personal Organization has no plan"),
    (402, "2308"): ("wallet_depleted", "prepaid credits depleted"),
    (402, "2309"): ("spend_limit_organization", "Organization spending limit reached"),
    (402, "2310"): ("spend_limit_workspace", "Workspace spending limit reached"),
    (402, "2311"): ("spend_limit_user_group", "user group spending limit reached"),
    (402, "2312"): ("spend_limit_user", "user spending limit reached"),
    (402, "2313"): ("spend_limit_api_key", "API-key spending limit reached"),
    (402, "2314"): ("no_api_budget", "no API budget: enable pay-as-you-go or Pro"),
    (403, "2305"): ("organization_inactive", "Organization inactive"),
    (403, "2306"): ("api_tier_pending", "API tier activation pending"),
    (403, "2307"): ("spend_check_denied", "billing spend check denied"),
    (429, "1300"): ("rate_limited_own_limit", "the Organization's own rate limit"),
    (429, "3505"): ("backend_out_of_capacity", "model out of capacity, not the caller's limit"),
    (429, "3801"): ("backend_out_of_capacity", "model out of capacity, not the caller's limit"),
    (503, "3505"): ("backend_out_of_capacity", "model out of capacity, returned as 503"),
    (503, "3801"): ("backend_out_of_capacity", "model out of capacity, returned as 503"),
    (500, "1000"): ("service_unavailable", "service unavailable"),
    (503, "1000"): ("service_unavailable", "service unavailable"),
    (503, "3800"): ("service_unavailable", "service unavailable"),
}
SPEND_LIMIT_SCOPE = {
    "2309": "organization",
    "2310": "workspace",
    "2311": "user_group",
    "2312": "user",
    "2313": "api_key",
}
STATUS_FALLBACK = {
    400: ("bad_request", "request rejected"),
    401: ("invalid_api_key", "key missing, wrong or revoked"),
    402: ("payment_required", "billing blocks this call; code not in the documented table"),
    403: ("forbidden", "this key cannot read that resource"),
    404: ("not_found", "endpoint or resource absent"),
    422: ("validation_error", "request parameters rejected"),
    429: ("rate_limited_unclassified", "rate limited; code not in the documented table"),
}

_REDACTIONS = (
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-~+/=]+"), "Bearer [REDACTED]"),
    (
        re.compile(r"(?i)(x-api-key|api[_-]?key|authorization|token|secret)(\"?\s*[:=]\s*\"?)[^\s\"',;}]+"),
        r"\1\2[REDACTED]",
    ),
    (re.compile(r"SYNTHETIC-KEY-[A-Za-z0-9._\-]*"), "[REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9]{32,}\b"), "[REDACTED]"),
)


class MistralApiError(Exception):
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


def parse_error(status: int, body: Any, secrets: tuple[str, ...] = ()) -> dict[str, Any]:
    """Parse a Mistral error body into {status, code, type, message}.

    ``code`` is always a string or None (Agents and Conversations send it as a number). Handles
    the plain body, the OpenAI-compatible ``{"error": {...}}`` wrapper, and the 401
    ``{"detail": "Invalid API Key"}`` body that carries no code. ``message`` is redacted.
    """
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
            detail = body["detail"]
            if isinstance(detail, list):
                message = "; ".join(
                    str(item.get("msg", item)) if isinstance(item, dict) else str(item) for item in detail
                )
            else:
                message = detail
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
        "code": code,
        "type": str(etype) if etype is not None else None,
        "message": redact(message, secrets) if message is not None else None,
    }


def classify_error(status: int, code: str | None, headers: dict[str, str] | None = None) -> dict[str, Any]:
    """Map (HTTP status, Mistral code) to a named missing piece. Never raises."""
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    if status == 429 and code == "1300" and str(headers.get("x-ratelimit-limit-req-minute", "")).strip() == "0":
        return {
            "name": "free_mode_no_api_budget",
            "meaning": "rate limit of 0 requests per minute: Free mode, no API budget (do not raise the limit)",
            "documented": True,
        }
    if code is not None and (status, code) in ERROR_TABLE:
        name, meaning = ERROR_TABLE[(status, code)]
        out: dict[str, Any] = {"name": name, "meaning": meaning, "documented": True}
        if code in SPEND_LIMIT_SCOPE:
            out["spend_limit_scope"] = SPEND_LIMIT_SCOPE[code]
        return out
    if status in STATUS_FALLBACK:
        name, meaning = STATUS_FALLBACK[status]
    elif status >= 500:
        name, meaning = "server_error", "service-side failure; code not in the documented table"
    else:
        name, meaning = "http_error", "unexpected HTTP status"
    return {"name": name, "meaning": meaning, "documented": False}


def rate_limit_observation(headers: dict[str, str] | None) -> dict[str, Any]:
    """Keep Retry-After and x-ratelimit-* headers; name the state when none came back."""
    kept = {
        k.lower(): v
        for k, v in (headers or {}).items()
        if k.lower().startswith("x-ratelimit-") or k.lower() == "retry-after"
    }
    if not kept:
        return {"state": "no_rate_limit_headers_observed", "headers": {}}
    return {"state": "observed", "headers": dict(sorted(kept.items()))}


@dataclass
class Config:
    base_url: str = DEFAULT_BASE_URL
    api_key: str = ""
    admin_api_key: str = ""

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Config":
        names = ("MISTRAL_API_KEY", "MISTRAL_ADMIN_API_KEY", "MISTRAL_BASE_URL")
        if env is None:
            env = {name: os.environ.get(name, "") for name in names}
        base = (env.get("MISTRAL_BASE_URL") or DEFAULT_BASE_URL).strip().rstrip("/")
        validate_base_url(base)
        return cls(
            base_url=base,
            api_key=(env.get("MISTRAL_API_KEY") or "").strip(),
            admin_api_key=(env.get("MISTRAL_ADMIN_API_KEY") or "").strip(),
        )

    @property
    def has_api_key(self) -> bool:
        return bool(self.api_key)

    @property
    def has_admin_key(self) -> bool:
        return bool(self.admin_api_key)

    def secrets(self) -> tuple[str, ...]:
        return tuple(s for s in (self.api_key, self.admin_api_key) if s)

    def __repr__(self) -> str:  # never show key values
        return (
            f"Config(base_url={self.base_url!r}, api_key={'set' if self.api_key else 'absent'}, "
            f"admin_api_key={'set' if self.admin_api_key else 'absent'})"
        )


def validate_base_url(base: str) -> None:
    parsed = urllib.parse.urlsplit(base)
    if parsed.scheme != "https":
        raise MistralApiError("insecure_base_url", "only https is used")
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise MistralApiError("invalid_base_url", "give the origin only, for example https://api.mistral.ai")
    if parsed.hostname not in ALLOWED_API_HOSTS or parsed.port not in (None, 443):
        raise MistralApiError("host_not_allowed", "allowed hosts: " + ", ".join(ALLOWED_API_HOSTS))


def path_kind(path: str) -> str:
    """Return 'standard' or 'admin' for an allowlisted read path, else raise path_not_allowed."""
    if not isinstance(path, str) or ".." in path or "//" in path or "?" in path or "#" in path:
        raise MistralApiError("path_not_allowed", "only allowlisted read paths are requested")
    if path in ADMIN_PATHS:
        return "admin"
    if any(pattern.match(path) for pattern in STANDARD_PATHS):
        return "standard"
    raise MistralApiError("path_not_allowed", "only allowlisted read paths are requested")


def path_segment(value: str) -> str:
    """Percent-encode one path segment (an ID taken from a capture)."""
    return urllib.parse.quote(str(value), safe="")


def fixture_name(path: str, params: dict[str, Any] | None = None) -> str:
    """File name an offline capture must have for a GET of ``path`` with ``params``.

    ``/v1/batch/jobs`` + ``{"page": 0}`` -> ``v1__batch__jobs@page=0.json``; without params
    ``v1__batch__jobs.json``. Status JSON uses ``status-summary.json`` / ``status-incidents.json``.
    """
    for key, status_path in STATUS_PATHS.items():
        if path == status_path:
            return f"status-{key}.json"
    stem = path.strip("/").replace("/", "__")
    query = _encode_query(params)
    return f"{stem}@{query}.json" if query else f"{stem}.json"


Transport = Callable[[urllib.request.Request, float], tuple[int, dict[str, str], bytes]]


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: urllib would resend the Authorization header to the new host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        return None


_OPENER = urllib.request.build_opener(_RefuseRedirects)


def urllib_transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, str], bytes]:
    if request.get_method() != "GET":
        raise MistralApiError("method_not_allowed", "this client sends GET only")
    try:
        with _OPENER.open(request, timeout=timeout) as response:  # noqa: S310 (https, allowlisted host)
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return response.status, {k.lower(): v for k, v in response.headers.items()}, body
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise MistralApiError(
                "redirect_refused", "the API answered with a redirect; keys are never sent to another URL", exc.code
            ) from None
        body = exc.read(MAX_ERROR_BODY_BYTES) if exc.fp else b""
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, body
    except TimeoutError:
        raise MistralApiError("timeout", "no response within the timeout") from None
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, TimeoutError):
            raise MistralApiError("timeout", "no response within the timeout") from None
        raise MistralApiError("network_unreachable", type(exc).__name__) from None


def fixture_transport(directory: str | os.PathLike[str]) -> Transport:
    """A transport that answers GETs from JSON captures in ``directory``; never touches the network.

    A capture file holds either the bare response body (served as HTTP 200 with no headers) or an
    envelope ``{"__capture__": {"status": 402, "headers": {...}, "body": {...}}}``.
    """
    root = Path(directory)

    def transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, str], bytes]:
        if request.get_method() != "GET":
            raise MistralApiError("method_not_allowed", "this client sends GET only")
        parts = urllib.parse.urlsplit(request.full_url)
        params = dict(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
        candidates = [fixture_name(parts.path, params)]
        if params:
            candidates.append(fixture_name(parts.path))
        for name in candidates:
            file = root / name
            if file.is_file():
                try:
                    data = json.loads(file.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    raise MistralApiError("fixture_invalid_json", name) from None
                if isinstance(data, dict) and isinstance(data.get("__capture__"), dict):
                    capture = data["__capture__"]
                    headers = {str(k).lower(): str(v) for k, v in (capture.get("headers") or {}).items()}
                    body = capture.get("body")
                    raw = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
                    return int(capture.get("status", 200)), headers, raw
                return 200, {}, json.dumps(data).encode("utf-8")
        raise MistralApiError("fixture_missing", candidates[0])

    return transport


@dataclass
class ApiResponse:
    status: int
    data: Any
    rate_limit: dict[str, Any]
    url_path: str
    params: dict[str, Any]


@dataclass
class Client:
    config: Config = field(default_factory=Config)
    transport: Transport = urllib_transport
    sleep: Callable[[float], None] = time.sleep
    timeout: float = DEFAULT_TIMEOUT_SECONDS
    offline: bool = False
    request_count: int = 0
    last_rate_limit: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, **kwargs: Any) -> "Client":
        return cls(Config.from_env(env), **kwargs)

    @classmethod
    def from_fixtures(cls, directory: str | os.PathLike[str], config: Config | None = None) -> "Client":
        """Offline client: reads captures from ``directory``; no key is needed or sent."""
        root = Path(directory)
        if not root.is_dir():
            raise MistralApiError("fixture_dir_missing", str(root))
        return cls(config or Config(), transport=fixture_transport(root), sleep=lambda _s: None, offline=True)

    # -- requests ---------------------------------------------------------------------------

    def request(self, method: str, path: str, params: dict[str, Any] | None = None) -> ApiResponse:
        """The only entry point that accepts a method name, so that it can refuse all but GET."""
        if str(method).upper() != "GET":
            raise MistralApiError("method_not_allowed", "this client sends GET only")
        kind = path_kind(path)
        headers = self._headers(kind)
        return self._fetch(self.config.base_url, path, params or {}, headers)

    def get_response(self, path: str, params: dict[str, Any] | None = None) -> ApiResponse:
        """GET an allowlisted path; return status, decoded JSON and the rate-limit observation."""
        return self.request("GET", path, params)

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET an allowlisted path and return decoded JSON."""
        return self.request("GET", path, params).data

    def get_status(self, which: str) -> Any:
        """Unauthenticated GET of the public status JSON: ``summary`` or ``incidents``."""
        if which not in STATUS_PATHS:
            raise MistralApiError("path_not_allowed", "status reads are summary or incidents")
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        return self._fetch(STATUS_BASE_URL, STATUS_PATHS[which], {}, headers).data

    def _headers(self, kind: str) -> dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if kind == "admin":
            if self.config.admin_api_key:
                headers["x-api-key"] = self.config.admin_api_key
            elif not self.offline:
                raise MistralApiError(
                    "enterprise_admin_key_absent",
                    "set MISTRAL_ADMIN_API_KEY (Enterprise only) or continue on the non-Enterprise path",
                )
        else:
            if self.config.api_key:
                headers["Authorization"] = "Bearer " + self.config.api_key
            elif not self.offline:
                raise MistralApiError("missing_api_key", "set MISTRAL_API_KEY")
        return headers

    def _fetch(self, base: str, path: str, params: dict[str, Any], headers: dict[str, str]) -> ApiResponse:
        query = _encode_query(params)
        url = base + path + ("?" + query if query else "")
        status, resp_headers, body = self._send(url, headers)
        observed = rate_limit_observation(resp_headers)
        self.last_rate_limit = observed
        if status >= 400:
            raise self._error(status, resp_headers, body, observed)
        if len(body) > MAX_RESPONSE_BYTES:
            raise MistralApiError("response_too_large", "narrow the request (page_size, filters)", status)
        try:
            data = json.loads(body.decode("utf-8")) if body else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise MistralApiError("invalid_json_response", "", status) from None
        return ApiResponse(status, data, observed, path, dict(params))

    def _send(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        attempt = 0
        while True:
            request = urllib.request.Request(url, headers=headers, method="GET")
            if request.get_method() != "GET":  # defence in depth
                raise MistralApiError("method_not_allowed", "this client sends GET only")
            self.request_count += 1
            status, resp_headers, body = self.transport(request, self.timeout)
            resp_headers = {k.lower(): v for k, v in (resp_headers or {}).items()}
            if status not in RETRYABLE_STATUSES or attempt >= MAX_RETRIES:
                return status, resp_headers, body
            if status == 429 and str(resp_headers.get("x-ratelimit-limit-req-minute", "")).strip() == "0":
                return status, resp_headers, body  # Free mode: waiting cannot help.
            wait = _retry_after(resp_headers.get("retry-after"), attempt)
            if wait is None:
                return status, resp_headers, body
            self.sleep(wait)
            attempt += 1

    def _error(self, status: int, headers: dict[str, str], body: bytes, observed: dict[str, Any]) -> MistralApiError:
        parsed = parse_error(status, body, self.config.secrets())
        verdict = classify_error(status, parsed["code"], headers)
        hint = verdict["meaning"]
        if "spend_limit_scope" in verdict:
            hint += f" (scope: {verdict['spend_limit_scope']})"
        return MistralApiError(verdict["name"], hint, status, parsed, observed)

    # -- probe ------------------------------------------------------------------------------

    def probe(self, admin_path: str | None = None, admin_params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Step 1 of every operator. Never raises for API failures: names what is missing.

        Reads ``GET /v1/models`` with the standard key and, when ``admin_path`` is given, that one
        admin endpoint. Returns {"ok", "standard": {...}, "admin": {...} or None}.
        """
        result: dict[str, Any] = {"ok": False, "offline": self.offline, "standard": None, "admin": None}
        try:
            response = self.get_response("/v1/models")
            models = response.data.get("data") if isinstance(response.data, dict) else response.data
            result["standard"] = {
                "state": "ok",
                "model_count": len(models) if isinstance(models, list) else None,
                "rate_limit": response.rate_limit,
            }
        except MistralApiError as exc:
            result["standard"] = {"state": exc.code, **exc.as_dict()}
        if admin_path is not None:
            if path_kind(admin_path) != "admin":
                raise MistralApiError("path_not_allowed", "admin_path must be an /v1/admin/ read path")
            try:
                response = self.get_response(admin_path, admin_params)
                result["admin"] = {"state": "ok", "path": admin_path, "rate_limit": response.rate_limit}
            except MistralApiError as exc:
                state = exc.code
                if exc.status in (401, 403):
                    state = "admin_key_without_access"
                result["admin"] = {"state": state, "path": admin_path, **exc.as_dict()}
        result["ok"] = result["standard"]["state"] == "ok"
        return result

    # -- pagination -------------------------------------------------------------------------

    def pages(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int = 50,
        page_size: int = DEFAULT_PAGE_SIZE,
        first_page: int = 0,
    ) -> tuple[list[dict[str, Any]], bool]:
        """Walk a ``page``/``page_size`` list endpoint and keep each page's request and response.

        Stops when a page is empty or short, when ``total`` items have been seen, or when a
        ``pagination.has_more`` / ``total_pages`` field says there is no more. Returns
        (pages, complete); ``complete`` is False when ``max_pages`` stopped the walk.
        """
        pages: list[dict[str, Any]] = []
        seen = 0
        for index in range(max_pages):
            request = dict(params or {}, page=first_page + index, page_size=page_size)
            response = self.get(path, request)
            pages.append({"request": request, "response": response})
            items = list_items(response)
            seen += len(items)
            if _last_page(response, items, seen, page_size, first_page + index, first_page):
                return pages, True
        return pages, False

    def list_all(
        self, path: str, params: dict[str, Any] | None = None, max_pages: int = 50, page_size: int = DEFAULT_PAGE_SIZE
    ) -> tuple[list[Any], bool]:
        """All items from a paged list endpoint, plus whether the walk was complete."""
        pages, complete = self.pages(path, params, max_pages=max_pages, page_size=page_size)
        items: list[Any] = []
        for page in pages:
            items.extend(list_items(page["response"]))
        return items, complete


def list_items(response: Any) -> list[Any]:
    """The item list of a list response (``data``, ``items`` or a bare list)."""
    if isinstance(response, list):
        return response
    if isinstance(response, dict):
        for key in ("data", "items"):
            if isinstance(response.get(key), list):
                return response[key]
    return []


def base_host(config: Config) -> str:
    """Host name of the configured base URL, for receipts that must not echo credentials."""
    return urllib.parse.urlsplit(config.base_url).hostname or ""


def _last_page(response: Any, items: list[Any], seen: int, page_size: int, page: int, first_page: int) -> bool:
    if not items or len(items) < page_size:
        return True
    if isinstance(response, dict):
        total = response.get("total")
        if isinstance(total, int) and not isinstance(total, bool) and seen >= total:
            return True
        pagination = response.get("pagination")
        if isinstance(pagination, dict):
            if pagination.get("has_more") is False:
                return True
            total_pages = pagination.get("total_pages")
            if isinstance(total_pages, int) and page - first_page + 1 >= total_pages:
                return True
    return False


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


def _retry_after(value: str | None, attempt: int) -> float | None:
    """Seconds to wait before retry ``attempt``; None means give up (bad or over-long value)."""
    if value is None:
        return float(min(2**attempt, MAX_RETRY_AFTER_SECONDS))
    try:
        seconds = float(value)
    except ValueError:
        return None
    if not math.isfinite(seconds) or seconds < 0 or seconds > MAX_RETRY_AFTER_SECONDS:
        return None
    return seconds


def emit_error(exc: MistralApiError) -> int:
    """Print a secret-free error object to stdout and return exit code 2."""
    print(json.dumps(exc.as_dict(), sort_keys=True))
    return 2
