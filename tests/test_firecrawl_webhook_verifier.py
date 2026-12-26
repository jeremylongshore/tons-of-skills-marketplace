"""Offline tests for the Firecrawl webhook verifier, against real receivers on the loopback address."""

import hashlib
import hmac
import json
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tests.firecrawl_loader import fixtures, load_script

verify = load_script("firecrawl-webhook-verifier", "verify_webhook")
DATA = fixtures("firecrawl-webhook-verifier")
ASSET = DATA.parent / "assets/firecrawl_webhook_template.py"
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
    text = 'firecrawl; h = req.headers["X-Firecrawl-Signature"]; ok = h == expected; hmac.new(k); t == "agent.failed"'
    assert [kind for _, kind, _ in verify.scan_text(text)] == ["unsafe-compare"]


def test_nothing_to_scan_is_not_a_pass(tmp_path):
    (tmp_path / "a.py").write_text("print('hello')")
    assert verify.main(["scan", str(tmp_path)]) == 2


def kinds(text, suffix=".py"):
    return [kind for _, kind, _ in verify.scan_text("firecrawl\n" + text, suffix)]


@pytest.mark.parametrize(
    "text, suffix, expected",
    [
        ('# X-Firecrawl-Signature compare_digest\nif t == "crawl.page": pass', ".py", ["no-signature"]),
        ('// verifySignature(x)\nif (t === "crawl.page") {}', ".ts", ["no-signature"]),
        ('verifySignature(req);\nif (t === "crawl.page") {}', ".ts", []),
        ('s = h["X-Firecrawl-Signature"]\nif secret:\n  compare_digest(s, x)\nt == "crawl.page"', ".py", ["optional-check"]),
        ('s = h["X-Firecrawl-Signature"]\nif not secret: raise X\ncompare_digest(s, x)\nt == "crawl.page"', ".py", []),
        ('post("/v2/crawl", events=["completed", "failed"])', ".py", ["never-sent"]),
        ('{"url": "https://api.firecrawl.dev/v2/crawl", "events": ["completed", "failed"]}', ".json", ["never-sent"]),
        ('start_agent(events=["completed", "failed"])', ".py", []),
        ('open("crawl.log")', ".py", []),
    ],
)  # fmt: skip
def test_shapes_found_in_public_code(text, suffix, expected):
    assert kinds(text, suffix) == expected


def test_a_receiver_that_does_not_know_the_job_is_not_blamed_for_its_signature_check():
    def unknown_job(headers, body):
        ok = correct(headers, body)
        return ok if ok != 200 or json.loads(body)["id"] == "known" else 503

    with receiver(unknown_job) as url:
        assert all("may not know this job" in row["note"] for row in verify.probe(url, SECRET)["findings"])
        assert verify.probe(url, SECRET, job="known")["findings"] == []


def test_different_secrets_are_named_as_the_cause():
    with receiver(lambda headers, body: 401) as url:
        notes = {row["note"] for row in verify.probe(url, SECRET)["findings"]}
    assert len(notes) == 1
    assert "same test secret" in next(iter(notes))


@pytest.mark.parametrize("decide, code", [(correct, 0), (trusts_everyone, 1), (rewrites_json, 1)])
def test_the_bundled_regression_test_tells_receivers_apart(decide, code, monkeypatch):
    space = {"__name__": "bundled"}
    exec(ASSET.read_text(), space)
    monkeypatch.setitem(globals(), "SECRET", space["SECRET"].decode())
    space["deliver"] = lambda body, headers: decide(headers, body)
    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromTestCase(space["FirecrawlWebhook"]).run(result)
    assert not result.errors and result.wasSuccessful() == (code == 0)
    assert len(result.skipped) == 1


def test_the_bundled_test_cannot_pass_before_it_is_filled_in_and_has_no_network_code():
    space = {"__name__": "bundled"}
    exec(ASSET.read_text(), space)
    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromTestCase(space["FirecrawlWebhook"]).run(result)
    assert result.errors and not result.wasSuccessful()
    assert not {"urllib", "requests", "socket", "http"} & set(space)


def test_the_report_can_be_saved_as_a_record(tmp_path, capsys):
    out = tmp_path / "scan.md"
    assert verify.main(["--out", str(out), "scan", str(DATA / "safe_receiver.py")]) == 0
    assert "**Checked:** 20" in out.read_text() == capsys.readouterr().out


@pytest.mark.parametrize("status", [404, 405, 307])
def test_a_wrong_address_is_not_judged_as_a_receiver(status, monkeypatch, capsys):
    monkeypatch.setenv("FIRECRAWL_WEBHOOK_SECRET", SECRET)
    with receiver(lambda headers, body: status) as url:
        assert verify.main(["probe", url]) == 2
    assert "not the receiver" in capsys.readouterr().err


def scanned(tmp_path, name, text):
    (tmp_path / name).write_text(text)
    return {(f["kind"], f["certain"]) for f in verify.scan([tmp_path])["findings"]}


def test_a_regular_expression_does_not_hide_the_rest_of_the_line(tmp_path):
    code = r'/* firecrawl */ const u = x.replace(/^https?:\/\//, ""); if (e.type === "crawl.failed") f()'
    assert ("never-sent", True) in scanned(tmp_path, "a.js", code)


def test_file_names_are_not_events_and_other_names_are_not_certain(tmp_path):
    assert scanned(tmp_path, "a.py", 'firecrawl; open("crawl.yaml"); log = "agent.jsonl"') == set()
    assert ("unknown-event", False) in scanned(tmp_path, "a.py", 'firecrawl; get("crawl.limit")')


def test_a_filter_or_receiver_that_is_hard_to_place_is_still_reported(tmp_path):
    assert scanned(tmp_path, "a.py", 'firecrawl = {"events": ["completed", "failed"]}') == {("check-filter", False)}
    found = scanned(tmp_path, "a.py", 'if body["type"] == "crawl.failed": alert()')
    assert ("never-sent", False) in found and not any(certain for _, certain in found)
