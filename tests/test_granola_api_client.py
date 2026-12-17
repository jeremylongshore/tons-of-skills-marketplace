"""Offline tests for the Granola pack's shared API client. All data is SYNTHETIC; no test touches the network."""

from __future__ import annotations

import http.server
import importlib.util
import io
import json
import math
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from unittest import mock

PACK = Path(__file__).resolve().parents[1] / "plugins/saas-packs/granola-pack"
SPEC = importlib.util.spec_from_file_location("granola_api", PACK / "shared/granola_api.py")
api = importlib.util.module_from_spec(SPEC)
sys.modules["granola_api"] = api
SPEC.loader.exec_module(api)

SECRET = "SYNTHETIC-KEY-granola-canary-0001"
GRN_SECRET = "grn_SYNTHETICcanary0002"
ENV = {"GRANOLA_API_KEY": SECRET}
BASE = "https://public-api.granola.ai/v1"


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        status, headers, body = self.responses.pop(0)
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        return status, headers, raw


def client(responses, env=None, sleeps=None, throttle=None):
    transport = FakeTransport(responses)
    sleeper = sleeps.append if sleeps is not None else (lambda s: None)
    config = api.Config.from_env(env if env is not None else ENV)
    return (
        api.Client(config, transport=transport, sleep=sleeper, throttle=throttle or api.Throttle(enabled=False)),
        transport,
    )


def err(message):
    return {"error": {"message": message}}


ENTERPRISE_SECRET = "SYNTHETIC-KEY-granola-enterprise-canary-0003"
BOTH = {"GRANOLA_API_KEY": SECRET, "GRANOLA_ENTERPRISE_API_KEY": ENTERPRISE_SECRET}


class EnterpriseKeyTests(unittest.TestCase):
    """GRANOLA_ENTERPRISE_API_KEY goes only to Enterprise paths; the notes key never goes there while it is set."""

    def _auth_for(self, env, path):
        c, transport = client([(200, {}, {"events": [], "hasMore": False})], env=env)
        c.get(path)
        return transport.requests[0].get_header("Authorization")

    def test_enterprise_paths_carry_the_enterprise_key(self):
        for path in ("/audit", "/analytics", "/legal-holds", "/legal-holds/hold_1", "/legal-holds/hold_1/custodians"):
            with self.subTest(path=path):
                self.assertEqual(self._auth_for(BOTH, path), f"Bearer {ENTERPRISE_SECRET}")

    def test_notes_paths_never_carry_the_enterprise_key(self):
        for path in ("/notes", "/notes/not_1", "/notes/not_1/transcript", "/folders", "/spaces"):
            with self.subTest(path=path):
                self.assertEqual(self._auth_for(BOTH, path), f"Bearer {SECRET}")

    def test_without_an_enterprise_key_the_notes_key_is_used_everywhere(self):
        self.assertEqual(self._auth_for(ENV, "/audit"), f"Bearer {SECRET}")

    def test_enterprise_key_alone_reads_enterprise_paths_but_not_notes(self):
        only = {"GRANOLA_ENTERPRISE_API_KEY": ENTERPRISE_SECRET}
        self.assertEqual(self._auth_for(only, "/audit"), f"Bearer {ENTERPRISE_SECRET}")
        c, _ = client([], env=only)
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "missing-api-key")

    def test_lookalike_paths_are_not_enterprise(self):
        self.assertFalse(api.is_enterprise_path("/auditx"))
        self.assertFalse(api.is_enterprise_path("/notes/audit"))
        self.assertTrue(api.is_enterprise_path("/legal-holds/h/custodians"))

    def test_both_keys_are_redacted_and_hidden_from_repr(self):
        config = api.Config.from_env(BOTH)
        self.assertEqual(set(config.secrets()), {SECRET, ENTERPRISE_SECRET})
        self.assertNotIn(ENTERPRISE_SECRET, repr(config))
        self.assertIn("enterprise_api_key=set", repr(config))
        c, _ = client([(403, {}, err(f"denied for {ENTERPRISE_SECRET}"))], env=BOTH)
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/audit")
        self.assertNotIn(ENTERPRISE_SECRET, json.dumps(ctx.exception.as_dict()))

    def test_malformed_enterprise_key_is_refused(self):
        with self.assertRaises(api.GranolaApiError) as ctx:
            api.Config.from_env({"GRANOLA_ENTERPRISE_API_KEY": "bad key"})
        self.assertEqual(ctx.exception.code, "invalid-api-key")

    def test_probe_reports_enterprise_key_presence(self):
        c, _ = client([(200, {}, {"events": [], "hasMore": False})], env=BOTH)
        self.assertTrue(c.probe(("audit",))["enterprise_key_present"])


class ConfigTests(unittest.TestCase):
    def test_default_base_url_key_and_repr_hides_key(self):
        config = api.Config.from_env(ENV)
        self.assertEqual(config.base_url, BASE)
        self.assertEqual(config.api_key, SECRET)
        self.assertNotIn(SECRET, repr(config))
        self.assertIn("set", repr(config))

    def test_trailing_slash_accepted(self):
        self.assertEqual(api.Config.from_env(dict(ENV, GRANOLA_BASE_URL=BASE + "/")).base_url, BASE)

    def test_only_https_granola_v1_accepted(self):
        cases = [
            "http://public-api.granola.ai/v1",
            "https://evil.example.com/v1",
            "https://public-api.granola.ai.evil.example/v1",
            "https://user:pw@public-api.granola.ai/v1",
            "https://public-api.granola.ai/v2",
            "https://public-api.granola.ai",
            "https://public-api.granola.ai/v1/notes",
            "https://public-api.granola.ai:8443/v1",
            "https://public-api.granola.ai/v1?x=1",
            "https://public-api.granola.ai/v1#frag",
            "https://[bad/v1",
            "ftp://public-api.granola.ai/v1",
        ]
        for url in cases:
            with self.assertRaises(api.GranolaApiError, msg=url) as ctx:
                api.Config.from_env(dict(ENV, GRANOLA_BASE_URL=url))
            self.assertEqual(ctx.exception.code, "invalid-base-url", url)

    def test_client_rechecks_a_hand_built_config(self):
        with self.assertRaises(api.GranolaApiError) as ctx:
            api.Client(api.Config(base_url="http://public-api.granola.ai/v1", api_key=SECRET))
        self.assertEqual(ctx.exception.code, "invalid-base-url")

    def test_fetch_refuses_a_non_https_url_even_if_config_is_mutated(self):
        c, t = client([])
        c.config.base_url = "http://public-api.granola.ai/v1"
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "invalid-base-url")
        self.assertEqual(t.requests, [])

    def test_key_with_control_characters_refused_without_echo(self):
        with self.assertRaises(api.GranolaApiError) as ctx:
            api.Config.from_env({"GRANOLA_API_KEY": "abc\r\nX-Evil: 1"})
        self.assertEqual(ctx.exception.code, "invalid-api-key")
        self.assertNotIn("abc", json.dumps(ctx.exception.as_dict()))

    def test_missing_key_named_without_request(self):
        c, t = client([], env={"GRANOLA_API_KEY": ""})
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "missing-api-key")
        self.assertEqual(t.requests, [])


class MethodAndPathTests(unittest.TestCase):
    def test_methods_other_than_get_and_search_post_refused_before_any_request(self):
        c, t = client([])
        for method in ("PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE", "CONNECT", "", None, 5):
            with self.assertRaises(api.GranolaApiError, msg=str(method)) as ctx:
                c.request(method, "/notes")
            self.assertEqual(ctx.exception.code, "method-not-allowed")
        for path in ("/notes/not_1", "/notes/not_1/transcript", "/legal-holds/h1", "/notes/search"):
            with self.assertRaises(api.GranolaApiError) as ctx:
                c.request("DELETE", path)
            self.assertEqual(ctx.exception.code, "method-not-allowed", path)
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.request("PATCH", "/legal-holds/h1", body={"status": "released"})
        self.assertEqual(ctx.exception.code, "method-not-allowed")
        self.assertEqual(t.requests, [])

    def test_post_only_to_the_two_search_paths(self):
        c, t = client([])
        for path in (
            "/notes",
            "/notes/not_1",
            "/notes/not_1/transcript",
            "/transcript-imports",
            "/legal-holds",
            "/notes/transcripts",
            "/notes/search/extra",
            "/audit",
        ):
            for verb in ("POST", "post"):
                with self.assertRaises(api.GranolaApiError, msg=path) as ctx:
                    c.request(verb, path, body={"query": "x"})
                self.assertEqual(ctx.exception.code, "path-not-allowed", path)
        self.assertEqual(t.requests, [])

    def test_get_on_a_post_only_path_refused(self):
        c, t = client([])
        for path in api.POST_SEARCH_PATHS:
            with self.assertRaises(api.GranolaApiError) as ctx:
                c.get(path)
            self.assertEqual(ctx.exception.code, "method-not-allowed", path)
        self.assertEqual(t.requests, [])

    def test_search_post_sends_json_body_with_bearer(self):
        c, t = client([(200, {}, {"results": []}), (200, {}, {"results": []})])
        c.search_notes({"query": "pilot"})
        c.search_transcripts({"query": "warehouse", "limit": 5})
        first, second = t.requests
        self.assertEqual(first.get_method(), "POST")
        self.assertEqual(first.full_url, BASE + "/notes/search")
        self.assertEqual(second.full_url, BASE + "/notes/transcripts/search")
        self.assertEqual(json.loads(first.data), {"query": "pilot"})
        self.assertEqual(first.get_header("Content-type"), "application/json")
        self.assertEqual(first.get_header("Authorization"), f"Bearer {SECRET}")

    def test_get_requests_are_https_bearer_and_have_no_body(self):
        c, t = client([(200, {}, {"notes": []})])
        c.get("/notes", {"page_size": 5, "include": None})
        sent = t.requests[0]
        self.assertEqual(sent.get_method(), "GET")
        self.assertTrue(sent.full_url.startswith("https://public-api.granola.ai/v1/notes"))
        self.assertIn("page_size=5", sent.full_url)
        self.assertNotIn("include", sent.full_url)
        self.assertEqual(sent.get_header("Authorization"), f"Bearer {SECRET}")
        self.assertIsNone(sent.data)

    def test_every_documented_read_path_is_allowed(self):
        paths = [
            "/notes",
            "/notes/not_1d3tmYTlCICgjy",
            "/notes/not_1/transcript",
            "/folders",
            "/spaces",
            "/audit",
            "/analytics",
            "/legal-holds",
            "/legal-holds/hold_1",
            "/legal-holds/hold_1/custodians",
        ]
        c, t = client([(200, {}, {})] * len(paths))
        for path in paths:
            c.get(path)
        self.assertEqual(len(t.requests), len(paths))

    def test_everything_else_is_path_not_allowed(self):
        c, t = client([])
        paths = [
            "/v1/notes",
            "/notes/../audit",
            "/notes/./not_1",
            "/notes/..",
            "/notes?x=1",
            "/notes#frag",
            "//notes",
            "/notes//not_1",
            "/notes/a%2Fb",
            "/notes/a/b",
            "/notes/not_1/transcript/extra",
            "/notes/not_1/attachments",
            "/transcript-imports",
            "/legal-holds/h1/custodians/c1",
            "/webhooks",
            "notes",
            "/",
            "",
            "/notes\\x",
            "/notes/" + "a" * 600,
            None,
            7,
        ]
        for path in paths:
            with self.assertRaises(api.GranolaApiError, msg=repr(path)) as ctx:
                c.get(path)
            self.assertEqual(ctx.exception.code, "path-not-allowed", repr(path))
        self.assertEqual(t.requests, [])

    def test_get_takes_no_body_and_bodies_are_checked(self):
        c, t = client([])
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.request("GET", "/notes", body={"a": 1})
        self.assertEqual(ctx.exception.code, "invalid-request-body")
        for body in (None, [1], "q", {"q": math.nan}, {"q": object()}, {"q": "x" * (api.MAX_REQUEST_BODY_BYTES + 1)}):
            with self.assertRaises(api.GranolaApiError, msg=repr(body)[:30]) as ctx:
                c.request("POST", "/notes/search", body=body)
            self.assertEqual(ctx.exception.code, "invalid-request-body")
        self.assertEqual(t.requests, [])

    def test_transports_refuse_other_methods_and_paths(self):
        cases = [
            urllib.request.Request(BASE + "/notes/not_1", method="DELETE"),
            urllib.request.Request(BASE + "/notes", method="PUT", data=b"{}"),
            urllib.request.Request(BASE + "/notes", method="POST", data=b"{}"),
            urllib.request.Request(BASE + "/transcript-imports", method="POST", data=b"{}"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            for request in cases:
                for transport in (api.urllib_transport, api.fixture_transport(folder)):
                    with self.assertRaises(api.GranolaApiError, msg=request.full_url) as ctx:
                        transport(request, 1)
                    self.assertEqual(ctx.exception.code, "method-not-allowed")

    def test_transport_allows_the_search_post_paths_only(self):
        allowed = urllib.request.Request(BASE + "/notes/search", method="POST", data=b"{}")
        self.assertIsNone(api._refuse_unless_allowed(allowed))
        self.assertIsNone(api._refuse_unless_allowed(urllib.request.Request(BASE + "/notes")))


class RedactionTests(unittest.TestCase):
    def test_redact_patterns(self):
        text = (
            f"Bearer abc.def-123 x-api-key: {SECRET} api_key=zzzz token=qqq {GRN_SECRET} "
            + "A" * 40
            + " https://f.example.com/a.png?X-Amz-Signature=SIGVALUE&X-Amz-Expires=300 Note not_SYN01kickoff stays"
        )
        out = api.redact(text, (SECRET,))
        for leaked in ("abc.def-123", SECRET, "zzzz", "qqq", GRN_SECRET, "A" * 40, "SIGVALUE", "=300"):
            self.assertNotIn(leaked, out)
        self.assertIn("not_SYN01kickoff", out)

    def test_redact_bounds_length_and_tolerates_none(self):
        self.assertLessEqual(len(api.redact("x " * 1000)), api.MAX_MESSAGE_CHARS + 20)
        self.assertEqual(api.redact(None), "")

    def test_redact_obj_walks_structures(self):
        out = api.redact_obj({"a": [f"Bearer {SECRET}", {"b": GRN_SECRET}], "n": 3}, (SECRET,))
        self.assertNotIn(SECRET, json.dumps(out))
        self.assertNotIn(GRN_SECRET, json.dumps(out))
        self.assertEqual(out["n"], 3)

    def test_echoed_key_in_error_body_never_surfaces(self):
        for key in (SECRET, GRN_SECRET):
            body = {"error": {"message": f"Invalid key {key}", "type": f"bad {key}", "code": f"c-{key}"}}
            c, _ = client([(401, {}, body)], env={"GRANOLA_API_KEY": key})
            with self.assertRaises(api.GranolaApiError) as ctx:
                c.get("/notes")
            dumped = json.dumps(ctx.exception.as_dict())
            self.assertNotIn(key, dumped)
            self.assertNotIn("canary", dumped)
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                self.assertEqual(api.emit_error(ctx.exception), 2)
            self.assertNotIn(key, buffer.getvalue())

    def test_key_is_not_in_the_request_log_stats_or_rate_limit_headers(self):
        c, _ = client(
            [
                (200, {}, {"notes": []}),
                (429, {"retry-after": "0", "x-ratelimit-note": SECRET}, err(SECRET)),
                (200, {}, {}),
                (200, {}, {"results": []}),
            ]
        )
        c.get("/notes", {"q": SECRET})
        c.get("/folders")
        c.search_notes({"query": f"find {SECRET}"})
        self.assertEqual(len(c.request_log), 4)
        self.assertEqual(c.request_log[3]["body"], {"query": "find [REDACTED]"})
        blob = json.dumps([c.request_log, c.stats(), c.last_rate_limit])
        self.assertNotIn(SECRET, blob)

    def test_probe_never_leaks_the_key(self):
        responses = [(401, {}, err(f"bad key {SECRET}"))] * 6
        c, _ = client(responses)
        self.assertNotIn(SECRET, json.dumps(c.probe()))


class AttachmentTests(unittest.TestCase):
    SIGNED = "https://files.example.com/a/s.png?X-Amz-Signature=ABCDEF&X-Amz-Expires=300"

    def test_signed_attachment_urls_become_seen_markers(self):
        body = {"id": "n", "attachments": [{"id": "att1", "url": self.SIGNED}, {"id": "att2", "url": self.SIGNED}]}
        c, _ = client([(200, {}, body)])
        data = c.get("/notes/not_1")
        self.assertEqual([a["url"] for a in data["attachments"]], [api.ATTACHMENT_URL_SEEN, api.ATTACHMENT_URL_SEEN])
        self.assertNotIn("X-Amz", json.dumps(data))
        self.assertEqual(c.attachment_urls_seen, 2)
        self.assertEqual(c.stats()["attachment_urls_seen"], 2)

    def test_signed_url_anywhere_and_unsigned_attachment_url_are_scrubbed_but_plain_links_stay(self):
        body = {
            "title": "t",
            "meeting_link": "https://meet.example.com/room",
            "export": {"link": self.SIGNED},
            "screenshots": [{"href": "https://files.example.com/plain.png"}],
        }
        clean, seen = api.scrub_attachment_urls(body)
        self.assertEqual(seen, 2)
        self.assertEqual(clean["meeting_link"], "https://meet.example.com/room")
        self.assertEqual(clean["export"]["link"], api.ATTACHMENT_URL_SEEN)
        self.assertEqual(clean["screenshots"][0]["href"], api.ATTACHMENT_URL_SEEN)
        self.assertIn("X-Amz", json.dumps(body))  # the input is not mutated

    def test_non_json_scalars_pass_through(self):
        self.assertEqual(api.scrub_attachment_urls([1, None, True, "x"]), ([1, None, True, "x"], 0))


class ErrorTests(unittest.TestCase):
    def raised(self, status, body, path="/notes/not_1", params=None, headers=None):
        c, t = client([(status, headers or {}, body)] * 8)
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get(path, params)
        return ctx.exception, t

    def test_401_unauthorized(self):
        e, t = self.raised(401, err("Invalid API key"))
        self.assertEqual((e.code, e.status), ("unauthorized", 401))
        self.assertEqual(e.error["message"], "Invalid API key")
        self.assertEqual(len(t.requests), 1)

    def test_402_and_plan_wording_are_plan_required(self):
        self.assertEqual(self.raised(402, err("Payment required"))[0].code, "plan-required")
        e, _ = self.raised(403, err("Your plan does not include API access"))
        self.assertEqual(e.code, "plan-required")
        self.assertIn("MCP", e.hint)

    def test_403_forbidden_names_the_admin_switch_where_known(self):
        generic, _ = self.raised(403, err("nope"), path="/notes/not_1")
        self.assertEqual(generic.code, "forbidden")
        self.assertIn("admin", generic.hint)
        for path, params in (
            ("/notes/not_1/transcript", None),
            ("/notes/not_1", {"include": "transcript"}),
        ):
            e, _ = self.raised(403, err("nope"), path=path, params=params)
            self.assertEqual(e.code, "forbidden")
            self.assertIn("transcript reading", e.hint, path)
        audit, _ = self.raised(403, err("nope"), path="/audit")
        self.assertEqual(audit.code, "forbidden")
        self.assertIn("Enterprise", audit.hint)

    def test_404_not_found(self):
        e, _ = self.raised(404, err("Note not found"))
        self.assertEqual(e.code, "not-found")

    def test_413_is_transcript_too_large_on_transcript_requests_only(self):
        for path, params in (("/notes/not_1/transcript", None), ("/notes/not_1", {"include": "transcript"})):
            self.assertEqual(self.raised(413, err("big"), path=path, params=params)[0].code, "transcript-too-large")
        self.assertEqual(self.raised(413, err("big"), path="/notes")[0].code, "http-error")

    def test_other_statuses_are_http_error_and_not_retried(self):
        for status in (400, 409, 500, 502, 503):
            e, t = self.raised(status, b"<html>bad</html>")
            self.assertEqual((e.code, e.status), ("http-error", status))
            self.assertEqual(len(t.requests), 1, status)

    def test_classify_error_never_raises_on_odd_input(self):
        self.assertEqual(api.classify_error(403, "/notes", None, None)[0], "forbidden")
        self.assertEqual(api.classify_error(418, "/notes", None, "")[0], "http-error")

    def test_parse_error_shapes(self):
        self.assertEqual(api.parse_error(401, b'{"detail": "Invalid"}')["message"], "Invalid")
        self.assertEqual(api.parse_error(400, {"error": "plain"})["message"], "plain")
        self.assertEqual(api.parse_error(502, b"<html>gateway</html>")["message"], "<html>gateway</html>")
        self.assertEqual(api.parse_error(400, {"code": 12})["code"], "12")
        self.assertIsNone(api.parse_error(400, {"code": True})["code"])

    def test_redirect_status_from_a_transport_is_refused(self):
        for status in (301, 302, 303, 307, 308):
            c, t = client([(status, {"location": "https://evil.example.com/"}, b"")])
            with self.assertRaises(api.GranolaApiError) as ctx:
                c.get("/notes")
            self.assertEqual((ctx.exception.code, ctx.exception.status), ("redirect-refused", status))
            self.assertEqual(len(t.requests), 1)

    def test_network_unreachable_and_timeout_from_urllib(self):
        request = urllib.request.Request(BASE + "/notes")
        cases = (
            (urllib.error.URLError(OSError("refused")), "network-unreachable"),
            (OSError("down"), "network-unreachable"),
            (TimeoutError(), "timeout"),
            (urllib.error.URLError(TimeoutError()), "timeout"),
        )
        for exc, code in cases:
            with mock.patch.object(api._OPENER, "open", side_effect=exc):
                with self.assertRaises(api.GranolaApiError) as ctx:
                    api.urllib_transport(request, 1)
            self.assertEqual(ctx.exception.code, code)

    def test_transport_error_propagates_through_the_client(self):
        c, _ = client([])
        c.transport = mock.Mock(side_effect=api.GranolaApiError("network-unreachable", "URLError"))
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "network-unreachable")

    def test_invalid_and_oversized_responses(self):
        c, _ = client([(200, {}, b"not json")])
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "invalid-json-response")
        c, _ = client([(200, {}, b" " * (api.MAX_RESPONSE_BYTES + 1))])
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "response-too-large")

    def test_empty_body_is_none(self):
        c, _ = client([(200, {}, b"")])
        self.assertIsNone(c.get("/notes"))

    def test_as_dict_shape(self):
        e = api.GranolaApiError("not-found", "h", 404, {"status": 404}, {"state": "x"})
        self.assertEqual(
            e.as_dict(),
            {
                "error": "not-found",
                "http_status": 404,
                "api_error": {"status": 404},
                "hint": "h",
                "rate_limit": {"state": "x"},
            },
        )
        self.assertEqual(api.GranolaApiError("x").as_dict(), {"error": "x"})


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class ThrottleTests(unittest.TestCase):
    def test_burst_of_25_then_five_per_second(self):
        clock = FakeClock()
        throttle = api.Throttle(clock=clock, sleep=clock.sleep)
        self.assertEqual([throttle.acquire() for _ in range(25)], [0.0] * 25)
        self.assertEqual(clock.sleeps, [])
        self.assertAlmostEqual(throttle.acquire(), 0.2)
        self.assertAlmostEqual(throttle.acquire(), 0.2)
        self.assertEqual(throttle.waits, 2)
        self.assertAlmostEqual(throttle.waited_seconds, 0.4)

    def test_bucket_refills_over_time(self):
        clock = FakeClock()
        throttle = api.Throttle(clock=clock, sleep=clock.sleep)
        for _ in range(25):
            throttle.acquire()
        clock.now += 1.0
        self.assertEqual([throttle.acquire() for _ in range(5)], [0.0] * 5)
        self.assertGreater(throttle.acquire(), 0)
        clock.now += 100
        self.assertEqual([throttle.acquire() for _ in range(25)], [0.0] * 25)  # capped at the burst
        self.assertGreater(throttle.acquire(), 0)

    def test_sustained_rate_over_many_requests(self):
        clock = FakeClock()
        throttle = api.Throttle(clock=clock, sleep=clock.sleep)
        for _ in range(75):
            throttle.acquire()
        # 25 free, then 50 at 5/s
        self.assertAlmostEqual(clock.now, 10.0, places=6)

    def test_client_throttles_and_records_waits(self):
        clock = FakeClock()
        throttle = api.Throttle(clock=clock, sleep=clock.sleep)
        c, t = client([(200, {}, {})] * 30, throttle=throttle)
        for _ in range(30):
            c.get("/folders")
        self.assertEqual(len(t.requests), 30)
        self.assertEqual(c.stats()["throttle_waits"], 5)
        self.assertAlmostEqual(c.stats()["throttle_wait_seconds"], 1.0)
        self.assertEqual(sum(1 for e in c.request_log if e["throttle_wait_s"] > 0), 5)

    def test_offline_client_never_throttles(self):
        c = api.Client.from_fixtures(PACK / "fixtures/notes")
        self.assertFalse(c.throttle.enabled)
        self.assertEqual(c.throttle.acquire(), 0.0)

    def test_default_rates_match_the_prd(self):
        self.assertEqual((api.RATE_LIMIT_PER_SECOND, api.RATE_LIMIT_BURST, api.MAX_RETRIES), (5.0, 25, 3))


class RetryTests(unittest.TestCase):
    def test_honours_retry_after_then_succeeds(self):
        sleeps = []
        c, t = client([(429, {"retry-after": "2"}, err("slow")), (200, {}, {"notes": []})], sleeps=sleeps)
        self.assertEqual(c.get("/notes"), {"notes": []})
        self.assertEqual(sleeps, [2.0])
        self.assertEqual(len(t.requests), 2)
        self.assertEqual(c.stats()["rate_limited_responses"], 1)
        self.assertEqual(c.stats()["retry_wait_seconds"], 2.0)
        self.assertEqual([e["attempt"] for e in c.request_log], [0, 1])
        self.assertEqual([e["status"] for e in c.request_log], [429, 200])

    def test_without_retry_after_backs_off_1_2_4_then_rate_limited(self):
        sleeps = []
        c, t = client([(429, {}, err("slow"))] * 10, sleeps=sleeps)
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "rate-limited")
        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(len(t.requests), api.MAX_RETRIES + 1)
        self.assertEqual(sleeps, [1.0, 2.0, 4.0])
        self.assertIn("3 retries", ctx.exception.hint)

    def test_with_retry_after_is_also_bounded_to_three_retries(self):
        sleeps = []
        c, t = client([(429, {"retry-after": "1"}, err("slow"))] * 10, sleeps=sleeps)
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(ctx.exception.code, "rate-limited")
        self.assertEqual(len(t.requests), 4)
        self.assertEqual(sleeps, [1.0, 1.0, 1.0])

    def test_zero_and_cap_values_are_accepted(self):
        for value, expected in (("0", 0.0), ("60", 60.0), ("1.5", 1.5), (" 3 ", 3.0)):
            sleeps = []
            c, t = client([(429, {"retry-after": value}, err("x")), (200, {}, {})], sleeps=sleeps)
            c.get("/notes")
            self.assertEqual(sleeps, [expected], value)
            self.assertEqual(len(t.requests), 2)

    def test_nan_inf_negative_overlong_and_garbage_are_not_retried(self):
        values = [
            "nan",
            "NaN",
            "inf",
            "-inf",
            "Infinity",
            "-Infinity",
            "-1",
            "-0.001",
            "61",
            "3600",
            "1e999",
            "abc",
            "",
            "Wed, 21 Oct 2026 07:28:00 GMT",
        ]
        for value in values:
            sleeps = []
            c, t = client([(429, {"retry-after": value}, err("x"))], sleeps=sleeps)
            with self.assertRaises(api.GranolaApiError, msg=repr(value)) as ctx:
                c.get("/notes")
            self.assertEqual(ctx.exception.code, "rate-limited", value)
            self.assertEqual(len(t.requests), 1, value)
            self.assertEqual(sleeps, [], value)
            self.assertIn("Retry-After", ctx.exception.hint, value)

    def test_retry_after_parser_directly(self):
        for bad in (math.nan, math.inf, -math.inf, -1.0):
            self.assertIsNone(api._retry_after(str(bad), 0)[0])
        self.assertEqual(api._retry_after(None, 0), (1.0, ""))
        self.assertEqual(api._retry_after(None, 2), (4.0, ""))
        self.assertEqual(api._retry_after(None, 30)[0], float(api.MAX_RETRY_AFTER_SECONDS))

    def test_rate_limit_headers_are_kept_on_the_error(self):
        headers = {"retry-after": "999", "x-ratelimit-remaining": "0", "content-type": "x"}
        c, _ = client([(429, headers, err("x"))])
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes")
        self.assertEqual(
            ctx.exception.rate_limit,
            {"state": "observed", "headers": {"retry-after": "999", "x-ratelimit-remaining": "0"}},
        )
        self.assertEqual(api.rate_limit_observation({}), {"state": "no_rate_limit_headers_observed", "headers": {}})

    def test_search_post_is_retried_with_the_same_body(self):
        c, t = client([(429, {"retry-after": "1"}, err("x")), (200, {}, {"results": []})])
        c.search_notes({"query": "q"})
        self.assertEqual([r.data for r in t.requests], [t.requests[0].data] * 2)
        self.assertEqual(json.loads(t.requests[1].data), {"query": "q"})

    def test_each_retry_goes_back_through_the_throttle(self):
        clock = FakeClock()
        throttle = api.Throttle(clock=clock, sleep=clock.sleep)
        c, _ = client([(429, {"retry-after": "0"}, err("x"))] + [(200, {}, {})] * 30, throttle=throttle)
        for _ in range(26):
            c.get("/folders")
        self.assertEqual(c.request_count, 27)  # 26 calls plus one retry
        self.assertEqual(throttle.waits, 2)  # 27 requests: the 26th and 27th wait for a token


class _Recorder(http.server.BaseHTTPRequestHandler):
    hits: list = []
    redirect_code = 302
    target = "/elsewhere"

    def _handle(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        type(self).hits.append((self.command, self.path, self.headers.get("Authorization")))
        if self.path.endswith("/start") or self.path == "/v1/notes/search":
            self.send_response(type(self).redirect_code)
            self.send_header("Location", type(self).target)
            self.end_headers()
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

    do_GET = do_POST = _handle  # noqa: N815

    def log_message(self, *args):
        pass


@contextmanager
def recording_server(redirect_code=302, target="/elsewhere"):
    handler = type("Handler", (_Recorder,), {"hits": [], "redirect_code": redirect_code, "target": target})
    server = http.server.HTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, handler.hits
    finally:
        server.shutdown()
        server.server_close()


class RedirectTests(unittest.TestCase):
    """A 30x must never be followed: urllib would resend Authorization to the new URL."""

    def test_get_redirect_stops_at_the_first_path(self):
        for code in (301, 302, 303, 307, 308):
            with recording_server(code) as (server, hits):
                url = f"http://127.0.0.1:{server.server_port}/v1/start"
                request = urllib.request.Request(url, headers={"Authorization": f"Bearer {SECRET}"}, method="GET")
                with self.assertRaises(api.GranolaApiError, msg=str(code)) as ctx:
                    api.urllib_transport(request, 5)
                self.assertEqual(ctx.exception.code, "redirect-refused")
                self.assertEqual(ctx.exception.status, code)
                self.assertEqual([(m, p) for m, p, _ in hits], [("GET", "/v1/start")], code)
                self.assertNotIn(SECRET, json.dumps(ctx.exception.as_dict()))

    def test_post_search_redirect_stops_at_the_first_path(self):
        for code in (301, 302, 307, 308):
            with recording_server(code) as (server, hits):
                url = f"http://127.0.0.1:{server.server_port}/v1/notes/search"
                request = urllib.request.Request(
                    url, data=b'{"query":"q"}', headers={"Authorization": f"Bearer {SECRET}"}, method="POST"
                )
                with self.assertRaises(api.GranolaApiError, msg=str(code)) as ctx:
                    api.urllib_transport(request, 5)
                self.assertEqual(ctx.exception.code, "redirect-refused")
                self.assertEqual([(m, p) for m, p, _ in hits], [("POST", "/v1/notes/search")], code)

    def test_cross_origin_redirect_never_reaches_the_other_server(self):
        with recording_server() as (other, other_hits):
            target = f"http://127.0.0.1:{other.server_port}/stolen"
            with recording_server(302, target) as (server, hits):
                request = urllib.request.Request(
                    f"http://127.0.0.1:{server.server_port}/v1/start",
                    headers={"Authorization": f"Bearer {SECRET}"},
                    method="GET",
                )
                with self.assertRaises(api.GranolaApiError) as ctx:
                    api.urllib_transport(request, 5)
                self.assertEqual(ctx.exception.code, "redirect-refused")
                self.assertEqual(len(hits), 1)
                self.assertEqual(other_hits, [])

    def test_a_plain_200_still_works_through_the_real_transport(self):
        with recording_server() as (server, hits):
            request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/v1/ok", method="GET")
            status, headers, body = api.urllib_transport(request, 5)
            self.assertEqual((status, json.loads(body)), (200, {}))
            self.assertIsInstance(headers, dict)
            self.assertEqual(len(hits), 1)

    def test_http_error_bodies_come_back_as_status_and_body(self):
        class NotFound(_Recorder):
            hits: list = []

            def _handle(self):
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b'{"error": {"message": "gone"}}')

            do_GET = do_POST = _handle  # noqa: N815

        server = http.server.HTTPServer(("127.0.0.1", 0), NotFound)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/v1/notes/x", method="GET")
            status, _headers, body = api.urllib_transport(request, 5)
            self.assertEqual(status, 404)
            self.assertIn(b"gone", body)
        finally:
            server.shutdown()
            server.server_close()


class FixtureTests(unittest.TestCase):
    def test_fixture_name_rules(self):
        self.assertEqual(api.fixture_name("/notes"), "notes.json")
        self.assertEqual(api.fixture_name("/notes", {"cursor": "c2"}), "notes@cursor=c2.json")
        self.assertEqual(api.fixture_name("/notes", {"page_size": 2, "cursor": "c"}), "notes@cursor=c&page_size=2.json")
        self.assertEqual(api.fixture_name("/notes/not_1/transcript"), "notes__not_1__transcript.json")
        self.assertEqual(
            api.fixture_name("/notes/not_1", {"include": "transcript"}), "notes__not_1@include=transcript.json"
        )
        self.assertEqual(
            api.fixture_name("/notes/search", method="POST", body={"query": "Pilot  Plan!"}),
            "post__notes__search@query=pilot-plan.json",
        )
        self.assertEqual(api.fixture_name("/notes/search", method="POST", body={}), "post__notes__search.json")

    def test_candidates_go_from_specific_to_bare(self):
        self.assertEqual(
            api.fixture_candidates("/notes", {"cursor": "c2", "folder_id": "f"}),
            ["notes@cursor=c2&folder_id=f.json", "notes@cursor=c2.json", "notes.json"],
        )
        self.assertEqual(api.fixture_candidates("/notes"), ["notes.json"])
        self.assertEqual(
            api.fixture_candidates("/notes/search", method="POST", body={"query": "x"}),
            ["post__notes__search@query=x.json", "post__notes__search.json"],
        )

    def test_offline_client_walks_the_notes_fixture_and_needs_no_key(self):
        c = api.Client.from_fixtures(PACK / "fixtures/notes")
        self.assertNotIn("Authorization", c._headers("GET", "/notes"))
        items, complete = c.list_all("/notes", page_size=6)
        self.assertTrue(complete)
        self.assertEqual(len(items), 11)
        self.assertNotIn("not_SYN12nosummary", {i["id"] for i in items})
        note = c.get("/notes/not_SYN06hollin", {"include": "transcript"})
        self.assertEqual(len(note["transcript"]), 9)
        self.assertEqual(c.get("/notes/not_SYN12nosummary")["summary_text"], None)
        self.assertEqual(len(c.get("/notes/not_SYN06hollin/transcript")["segments"]), 9)
        self.assertEqual(len(api.list_items(c.get("/folders"))), 2)
        self.assertEqual(c.search_notes({"query": "pilot"})["results"][0]["note_id"], "not_SYN01kickoff")
        hits = c.search_transcripts({"query": "warehouse"})["results"]
        self.assertIn("not_SYN12nosummary", {h["note_id"] for h in hits})
        self.assertEqual(c.stats()["throttle_waits"], 0)

    def test_attachment_url_in_the_fixture_is_seen_not_returned(self):
        c = api.Client.from_fixtures(PACK / "fixtures/notes")
        for params in (None, {"include": "transcript"}):
            before = c.attachment_urls_seen
            data = c.get("/notes/not_SYN08readout", params)
            self.assertEqual(c.attachment_urls_seen, before + 1)
            self.assertNotIn("X-Amz", json.dumps(data))
            self.assertEqual(data["attachments"][0]["url"], api.ATTACHMENT_URL_SEEN)

    def test_error_fixtures_map_to_the_named_errors(self):
        expected = {
            "/notes/err-401": "unauthorized",
            "/notes/err-403": "forbidden",
            "/notes/err-403/transcript": "forbidden",
            "/notes/err-plan": "plan-required",
            "/notes/err-404": "not-found",
            "/notes/err-413/transcript": "transcript-too-large",
            "/notes/err-429-retry": "rate-limited",
            "/notes/err-429-bare": "rate-limited",
        }
        for path, code in expected.items():
            c = api.Client.from_fixtures(PACK / "fixtures/errors")
            with self.assertRaises(api.GranolaApiError, msg=path) as ctx:
                c.get(path)
            self.assertEqual(ctx.exception.code, code, path)
        c = api.Client.from_fixtures(PACK / "fixtures/errors")
        with self.assertRaises(api.GranolaApiError) as ctx:
            c.get("/notes/err-403/transcript")
        self.assertIn("transcript reading", ctx.exception.hint)

    def test_429_fixtures_with_and_without_retry_after(self):
        c = api.Client.from_fixtures(PACK / "fixtures/errors")
        with self.assertRaises(api.GranolaApiError):
            c.get("/notes/err-429-retry")
        self.assertEqual((c.request_count, c.retry_waits), (4, [1.0, 1.0, 1.0]))
        c = api.Client.from_fixtures(PACK / "fixtures/errors")
        with self.assertRaises(api.GranolaApiError):
            c.get("/notes/err-429-bare")
        self.assertEqual((c.request_count, c.retry_waits), (4, [1.0, 2.0, 4.0]))

    def test_missing_invalid_and_redirect_captures(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            c = api.Client.from_fixtures(root)
            with self.assertRaises(api.GranolaApiError) as ctx:
                c.get("/folders")
            self.assertEqual((ctx.exception.code, ctx.exception.hint), ("fixture-missing", "folders.json"))
            (root / "spaces.json").write_text("{not json")
            with self.assertRaises(api.GranolaApiError) as ctx:
                c.get("/spaces")
            self.assertEqual(ctx.exception.code, "fixture-invalid-json")
            (root / "audit.json").write_text(json.dumps({"__capture__": {"status": 302, "body": {}}}))
            with self.assertRaises(api.GranolaApiError) as ctx:
                c.get("/audit")
            self.assertEqual(ctx.exception.code, "redirect-refused")
        with self.assertRaises(api.GranolaApiError) as ctx:
            api.Client.from_fixtures(Path(folder) / "absent")
        self.assertEqual(ctx.exception.code, "fixture-dir-missing")

    def test_post_fixture_falls_back_to_the_bare_capture(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "post__notes__search.json").write_text(json.dumps({"results": [1]}))
            c = api.Client.from_fixtures(folder)
            self.assertEqual(c.search_notes({"query": "anything"}), {"results": [1]})


class PaginationTests(unittest.TestCase):
    def test_cursor_walk_with_both_spellings(self):
        c, t = client(
            [
                (200, {}, {"notes": [1, 2], "hasMore": True, "cursor": "c2"}),
                (200, {}, {"notes": [3], "has_more": True, "next_cursor": "c3"}),
                (200, {}, {"notes": [4], "hasMore": False, "cursor": None}),
            ]
        )
        items, complete = c.list_all("/notes", {"folder_id": "f1"}, page_size=2)
        self.assertEqual((items, complete), ([1, 2, 3, 4], True))
        self.assertIn("page_size=2", t.requests[0].full_url)
        self.assertIn("folder_id=f1", t.requests[2].full_url)
        self.assertIn("cursor=c3", t.requests[2].full_url)

    def test_single_page_without_cursor_is_complete(self):
        c, t = client([(200, {}, {"notes": [1]})])
        pages, complete = c.pages("/notes")
        self.assertTrue(complete)
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["request"], {})

    def test_max_pages_loop_and_missing_cursor_report_incomplete(self):
        c, _ = client([(200, {}, {"notes": [1], "hasMore": True, "cursor": f"c{i}"}) for i in range(5)])
        self.assertEqual(c.pages("/notes", max_pages=2)[1], False)
        c, t = client([(200, {}, {"notes": [1], "hasMore": True, "cursor": "same"})] * 5)
        pages, complete = c.pages("/notes")
        self.assertFalse(complete)
        self.assertEqual(len(pages), 2)
        c, _ = client([(200, {}, {"notes": [1], "hasMore": True})])
        self.assertFalse(c.pages("/notes")[1])

    def test_list_items_and_next_cursor_helpers(self):
        self.assertEqual(api.list_items([1]), [1])
        self.assertEqual(api.list_items({"events": [2]}), [2])
        self.assertEqual(api.list_items({"x": 1}), [])
        self.assertEqual(api.list_items(None), [])
        self.assertEqual(api.next_cursor("x"), (False, ""))
        self.assertEqual(api.next_cursor({"cursor": "z"}), (True, "z"))


class ProbeTests(unittest.TestCase):
    def test_all_scopes_answer(self):
        c, t = client([(200, {}, {})] * 6)
        probe = c.probe()
        self.assertTrue(probe["ok"])
        self.assertEqual(len(t.requests), 6)
        self.assertEqual(probe["answered"], list(api.PROBE_SCOPES))
        self.assertEqual(probe["key_type"], "notes+enterprise-admin")
        self.assertEqual(probe["missing"], [])
        self.assertTrue(probe["key_present"])

    def test_notes_key_without_enterprise_scopes_names_each_missing_piece(self):
        c, _ = client(
            [(200, {}, {})] * 3 + [(403, {}, err("no")), (403, {}, err("no")), (403, {}, err("no"))],
        )
        probe = c.probe()
        self.assertTrue(probe["ok"])
        self.assertTrue(probe["key_type"].startswith("notes"))
        by_scope = {m["scope"]: m for m in probe["missing"]}
        self.assertEqual(set(by_scope), {"audit", "analytics", "legal-holds"})
        for entry in by_scope.values():
            self.assertEqual(entry["state"], "forbidden")
            self.assertIn("Enterprise", entry["missing"])

    def test_enterprise_only_key(self):
        c, _ = client([(403, {}, err("no"))] * 3 + [(200, {}, {})] * 3)
        probe = c.probe()
        self.assertTrue(probe["key_type"].startswith("enterprise-admin"))
        self.assertIn("admin", probe["scopes"]["notes"]["missing"])

    def test_unauthorized_names_the_key_and_plan(self):
        c, _ = client([(401, {}, err("bad"))] * 6)
        probe = c.probe()
        self.assertFalse(probe["ok"])
        self.assertEqual(probe["key_type"], "none-answered")
        self.assertEqual({v["state"] for v in probe["scopes"].values()}, {"unauthorized"})
        self.assertIn("GRANOLA_API_KEY", probe["scopes"]["notes"]["missing"])
        self.assertIn("Business or Enterprise", probe["scopes"]["notes"]["missing"])

    def test_plan_required_points_basic_users_to_mcp(self):
        c, _ = client([(402, {}, err("plan"))] * 6)
        probe = c.probe(scopes=("notes", "audit"))
        self.assertIn("MCP", probe["scopes"]["notes"]["missing"])
        self.assertIn("Enterprise plan", probe["scopes"]["audit"]["missing"])

    def test_missing_key_makes_no_request_and_does_not_raise(self):
        c, t = client([], env={"GRANOLA_API_KEY": ""})
        probe = c.probe()
        self.assertFalse(probe["ok"])
        self.assertFalse(probe["key_present"])
        self.assertEqual(t.requests, [])
        self.assertEqual({v["state"] for v in probe["scopes"].values()}, {"missing-api-key"})
        self.assertIn("set GRANOLA_API_KEY", probe["scopes"]["notes"]["missing"])

    def test_rate_limit_and_network_failures_are_reported_not_raised(self):
        c, _ = client([(429, {"retry-after": "999"}, err("x")), (404, {}, err("x"))])
        probe = c.probe(scopes=("notes", "audit"))
        self.assertEqual(probe["scopes"]["notes"]["state"], "rate-limited")
        self.assertIn("could not be checked", probe["scopes"]["notes"]["missing"])
        self.assertEqual(probe["scopes"]["audit"]["state"], "not-found")
        self.assertIn("Enterprise only", probe["scopes"]["audit"]["missing"])

    def test_scoped_probe_and_unknown_scope(self):
        c, t = client([(200, {}, {})])
        probe = c.probe(scopes=("notes",))
        self.assertEqual((len(t.requests), probe["answered"]), (1, ["notes"]))
        self.assertIn("page_size=1", t.requests[0].full_url)
        with self.assertRaises(api.GranolaApiError):
            c.probe(scopes=("webhooks",))

    def test_offline_probe_against_fixtures(self):
        notes = api.Client.from_fixtures(PACK / "fixtures/notes").probe()
        self.assertTrue(notes["ok"] and notes["offline"])
        self.assertEqual(notes["answered"], ["notes", "folders", "spaces"])
        self.assertEqual(notes["scopes"]["audit"]["state"], "fixture-missing")
        audit = api.Client.from_fixtures(PACK / "fixtures/audit").probe()
        self.assertEqual(audit["answered"], ["audit"])
        self.assertTrue(audit["key_type"].startswith("enterprise-admin"))


class EmitErrorTests(unittest.TestCase):
    def test_emit_error_prints_json_and_returns_2(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = api.emit_error(api.GranolaApiError("not-found", "hint", 404))
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(buffer.getvalue()), {"error": "not-found", "hint": "hint", "http_status": 404})

    def test_path_segment_and_base_host(self):
        self.assertEqual(api.path_segment("a/b c"), "a%2Fb%20c")
        self.assertEqual(api.base_host(api.Config()), "public-api.granola.ai")

    def test_module_has_no_write_function(self):
        names = [n for n in dir(api) if not n.startswith("_")]
        for forbidden in ("delete", "import_transcript", "create_legal_hold", "execute", "put", "patch"):
            self.assertFalse([n for n in names if forbidden in n.lower()], forbidden)


if __name__ == "__main__":
    unittest.main()
