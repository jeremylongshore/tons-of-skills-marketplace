#!/usr/bin/env python3
"""The retention desk's only write path: two DELETE requests and nothing else.

The shared ``granola_api.py`` client cannot write, and stays that way. This module is separate on
purpose so that the write surface is small enough to read in one sitting:

- ``DELETE /notes/{note_id}`` (moves the note to trash), optionally with ``permanent=true``
  (irreversible), and ``DELETE /notes/{note_id}/transcript``. Every other method, path or query is
  refused in code before a request is built, and the transport refuses it again.
- HTTPS to ``https://public-api.granola.ai/v1`` only (the shared client's base-URL check).
- Redirects are never followed, so the Authorization header cannot travel to another URL.
- Only ``GRANOLA_API_KEY`` is sent; the Enterprise key is never used to delete.
- Error text is parsed and redacted with the shared client's ``parse_error``; keys never print.
- No retries: a 429 or any other failure stops the run (the caller records what was not attempted).

It is called only by ``execute_plan.py`` after the plan hash, the confirmation and the drift check.
Python 3.10+ standard library only.
"""

from __future__ import annotations

import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import granola_api as api  # noqa: E402

_SEG = r"[A-Za-z0-9._:\-]+"
NOTE_PATH = re.compile(rf"^/notes/{_SEG}$")
TRANSCRIPT_PATH = re.compile(rf"^/notes/{_SEG}/transcript$")
DELETION_DISABLED = "deletion disabled by an admin (off by default)"
HOLD_WORDS = re.compile(r"(?i)\b(legal[ _-]?hold|on hold|held)\b")

WRITE_ERRORS = {
    "deletion-disabled": DELETION_DISABLED + ": a workspace admin must allow API keys to delete notes",
    "blocked-by-hold": "a legal hold blocks this deletion (status code unconfirmed live)",
    "unauthorized": api.ERROR_HINTS["unauthorized"],
    "not-found": "the note or transcript is gone or the key cannot see it",
    "rate-limited": "rate limited; the run stops without retrying",
    "http-error": api.ERROR_HINTS["http-error"],
}


def check_write(method: Any, path: Any, params: dict[str, str] | None) -> str:
    """Refuse everything except the two allowlisted DELETEs. Returns which one it is."""
    if method != "DELETE":
        raise api.GranolaApiError("method-not-allowed", "the write path sends DELETE only")
    if (
        not isinstance(path, str)
        or len(path) > api.MAX_PATH_CHARS
        or any(ch in path for ch in "?#%\\")
        or "//" in path
        or any(segment in (".", "..") for segment in path.split("/")[1:])
    ):
        raise api.GranolaApiError("path-not-allowed", "only /notes/{id} and /notes/{id}/transcript")
    params = params or {}
    if NOTE_PATH.match(path):
        if params not in ({}, {"permanent": "true"}):
            raise api.GranolaApiError("query-not-allowed", "the only query allowed is permanent=true")
        return "permanent-delete" if params else "trash"
    if TRANSCRIPT_PATH.match(path):
        if params:
            raise api.GranolaApiError("query-not-allowed", "transcript deletion takes no query")
        return "transcript-delete"
    raise api.GranolaApiError("path-not-allowed", "only /notes/{id} and /notes/{id}/transcript")


def _check_request(request: urllib.request.Request) -> None:
    """Transport-level re-check of the full URL: host, scheme, method, path and query."""
    parts = urllib.parse.urlsplit(request.full_url)
    base = urllib.parse.urlsplit(api.DEFAULT_BASE_URL)
    if parts.scheme != "https" or parts.hostname not in api.ALLOWED_HOSTS or parts.port not in (None, 443):
        raise api.GranolaApiError("invalid-base-url", "writes go to https://public-api.granola.ai/v1 only")
    if parts.username or parts.password or parts.fragment or not parts.path.startswith(base.path + "/"):
        raise api.GranolaApiError("path-not-allowed", "only /notes/{id} and /notes/{id}/transcript")
    params = dict(urllib.parse.parse_qsl(parts.query, keep_blank_values=True))
    check_write(request.get_method(), parts.path[len(base.path) :], params)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)
WriteTransport = Callable[[urllib.request.Request, float], tuple[int, dict[str, str], bytes]]


def urllib_write_transport(request: urllib.request.Request, timeout: float) -> tuple[int, dict[str, str], bytes]:
    _check_request(request)
    try:
        with _OPENER.open(request, timeout=timeout) as response:  # noqa: S310 (https, allowlisted host and path)
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read(65536)
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise api.GranolaApiError("redirect-refused", "keys are never sent to another URL", exc.code) from None
        body = exc.read(api.MAX_ERROR_BODY_BYTES) if exc.fp else b""
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, body
    except TimeoutError:
        raise api.GranolaApiError("timeout", "no response within the timeout") from None
    except (urllib.error.URLError, OSError) as exc:
        raise api.GranolaApiError("network-unreachable", type(exc).__name__) from None


def classify_write_error(status: int, message: str | None) -> str:
    if status == 401:
        return "unauthorized"
    if status in (409, 423) or (status == 403 and message and HOLD_WORDS.search(message)):
        return "blocked-by-hold"
    if status == 403:
        return "deletion-disabled"
    if status == 404:
        return "not-found"
    if status == 429:
        return "rate-limited"
    return "http-error"


@dataclass
class WriteClient:
    config: api.Config = field(default_factory=api.Config)
    transport: WriteTransport = field(default_factory=lambda: urllib_write_transport)
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    timeout: float = api.DEFAULT_TIMEOUT_SECONDS
    throttle: api.Throttle | None = None
    request_log: list[dict[str, Any]] = field(default_factory=list)
    request_count: int = 0

    def __post_init__(self) -> None:
        api.validate_base_url(self.config.base_url)
        if self.throttle is None:
            self.throttle = api.Throttle(clock=self.clock, sleep=self.sleep)

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, **kwargs: Any) -> "WriteClient":
        return cls(api.Config.from_env(env), **kwargs)

    def delete_note(self, note_id: str, permanent: bool = False) -> dict[str, Any]:
        return self._delete("/notes/" + api.path_segment(note_id), {"permanent": "true"} if permanent else {})

    def delete_transcript(self, note_id: str) -> dict[str, Any]:
        return self._delete("/notes/" + api.path_segment(note_id) + "/transcript", {})

    def _delete(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        action = check_write("DELETE", path, params)
        if not self.config.api_key:
            raise api.GranolaApiError(
                "missing-api-key", "set GRANOLA_API_KEY (the notes key; Enterprise keys never delete)"
            )
        url = self.config.base_url + path + ("?" + urllib.parse.urlencode(params) if params else "")
        headers = {
            "Accept": "application/json",
            "User-Agent": api.USER_AGENT,
            "Authorization": "Bearer " + self.config.api_key,
        }
        request = urllib.request.Request(url, headers=headers, method="DELETE")
        _check_request(request)
        assert self.throttle is not None
        waited = self.throttle.acquire()
        self.request_count += 1
        status, _headers, raw = self.transport(request, self.timeout)
        self.request_log.append(
            {
                "seq": self.request_count,
                "method": "DELETE",
                "path": path,
                "params": dict(params),
                "action": action,
                "status": status,
                "throttle_wait_s": round(waited, 3),
            }
        )
        if 200 <= status < 300:
            return {"outcome": "done", "action": action, "http_status": status}
        if 300 <= status < 400:
            raise api.GranolaApiError("redirect-refused", "keys are never sent to another URL", status)
        parsed = api.parse_error(status, raw, self.config.secrets())
        code = classify_write_error(status, parsed["message"])
        raise api.GranolaApiError(code, WRITE_ERRORS[code], status, parsed)
