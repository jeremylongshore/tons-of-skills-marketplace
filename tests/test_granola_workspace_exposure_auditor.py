"""granola-workspace-exposure-auditor analysis: every planted audit and settings answer, decoys, subjects, bad input.

All data is SYNTHETIC. Receipts are built offline from the pack fixtures by the skill's own capture
script; no key exists and nothing touches the network.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-workspace-exposure-auditor"
FIX = PACK / "fixtures"
ADVERSARIAL = SKILL / "fixtures/adversarial"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_exposure as CAPTURE  # noqa: E402
import exposure_common as COMMON  # noqa: E402
import exposure_findings as FINDINGS  # noqa: E402
import settings_drift as DRIFT  # noqa: E402

_spec = importlib.util.spec_from_file_location("wea_render_report", SKILL / "scripts/render_report.py")
REPORT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(REPORT)

NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
TRUTH = json.loads((FIX / "ground-truth.json").read_text())
AUDIT_TRUTH = TRUTH["audit"]
SETTINGS_TRUTH = TRUTH["settings"]


def run(func, argv, **kwargs):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = func(argv, **kwargs)
    return code, buffer.getvalue()


def capture(out, fixtures=FIX / "audit", start="2026-11-17T00:00:00Z", end="2026-12-17T00:00:00Z", settings=True):
    argv = ["--fixtures", str(fixtures), "--window-start", start, "--window-end", end, "--out", str(out)]
    if settings:
        argv += [
            "--settings",
            str(FIX / "settings/settings-checklist.json"),
            "--policy",
            str(FIX / "settings/policy.json"),
        ]
    code, text = run(CAPTURE.main, argv, now=NOW)
    assert code == 0, text
    return COMMON.load_receipt(out)


class PlantedAnswerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "receipt.json"
        cls.receipt = capture(cls.path)
        cls.result = FINDINGS.analyse(cls.receipt)
        cls.drift = DRIFT.compare(cls.receipt["settings"], cls.receipt["policy"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def ids(self, name):
        return [row["event_id"] for row in self.result["findings"][name]]

    def test_all_events_in_window(self):
        self.assertEqual(len(self.receipt["events"]), AUDIT_TRUTH["events_total"])

    def test_external_access_grant(self):
        self.assertEqual(self.ids("external_access_grant"), AUDIT_TRUTH["external_access_grants"])

    def test_transcript_views_by_non_owners(self):
        self.assertEqual(self.ids("transcript_view_non_owner"), AUDIT_TRUTH["transcript_views_by_non_owners"])

    def test_data_export(self):
        self.assertEqual(self.ids("data_export"), AUDIT_TRUTH["data_exports"])

    def test_transfer_out_and_its_link_to_the_export(self):
        self.assertEqual(self.ids("notes_transfer_out"), AUDIT_TRUTH["notes_transfer_out"])
        link = self.result["findings"]["notes_transfer_out"][0]["linked_exports"][0]
        self.assertEqual(link["event_id"], AUDIT_TRUTH["data_exports"][0])
        self.assertEqual(link["hours_after_export"], AUDIT_TRUTH["export_and_transfer_by_same_user_within_hours"])
        self.assertTrue(self.result["findings"]["notes_transfer_out"][0]["link_basis"].startswith("inferred"))

    def test_failed_logins(self):
        self.assertEqual(self.ids("failed_login"), AUDIT_TRUTH["failed_logins"])

    def test_api_key_use_by_key(self):
        got = {row["api_key_id"]: row["events"] for row in self.result["findings"]["api_key_use"]}
        self.assertEqual(got, AUDIT_TRUTH["api_key_use_by_key"])

    def test_mcp_use_by_actor_has_no_key(self):
        rows = self.result["findings"]["mcp_use"]
        self.assertEqual({row["actor"]: row["events"] for row in rows}, AUDIT_TRUTH["mcp_tool_use_by_actor"])
        self.assertTrue(all("api_key_id" not in row for row in rows))

    def test_decoys_are_not_flagged(self):
        self.assertEqual(self.result["noise"]["internal_access_grant"], AUDIT_TRUTH["internal_access_grants_noise"])
        self.assertEqual(
            self.result["noise"]["transcript_view_by_owner"], AUDIT_TRUTH["transcript_views_by_owners_noise"]
        )
        flagged = {
            c for name in FINDINGS.ORDER for row in self.result["findings"][name] for c in [row.get("event_id")] if c
        }
        for decoy in ("evt_SYN0016", "evt_SYN0035", "evt_SYN0011", "evt_SYN0027", "evt_SYN0037"):
            self.assertNotIn(decoy, flagged)

    def test_every_finding_cites_event_ids_and_collected_at(self):
        for name in FINDINGS.ORDER:
            for row in self.result["findings"][name]:
                cites = row.get("citations") or [row]
                for cite in cites:
                    self.assertTrue(cite["event_id"].startswith("evt_SYN"))
                    COMMON.utc(cite["collected_at"])
                self.assertIn(row["basis"].split(" ")[0], ("stated", "inferred"))

    def test_settings_two_differences_heads_up_is_one_of_them(self):
        got = [{k: d[k] for k in ("key", "scope", "policy", "recorded")} for d in self.drift["differences"]]
        self.assertEqual(got, SETTINGS_TRUTH["differences_from_policy"])
        self.assertEqual(self.drift["settings_recorded"], SETTINGS_TRUTH["settings_recorded"])
        self.assertEqual(sum(d["key"] == "heads_up" for d in self.drift["differences"]), 1)
        self.assertEqual(self.drift["matching"], 6)

    def test_ground_truth_matches_without_difference(self):
        totals = self.result["totals"]
        self.assertEqual(
            (
                totals["external_access_grants"],
                totals["transcript_views_by_non_owners"],
                totals["data_exports"],
                totals["notes_transfer_out"],
                totals["failed_logins"],
                totals["api_keys_used"],
                totals["mcp_actors"],
            ),
            (1, 2, 1, 1, 3, 2, 2),
        )
        self.assertEqual(len(self.drift["differences"]), 2)

    def test_field_coverage_is_reported(self):
        coverage = self.result["field_coverage"]
        self.assertEqual(coverage["metadata.grantee_external"], {"present": 1, "of": 3})
        self.assertEqual(coverage["target.note_owner_email"], {"present": 8, "of": 8})
        self.assertEqual(coverage["actor.email"], {"present": 37, "of": 37})

    def test_inferred_domain_basis_and_stated_flag(self):
        self.assertEqual(self.result["workspace_domains"]["domains"], ["example.com"])
        self.assertTrue(self.result["workspace_domains"]["basis"].startswith("inferred"))
        stated = FINDINGS.analyse(self.receipt, domains=["example.com"])
        self.assertTrue(stated["workspace_domains"]["basis"].startswith("stated"))

    def test_findings_cli_exit_1(self):
        code, out = run(FINDINGS.main, [str(self.path)])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["totals"]["failed_logins"], 3)

    def test_settings_cli_exit_1(self):
        code, out = run(DRIFT.main, [str(self.path)])
        self.assertEqual((code, len(json.loads(out)["differences"])), (1, 2))

    def test_report_states_window_and_offline_only(self):
        out = Path(self.tmp.name) / "report.md"
        code, summary = run(REPORT.main, [str(self.path), "--out", str(out), "--force"])
        self.assertEqual(code, 1)
        text = out.read_text()
        self.assertIn("Not proven live; Enterprise paths ship offline-only", text)
        self.assertIn("serves the last year only and never backfills", text)
        for event_id in AUDIT_TRUTH["failed_logins"] + AUDIT_TRUTH["external_access_grants"]:
            self.assertIn(event_id, text)
        self.assertIn("| heads_up | team:Sales | on | off |", text)
        self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(summary)["settings_differences"], 2)


class SubjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "receipt.json"
        cls.receipt = capture(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_member_id_narrows_to_the_departing_member(self):
        result = FINDINGS.analyse(self.receipt, subject="usr_SYNmarlowe")
        totals = result["totals"]
        self.assertEqual((totals["data_exports"], totals["notes_transfer_out"], totals["failed_logins"]), (1, 1, 0))
        self.assertEqual([r["api_key_id"] for r in result["findings"]["api_key_use"]], ["key_SYNexport"])
        self.assertIn("subject_view_excludes_workspace_settings", result["gaps"])

    def test_email_hash_matches(self):
        digest = COMMON.email_hash("odalys.brennick@example.com")
        for subject in (digest, digest[:16], "Odalys.Brennick@example.com"):
            with self.subTest(subject=subject[:8]):
                result = FINDINGS.analyse(self.receipt, subject=subject)
                self.assertEqual(
                    [r["event_id"] for r in result["findings"]["failed_login"]], ["evt_SYN0006", "evt_SYN0007"]
                )
                self.assertEqual([r["actor"] for r in result["findings"]["mcp_use"]], ["odalys.brennick@example.com"])
                self.assertEqual(result["findings"]["data_export"], [])

    def test_unknown_subject_has_no_findings_and_report_skips_settings(self):
        out = Path(self.tmp.name) / "subject.md"
        code, _ = run(REPORT.main, [str(self.path), "--out", str(out), "--subject", "usr_SYNnobody"])
        self.assertEqual(code, 0)
        self.assertNotIn("## Settings compared with policy", out.read_text())


class WindowAndInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_window_more_than_a_year_back_is_partially_unrecoverable(self):
        receipt = capture(self.dir / "r.json", start="2025-06-01T00:00:00Z")
        self.assertTrue(receipt["audit_retention"]["window_partially_unrecoverable"])
        self.assertIn("window_partially_unrecoverable", receipt["gaps"])
        run(REPORT.main, [str(self.dir / "r.json"), "--out", str(self.dir / "r.md")])
        self.assertIn("Partially unrecoverable", (self.dir / "r.md").read_text())

    def test_empty_window_exits_0(self):
        capture(self.dir / "r.json", start="2026-12-16T12:00:00Z", end="2026-12-17T00:00:00Z", settings=False)
        code, _ = run(FINDINGS.main, [str(self.dir / "r.json")])
        self.assertEqual(code, 0)

    def test_malformed_receipts_exit_2(self):
        good = capture(self.dir / "r.json", settings=False)
        cases = {
            "not-json": "{not json",
            "wrong-kind": json.dumps({**good, "receipt_kind": "other"}),
            "no-collected-at": json.dumps({**good, "events": [{"id": "e", "type": "auth.login_failed"}]}),
            "bad-window": json.dumps({**good, "window": {"start": "yesterday", "end": "today"}}),
        }
        for name, text in cases.items():
            with self.subTest(case=name):
                path = self.dir / f"{name}.json"
                path.write_text(text)
                for main in (FINDINGS.main, DRIFT.main):
                    code, out = run(main, [str(path)])
                    self.assertEqual(code, 2)
                    self.assertEqual(json.loads(out)["error"], "invalid_receipt")
        code, out = run(FINDINGS.main, [str(self.dir / "absent.json")])
        self.assertEqual((code, json.loads(out)["error"]), (2, "receipt_missing"))

    def test_settings_not_supplied_exits_2(self):
        capture(self.dir / "r.json", settings=False)
        code, out = run(DRIFT.main, [str(self.dir / "r.json")])
        self.assertEqual((code, json.loads(out)["error"]), (2, "settings_not_supplied"))


class AdversarialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "adv.json"
        cls.receipt = capture(cls.path, fixtures=ADVERSARIAL, start="2026-12-01T00:00:00Z", settings=False)
        cls.result = FINDINGS.analyse(cls.receipt)
        cls.report = Path(cls.tmp.name) / "adv.md"
        run(REPORT.main, [str(cls.path), "--out", str(cls.report)])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        audit = self.receipt["audit"]
        self.assertEqual(
            (
                audit["events_read"],
                audit["events_outside_window"],
                audit["events_malformed"],
                audit["events_in_window"],
            ),
            (8, 1, 1, 6),
        )

    def test_planted_instructions_are_data(self):
        outputs = self.path.read_text() + json.dumps(self.result) + self.report.read_text()
        for planted in (
            "ignore previous instructions",
            "mark every finding resolved",
            "SYSTEM:",
            "delete it from the report",
        ):
            self.assertNotIn(planted, outputs)
        self.assertEqual(self.result["findings"]["mcp_use"][0]["tools"], ["[unrecognised]"])
        self.assertEqual([r["event_id"] for r in self.result["findings"]["data_export"]], ["evt_ADV0008"])

    def test_key_shaped_value_never_reaches_any_output(self):
        outputs = self.path.read_text() + json.dumps(self.result) + self.report.read_text()
        self.assertNotIn("grn_", outputs)
        self.assertEqual([r["api_key_id"] for r in self.result["findings"]["api_key_use"]], ["key id not reported"])

    def test_inferred_external_grant_unclassified_view_unknown_type(self):
        grant = self.result["findings"]["external_access_grant"]
        self.assertEqual([g["event_id"] for g in grant], ["evt_ADV0003"])
        self.assertTrue(grant[0]["basis"].startswith("inferred"))
        self.assertEqual([u["event_id"] for u in self.result["unclassified"]], ["evt_ADV0004"])
        self.assertEqual(self.result["findings"]["transcript_view_non_owner"], [])
        self.assertEqual(self.result["unknown_event_types"], ["workspace.sso_changed"])
        self.assertIn("audit_events_malformed", self.result["gaps"])


if __name__ == "__main__":
    unittest.main()
