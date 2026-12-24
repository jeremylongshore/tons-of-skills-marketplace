"""granola-retention-desk execute: plan hash, refusals, drift stop, hold skip, and the DELETE-only transport.

Fake read and write transports stand in for the network. Every key is a planted SYNTHETIC canary.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-retention-desk"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_retention as CAPTURE  # noqa: E402
import execute_plan as EXECUTE  # noqa: E402
import granola_api as API  # noqa: E402
import plan_retention as PLAN  # noqa: E402
import retention_lib as LIB  # noqa: E402
import write_transport as WT  # noqa: E402

KEY = "SYNTHETIC-KEY-retention-canary-execute-0001"
EKEY = "SYNTHETIC-KEY-retention-canary-execute-0002"
NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
DIRS = [PACK / "fixtures/retention", SKILL / "fixtures/subject-notes", PACK / "fixtures/notes"]
CONTEXT = str(PACK / "fixtures/retention/context.json")
CONTEXT_UNKNOWN = str(SKILL / "fixtures/context-permission-unknown.json")


def quiet(func, *args, **kwargs):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = func(*args, **kwargs)
    return code, buffer.getvalue()


class ReadTransport:
    """Fixture replay for reads, with per-path overrides to simulate drift."""

    def __init__(self, overrides=None):
        self.fixtures = LIB.multi_fixture_transport(DIRS)
        self.overrides = overrides or {}
        self.seen = []

    def __call__(self, request, timeout):
        path = urllib.parse.urlsplit(request.full_url).path[len("/v1") :]
        self.seen.append((request.get_method(), path))
        if path in self.overrides:
            return self.overrides[path]
        return self.fixtures(request, timeout)


class WriteTransport:
    """Records every DELETE; answers with ``statuses`` in order, then 204."""

    def __init__(self, statuses=(), bodies=()):
        self.statuses = list(statuses)
        self.bodies = list(bodies)
        self.seen = []

    def __call__(self, request, timeout):
        WT._check_request(request)
        self.seen.append((request.get_method(), request.full_url, request.get_header("Authorization")))
        status = self.statuses.pop(0) if self.statuses else 204
        body = self.bodies.pop(0) if self.bodies else b""
        return status, {}, body


def read_client(overrides=None, enterprise=EKEY):
    transport = ReadTransport(overrides)
    client = API.Client(
        API.Config(api_key=KEY, enterprise_api_key=enterprise),
        transport=transport,
        sleep=lambda _s: None,
        throttle=API.Throttle(enabled=False),
    )
    return client, transport


def write_client(statuses=(), bodies=(), key=KEY, enterprise=EKEY):
    transport = WriteTransport(statuses, bodies)
    client = WT.WriteClient(
        API.Config(api_key=key, enterprise_api_key=enterprise),
        transport=transport,
        sleep=lambda _s: None,
        throttle=API.Throttle(enabled=False),
    )
    return client, transport


def note_body(note_id):
    return json.loads((SKILL / f"fixtures/subject-notes/notes__{note_id}.json").read_text())


class Base(unittest.TestCase):
    context = CONTEXT_UNKNOWN
    enterprise = EKEY
    plan_flags: tuple = ()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        reader, _t = read_client(enterprise=self.enterprise)
        receipt = self.dir / "receipt.json"
        code, text = quiet(CAPTURE.main, ["--context", self.context, "--out", str(receipt)], client=reader, now=NOW)
        assert code == 1, text
        self.plan_path = self.dir / "plan.json"
        code, text = quiet(PLAN.main, [str(receipt), "--out", str(self.plan_path), *self.plan_flags])
        self.hash = json.loads(text)["plan_sha256"]

    def tearDown(self):
        self.tmp.cleanup()

    def execute(self, *extra, reader=None, writer=None, plan_hash=None, isatty=lambda: False, stdin=None):
        reader = reader or read_client(enterprise=self.enterprise)
        writer = writer or write_client()
        out = self.dir / "execute.json"
        argv = ["--plan", str(self.plan_path), "--plan-sha256", plan_hash or self.hash, "--out", str(out), *extra]
        code, text = quiet(
            EXECUTE.main,
            argv,
            read_client=reader[0],
            write_client=writer[0],
            now=lambda: NOW,
            stdin=stdin,
            isatty=isatty,
        )
        return code, json.loads(text), out, reader[1], writer[1]

    def rewrite_plan(self, change):
        doc = json.loads(self.plan_path.read_text())
        change(doc["plan"])
        doc["plan_sha256"] = LIB.plan_hash(doc["plan"])
        self.plan_path.write_text(json.dumps(doc))
        self.hash = doc["plan_sha256"]


class HashAndRefusalTests(Base):
    def test_hash_mismatch_refuses_before_any_request(self):
        wrong = ("0" if self.hash[0] != "0" else "1") + self.hash[1:]
        code, out, path, reads, writes = self.execute("--execute", "--yes", plan_hash=wrong)
        self.assertEqual((code, out["error"]), (2, "plan-hash-mismatch"))
        self.assertEqual((reads.seen, writes.seen), ([], []))
        self.assertFalse(path.exists())

    def test_edited_plan_with_the_old_hash_is_refused(self):
        doc = json.loads(self.plan_path.read_text())
        doc["plan"]["items"][0]["action"] = "permanent-delete"
        self.plan_path.write_text(json.dumps(doc))
        code, out, _p, reads, writes = self.execute("--execute", "--yes", "--permanent")
        self.assertEqual((code, out["error"]), (2, "plan-hash-mismatch"))
        self.assertEqual((reads.seen, writes.seen), ([], []))

    def test_malformed_hash_is_invalid_input(self):
        code, out, *_rest = self.execute("--execute", "--yes", plan_hash="abc")
        self.assertEqual((code, out["error"]), (2, "invalid-plan-sha256"))

    def test_permanent_flag_missing_from_the_plan_is_refused(self):
        self.rewrite_plan(lambda p: p["items"][0].update(action="permanent-delete"))
        code, out, _p, reads, writes = self.execute("--execute", "--yes", "--permanent")
        self.assertEqual((code, out["error"]), (2, "permanent-flag-missing"))
        self.assertEqual((reads.seen, writes.seen), ([], []))

    def test_confirmation_needs_a_tty_or_yes(self):
        code, out, _p, reads, writes = self.execute("--execute")
        self.assertEqual((code, out["error"]), (2, "confirmation-required"))
        self.assertEqual((reads.seen, writes.seen), ([], []))

    def test_tty_confirmation_must_match_the_hash(self):
        code, out, _p, _r, writes = self.execute("--execute", isatty=lambda: True, stdin=io.StringIO("nope\n"))
        self.assertEqual((code, out["error"]), (2, "confirmation-mismatch"))
        self.assertEqual(writes.seen, [])
        code, out, _p, _r, writes = self.execute(
            "--execute", isatty=lambda: True, stdin=io.StringIO(self.hash[:12] + "\n")
        )
        self.assertEqual((code, out["status"], len(writes.seen)), (0, "completed", 4))

    def test_fixture_replay_never_executes(self):
        argv = [
            "--plan",
            str(self.plan_path),
            "--plan-sha256",
            self.hash,
            "--execute",
            "--yes",
            "--out",
            str(self.dir / "x.json"),
        ]
        argv += [a for d in DIRS for a in ("--fixtures", str(d))]
        code, text = quiet(EXECUTE.main, argv)
        self.assertEqual((code, json.loads(text)["error"]), (2, "execute-offline-refused"))

    def test_verify_only_reads_and_never_writes(self):
        reader = read_client()
        argv = ["--plan", str(self.plan_path), "--plan-sha256", self.hash]
        code, text = quiet(EXECUTE.main, argv, read_client=reader[0], write_client=None)
        out = json.loads(text)
        self.assertEqual((code, out["status"], out["would_act_on"]), (0, "verified", 4))
        self.assertTrue(all(method == "GET" for method, _p in reader[1].seen))


class ExecuteTests(Base):
    def test_only_the_listed_trash_actions_run_and_the_held_note_is_skipped(self):
        code, out, path, _r, writes = self.execute("--execute", "--yes")
        self.assertEqual((code, out["status"], out["done"], out["skipped-held"]), (0, "completed", 4, 1))
        urls = sorted(url for _m, url, _a in writes.seen)
        expected = sorted(
            f"https://public-api.granola.ai/v1/notes/{n}"
            for n in ("not_SYNR01", "not_SYNR02", "not_SYNR04", "not_SYNR05")
        )
        self.assertEqual(urls, expected)
        self.assertEqual({m for m, _u, _a in writes.seen}, {"DELETE"})
        self.assertEqual({a for _m, _u, a in writes.seen}, {"Bearer " + KEY})
        receipt = json.loads(path.read_text())
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        self.assertEqual((receipt["plan_sha256"], receipt["confirmation"]), (self.hash, "--yes"))
        self.assertEqual(len(receipt["requests"]["write"]), 4)
        held = next(r for r in receipt["results"] if r["note_id"] == "not_SYNR03")
        self.assertEqual(held["outcome"], "skipped-held")

    def test_drift_note_gone_stops_before_any_action(self):
        gone = (404, {}, json.dumps({"error": {"message": "not found"}}).encode())
        code, out, path, _r, writes = self.execute(
            "--execute", "--yes", reader=read_client({"/notes/not_SYNR04": gone})
        )
        self.assertEqual((code, out["status"]), (1, "stopped-drift"))
        self.assertEqual(out["drift"], [{"note_id": "not_SYNR04", "reason": "note-gone"}])
        self.assertEqual(writes.seen, [])
        self.assertEqual(json.loads(path.read_text())["totals"]["done"], 0)

    def test_drift_note_changed_stops(self):
        changed = note_body("not_SYNR01")
        changed["updated_at"] = "2026-12-17T09:00:00Z"
        reader = read_client({"/notes/not_SYNR01": (200, {}, json.dumps(changed).encode())})
        code, out, _p, _r, writes = self.execute("--execute", "--yes", reader=reader)
        self.assertEqual((code, out["drift"]), (1, [{"note_id": "not_SYNR01", "reason": "note-changed"}]))
        self.assertEqual(writes.seen, [])

    def test_drift_newly_held_stops(self):
        holds = json.loads((PACK / "fixtures/retention/legal-holds.json").read_text())
        holds["legal_holds"][0]["note_ids"].append("not_SYNR02")
        reader = read_client({"/legal-holds": (200, {}, json.dumps(holds).encode())})
        code, out, _p, _r, writes = self.execute("--execute", "--yes", reader=reader)
        self.assertEqual((code, out["drift"]), (1, [{"note_id": "not_SYNR02", "reason": "newly-held:hold_SYN0001"}]))
        self.assertEqual(writes.seen, [])

    def test_drift_hold_state_unknown_stops(self):
        reader = read_client({"/legal-holds": (500, {}, b"{}")})
        code, out, _p, _r, writes = self.execute("--execute", "--yes", reader=reader)
        self.assertEqual((code, out["status"]), (1, "stopped-drift"))
        self.assertEqual(out["drift"][0]["reason"], "hold-state-unknown:http-error")
        self.assertEqual(writes.seen, [])

    def test_hold_state_that_became_unreadable_without_the_enterprise_key_stops(self):
        code, out, _p, _r, writes = self.execute("--execute", "--yes", reader=read_client(enterprise=""))
        self.assertTrue(out["drift"][0]["reason"].startswith("hold-state-unknown"))
        self.assertEqual((code, writes.seen), (1, []))

    def test_403_is_reported_as_deletion_disabled_by_an_admin(self):
        body = json.dumps({"error": {"message": "Deleting notes is not allowed for this key " + KEY}}).encode()
        code, out, path, _r, writes = self.execute("--execute", "--yes", writer=write_client([403], [body]))
        self.assertEqual((code, out["status"]), (1, "stopped-error"))
        self.assertEqual(out["deletion_permission"], "deletion disabled by an admin (off by default)")
        self.assertEqual((len(writes.seen), out["failed"], out["not-attempted"]), (1, 1, 3))
        text = path.read_text()
        self.assertIn("deletion disabled by an admin (off by default)", text)
        self.assertNotIn(KEY, text)

    def test_429_stops_without_retrying(self):
        code, out, _p, _r, writes = self.execute("--execute", "--yes", writer=write_client([204, 429]))
        self.assertEqual((code, out["done"], out["failed"], out["not-attempted"]), (1, 1, 1, 2))
        self.assertEqual(len(writes.seen), 2)

    def test_stdout_carries_no_key_or_note_text(self):
        _code, out, *_rest = self.execute("--execute", "--yes")
        text = json.dumps(out)
        for needle in (KEY, EKEY, "Wren", "Brindlewood"):
            self.assertNotIn(needle, text)

    def test_existing_receipt_is_not_overwritten(self):
        self.execute("--execute", "--yes")
        code, out, _p, reads, writes = self.execute("--execute", "--yes")
        self.assertEqual((code, out["error"], reads.seen, writes.seen), (2, "output-exists", [], []))


class StatedDisabledTests(Base):
    context = CONTEXT

    def test_plan_stating_deletion_disabled_is_refused(self):
        code, out, _p, reads, writes = self.execute("--execute", "--yes")
        self.assertEqual((code, out["error"]), (2, "deletion-disabled-stated"))
        self.assertEqual((reads.seen, writes.seen), ([], []))


class PermanentTests(Base):
    plan_flags = ("--permanent",)

    def test_permanent_needs_the_flag_on_the_execute_command(self):
        code, out, _p, reads, writes = self.execute("--execute", "--yes")
        self.assertEqual((code, out["error"]), (2, "permanent-flag-required"))
        self.assertEqual((reads.seen, writes.seen), ([], []))

    def test_permanent_sends_permanent_true_only_for_listed_notes(self):
        code, out, *_rest, writes = self.execute("--execute", "--yes", "--permanent")
        self.assertEqual((code, out["done"]), (0, 4))
        for _m, url, _a in writes.seen:
            self.assertTrue(url.endswith("?permanent=true"), url)

    def test_permanent_on_an_unknown_hold_state_is_refused(self):
        def make_unknown(plan):
            plan["items"][0]["hold_state"] = "unknown"

        self.rewrite_plan(make_unknown)
        code, out, _p, reads, writes = self.execute("--execute", "--yes", "--permanent")
        self.assertEqual((code, out["error"]), (2, "hold-state-unknown"))
        self.assertEqual((reads.seen, writes.seen), ([], []))


class TranscriptTests(Base):
    plan_flags = ("--transcript-only",)

    def test_transcript_delete_uses_the_transcript_path(self):
        code, out, *_rest, writes = self.execute("--execute", "--yes")
        self.assertEqual((code, out["done"]), (0, 4))
        self.assertTrue(all(url.endswith("/transcript") for _m, url, _a in writes.seen))


class HoldUnknownTrashTests(Base):
    enterprise = ""

    def test_trash_is_allowed_when_hold_state_is_unknown(self):
        plan = json.loads(self.plan_path.read_text())["plan"]
        self.assertEqual(plan["hold_state_source"], "unknown")
        code, out, _p, reads, writes = self.execute("--execute", "--yes")
        self.assertEqual((code, out["status"], out["done"]), (0, "completed", 5))
        self.assertFalse(any(p.startswith("/legal-holds") for _m, p in reads.seen))
        self.assertTrue(all("permanent" not in url for _m, url, _a in writes.seen))


class HoldProposalTests(Base):
    plan_flags = ("--propose-hold", "Wren Halloway request")

    def test_hold_proposal_has_nothing_to_execute(self):
        code, out, _p, reads, writes = self.execute("--execute", "--yes")
        self.assertEqual((code, out["error"]), (2, "nothing-to-execute"))
        self.assertEqual((reads.seen, writes.seen), ([], []))


class WriteTransportTests(unittest.TestCase):
    def test_only_two_deletes_are_allowed(self):
        self.assertEqual(WT.check_write("DELETE", "/notes/not_1", {}), "trash")
        self.assertEqual(WT.check_write("DELETE", "/notes/not_1", {"permanent": "true"}), "permanent-delete")
        self.assertEqual(WT.check_write("DELETE", "/notes/not_1/transcript", {}), "transcript-delete")

    def test_every_other_method_path_or_query_is_refused(self):
        refused = [
            ("GET", "/notes/not_1", {}),
            ("POST", "/notes/not_1", {}),
            ("PATCH", "/legal-holds/hold_1", {}),
            ("DELETE", "/legal-holds/hold_1", {}),
            ("DELETE", "/notes", {}),
            ("DELETE", "/notes/not_1/attachments", {}),
            ("DELETE", "/notes/../audit", {}),
            ("DELETE", "/notes/not_1%2F..", {}),
            ("DELETE", "/notes/not_1", {"permanent": "false"}),
            ("DELETE", "/notes/not_1", {"permanent": "true", "x": "1"}),
            ("DELETE", "/notes/not_1/transcript", {"permanent": "true"}),
            ("delete", "/notes/not_1", {}),
        ]
        for method, path, params in refused:
            with self.subTest(method=method, path=path, params=params):
                with self.assertRaises(API.GranolaApiError):
                    WT.check_write(method, path, params)

    def test_transport_refuses_other_hosts_and_plain_http(self):
        for url in (
            "http://public-api.granola.ai/v1/notes/not_1",
            "https://evil.example.com/v1/notes/not_1",
            "https://public-api.granola.ai/v2/notes/not_1",
            "https://public-api.granola.ai/v1/notes/not_1?permanent=yes",
        ):
            with self.subTest(url=url):
                with self.assertRaises(API.GranolaApiError):
                    WT._check_request(urllib.request.Request(url, method="DELETE"))

    def test_redirects_are_never_followed(self):
        handler = WT._NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "https://elsewhere.example.com/"))

    def test_an_invalid_note_id_never_becomes_a_request(self):
        client, transport = write_client()
        with self.assertRaises(API.GranolaApiError):
            client.delete_note("../legal-holds")
        self.assertEqual(transport.seen, [])

    def test_the_enterprise_key_never_deletes(self):
        client, transport = write_client(key="", enterprise=EKEY)
        with self.assertRaises(API.GranolaApiError) as ctx:
            client.delete_note("not_SYNR01")
        self.assertEqual(ctx.exception.code, "missing-api-key")
        self.assertEqual(transport.seen, [])

    def test_hold_errors_and_status_codes_are_named(self):
        self.assertEqual(WT.classify_write_error(403, "Note is under a legal hold"), "blocked-by-hold")
        self.assertEqual(WT.classify_write_error(409, None), "blocked-by-hold")
        self.assertEqual(WT.classify_write_error(403, "Forbidden"), "deletion-disabled")
        self.assertEqual(WT.classify_write_error(401, None), "unauthorized")

    def test_shared_read_client_still_cannot_delete(self):
        with self.assertRaises(API.GranolaApiError):
            API.check_request("DELETE", "/notes/not_1")


if __name__ == "__main__":
    unittest.main()
