"""Offline tests for the Langfuse pack's shared read-only API client."""

from __future__ import annotations

import base64
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "plugins/saas-packs/langfuse-pack"
SPEC = importlib.util.spec_from_file_location("langfuse_api", PACK / "shared/langfuse_api.py")
api = importlib.util.module_from_spec(SPEC)
sys.modules["langfuse_api"] = api
SPEC.loader.exec_module(api)

SECRET = "sk-lf-secret-canary"
ENV = {
    "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-public",
    "LANGFUSE_SECRET_KEY": SECRET,
}


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        status, headers, body = self.responses.pop(0)
        return status, headers, json.dumps(body).encode() if not isinstance(body, bytes) else body


def client(responses, env=None, sleeps=None):
    transport = FakeTransport(responses)
    sleeper = sleeps.append if sleeps is not None else lambda s: None
    return api.Client(api.Config.from_env(env or ENV), transport=transport, sleep=sleeper), transport


class ConfigTests(unittest.TestCase):
    def test_missing_variables_named_without_values(self):
        with self.assertRaises(api.LangfuseApiError) as ctx:
            api.Config.from_env({"LANGFUSE_BASE_URL": "https://cloud.langfuse.com"})
        self.assertEqual(ctx.exception.code, "missing-configuration")
        self.assertIn("LANGFUSE_SECRET_KEY", ctx.exception.hint)

    def test_host_fallback(self):
        env = dict(ENV)
        env.pop("LANGFUSE_BASE_URL")
        env["LANGFUSE_HOST"] = "https://us.cloud.langfuse.com/"
        self.assertEqual(api.Config.from_env(env).base_url, "https://us.cloud.langfuse.com")

    def test_plain_http_refused_except_loopback(self):
        with self.assertRaises(api.LangfuseApiError) as ctx:
            api.Config.from_env(dict(ENV, LANGFUSE_BASE_URL="http://langfuse.example.com"))
        self.assertEqual(ctx.exception.code, "insecure-base-url")
        api.Config.from_env(dict(ENV, LANGFUSE_BASE_URL="http://localhost:3000"))

    def test_bearer_needs_project(self):
        with self.assertRaises(api.LangfuseApiError):
            api.Config.from_env(dict(ENV, LANGFUSE_AUTH="bearer"))


class ClientTests(unittest.TestCase):
    def test_basic_auth_header_and_probe(self):
        c, t = client([(200, {}, {"data": [{"id": "p1", "name": "prod", "organization": {}}]})])
        result = c.probe()
        self.assertEqual(result, {"auth": "basic", "projects": [{"id": "p1", "name": "prod"}]})
        sent = t.requests[0].get_header("Authorization")
        self.assertEqual(base64.b64decode(sent.split()[1]).decode(), f"pk-lf-public:{SECRET}")
        self.assertEqual(t.requests[0].get_method(), "GET")

    def test_auto_falls_back_to_bearer_when_project_set(self):
        env = dict(ENV, LANGFUSE_PROJECT_ID="proj")
        c, t = client([(401, {}, {}), (200, {}, {"data": []})], env)
        c.probe()
        self.assertEqual(c.auth_used, "bearer")
        self.assertEqual(t.requests[1].get_header("Authorization"), f"Bearer {SECRET}")
        self.assertEqual(t.requests[1].get_header("Langfuse-project-id"), "proj")

    def test_unauthorized_is_a_fixed_code_without_secret(self):
        c, _ = client([(401, {}, {"message": "bad"})])
        with self.assertRaises(api.LangfuseApiError) as ctx:
            c.probe()
        self.assertEqual(ctx.exception.code, "unauthorized")
        self.assertNotIn(SECRET, json.dumps(ctx.exception.as_dict()))

    def test_rate_limit_honours_retry_after(self):
        sleeps = []
        c, _ = client([(429, {"retry-after": "2"}, {}), (200, {}, {"data": []})], sleeps=sleeps)
        c.probe()
        self.assertEqual(sleeps, [2.0])

    def test_rate_limit_gives_up_on_long_wait(self):
        c, _ = client([(429, {"retry-after": "3600"}, {})])
        with self.assertRaises(api.LangfuseApiError) as ctx:
            c.probe()
        self.assertEqual(ctx.exception.code, "rate-limited")

    def test_only_public_api_paths(self):
        c, _ = client([])
        for path in ("/api/admin/x", "/api/public/../admin"):
            with self.assertRaises(api.LangfuseApiError):
                c.get(path)

    def test_cursor_pages_keep_request_and_stop(self):
        c, t = client(
            [
                (200, {}, {"data": [1], "meta": {"cursor": "c2"}}),
                (200, {}, {"data": [2], "meta": {}}),
            ]
        )
        pages, complete = c.cursor_pages("/api/public/v2/observations", {"traceId": "t", "limit": 50}, 5)
        self.assertTrue(complete)
        self.assertEqual([p["request"].get("cursor") for p in pages], [None, "c2"])
        self.assertIn("cursor=c2", t.requests[1].full_url)

    def test_cursor_pages_report_truncation(self):
        c, _ = client([(200, {}, {"data": [], "meta": {"cursor": "next"}})])
        pages, complete = c.cursor_pages("/api/public/v2/observations", {}, 1)
        self.assertFalse(complete)
        self.assertEqual(len(pages), 1)

    def test_numbered_pages_use_total_pages(self):
        c, _ = client(
            [
                (200, {}, {"data": [], "meta": {"totalPages": 2}}),
                (200, {}, {"data": [], "meta": {"totalPages": 2}}),
            ]
        )
        pages, complete = c.numbered_pages("/api/public/dataset-items", {"datasetName": "d"}, 5)
        self.assertTrue(complete)
        self.assertEqual([p["request"]["page"] for p in pages], [1, 2])

    def test_query_values_are_api_shaped(self):
        c, t = client([(200, {}, {"data": []})])
        c.get("/api/public/v2/observations", {"expandMetadata": False, "filter": [{"column": "id"}]})
        url = t.requests[0].full_url
        self.assertIn("expandMetadata=false", url)
        self.assertIn("filter=%5B%7B%22column%22%3A%22id%22%7D%5D", url)


class LiveTransportTests(unittest.TestCase):
    def test_live_transport_refuses_redirects_so_keys_never_follow(self):
        import http.server
        import threading
        import urllib.request

        hits = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                hits.append((self.path, self.headers.get("Authorization")))
                if self.path == "/start":
                    self.send_response(302)
                    self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/elsewhere")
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
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/start", headers={"Authorization": "Basic " + SECRET}
            )
            with self.assertRaises(api.LangfuseApiError) as caught:
                api.urllib_transport(request, 5)
            self.assertEqual(caught.exception.code, "redirect-refused")
            self.assertEqual([path for path, _ in hits], ["/start"])
        finally:
            server.shutdown()
            server.server_close()


class BundleTests(unittest.TestCase):
    def test_bundled_copies_match_canonical(self):
        result = subprocess.run([sys.executable, str(PACK / "shared/sync_bundled.py")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
