"""Firecrawl webhook regression test. Copy it into your project and fill in deliver() and work_done().

Use TEST storage only: the receiver acts on what it accepts. Python 3.10+, no packages needed.
"""

import hashlib
import hmac
import json
import unittest

SECRET = b"test-secret-not-real"  # give the receiver the same value
JOB = "00000000-0000-4000-8000-000000000000"  # use a job your test storage knows, if the receiver looks it up


def deliver(body, headers):
    """Post the raw bytes to your receiver through your framework's own test client, and return the status.

    Flask:    return app.test_client().post("/webhooks/firecrawl", data=body, headers=headers).status_code
    FastAPI:  return TestClient(app).post("/webhooks/firecrawl", content=body, headers=headers).status_code
    Django:   return Client().post("/webhooks/firecrawl", body, "application/json", headers=headers).status_code
    """
    raise NotImplementedError("fill in deliver() with your framework's test client")


def send(body, signature):
    headers = {"Content-Type": "application/json"}
    if signature is not None:
        headers["X-Firecrawl-Signature"] = signature
    return deliver(body, headers)


def work_done(webhook_id):
    """Return how many times your code did the work for this delivery, from your own test storage."""
    raise unittest.SkipTest("fill in work_done() to check that a repeated delivery does the work once")


def event(kind="crawl.started", number=1, **extra):
    body = {"success": True, "type": kind, "id": JOB, "webhookId": f"test-{number}", "data": [], "metadata": {}}
    return json.dumps(body | extra).encode()


def sign(body, secret=SECRET):
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


class FirecrawlWebhook(unittest.TestCase):
    def test_a_signed_event_is_accepted(self):
        self.assertIn(send(event(), sign(event())), range(200, 300))

    def test_the_raw_body_is_checked_not_rewritten_json(self):
        body = json.dumps(json.loads(event("crawl.page", 2)), indent=3).encode()
        self.assertIn(send(body, sign(body)), range(200, 300))

    def test_forgeries_are_refused(self):
        body = event()
        for name, signature in {
            "no signature": None,
            "empty": "sha256=",
            "wrong secret": sign(body, b"wrong"),
            "other body": sign(body + b" "),
        }.items():
            with self.subTest(name):
                self.assertIn(send(body, signature), range(400, 500))

    def test_a_repeated_delivery_does_the_work_once(self):
        body = event("crawl.completed", 3)
        for _ in range(2):
            self.assertIn(send(body, sign(body)), range(200, 300))
        self.assertEqual(work_done("test-3"), 1)


if __name__ == "__main__":
    unittest.main()
