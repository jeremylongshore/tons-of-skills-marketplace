"""Offline tests for the Firecrawl webhook verifier, against real receivers on the loopback address."""

import hashlib
import hmac
import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tests.firecrawl_loader import fixtures, load_script

verify = load_script("firecrawl-webhook-verifier", "verify_webhook")
DATA = fixtures("firecrawl-webhook-verifier")
SECRET = "SYNTHETIC-SECRET"


def signature(body):
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def correct(headers, body):
    return 200 if hmac.compare_digest(headers.get("X-Firecrawl-Signature", ""), signature(body)) else 401


def trusts_everyone(headers, body):
    return 200


def rewrites_json(headers, body):
    again = json.dumps(json.loads(body)).encode()
    return 200 if headers.get("X-Firecrawl-Signature") == signature(again) else 401


@contextmanager
def receiver(decide):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(decide(self.headers, body))
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/hook"
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize(
    "decide, failing",
    [
        (correct, set()),
        (trusts_everyone, {"no signature", "wrong secret", "body changed after signing", "malformed signature"}),
        (rewrites_json, {"unusual spacing and accents"}),
    ],
)
def test_probe_tells_receivers_apart(decide, failing):
    with receiver(decide) as url:
        report = verify.probe(url, SECRET)
    assert {row["delivery"] for row in report["findings"]} == failing and report["checked"] == 9


@pytest.mark.parametrize(
    "url", ["https://example.com/hook", "http://127.0.0.1.example.com/", "file:///etc/passwd", "http://10.0.0.5/"]
)
def test_probe_refuses_other_computers(url, monkeypatch):
    monkeypatch.setenv("FIRECRAWL_WEBHOOK_SECRET", SECRET)
    monkeypatch.setattr(verify.http.client, "HTTPConnection", lambda *a, **k: pytest.fail("sent"))
    assert verify.main(["probe", url]) == 2


def test_probe_needs_a_secret_and_an_answer(monkeypatch):
    monkeypatch.delenv("FIRECRAWL_WEBHOOK_SECRET", raising=False)
    assert verify.main(["probe", "http://127.0.0.1:9/"]) == 2
    with pytest.raises(ValueError, match="did not answer"):
        verify.probe("http://127.0.0.1:9/", SECRET)


def test_scan_finds_the_planted_faults_and_passes_the_safe_receiver():
    assert [f["kind"] for f in verify.scan([DATA / "unsafe_receiver.py"])["findings"]] == [
        "never-sent",
        "retired",
        "no-signature",
        "trusts-completed",
    ]
    assert verify.main(["scan", str(DATA / "safe_receiver.py")]) == 0


def test_plain_comparison_is_flagged():
    text = 'firecrawl; h = req.headers["X-Firecrawl-Signature"]; ok = h == expected; t == "agent.failed"'
    assert [kind for _, kind, _ in verify.scan_text(text)] == ["unsafe-compare"]


def test_nothing_to_scan_is_not_a_pass(tmp_path):
    (tmp_path / "a.py").write_text("print('hello')")
    assert verify.main(["scan", str(tmp_path)]) == 2
