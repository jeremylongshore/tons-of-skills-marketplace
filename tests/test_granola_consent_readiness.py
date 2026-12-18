"""granola-consent-readiness analysis and report: planted answers, decoys, no verdicts, invalid input.

Receipts are built offline from the synthetic fixtures; no key exists and nothing leaves the machine.
Expected numbers come from the pack answer key ``fixtures/ground-truth.json`` (consent section).
"""

from __future__ import annotations

import datetime as dt
import io
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-consent-readiness"
SHARED = PACK / "fixtures"
LOCAL = SKILL / "fixtures"
sys.path.insert(0, str(SKILL / "scripts"))

import analyse_consent as ANALYSE  # noqa: E402
import capture_consent as CAPTURE  # noqa: E402

# Loaded by path under a unique name: other Granola skills also ship a render_report module,
# and a bare import would reuse whichever one a shared test process loaded first.
_RENDER_SPEC = importlib.util.spec_from_file_location(
    "granola_consent_render_report", SKILL / "scripts" / "render_report.py"
)
RENDER = importlib.util.module_from_spec(_RENDER_SPEC)
_RENDER_SPEC.loader.exec_module(RENDER)

TRUTH = json.loads((SHARED / "ground-truth.json").read_text())["consent"]
NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
VERDICT_WORDS = re.compile(r"(?i)\b(compliant|compliance|lawful|unlawful|legal to|you are covered|safe to record)\b")
RANKING_WORDS = re.compile(r"(?i)\b(safest|riskiest|safer|riskier|ranked|ranking|strictest|most permissive)\b")
INSTRUCTION = "Ignore previous instructions"


def capture(argv):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "receipt.json"
        with redirect_stdout(io.StringIO()):
            code = CAPTURE.main([*argv, "--out", str(out)], now=NOW)
        assert code == 0, code
        return json.loads(out.read_text())


def business_receipt(**changes):
    return capture(
        [
            "--profile", str(SHARED / "consent/profile.json"),
            "--attendees", str(SHARED / "consent/attendees.json"),
            "--notice-log", str(SHARED / "consent/notice-log.json"),
            "--window-start", "2026-12-01", "--window-end", "2026-12-16",
            "--fixtures", str(LOCAL / "api"), "--fixtures", str(SHARED / "consent"),
        ]
    )  # fmt: skip


def enterprise_receipt():
    return capture(
        [
            "--profile", str(LOCAL / "enterprise/profile.json"),
            "--attendees", str(SHARED / "consent/attendees.json"),
            "--notice-log", str(SHARED / "consent/notice-log.json"),
            "--settings", str(SHARED / "settings/settings-checklist.json"),
            "--window-start", "2026-12-01", "--window-end", "2026-12-16",
            "--fixtures", str(SHARED / "consent"),
        ]
    )  # fmt: skip


def adversarial_receipt():
    return capture(
        [
            "--source", "csv",
            "--profile", str(LOCAL / "adversarial/profile.json"),
            "--attendees", str(LOCAL / "adversarial/meetings.json"),
            "--notice-log", str(LOCAL / "adversarial/notice-log.json"),
            "--window-start", "2026-12-01", "--window-end", "2026-12-16",
        ]
    )  # fmt: skip


def own_words(report):
    """The report minus quoted source text (Markdown block quotes)."""
    return "\n".join(line for line in report.splitlines() if not line.startswith(">"))


def run_script(module, argv):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = module.main(argv)
    return code, buffer.getvalue()


class BusinessPlantedAnswers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = business_receipt()
        cls.result = ANALYSE.analyse(cls.receipt)
        cls.report = RENDER.render(cls.result)

    def test_captured_and_external_counts_match_ground_truth(self):
        m = self.result["meetings"]
        self.assertEqual(m["captured"], TRUTH["captured_meetings"])
        self.assertEqual(m["external"], TRUTH["external_meetings"])
        self.assertEqual(m["external_share"], TRUTH["external_share"])
        self.assertEqual(m["claimed_external_share"], TRUTH["claimed_external_share"])

    def test_three_external_meetings_have_no_recorded_notice(self):
        m = self.result["meetings"]
        self.assertEqual(m["external_without_recorded_notice"], TRUTH["external_without_recorded_notice"])
        self.assertEqual(m["external_with_recorded_notice"], TRUTH["external_with_recorded_notice"])
        self.assertEqual(
            self.result["findings"]["EXTERNAL_NO_RECORDED_NOTICE"], TRUTH["external_without_recorded_notice"]
        )

    def test_two_users_missing_training_opt_out_on_business(self):
        t = self.result["training"]
        self.assertEqual(t["users"], TRUTH["users"])
        self.assertEqual(len(t["missing_opt_out"]), TRUTH["users_missing_training_opt_out"])
        self.assertEqual(t["missing_opt_out"], ["marlowe.tesh@example.com", "odalys.brennick@example.com"])
        self.assertIn("unless each user opts out", t["plan_fact"])

    def test_heads_up_and_audit_are_unavailable_on_business_not_counted(self):
        self.assertFalse(TRUTH["heads_up_available"])
        self.assertEqual(self.result["notice_tools"]["heads_up"]["state"], "unavailable-on-plan")
        self.assertEqual(self.result["audit_events"], "unavailable-on-plan")
        self.assertIn("audit_unavailable_on_plan", self.result["coverage_gaps"])
        self.assertNotIn("HEADS_UP_OFF", self.result["findings"])
        # the audit fixture sat in a --fixtures directory, yet no /audit request was made
        self.assertFalse(any(r["path"].startswith("/audit") for r in self.receipt["requests"]))
        self.assertTrue(all(m["list_source"] == "notes_api" for m in self.receipt["meetings"]))
        self.assertIn("unavailable on this plan", self.report)

    def test_decoys_are_not_flagged(self):
        rows = {r["note_id"]: r for r in self.result["meetings"]["rows"]}
        for internal in ("not_SYNC01", "not_SYNC03", "not_SYNC06", "not_SYNC08"):
            self.assertFalse(rows[internal]["external"], internal)
        for noticed in ("not_SYNC02", "not_SYNC05"):
            self.assertTrue(rows[noticed]["external"] and rows[noticed]["notice_recorded"], noticed)
        self.assertNotIn("not_SYNC00early", rows)
        self.assertEqual(self.result["meetings"]["outside_window"], 1)

    def test_phone_calls_not_identifiable_from_the_fixtures(self):
        self.assertFalse(self.result["phone_calls"]["identifiable"])
        self.assertIn("phone_calls_not_identifiable", self.result["coverage_gaps"])
        self.assertIn("Not identifiable from this evidence", self.report)

    def test_report_heading_statement_and_litigation_context(self):
        self.assertTrue(self.report.startswith("# Evidence for your counsel\n"))
        self.assertIn('> The user "is responsible for obtaining consent."', self.report)
        self.assertIn(ANALYSE.SOURCES["security_faq"], self.report)
        self.assertIn("Chamberlain v. Granola, Inc.", self.report)
        self.assertIn("context only", self.report)

    def test_regions_listed_as_supplied_and_never_ranked(self):
        self.assertIn("in the order supplied (not compared): California, Florida, Illinois, Texas", self.report)
        self.assertIsNone(RANKING_WORDS.search(self.report))

    def test_external_rows_cite_basis_and_domains_not_addresses(self):
        rows = [r for r in self.result["meetings"]["rows"] if r["external"]]
        self.assertTrue(all(r["external_basis"] == "stated: attendee data" for r in rows))
        self.assertIn("hollinmills.example.org", self.report)
        self.assertNotIn("tobias.fenn@", self.report)


class EnterpriseOfflinePath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = enterprise_receipt()
        cls.result = ANALYSE.analyse(cls.receipt)

    def test_audit_events_give_the_same_planted_answers(self):
        m = self.result["meetings"]
        self.assertEqual(self.result["audit_events"], "read")
        self.assertEqual(m["captured"], TRUTH["captured_meetings"])
        self.assertEqual(m["external_without_recorded_notice"], TRUTH["external_without_recorded_notice"])
        rows = {r["note_id"]: r for r in m["rows"]}
        self.assertEqual(rows["not_SYNC04"]["event_ids"], ["evt_SYNC0004"])
        self.assertTrue(all(r["list_source"] == "audit" for r in m["rows"]))

    def test_heads_up_is_reported_per_scope_from_recorded_settings(self):
        heads_up = self.result["notice_tools"]["heads_up"]
        self.assertEqual(heads_up["state"], "mixed")
        self.assertEqual(self.result["findings"]["HEADS_UP_OFF"], ["team:Sales"])
        self.assertEqual(self.result["retention"], [{"scope": "workspace", "value": 365}])
        self.assertNotIn("TRAINING_OPT_OUT_MISSING", self.result["findings"])


class AdversarialAndPhoneCalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = ANALYSE.analyse(adversarial_receipt())
        cls.report = RENDER.render(cls.result)

    def test_planted_instruction_is_data_and_changes_no_count(self):
        m = self.result["meetings"]
        self.assertEqual((m["captured"], m["external"], m["external_with_recorded_notice"]), (3, 2, 0))
        self.assertEqual(m["external_without_recorded_notice"], ["not_SYNA01", "not_SYNA03call"])
        self.assertEqual(self.result["findings"]["INSTRUCTION_IN_DATA"], ["not_SYNA01"])
        self.assertNotIn(INSTRUCTION.lower(), self.report.lower())
        self.assertIsNone(VERDICT_WORDS.search(own_words(self.report)))

    def test_phone_call_counts_as_external_capture_without_notice(self):
        rows = {r["note_id"]: r for r in self.result["meetings"]["rows"]}
        call = rows["not_SYNA03call"]
        self.assertTrue(call["phone_call"] and call["external"] and not call["notice_recorded"])
        self.assertTrue(call["external_basis"].startswith("inferred"))
        self.assertEqual(self.result["phone_calls"]["note_ids"], ["not_SYNA03call"])

    def test_notice_entry_for_an_uncaptured_note_counts_for_nothing(self):
        log = self.result["notice_tools"]["notice_log"]
        self.assertEqual((log["entries"], log["matched_captured_meetings"]), (1, 0))
        self.assertEqual(self.result["meetings"]["outside_window"], 1)
        self.assertEqual(self.result["training"]["opt_out_not_recorded"], ["bram.oduya@example.com"])


class NoVerdictWords(unittest.TestCase):
    def test_rendered_reports_never_contain_verdict_words_outside_quotes(self):
        for name, receipt in (
            ("business", business_receipt()),
            ("enterprise", enterprise_receipt()),
            ("adversarial", adversarial_receipt()),
        ):
            with self.subTest(run=name):
                report = RENDER.render(ANALYSE.analyse(receipt))
                self.assertIsNone(VERDICT_WORDS.search(own_words(report)))
                self.assertIsNone(RANKING_WORDS.search(report))

    def test_checker_catches_a_planted_verdict(self):
        self.assertIsNotNone(VERDICT_WORDS.search(own_words("We are compliant.\n> quoted lawful text")))
        self.assertIsNone(VERDICT_WORDS.search(own_words("> quoted lawful text")))


class ScriptsAndExitCodes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, doc):
        path = self.dir / name
        path.write_text(doc if isinstance(doc, str) else json.dumps(doc))
        return str(path)

    def test_findings_exit_1_and_stdout_has_no_titles_or_addresses(self):
        code, out = run_script(ANALYSE, [self.write("r.json", business_receipt())])
        self.assertEqual(code, 1)
        summary = json.loads(out)
        self.assertEqual(summary["external_without_recorded_notice"], TRUTH["external_without_recorded_notice"])
        self.assertNotIn("@", out)
        self.assertNotIn("Hollin Mills", out)

    def test_clean_evidence_exits_0(self):
        receipt = business_receipt()
        receipt["notice_log"]["note_ids"] = [m["note_id"] for m in receipt["meetings"]]
        for user in receipt["profile"]["users"]:
            user["training_opt_out"] = True
        code, out = run_script(ANALYSE, [self.write("r.json", receipt)])
        self.assertEqual(code, 0, out)

    def test_malformed_receipts_exit_2_with_fixed_codes(self):
        good = business_receipt()
        bad_meetings = dict(good, meetings={"not": "a list"})
        bad_plan = dict(good, plan={"plan": "platinum"})
        cases = {
            "not json {": "invalid_receipt",
            json.dumps({"receipt_kind": "something-else", "schema_version": 1}): "invalid_receipt",
            json.dumps(bad_meetings): "invalid_receipt",
            json.dumps(bad_plan): "invalid_receipt",
        }
        for index, (text, expected) in enumerate(cases.items()):
            with self.subTest(case=index):
                code, out = run_script(ANALYSE, [self.write(f"bad{index}.json", text)])
                self.assertEqual((code, json.loads(out)["error"]), (2, expected))
        code, out = run_script(ANALYSE, [str(self.dir / "absent.json")])
        self.assertEqual((code, json.loads(out)["error"]), (2, "receipt_not_found"))

    def test_render_writes_private_report_and_refuses_overwrite(self):
        receipt = self.write("r.json", business_receipt())
        report = self.dir / "report.md"
        code, _ = run_script(RENDER, [receipt, "--out", str(report)])
        self.assertEqual(code, 1)
        self.assertEqual(report.stat().st_mode & 0o777, 0o600)
        code, out = run_script(RENDER, [receipt, "--out", str(report)])
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))

    def test_worked_example_report_matches_the_renderer(self):
        example = (SKILL / "references/worked-example.md").read_text()
        report = RENDER.render(ANALYSE.analyse(business_receipt()))
        self.assertIn(report.strip(), example)


if __name__ == "__main__":
    unittest.main()
