#!/usr/bin/env python3
"""Read-only Langfuse public API client shared by the Langfuse pack's capture scripts.

Canonical copy: ``shared/langfuse_api.py``. Each skill bundles a byte-identical copy at
``scripts/langfuse_api.py`` so it works without the rest of the pack; regenerate the copies
with ``python3 shared/sync_bundled.py --write`` and check them with ``--check`` (the default).

Scope and guarantees:
- GET requests only, and only to paths under ``/api/public/``.
- Credentials come from the environment and are never printed, logged or written to output.
- HTTPS is required except for a loopback self-hosted instance.
- HTTP 429 honours ``Retry-After`` (bounded); other errors stop with a fixed error code.
- Python 3.10+ standard library only.

Environment (names match the Langfuse SDKs):
  LANGFUSE_BASE_URL   e.g. https://cloud.langfuse.com (EU), https://us.cloud.langfuse.com,
                      https://jp.cloud.langfuse.com, https://hipaa.cloud.langfuse.com, or a
                      self-hosted origin. LANGFUSE_HOST is accepted as a fallback.
  LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY   project API key pair.
  LANGFUSE_PROJECT_ID optional; enables the bearer form described on Langfuse's Public API page.
  LANGFUSE_AUTH       optional: "basic" (public:secret, what the SDKs send), "bearer"
                      (secret key + langfuse-project-id header) or "auto" (default: basic,
                      then bearer if basic is refused and a project id is set).
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

API_PREFIX = "/api/public/"
MAX_RESPONSE_BYTES = 6 * 1024 * 1024  # Langfuse documents a 5 MB response limit.
MAX_RETRY_AFTER_SECONDS = 60
MAX_RATE_LIMIT_RETRIES = 3
DEFAULT_TIMEOUT_SECONDS = 30
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class LangfuseApiError(Exception):
    """A fixed, secret-free failure code plus a short human hint."""

    def __init__(self, code: str, hint: str = "", status: int | None = None):
        super().__init__(code)
        self.code = code
        self.hint = hint
        self.status = status

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"error": self.code}
        if self.status is not None:
            out["http_status"] = self.status
        if self.hint:
            out["hint"] = self.hint
        return out


@dataclass
class Config:
    base_url: str
    public_key: str
    secret_key: str
    project_id: str = ""
    auth_mode: str = "auto"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Config":
        names = (
            "LANGFUSE_BASE_URL",
            "LANGFUSE_HOST",
            "LANGFUSE_PUBLIC_KEY",
            "LANGFUSE_SECRET_KEY",
            "LANGFUSE_PROJECT_ID",
            "LANGFUSE_AUTH",
        )
        if env is None:
            env = {name: os.environ.get(name, "") for name in names}
        base = (env.get("LANGFUSE_BASE_URL") or env.get("LANGFUSE_HOST") or "").strip().rstrip("/")
        public_key = env.get("LANGFUSE_PUBLIC_KEY", "").strip()
        secret_key = env.get("LANGFUSE_SECRET_KEY", "").strip()
        missing = [
            name
            for name, value in (
                ("LANGFUSE_BASE_URL", base),
                ("LANGFUSE_PUBLIC_KEY", public_key),
                ("LANGFUSE_SECRET_KEY", secret_key),
            )
            if not value
        ]
        if missing:
            raise LangfuseApiError("missing-configuration", "set " + ", ".join(missing))
        mode = (env.get("LANGFUSE_AUTH") or "auto").strip().lower()
        if mode not in {"auto", "basic", "bearer"}:
            raise LangfuseApiError("invalid-auth-mode", "LANGFUSE_AUTH must be auto, basic or bearer")
        project_id = env.get("LANGFUSE_PROJECT_ID", "").strip()
        if mode == "bearer" and not project_id:
            raise LangfuseApiError("missing-configuration", "bearer auth needs LANGFUSE_PROJECT_ID")
        validate_base_url(base)
        return cls(base, public_key, secret_key, project_id, mode)


def validate_base_url(base: str) -> None:
    parsed = urllib.parse.urlsplit(base)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise LangfuseApiError("invalid-base-url", "use an origin such as https://cloud.langfuse.com")
    if parsed.scheme == "http" and parsed.hostname not in LOOPBACK_HOSTS:
        raise LangfuseApiError("insecure-base-url", "credentials are only sent over https (or to loopback)")
    if parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise LangfuseApiError("invalid-base-url", "give the origin only, without credentials or query")


Transport = Callable[[urllib.request.Request, float], tuple[int, dict[str, str], bytes]]


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: urllib would resend the Authorization header to the new URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        return None


_OPENER = urllib.request.build_opener(_RefuseRedirects)


def urllib_transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, str], bytes]:
    try:
        with _OPENER.open(request, timeout=timeout) as response:  # noqa: S310 (scheme validated)
            body = response.read(MAX_RESPONSE_BYTES + 1)
            return response.status, {k.lower(): v for k, v in response.headers.items()}, body
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise LangfuseApiError(
                "redirect-refused",
                "the server answered with a redirect; give the final origin as the base URL",
                exc.code,
            ) from None
        body = exc.read(64 * 1024) if exc.fp else b""
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, body
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LangfuseApiError("network-unreachable", type(exc).__name__) from None


@dataclass
class Client:
    config: Config
    transport: Transport = urllib_transport
    sleep: Callable[[float], None] = time.sleep
    timeout: float = DEFAULT_TIMEOUT_SECONDS
    auth_used: str = ""
    request_count: int = 0
    _modes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.config.auth_mode == "auto":
            self._modes = ["basic", "bearer"] if self.config.project_id else ["basic"]
        else:
            self._modes = [self.config.auth_mode]

    def _headers(self, mode: str) -> dict[str, str]:
        headers = {"Accept": "application/json", "User-Agent": "tons-of-skills-langfuse-pack/2.1"}
        if mode == "basic":
            token = f"{self.config.public_key}:{self.config.secret_key}".encode("utf-8")
            headers["Authorization"] = "Basic " + base64.b64encode(token).decode("ascii")
        else:
            headers["Authorization"] = "Bearer " + self.config.secret_key
            headers["langfuse-project-id"] = self.config.project_id
        return headers

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET a public API path and return decoded JSON."""
        if not path.startswith(API_PREFIX) or ".." in path:
            raise LangfuseApiError("path-not-allowed", "only /api/public/ paths are read")
        query = urllib.parse.urlencode(
            {k: _query_value(v) for k, v in (params or {}).items() if v is not None}, doseq=False
        )
        url = self.config.base_url + path + ("?" + query if query else "")
        modes = [self.auth_used] if self.auth_used else list(self._modes)
        last_status = None
        for mode in modes:
            status, headers, body = self._send(url, mode)
            last_status = status
            if status in (401, 403) and mode != modes[-1]:
                continue
            if status == 401:
                raise LangfuseApiError("unauthorized", "check the key pair and region base URL", status)
            if status == 403:
                raise LangfuseApiError("forbidden", "this key cannot read that resource", status)
            if status == 404:
                raise LangfuseApiError("not-found", "endpoint or resource absent (older self-hosted version?)", status)
            if status >= 400:
                raise LangfuseApiError("http-error", "", status)
            if len(body) > MAX_RESPONSE_BYTES:
                raise LangfuseApiError("response-too-large", "narrow the time window or limit", status)
            self.auth_used = mode
            try:
                return json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise LangfuseApiError("invalid-json-response", "", status) from None
        raise LangfuseApiError("unauthorized", "no auth form was accepted", last_status)

    def _send(self, url: str, mode: str) -> tuple[int, dict[str, str], bytes]:
        for attempt in range(MAX_RATE_LIMIT_RETRIES + 1):
            request = urllib.request.Request(url, headers=self._headers(mode), method="GET")
            self.request_count += 1
            status, headers, body = self.transport(request, self.timeout)
            if status != 429:
                return status, headers, body
            if attempt == MAX_RATE_LIMIT_RETRIES:
                break
            wait = _retry_after(headers.get("retry-after"))
            if wait is None:
                break
            self.sleep(wait)
        raise LangfuseApiError("rate-limited", "Langfuse rate limits are per organization and plan", 429)

    def probe(self) -> dict[str, Any]:
        """Prove the credentials can read, before any capture. Returns visible projects."""
        data = self.get("/api/public/projects")
        projects = data.get("data") if isinstance(data, dict) else None
        if not isinstance(projects, list):
            raise LangfuseApiError("unexpected-response-shape", "/api/public/projects")
        return {
            "auth": self.auth_used,
            "projects": [{"id": p.get("id"), "name": p.get("name")} for p in projects if isinstance(p, dict)],
        }

    def cursor_pages(self, path: str, params: dict[str, Any], max_pages: int) -> tuple[list[dict[str, Any]], bool]:
        """Follow ``meta.cursor`` and keep each page's request and native response.

        Returns (pages, complete). ``complete`` is False when ``max_pages`` stopped the walk.
        """
        pages: list[dict[str, Any]] = []
        request = dict(params)
        for _ in range(max_pages):
            response = self.get(path, request)
            pages.append({"request": dict(request), "response": response})
            cursor = (response.get("meta") or {}).get("cursor") if isinstance(response, dict) else None
            if not cursor:
                return pages, True
            request = dict(params, cursor=cursor)
        return pages, False

    def numbered_pages(self, path: str, params: dict[str, Any], max_pages: int) -> tuple[list[dict[str, Any]], bool]:
        """Walk ``page``/``limit`` endpoints using ``meta.totalPages``."""
        pages: list[dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            request = dict(params, page=page)
            response = self.get(path, request)
            pages.append({"request": request, "response": response})
            total = (response.get("meta") or {}).get("totalPages") if isinstance(response, dict) else None
            if not isinstance(total, int) or page >= total:
                return pages, True
        return pages, False


def path_segment(value: str) -> str:
    """Percent-encode one path segment (for example a prompt name that contains a slash)."""
    return urllib.parse.quote(value, safe="")


def base_host(config: Config) -> str:
    """Host name of the configured base URL, for summaries that must not echo credentials."""
    return urllib.parse.urlsplit(config.base_url).hostname or ""


def _query_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"))
    return str(value)


def _retry_after(value: str | None) -> float | None:
    if value is None:
        return 1.0
    try:
        seconds = float(value)
    except ValueError:
        return None
    if seconds < 0 or seconds > MAX_RETRY_AFTER_SECONDS:
        return None
    return seconds


def emit_error(exc: LangfuseApiError) -> int:
    """Print a secret-free error object to stdout and return exit code 2."""
    print(json.dumps(exc.as_dict(), sort_keys=True))
    return 2
