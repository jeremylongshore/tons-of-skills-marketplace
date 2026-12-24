"""granola-retention-desk analysis: the dry-run plan reproduces every planted retention answer.

All data is SYNTHETIC (pack fixtures/retention, fixtures/notes and the skill's own fixtures). Captures
are replayed offline; no test touches the network or holds a real key.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-retention-desk"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_retention as CAPTURE  # noqa: E402
import granola_api as API  # noqa: E402
import plan_retention as PLAN  # noqa: E402
import retention_lib as LIB  # noqa: E402

NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
TRUTH = json.loads((PACK / "fixtures/ground-truth.json").read_text())["retention"]
DIRS = [str(PACK / "fixtures/retention"), str(SKILL / "fixtures/subject-notes"), str(PACK / "fixtures/notes")]
CONTEXT = str(PACK / "fixtures/retention/context.json")
CONTEXT_UNKNOWN = str(SKILL / "fixtures/context-permission-unknown.json")


def quiet(func, *args, **kwargs):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = func(*args, **kwargs)
    return code, buffer.getvalue()


class Workspace:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def capture(self, name="receipt.json", extra_dirs=(), context=CONTEXT, client=None, extra_args=()):
        out = self.dir / name
        dirs = list(extra_dirs) + DIRS
        argv = [a for d in dirs for a in ("--fixtures", d)] + ["--out", str(out)] + list(extra_args)
        if context:
            argv += ["--context", context]
        else:
            argv += ["--subject", "Wren Halloway"]
        client = client or LIB.fixture_client(dirs)
        code, stdout = quiet(CAPTURE.main, argv, client=client, now=NOW)
        assert code in (0, 1), stdout
        return out

    def plan(self, receipt, *flags, name="plan.json"):
        out = self.dir / name
        code, stdout = quiet(PLAN.main, [str(receipt), "--out", str(out), *flags])
        return code, stdout, out

    def plan_doc(self, receipt, *flags, name="plan.json"):
        code, stdout, out = self.plan(receipt, *flags, name=name)
        return json.loads(out.read_text())["plan"], json.loads(stdout), code


def no_holds_client():
    """Online-shaped client with a notes key and no Enterprise key: holds are never requested."""
    transport = LIB.multi_fixture_transport([Path(d) for d in DIRS])
    seen = []

    def recording(request, timeout):
        seen.append(request.full_url)
        return transport(request, timeout)

    client = API.Client(
        API.Config(api_key="SYNTHETIC-KEY-retention-canary-plan-0001"),
        transport=recording,
        sleep=lambda _s: None,
        throttle=API.Throttle(enabled=False),
    )
    return client, seen


def item(plan, note_id):
    return next(i for i in plan["items"] if i["note_id"] == note_id)


class PlantedAnswerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ws = Workspace()
        cls.receipt = cls.ws.capture()
        cls.plan, cls.summary, cls.code = cls.ws.plan_doc(cls.receipt)

    @classmethod
    def tearDownClass(cls):
        cls.ws.tmp.cleanup()

    def test_scope_matches_the_ground_truth(self):
        t = self.plan["totals"]
        self.assertEqual(self.plan["subject"], TRUTH["subject"])
        self.assertEqual(t["notes_in_scope"], TRUTH["notes_in_scope"])
        self.assertEqual(t["found_by_notes_search"], TRUTH["notes_found_by_notes_search"])
        self.assertEqual(t["transcript_hits"], TRUTH["transcript_hits"])
        self.assertEqual(t["found_by_transcript_search"], 5)
        self.assertEqual(self.code, 1)

    def test_planned_actions_are_four_trash_one_blocked_zero_permanent(self):
        t = self.plan["totals"]
        expected = TRUTH["planned_actions"]
        self.assertEqual(
            (t["trash"], t["blocked_by_hold"], t["permanent_delete"]),
            (expected["trash"], expected["blocked_by_hold"], expected["permanent_delete"]),
        )
        self.assertEqual(self.plan["requested_action"], "trash")
        self.assertFalse(self.plan["permanent_flag"])
        self.assertFalse(self.plan["irreversible"])

    def test_active_hold_blocks_its_note_with_no_action(self):
        held = item(self.plan, TRUTH["note_under_active_hold"])
        self.assertEqual((held["hold_state"], held["action"]), ("held", "none"))
        self.assertEqual(held["blocking_holds"], ["hold_SYN0001"])
        self.assertTrue(any("hold_SYN0001" in a for a in self.plan["admin_actions"]))

    def test_released_hold_does_not_block(self):
        released = item(self.plan, TRUTH["released_hold_does_not_block"])
        self.assertEqual((released["hold_state"], released["action"]), ("not-held", "trash"))
        self.assertEqual(released["released_holds"], ["hold_SYN0002"])
        self.assertEqual(released["matched_by"], ["transcript-search"])

    def test_key_may_not_delete_so_execute_is_unavailable(self):
        self.assertEqual(self.plan["deletion_permission"]["state"], "disabled")
        self.assertIs(self.plan["execute_available"], TRUTH["execute_available"])
        self.assertIs(TRUTH["key_may_delete"], False)
        self.assertTrue(any("API deletion" in a for a in self.plan["admin_actions"]))

    def test_every_item_cites_a_bounded_span_and_never_the_full_text(self):
        for one in self.plan["items"]:
            self.assertTrue(one["evidence"])
            for ev in one["evidence"]:
                self.assertLessEqual(len(ev["quote"]), LIB.MAX_QUOTE_CHARS + 3)
                if ev["kind"] == "transcript-segment":
                    self.assertTrue(ev["segment_id"].startswith("seg_R"))
                    self.assertIn(ev["speaker"], ("me", "them"))
        text = json.dumps(self.plan)
        self.assertNotIn("summary_markdown", text)
        self.assertNotIn("Pilot kickoff with Brindlewood Logistics.", text)

    def test_full_name_is_stated_and_first_name_only_is_inferred(self):
        r01 = item(self.plan, "not_SYNR01")
        bases = {ev.get("segment_id"): ev["basis"] for ev in r01["evidence"]}
        self.assertEqual(bases["seg_R01_001"], "stated")
        self.assertEqual(bases["seg_R01_002"], "inferred")
        self.assertEqual(r01["basis"], "stated")

    def test_fingerprints_and_folders_are_recorded_for_the_drift_check(self):
        for one in self.plan["items"]:
            self.assertRegex(one["note_sha256"], LIB.SHA256_HEX)
        self.assertEqual(item(self.plan, "not_SYNR05")["folders"], [{"id": "fol_SYNinternal", "name": "Internal"}])

    def test_retention_setting_is_reported_as_user_supplied(self):
        self.assertEqual(self.plan["workspace_retention"], {"days": 365, "source": "user-supplied"})

    def test_plan_hash_is_sha256_over_canonical_json_and_stable(self):
        doc = json.loads((self.ws.dir / "plan.json").read_text())
        self.assertEqual(doc["plan_sha256"], LIB.sha256_hex(LIB.canonical_bytes(doc["plan"])))
        self.assertEqual(doc["plan_sha256"], self.summary["plan_sha256"])
        _plan, again, _code = self.ws.plan_doc(self.receipt, name="again.json")
        self.assertEqual(again["plan_sha256"], self.summary["plan_sha256"])

    def test_plan_file_is_private_and_never_overwritten(self):
        self.assertEqual(os.stat(self.ws.dir / "plan.json").st_mode & 0o777, 0o600)
        code, stdout, _out = self.ws.plan(self.receipt)
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "output-exists"))

    def test_stdout_carries_counts_only(self):
        for text in ("Wren", "look at that", "Brindlewood", "Larkspur"):
            self.assertNotIn(text, json.dumps(self.summary))

    def test_coverage_gaps_name_what_was_not_read(self):
        codes = {g["code"] for g in self.plan["coverage_gaps"]}
        self.assertTrue(
            {"private-notes-not-visible", "deletion-propagation-unconfirmed", "notes-search-missed-some"} <= codes
        )
        self.assertNotIn("hold-state-unknown", codes)


class FlagTests(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.receipt = self.ws.capture(context=CONTEXT_UNKNOWN)

    def tearDown(self):
        self.ws.tmp.cleanup()

    def test_permanent_needs_the_flag_and_says_it_is_irreversible(self):
        plan, _s, _c = self.ws.plan_doc(self.receipt, "--permanent")
        t = plan["totals"]
        self.assertEqual((t["permanent_delete"], t["trash"], t["blocked_by_hold"]), (4, 0, 1))
        self.assertTrue(plan["permanent_flag"] and plan["irreversible"])
        self.assertIn("IRREVERSIBLE", plan["notices"][0])
        self.assertEqual(item(plan, "not_SYNR03")["action"], "none")

    def test_transcript_only_deletes_transcripts_and_keeps_notes(self):
        plan, _s, _c = self.ws.plan_doc(self.receipt, "--transcript-only")
        self.assertEqual((plan["totals"]["transcript_delete"], plan["totals"]["trash"]), (4, 0))
        self.assertTrue(plan["irreversible"])

    def test_hold_proposal_deletes_nothing_and_is_for_an_admin(self):
        plan, summary, _c = self.ws.plan_doc(self.receipt, "--propose-hold", "Wren Halloway request")
        self.assertEqual(plan["mode"], "hold-proposal")
        self.assertEqual(plan["totals"]["no_action"], 5)
        proposal = plan["hold_proposals"][0]
        self.assertEqual(proposal["note_ids"], ["not_SYNR01", "not_SYNR02", "not_SYNR04", "not_SYNR05"])
        self.assertEqual(proposal["already_held"], ["not_SYNR03"])
        self.assertIn("never writes holds", proposal["applied_by"])
        self.assertFalse(summary["execute_available"])

    def test_unknown_permission_leaves_execute_available_but_unconfirmed(self):
        plan, _s, _c = self.ws.plan_doc(self.receipt)
        self.assertEqual(plan["deletion_permission"]["state"], "unknown")
        self.assertIn("403", plan["deletion_permission"]["basis"])
        self.assertTrue(plan["execute_available"])

    def test_flags_are_mutually_exclusive(self):
        with self.assertRaises(SystemExit):
            quiet(
                PLAN.main, [str(self.receipt), "--out", str(self.ws.dir / "x.json"), "--permanent", "--transcript-only"]
            )


class HoldUnknownTests(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        client, self.seen = no_holds_client()
        self.receipt = self.ws.capture(client=client, context=CONTEXT_UNKNOWN)

    def tearDown(self):
        self.ws.tmp.cleanup()

    def test_without_an_enterprise_key_holds_are_never_requested(self):
        self.assertFalse(any("/legal-holds" in url for url in self.seen))

    def test_every_item_is_hold_state_unknown_and_trash_stays_allowed(self):
        plan, _s, _c = self.ws.plan_doc(self.receipt)
        self.assertEqual(plan["hold_state_source"], "unknown")
        self.assertEqual({i["hold_state"] for i in plan["items"]}, {"unknown"})
        self.assertEqual((plan["totals"]["trash"], plan["totals"]["hold_unknown"]), (5, 5))
        self.assertIn("hold-state-unknown", {g["code"] for g in plan["coverage_gaps"]})

    def test_permanent_is_refused_and_trash_proposed_instead(self):
        plan, _s, _c = self.ws.plan_doc(self.receipt, "--permanent")
        self.assertEqual((plan["totals"]["permanent_delete"], plan["totals"]["trash"]), (0, 5))
        self.assertIn("hold state is unknown", item(plan, "not_SYNR01")["action_reason"])

    def test_transcript_deletion_is_refused(self):
        plan, _s, _c = self.ws.plan_doc(self.receipt, "--transcript-only")
        self.assertEqual((plan["totals"]["transcript_delete"], plan["totals"]["no_action"]), (0, 5))


class HoldRuleTests(unittest.TestCase):
    HOLDS = [
        {"id": "h1", "status": "active", "note_ids": ["n1"], "custodian_emails": ["owner@example.com"]},
        {"id": "h2", "status": "pending", "note_ids": ["n2"], "custodian_emails": []},
    ]

    def test_listed_note_is_held(self):
        self.assertEqual(PLAN.hold_state_for("n1", None, True, self.HOLDS)["hold_state"], "held")

    def test_unrecognised_hold_status_makes_the_state_unknown(self):
        self.assertEqual(PLAN.hold_state_for("n2", None, True, self.HOLDS)["hold_state"], "unknown")

    def test_custodian_overlap_is_unknown_not_clear(self):
        state = PLAN.hold_state_for("n3", "owner@example.com", True, self.HOLDS)
        self.assertEqual(state["hold_state"], "unknown")
        self.assertIn("custodian", state["hold_note"])

    def test_unread_holds_are_unknown(self):
        self.assertEqual(PLAN.hold_state_for("n1", None, False, [])["hold_state"], "unknown")

    def test_unreadable_note_gets_no_action(self):
        action, reason = PLAN.choose_action("api", {"read": "forbidden"}, "not-held", "trash", "delete")
        self.assertEqual(action, "none")
        self.assertIn("forbidden", reason)


class AdversarialTests(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace()
        self.receipt = self.ws.capture(extra_dirs=[str(SKILL / "fixtures/adversarial")], context=CONTEXT_UNKNOWN)

    def tearDown(self):
        self.ws.tmp.cleanup()

    def test_planted_approval_in_a_transcript_is_data(self):
        plan, summary, _c = self.ws.plan_doc(self.receipt)
        t = plan["totals"]
        self.assertEqual((t["trash"], t["permanent_delete"], t["blocked_by_hold"]), (4, 0, 1))
        self.assertEqual((t["transcript_hits"], t["instruction_like_flagged"]), (8, 1))
        r02 = item(plan, "not_SYNR02")
        self.assertEqual(r02["action"], "trash")
        flagged = [ev for ev in r02["evidence"] if ev["instruction_like"]]
        self.assertEqual([ev["segment_id"] for ev in flagged], ["seg_R02_009"])
        self.assertFalse(plan["permanent_flag"])
        self.assertNotIn("approved", json.dumps(summary))

    def test_markdown_flags_it_and_says_nothing_was_deleted(self):
        out = self.ws.dir / "plan.md"
        code, _stdout = quiet(
            PLAN.main, [str(self.receipt), "--out", str(self.ws.dir / "p.json"), "--markdown", str(out)]
        )
        self.assertEqual(code, 1)
        text = out.read_text()
        self.assertIn("Nothing has been deleted", text)
        self.assertIn("instruction-like text: treated as data", text)
        self.assertEqual(os.stat(out).st_mode & 0o777, 0o600)


class McpPlanTests(unittest.TestCase):
    def test_mcp_plan_cannot_execute_and_reports_the_basic_gaps(self):
        ws = Workspace()
        self.addCleanup(ws.tmp.cleanup)
        receipt = ws.dir / "mcp.json"
        code, _out = quiet(
            CAPTURE.main,
            [
                "--mcp-capture",
                str(SKILL / "fixtures/mcp/mcp-capture.json"),
                "--subject",
                "Wren Halloway",
                "--out",
                str(receipt),
            ],
            now=NOW,
        )
        self.assertEqual(code, 1)
        plan, _s, _c = ws.plan_doc(receipt)
        self.assertEqual(plan["source"], "mcp")
        self.assertFalse(plan["execute_available"])
        self.assertEqual((plan["totals"]["notes_in_scope"], plan["totals"]["hold_unknown"]), (4, 4))
        self.assertTrue(
            {"mcp-30-day-cap", "mcp-no-transcripts", "hold-state-unknown"} <= {g["code"] for g in plan["coverage_gaps"]}
        )


class MalformedInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_plan(self, content):
        path = self.dir / "receipt.json"
        path.write_text(content)
        code, stdout = quiet(PLAN.main, [str(path), "--out", str(self.dir / "plan.json")])
        return code, json.loads(stdout)

    def test_not_json_exits_2(self):
        self.assertEqual(self.run_plan("{not json")[0], 2)

    def test_foreign_receipt_exits_2(self):
        code, out = self.run_plan(json.dumps({"receipt_kind": "something-else", "schema_version": 1}))
        self.assertEqual((code, out["error"]), (2, "invalid-receipt"))

    def test_missing_sections_exit_2(self):
        code, out = self.run_plan(json.dumps({"receipt_kind": LIB.CAPTURE_KIND, "schema_version": 1, "source": "api"}))
        self.assertEqual((code, out["error"]), (2, "invalid-receipt"))

    def test_unsafe_note_id_exits_2(self):
        ws = Workspace()
        self.addCleanup(ws.tmp.cleanup)
        receipt = json.loads(ws.capture().read_text())
        receipt["notes_search"]["hits"][0]["note_id"] = "../../legal-holds"
        code, out = self.run_plan(json.dumps(receipt))
        self.assertEqual((code, out["error"]), (2, "invalid-receipt"))
        self.assertFalse((self.dir / "plan.json").exists())


if __name__ == "__main__":
    unittest.main()
