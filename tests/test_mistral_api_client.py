"""Offline tests for the Mistral pack's shared read-only API client. All data is SYNTHETIC."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack"
SPEC = importlib.util.spec_from_file_location("mistral_api", PACK / "shared/mistral_api.py")
api = importlib.util.module_from_spec(SPEC)
sys.modules["mistral_api"] = api
SPEC.loader.exec_module(api)

SECRET = "SYNTHETIC-KEY-standard-canary-0001"
ADMIN_SECRET = "SYNTHETIC-KEY-admin-canary-0002"
ENV = {"MISTRAL_API_KEY": SECRET}


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        status, headers, body = self.responses.pop(0)
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        return status, headers, raw


def client(responses, env=None, sleeps=None):
    transport = FakeTransport(responses)
    sleeper = sleeps.append if sleeps is not None else (lambda s: None)
    return api.Client(api.Config.from_env(env or ENV), transport=transport, sleep=sleeper), transport


def err(status, code, etype, message):
    return {"object": "error", "message": message, "type": etype, "param": None, "code": code}


class ConfigTests(unittest.TestCase):
    def test_default_base_url_and_repr_hides_keys(self):
        config = api.Config.from_env(dict(ENV, MISTRAL_ADMIN_API_KEY=ADMIN_SECRET))
        self.assertEqual(config.base_url, "https://api.mistral.ai")
        self.assertNotIn(SECRET, repr(config))
        self.assertNotIn(ADMIN_SECRET, repr(config))

    def test_regional_hosts_allowed_others_refused(self):
        for host in ("https://api.eu.mistral.ai", "https://api.us.mistral.ai/"):
            api.Config.from_env(dict(ENV, MISTRAL_BASE_URL=host))
        cases = {
            "http://api.mistral.ai": "insecure_base_url",
            "https://evil.example.com": "host_not_allowed",
            "https://api.mistral.ai.evil.example": "host_not_allowed",
            "https://user:pw@api.mistral.ai": "invalid_base_url",
            "https://api.mistral.ai/v1": "invalid_base_url",
        }
        for url, code in cases.items():
            with self.assertRaises(api.MistralApiError) as ctx:
                api.Config.from_env(dict(ENV, MISTRAL_BASE_URL=url))
            self.assertEqual(ctx.exception.code, code, url)

    def test_missing_key_named_without_request(self):
        c, t = client([], env={"MISTRAL_API_KEY": ""})
        with self.assertRaises(api.MistralApiError) as ctx:
            c.get("/v1/models")
        self.assertEqual(ctx.exception.code, "missing_api_key")
        self.assertEqual(t.requests, [])


class GetOnlyTests(unittest.TestCase):
    def test_non_get_methods_refused_before_any_request(self):
        c, t = client([])
        for method in ("POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "post"):
            with self.assertRaises(api.MistralApiError) as ctx:
                c.request(method, "/v1/batch/jobs")
            self.assertEqual(ctx.exception.code, "method_not_allowed")
        self.assertEqual(t.requests, [])

    def test_transports_refuse_non_get(self):
        import urllib.request

        request = urllib.request.Request("https://api.mistral.ai/v1/models", method="POST", data=b"{}")
        with self.assertRaises(api.MistralApiError) as ctx:
            api.urllib_transport(request, 1)
        self.assertEqual(ctx.exception.code, "method_not_allowed")
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(api.MistralApiError) as ctx:
                api.fixture_transport(folder)(request, 1)
        self.assertEqual(ctx.exception.code, "method_not_allowed")

    def test_requests_sent_are_get_with_bearer(self):
        c, t = client([(200, {}, {"object": "list", "data": []})])
        c.get("/v1/models")
        self.assertEqual(t.requests[0].get_method(), "GET")
        self.assertEqual(t.requests[0].get_header("Authorization"), f"Bearer {SECRET}")
        self.assertIsNone(t.requests[0].data)

    def test_write_and_inference_paths_refused(self):
        c, t = client([])
        for path in (
            "/v1/chat/completions",
            "/v1/embeddings",
            "/v1/ocr",
            "/v1/api-keys/self-revoke",
            "/v1/files/abc/content",
            "/v1/batch/jobs/abc/cancel",
            "/v1/models/../admin/users",
            "/v1/admin/workspaces",
            "/v1/models?x=1",
        ):
            with self.assertRaises(api.MistralApiError) as ctx:
                c.get(path)
            self.assertEqual(ctx.exception.code, "path_not_allowed", path)
        self.assertEqual(t.requests, [])

    def test_admin_paths_use_x_api_key_only(self):
        env = dict(ENV, MISTRAL_ADMIN_API_KEY=ADMIN_SECRET)
        c, t = client([(200, {}, {"currency": "USD"})], env=env)
        c.get("/v1/admin/usage", {"month": 11, "year": 2026})
        sent = t.requests[0]
        self.assertEqual(sent.get_header("X-api-key"), ADMIN_SECRET)
        self.assertIsNone(sent.get_header("Authorization"))
        self.assertIn("month=11", sent.full_url)

    def test_admin_key_absent_is_named(self):
        c, t = client([])
        with self.assertRaises(api.MistralApiError) as ctx:
            c.get("/v1/admin/usage")
        self.assertEqual(ctx.exception.code, "enterprise_admin_key_absent")
        self.assertEqual(t.requests, [])

    def test_status_json_is_unauthenticated(self):
        c, t = client([(200, {}, {"status": {"description": "All Systems Operational"}})])
        c.get_status("summary")
        self.assertEqual(t.requests[0].full_url, "https://status.mistral.ai/api/v2/summary.json")
        self.assertIsNone(t.requests[0].get_header("Authorization"))
        with self.assertRaises(api.MistralApiError):
            c.get_status("components")


class RedactionTests(unittest.TestCase):
    def test_redact_patterns(self):
        text = (
            f"Bearer abc.def-123 x-api-key: {ADMIN_SECRET} api_key=zzzz "
            "token=qqq " + "A" * 40 + " Invalid model: codestral-2508"
        )
        out = api.redact(text, (SECRET,))
        self.assertNotIn("abc.def-123", out)
        self.assertNotIn(ADMIN_SECRET, out)
        self.assertNotIn("zzzz", out)
        self.assertNotIn("qqq", out)
        self.assertNotIn("A" * 40, out)
        self.assertIn("codestral-2508", out)

    def test_redact_bounds_length(self):
        self.assertLessEqual(len(api.redact("x " * 1000)), api.MAX_MESSAGE_CHARS + 20)

    def test_echoed_key_in_error_body_never_surfaces(self):
        body = err(400, "1500", "invalid_model", f"Invalid model: m (key {SECRET})")
        c, _ = client([(400, {}, body)])
        with self.assertRaises(api.MistralApiError) as ctx:
            c.get("/v1/models/m")
        dumped = json.dumps(ctx.exception.as_dict())
        self.assertNotIn(SECRET, dumped)
        self.assertNotIn("standard-canary", dumped)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(api.emit_error(ctx.exception), 2)
        self.assertNotIn(SECRET, buffer.getvalue())


class ErrorParsingTests(unittest.TestCase):
    def test_invalid_model_1500(self):
        c, _ = client([(400, {}, err(400, "1500", "invalid_model", "Invalid model: codestral-2508"))])
        with self.assertRaises(api.MistralApiError) as ctx:
            c.get("/v1/models/codestral-2508")
        e = ctx.exception
        self.assertEqual(e.code, "invalid_model")
        self.assertEqual(e.status, 400)
        self.assertEqual(
            e.error,
            {"status": 400, "code": "1500", "type": "invalid_model", "message": "Invalid model: codestral-2508"},
        )
        self.assertIsInstance(e.error["code"], str)

    def test_api_key_spend_limit_2313(self):
        body = err(402, "2313", "billing_spend_limit_api_key", "API key spending limit reached; resets 2026-12-01")
        c, _ = client([(402, {}, body)])
        with self.assertRaises(api.MistralApiError) as ctx:
            c.get("/v1/models")
        e = ctx.exception
        self.assertEqual(e.code, "spend_limit_api_key")
        self.assertEqual(e.error["code"], "2313")
        self.assertEqual(e.error["type"], "billing_spend_limit_api_key")
        self.assertIn("api_key", e.hint)

    def test_no_api_budget_2314_and_inactive_2305(self):
        self.assertEqual(api.classify_error(402, "2314")["name"], "no_api_budget")
        self.assertEqual(api.classify_error(403, "2305")["name"], "organization_inactive")
        self.assertEqual(api.classify_error(402, "2306")["name"], "organization_has_no_plan")
        self.assertEqual(api.classify_error(403, "2306")["name"], "api_tier_pending")

    def test_spend_scope_map(self):
        scopes = {c: api.classify_error(402, c)["spend_limit_scope"] for c in ("2309", "2310", "2311", "2312", "2313")}
        self.assertEqual(
            scopes,
            {"2309": "organization", "2310": "workspace", "2311": "user_group", "2312": "user", "2313": "api_key"},
        )

    def test_own_limit_vs_capacity(self):
        self.assertEqual(api.classify_error(429, "1300")["name"], "rate_limited_own_limit")
        self.assertEqual(api.classify_error(429, "3505")["name"], "backend_out_of_capacity")
        self.assertEqual(api.classify_error(503, "3801")["name"], "backend_out_of_capacity")
        free = api.classify_error(429, "1300", {"X-RateLimit-Limit-Req-Minute": "0"})
        self.assertEqual(free["name"], "free_mode_no_api_budget")

    def test_401_detail_body_has_no_code(self):
        parsed = api.parse_error(401, b'{"detail": "Invalid API Key"}')
        self.assertEqual(parsed, {"status": 401, "code": None, "type": None, "message": "Invalid API Key"})
        self.assertEqual(api.classify_error(401, None)["name"], "invalid_api_key")

    def test_numeric_code_and_openai_wrapper_and_junk(self):
        self.assertEqual(api.parse_error(400, {"code": 3730, "message": "m"})["code"], "3730")
        wrapped = api.parse_error(429, {"error": {"code": "1300", "type": "rate_limited", "message": "slow"}})
        self.assertEqual((wrapped["code"], wrapped["type"]), ("1300", "rate_limited"))
        junk = api.parse_error(502, b"<html>bad gateway</html>")
        self.assertEqual(junk["code"], None)
        self.assertIn("bad gateway", junk["message"])
        self.assertEqual(api.parse_error(422, {"detail": [{"msg": "field required"}]})["message"], "field required")

    def test_undocumented_codes_fall_back_by_status(self):
        self.assertEqual(
            api.classify_error(400, "3740"), {"name": "bad_request", "meaning": "request rejected", "documented": False}
        )
        self.assertEqual(api.classify_error(504, None)["name"], "server_error")
        self.assertEqual(api.classify_error(418, None)["name"], "http_error")


class RetryTests(unittest.TestCase):
    def test_honours_retry_after_then_succeeds(self):
        sleeps = []
        c, t = client(
            [(429, {"retry-after": "2"}, err(429, "1300", "rate_limited", "x")), (200, {}, {"data": []})], sleeps=sleeps
        )
        c.get("/v1/models")
        self.assertEqual(sleeps, [2.0])
        self.assertEqual(len(t.requests), 2)

    def test_retries_are_bounded(self):
        sleeps = []
        responses = [(503, {}, err(503, "3505", "internal_server_error", "cap"))] * (api.MAX_RETRIES + 5)
        c, t = client(responses, sleeps=sleeps)
        with self.assertRaises(api.MistralApiError) as ctx:
            c.get("/v1/models")
        self.assertEqual(ctx.exception.code, "backend_out_of_capacity")
        self.assertEqual(len(t.requests), api.MAX_RETRIES + 1)
        self.assertEqual(sleeps, [1.0, 2.0, 4.0])

    def test_gives_up_on_long_or_bad_retry_after(self):
        for value in ("3600", "-1", "Wed, 21 Oct 2026 07:28:00 GMT"):
            c, t = client([(429, {"retry-after": value}, err(429, "1300", "rate_limited", "x"))])
            with self.assertRaises(api.MistralApiError) as ctx:
                c.get("/v1/models")
            self.assertEqual(ctx.exception.code, "rate_limited_own_limit")
            self.assertEqual(len(t.requests), 1, value)

    def test_free_mode_429_not_retried(self):
        headers = {"x-ratelimit-limit-req-minute": "0", "retry-after": "1"}
        c, t = client([(429, headers, err(429, "1300", "rate_limited", "x"))])
        with self.assertRaises(api.MistralApiError) as ctx:
            c.get("/v1/models")
        self.assertEqual(ctx.exception.code, "free_mode_no_api_budget")
        self.assertEqual(len(t.requests), 1)
        self.assertEqual(ctx.exception.rate_limit["headers"]["x-ratelimit-limit-req-minute"], "0")

    def test_client_errors_not_retried(self):
        c, t = client([(402, {}, err(402, "2314", "billing_no_api_budget_configured", "sub"))])
        with self.assertRaises(api.MistralApiError):
            c.get("/v1/models")
        self.assertEqual(len(t.requests), 1)


class RateLimitObservationTests(unittest.TestCase):
    def test_observed_and_absent_states(self):
        c, _ = client([(200, {"X-RateLimit-Remaining-Tokens-Minute": "100", "Content-Type": "x"}, {"data": []})])
        response = c.get_response("/v1/models")
        self.assertEqual(
            response.rate_limit, {"state": "observed", "headers": {"x-ratelimit-remaining-tokens-minute": "100"}}
        )
        self.assertEqual(api.rate_limit_observation({}), {"state": "no_rate_limit_headers_observed", "headers": {}})


class PaginationTests(unittest.TestCase):
    def test_pages_stop_on_total(self):
        c, t = client([(200, {}, {"data": [1, 2], "total": 4}), (200, {}, {"data": [3, 4], "total": 4})])
        items, complete = c.list_all("/v1/batch/jobs", {"status": "RUNNING"}, page_size=2)
        self.assertTrue(complete)
        self.assertEqual(items, [1, 2, 3, 4])
        self.assertIn("page=0", t.requests[0].full_url)
        self.assertIn("page=1", t.requests[1].full_url)
        self.assertIn("page_size=2", t.requests[1].full_url)
        self.assertIn("status=RUNNING", t.requests[1].full_url)

    def test_short_page_ends_walk(self):
        c, t = client([(200, {}, {"data": [1]})])
        pages, complete = c.pages("/v1/files", page_size=100)
        self.assertTrue(complete)
        self.assertEqual(len(t.requests), 1)
        self.assertEqual(pages[0]["request"], {"page": 0, "page_size": 100})

    def test_has_more_false_ends_walk(self):
        c, _ = client([(200, {}, {"data": [1, 2], "pagination": {"has_more": False}})])
        _, complete = c.pages("/v1/libraries/lib1/documents", page_size=2)
        self.assertTrue(complete)

    def test_max_pages_reports_truncation(self):
        c, _ = client([(200, {}, {"data": [1, 2]})])
        pages, complete = c.pages("/v1/files", page_size=2, max_pages=1)
        self.assertFalse(complete)
        self.assertEqual(len(pages), 1)


class OfflineModeTests(unittest.TestCase):
    def test_fixture_reads_need_no_key_and_send_none(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "v1__models.json").write_text(
                json.dumps({"data": [{"id": "mistral-small-latest"}], "_note": "SYNTHETIC"})
            )
            (root / "v1__files@page=0&page_size=100.json").write_text(json.dumps({"data": [{"id": "f1"}], "total": 1}))
            (root / "status-summary.json").write_text(json.dumps({"status": {"indicator": "none"}}))
            c = api.Client.from_fixtures(root)
            self.assertEqual(c.get("/v1/models")["data"][0]["id"], "mistral-small-latest")
            self.assertEqual(c.list_all("/v1/files"), ([{"id": "f1"}], True))
            self.assertEqual(c.get_status("summary")["status"]["indicator"], "none")
            probe = c.probe()
            self.assertTrue(probe["ok"])
            self.assertTrue(probe["offline"])
            self.assertEqual(probe["standard"]["model_count"], 1)
            self.assertEqual(probe["standard"]["rate_limit"]["state"], "no_rate_limit_headers_observed")

    def test_capture_envelope_goes_through_error_handling(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            capture = {
                "__capture__": {
                    "status": 402,
                    "headers": {"X-RateLimit-Limit-Req-Minute": "0"},
                    "body": err(
                        402, "2314", "billing_no_api_budget_configured", "You need a subscription to access this API"
                    ),
                }
            }
            (root / "v1__models.json").write_text(json.dumps(capture))
            c = api.Client.from_fixtures(root)
            probe = c.probe(admin_path="/v1/admin/usage")
            self.assertFalse(probe["ok"])
            self.assertEqual(probe["standard"]["state"], "no_api_budget")
            self.assertEqual(probe["standard"]["api_error"]["code"], "2314")
            self.assertEqual(probe["admin"]["state"], "fixture_missing")

    def test_fixture_missing_and_bad_dir(self):
        with tempfile.TemporaryDirectory() as folder:
            c = api.Client.from_fixtures(folder)
            with self.assertRaises(api.MistralApiError) as ctx:
                c.get("/v1/batch/jobs")
            self.assertEqual(ctx.exception.code, "fixture_missing")
        with self.assertRaises(api.MistralApiError) as ctx:
            api.Client.from_fixtures(Path(folder) / "absent")
        self.assertEqual(ctx.exception.code, "fixture_dir_missing")

    def test_fixture_name(self):
        self.assertEqual(
            api.fixture_name("/v1/batch/jobs", {"page_size": 2, "page": 0}), "v1__batch__jobs@page=0&page_size=2.json"
        )
        self.assertEqual(api.fixture_name("/api/v2/incidents.json"), "status-incidents.json")


class ProbeTests(unittest.TestCase):
    def test_probe_names_missing_key_without_raising(self):
        c, _ = client([], env={"MISTRAL_API_KEY": ""})
        probe = c.probe(admin_path="/v1/admin/users")
        self.assertEqual(probe["standard"]["state"], "missing_api_key")
        self.assertEqual(probe["admin"]["state"], "enterprise_admin_key_absent")
        self.assertFalse(probe["ok"])

    def test_probe_admin_without_access(self):
        env = dict(ENV, MISTRAL_ADMIN_API_KEY=ADMIN_SECRET)
        c, _ = client([(200, {}, {"data": []}), (403, {}, {"detail": "Forbidden"})], env=env)
        probe = c.probe(admin_path="/v1/admin/usage", admin_params={"month": 12, "year": 2026})
        self.assertTrue(probe["ok"])
        self.assertEqual(probe["admin"]["state"], "admin_key_without_access")
        self.assertNotIn(ADMIN_SECRET, json.dumps(probe))

    def test_probe_rejects_non_admin_admin_path(self):
        c, _ = client([(200, {}, {"data": []})])
        with self.assertRaises(api.MistralApiError):
            c.probe(admin_path="/v1/files")


if __name__ == "__main__":
    unittest.main()


def test_live_transport_refuses_redirects_so_keys_never_follow():
    """A 30x from the API must not be followed: urllib would resend Authorization to the new host."""
    import http.server
    import threading
    import urllib.request

    import pytest

    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            hits.append((self.path, self.headers.get("Authorization")))
            if self.path == "/start":
                self.send_response(302)
                self.send_header("Location", "/elsewhere")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/start"
        request = urllib.request.Request(url, headers={"Authorization": "Bearer SYNTHETIC-KEY-x"}, method="GET")
        with pytest.raises(api.MistralApiError) as caught:
            api.urllib_transport(request, 5)
        assert caught.value.code == "redirect_refused"
        assert [path for path, _ in hits] == ["/start"]
    finally:
        server.shutdown()
