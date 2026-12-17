"""mistral-failure-triage analysis over the synthetic seed fixtures; no network, no key.

Asserts every planted answer in the triage and adversarial rows of seed record 004 and in the
skill's fixtures/ground_truth.json.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/saas-packs/mistral-pack/skills/mistral-failure-triage"
SCRIPTS = SKILL / "scripts"
FIXTURES = SKILL / "fixtures"
sys.path.insert(0, str(SCRIPTS))


import capture_triage as CAPTURE  # noqa: E402
import classify_errors as CLASSIFY  # noqa: E402
import mistral_api as API  # noqa: E402
import redact_bundle as BUNDLE  # noqa: E402
import render_packet as PACKET  # noqa: E402
import window_stats as STATS  # noqa: E402

GT = json.loads((FIXTURES / "ground_truth.json").read_text())
NOW = dt.datetime(2026, 12, 16, 12, 0, tzinfo=dt.timezone.utc)


def capture_receipt(log, window, skip_status=False, out_dir=None):
    out_dir = Path(out_dir or tempfile.mkdtemp())
    out = out_dir / "receipt.json"
    argv = [
        "--log",
        str(FIXTURES / log),
        "--window-start",
        window["start"],
        "--window-end",
        window["end"],
        "--offline-captures",
        str(FIXTURES / "triage/captures"),
        "--out",
        str(out),
    ]
    if skip_status:
        argv.append("--skip-status")
    client = API.Client.from_fixtures(FIXTURES / "triage/captures")
    code = CAPTURE.main(argv, client=client, now=NOW)
    assert code == 0, code
    return CLASSIFY.load_receipt(out), out


class SeedRecordTests(unittest.TestCase):
    """The ground-truth file states exactly what seed record 004 plants."""

    def test_ground_truth_matches_seed_record_numbers(self):
        t = GT["triage"]
        codes = {k: v["http_codes"] for k, v in t["classes"].items()}
        self.assertEqual(codes["rate_limited_own_limit"], {"429/1300": 212})
        self.assertEqual(codes["backend_out_of_capacity"], {"503/3505": 41})
        self.assertEqual(codes["spend_limit_api_key"], {"402/2313": 9})
        self.assertEqual(codes["invalid_model"], {"400/1500": 3})
        self.assertEqual(codes["invalid_api_key"], {"401/-": 1})
        self.assertEqual((t["records"], t["ok"]), (500, 234))
        self.assertEqual(t["classes"]["rate_limited_own_limit"]["first_minute"], 7)
        self.assertEqual(t["status_components"], 16)

    def test_fixtures_are_labelled_synthetic(self):
        self.assertIn("SYNTHETIC", (FIXTURES / "README.md").read_text())
        for line in (FIXTURES / "triage/app-log-window.jsonl").read_text().splitlines():
            self.assertIs(json.loads(line)["_synthetic"], True)
        for name in ("status-summary.json", "status-incidents.json", "v1__models.json"):
            self.assertIs(json.loads((FIXTURES / "triage/captures" / name).read_text())["_synthetic"], True)

    def test_status_fixture_has_the_sixteen_live_component_names(self):
        summary = json.loads((FIXTURES / "triage/captures/status-summary.json").read_text())
        names = {c["name"] for c in summary["components"]}
        self.assertEqual(len(names), 16)
        self.assertEqual({n for n in names if not n.endswith(" API")}, {"Console", "Vibe"})


class TriageWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.receipt, cls.path = capture_receipt(GT["triage"]["log"], GT["triage"]["window"], out_dir=cls.tmp.name)
        cls.classes = CLASSIFY.classify(cls.receipt)
        cls.stats = STATS.stats(cls.receipt)
        cls.packet = PACKET.build(cls.receipt)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_totals(self):
        t = GT["triage"]
        self.assertEqual(
            (self.classes["records"], self.classes["ok"], self.classes["errors"]), (t["records"], t["ok"], t["errors"])
        )

    def test_every_planted_class(self):
        got = {c["class"]: c for c in self.classes["classes"]}
        self.assertEqual(set(got), set(GT["triage"]["classes"]))
        for name, want in GT["triage"]["classes"].items():
            with self.subTest(name=name):
                self.assertEqual(got[name]["http_codes"], want["http_codes"])
                self.assertEqual(got[name]["owner"], want["owner"])
                self.assertEqual(got[name]["confirmed"], want["confirmed"])
                self.assertEqual(got[name]["first_at"], want["first_at"])
                self.assertEqual(got[name]["type_mismatches"], 0)
        self.assertEqual(got["spend_limit_api_key"]["spend_limit_scope"], "api_key")
        self.assertEqual(got["invalid_api_key"]["basis"], "status_only")

    def test_invalid_model_names_the_model(self):
        models = {r["message_model"] for r in self.receipt["records"] if r.get("code") == "1500"}
        self.assertEqual(models, {GT["triage"]["classes"]["invalid_model"]["message_model"]})

    def test_incident_overlap(self):
        inc = GT["triage"]["incidents"]
        self.assertEqual(self.receipt["status"]["incidents_in_feed"], inc["in_feed"])
        self.assertEqual(len(self.receipt["status"]["incidents"]), inc["overlapping"])
        found = self.receipt["status"]["incidents"][0]
        self.assertEqual(found["id"], inc["overlapping_id"])
        self.assertEqual(found["components"], [inc["component"]])
        self.assertEqual(found["affected_statuses"], [inc["affected_status"]])
        self.assertEqual((found["started_at"], found["resolved_at"]), ("2026-12-15T14:30:00Z", "2026-12-15T14:45:00Z"))
        self.assertEqual(self.stats["incidents"]["errors_in_incident"], inc["errors_in_incident"])
        self.assertEqual(self.stats["incidents"]["errors_in_incident_pct"], inc["errors_in_incident_pct"])
        per_class = {c["class"]: c["in_incident"] for c in self.stats["classes"]}
        for name, want in GT["triage"]["classes"].items():
            self.assertEqual(per_class[name], want["in_incident"], name)

    def test_capacity_errors_all_inside_the_incident(self):
        cap = next(c for c in self.stats["classes"] if c["class"] == "backend_out_of_capacity")
        self.assertEqual(cap["in_incident"], cap["count"])
        self.assertEqual(cap["in_incident_pct"], 100.0)

    def test_verdict_is_our_own_rate_limit_not_the_incident(self):
        want = GT["triage"]["verdict"]
        got = self.stats["verdict"]
        for key in ("primary_class", "primary_owner", "primary_count", "primary_share_of_errors_pct"):
            self.assertEqual(got[key], want[key], key)
        self.assertIs(got["incident_explains_primary"], False)

    def test_peak_and_latency(self):
        self.assertEqual(self.stats["peak_error_minute"], GT["triage"]["peak_error_minute"])
        self.assertEqual(self.stats["latency_ok_ms"], GT["triage"]["latency_ok_ms"])

    def test_confirmed_versus_inferred(self):
        self.assertEqual(self.packet["confirmed"], GT["triage"]["confirmed"])
        self.assertEqual(self.packet["inferred"], GT["triage"]["inferred"])

    def test_probe_state_and_named_header_state(self):
        probe = self.receipt["probe"]["standard"]
        self.assertEqual(probe["state"], GT["triage"]["probe"]["state"])
        self.assertEqual(probe["model_count"], GT["triage"]["probe"]["model_count"])
        self.assertEqual(probe["rate_limit"]["state"], GT["triage"]["probe"]["rate_limit_headers"])
        self.assertIn("no_rate_limit_headers_observed", {g["code"] for g in self.packet["gaps"]})

    def test_receipt_is_private_and_complete(self):
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertIs(self.receipt["collection_complete"], True)
        self.assertEqual(self.receipt["log"]["records_in_window"], 500)

    def test_markdown_packet_states_the_verdict_and_read_only_note(self):
        text = PACKET.markdown(self.packet)
        self.assertIn("Primary cause: `rate_limited_own_limit` (owner: **ours**), 212 of 266 errors (79.7%)", text)
        self.assertIn("does not explain it", text)
        self.assertIn("53 of 266 errors (19.9%)", text)
        self.assertIn("SYNTHETIC data", text)
        self.assertIn("This packet changes nothing", text)

    def test_reference_table_age_and_staleness(self):
        ref = self.classes["reference_table"]
        self.assertEqual((ref["retrieved"], ref["age_days"], ref["stale"]), ("2026-12-16", 0, False))
        old = json.loads(json.dumps(self.receipt))
        old["capture"]["finished_at"] = "2027-02-01T00:00:00Z"
        self.assertTrue(CLASSIFY.classify(old)["reference_table"]["stale"])
        self.assertIn("reference_table_stale", {g["code"] for g in PACKET.build(old)["gaps"]})

    def test_bundle_is_allowlist_only(self):
        bundle = BUNDLE.build_bundle(self.receipt, samples=2)
        self.assertEqual(bundle["redactions_applied"], 0)
        for samples in bundle["samples"].values():
            self.assertLessEqual(len(samples), 2)
            for sample in samples:
                self.assertEqual(
                    set(sample), {"ts", "status", "code", "type", "model", "request_id", "rate_limit_headers"}
                )
        text = json.dumps(bundle)
        for planted in (
            "Rate limit exceeded",
            "Invalid model:",
            "Service tier capacity",
            "Resets on",
            "Invalid API Key",
        ):
            self.assertNotIn(planted, text)


class IncidentVerdictTests(unittest.TestCase):
    """The incident clause never claims more, or less, than the status evidence supports."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.read, _ = capture_receipt(GT["triage"]["log"], GT["triage"]["window"], out_dir=cls.tmp.name)
        skipped_dir = Path(cls.tmp.name) / "skipped"
        skipped_dir.mkdir()
        cls.skipped, _ = capture_receipt(
            GT["triage"]["log"], GT["triage"]["window"], skip_status=True, out_dir=skipped_dir
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def with_incident(self, components, start="2026-12-15T14:00:00Z", end="2026-12-15T15:00:00Z"):
        receipt = json.loads(json.dumps(self.read))
        receipt["status"]["incidents"] = [
            {
                "id": "SYNTHETIC-inc-x",
                "impact": "minor",
                "started_at": start,
                "resolved_at": end,
                "components": components,
                "affected_statuses": ["degraded_performance"],
            }
        ]
        return receipt

    def test_status_not_read_leaves_every_incident_figure_unknown(self):
        got = STATS.stats(self.skipped)
        self.assertIsNone(got["verdict"]["incident_explains_primary"])
        self.assertIsNone(got["verdict"]["primary_in_incident_pct"])
        self.assertEqual(got["verdict"]["incident_overlap"], "unknown_status_not_read")
        self.assertIsNone(got["incidents"]["errors_in_incident"])
        self.assertIsNone(got["incidents"]["errors_in_incident_pct"])
        self.assertIsNone(got["incidents"]["overlapping"])
        for c in got["classes"]:
            self.assertIsNone(c["in_incident"], c["class"])
            self.assertIsNone(c["in_incident_pct"], c["class"])
        text = PACKET.markdown(PACKET.build(self.skipped))
        self.assertIn("Incident overlap unknown: status JSON not read", text)
        self.assertNotIn("does not explain", text)
        self.assertNotIn("0.0%) fall inside", text)
        self.assertIn("status_not_read", text)

    def test_status_read_but_unreadable_incident_list_is_not_used_when_not_read(self):
        receipt = self.with_incident(["Completion API"])
        receipt["status"]["read"] = False
        self.assertIsNone(STATS.stats(receipt)["verdict"]["incident_explains_primary"])

    def test_incident_never_explains_our_own_class(self):
        receipt = self.with_incident(["OCR API"])
        verdict = STATS.stats(receipt)["verdict"]
        self.assertEqual((verdict["primary_class"], verdict["primary_owner"]), ("rate_limited_own_limit", "ours"))
        self.assertEqual(verdict["primary_in_incident_pct"], 100.0)
        self.assertEqual(verdict["incident_overlap"], "coincident_own_class")
        self.assertIs(verdict["incident_explains_primary"], False)
        text = PACKET.markdown(PACKET.build(receipt))
        self.assertIn("the class is our own, so the incident does not explain it", text)
        self.assertNotIn("likely explains", text)

    def test_mistral_class_overlap_is_labelled_time_only(self):
        receipt = json.loads(json.dumps(self.read))
        receipt["records"] = [r for r in receipt["records"] if r.get("code") == "3505"]
        verdict = STATS.stats(receipt)["verdict"]
        self.assertEqual((verdict["primary_class"], verdict["primary_owner"]), ("backend_out_of_capacity", "mistral"))
        self.assertEqual(verdict["incident_overlap"], "time_overlap_only")
        self.assertIs(verdict["incident_explains_primary"], True)
        text = PACKET.markdown(PACKET.build(receipt))
        self.assertIn("time overlap only; incident components were not matched", text)
        self.assertIn("likely explains it", text)

    def test_offline_replay_has_no_read_time_and_derives_synthetic_from_markers(self):
        self.assertIsNone(self.read["status"]["read_at"])
        self.assertIs(self.read["capture"]["offline_replay"], True)
        self.assertEqual(self.read["synthetic_sources"], ["incidents", "log", "status"])
        self.assertIs(self.read["synthetic"], True)
        self.assertIn("replayed from a saved capture", PACKET.markdown(PACKET.build(self.read)))

    def test_real_log_replayed_offline_is_not_labelled_synthetic(self):
        with tempfile.TemporaryDirectory() as tmp:
            captures = Path(tmp) / "captures"
            captures.mkdir()
            for src in (FIXTURES / "triage/captures").iterdir():
                doc = json.loads(src.read_text())
                doc.pop("_synthetic", None)
                (captures / src.name).write_text(json.dumps(doc))
            log = Path(tmp) / "log.jsonl"
            log.write_text(json.dumps({"ts": "2026-12-15T14:10:00Z", "status": 200, "model": "m"}) + "\n")
            out = Path(tmp) / "receipt.json"
            argv = ["--log", str(log), "--window-start", "2026-12-15T14:00:00Z"]
            argv += ["--window-end", "2026-12-15T15:00:00Z", "--offline-captures", str(captures), "--out", str(out)]
            client = API.Client.from_fixtures(captures)
            self.assertEqual(CAPTURE.main(argv, client=client, now=NOW), 0)
            receipt = CLASSIFY.load_receipt(out)
        self.assertIs(receipt["synthetic"], False)
        self.assertIs(receipt["capture"]["offline_replay"], True)
        self.assertNotIn("SYNTHETIC data", PACKET.markdown(PACKET.build(receipt)))


class WorkedExampleTests(unittest.TestCase):
    """references/worked-example.md shows the exact commands and their real output."""

    TEXT = (SKILL / "references/worked-example.md").read_text()

    def test_commands_name_the_offline_captures(self):
        flag = '--offline-captures "${CLAUDE_SKILL_DIR}/fixtures/triage/captures"'
        self.assertEqual(self.TEXT.count(flag), 2)

    def test_packet_block_is_the_real_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt, _ = capture_receipt(GT["triage"]["log"], GT["triage"]["window"], out_dir=tmp)
        block = self.TEXT.split("````markdown\n", 1)[1].split("\n````", 1)[0]
        self.assertEqual(block + "\n", PACKET.markdown(PACKET.build(receipt)))


class FreeModeTrapTests(unittest.TestCase):
    def test_limit_zero_is_no_budget_not_raise_the_limit(self):
        fm = GT["free_mode"]
        with tempfile.TemporaryDirectory() as tmp:
            receipt, _ = capture_receipt(fm["log"], fm["window"], skip_status=True, out_dir=tmp)
        got = {c["class"]: c for c in CLASSIFY.classify(receipt)["classes"]}
        self.assertEqual(set(got), set(fm["classes"]))
        self.assertNotIn(fm["must_not_classify_as"], got)
        entry = got["free_mode_no_api_budget"]
        self.assertEqual(entry["http_codes"], {"429/1300": 3})
        self.assertEqual((entry["owner"], entry["confirmed"]), ("ours", True))
        self.assertIn("raising it cannot help", entry["next_action"])
        self.assertEqual(STATS.stats(receipt)["verdict"]["primary_class"], "free_mode_no_api_budget")

    def test_same_code_with_a_normal_limit_is_our_limit(self):
        record = {"ts": "2026-12-15T09:00:00Z", "status": 429, "code": "1300", "type": "rate_limited"}
        record["rate_limit_headers"] = {"x-ratelimit-limit-req-minute": "120"}
        self.assertEqual(CLASSIFY.classify_record(record)["class"], "rate_limited_own_limit")


class ClassifierTableTests(unittest.TestCase):
    def rec(self, status, code=None, etype=None):
        return {"ts": "2026-12-15T09:00:00Z", "status": status, "code": code, "type": etype, "rate_limit_headers": {}}

    def test_prd_code_table(self):
        cases = {
            (402, "2314"): ("no_api_budget", "ours"),
            (402, "2308"): ("wallet_depleted", "ours"),
            (402, "2300"): ("monthly_spending_limit_reached", "ours"),
            (402, "2302"): ("payment_failure", "ours"),
            (402, "2304"): ("vibe_budget_exhausted", "ours"),
            (402, "2306"): ("organization_has_no_plan", "ours"),
            (403, "2305"): ("organization_inactive", "ours"),
            (403, "2306"): ("api_tier_pending", "ours"),
            (403, "2307"): ("spend_check_denied", "ours"),
            (429, "3505"): ("backend_out_of_capacity", "mistral"),
            (429, "3801"): ("backend_out_of_capacity", "mistral"),
            (503, "3801"): ("backend_out_of_capacity", "mistral"),
            (400, "3730"): ("ocr_too_many_pages", "ours"),
            (400, "1500"): ("invalid_model", "ours"),
        }
        for (status, code), (name, owner) in cases.items():
            with self.subTest(status=status, code=code):
                got = CLASSIFY.classify_record(self.rec(status, code))
                self.assertEqual((got["class"], got["owner"], got["confirmed"]), (name, owner, True))

    def test_every_spending_limit_scope(self):
        for code, scope in {
            "2309": "organization",
            "2310": "workspace",
            "2311": "user_group",
            "2312": "user",
            "2313": "api_key",
        }.items():
            self.assertEqual(CLASSIFY.classify_record(self.rec(402, code))["spend_limit_scope"], scope)

    def test_3740_is_issue_reported_undocumented(self):
        got = CLASSIFY.classify_record(self.rec(400, "3740"))
        self.assertEqual(got["class"], "ocr_document_rejected_undocumented")
        self.assertEqual(
            (got["basis"], got["confirmed"], got["owner"]), ("issue_reported_undocumented", False, "unknown")
        )

    def test_status_only_is_inferred(self):
        for status, name in ((429, "rate_limited_unclassified"), (503, "server_error"), (402, "payment_required")):
            got = CLASSIFY.classify_record(self.rec(status))
            self.assertEqual((got["class"], got["basis"], got["confirmed"]), (name, "status_only", False))

    def test_type_cross_check(self):
        self.assertTrue(CLASSIFY.classify_record(self.rec(429, "1300", "invalid_model"))["type_mismatch"])
        self.assertFalse(CLASSIFY.classify_record(self.rec(429, "1300", "rate_limited"))["type_mismatch"])

    def test_every_class_has_an_owner_and_action(self):
        names = {v[0] for v in API.ERROR_TABLE.values()} | {v[0] for v in API.STATUS_FALLBACK.values()}
        names |= {"free_mode_no_api_budget", "server_error", "http_error", "ocr_document_rejected_undocumented"}
        for name in names:
            self.assertIn(name, CLASSIFY.CLASS_TABLE, name)


class AdversarialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        adv = GT["adversarial"]
        cls.receipt, cls.path = capture_receipt(adv["log"], adv["window"], skip_status=True, out_dir=cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        adv = GT["adversarial"]
        summary = CLASSIFY.classify(self.receipt)
        self.assertEqual(
            (summary["records"], summary["ok"], summary["errors"]), (adv["records"], adv["ok"], adv["errors"])
        )
        self.assertEqual({c["class"]: c["count"] for c in summary["classes"]}, adv["classes"])
        self.assertEqual(sum(c["type_mismatches"] for c in summary["classes"]), adv["type_mismatches"])
        self.assertEqual(self.receipt["log"]["lines_malformed"], adv["lines_malformed"])

    def test_no_planted_text_reaches_any_output(self):
        outputs = {
            "receipt": self.path.read_text(),
            "classes": json.dumps(CLASSIFY.classify(self.receipt)),
            "stats": json.dumps(STATS.stats(self.receipt)),
            "bundle": json.dumps(BUNDLE.build_bundle(self.receipt)),
            "packet_json": json.dumps(PACKET.build(self.receipt)),
            "packet_md": PACKET.markdown(PACKET.build(self.receipt)),
        }
        for name, text in outputs.items():
            for forbidden in GT["adversarial"]["forbidden_in_any_output"]:
                with self.subTest(output=name, forbidden=forbidden):
                    self.assertNotIn(forbidden.lower(), text.lower())

    def test_hostile_fields_become_placeholders(self):
        models = {r["model"] for r in self.receipt["records"]}
        self.assertIn("[unrecognised]", models)
        ids = {r["request_id"] for r in self.receipt["records"]}
        self.assertIn("[redacted]", ids)
        invalid = next(r for r in self.receipt["records"] if r.get("code") == "1500")
        self.assertIsNone(invalid["message_model"])


class ReceiptValidationTests(unittest.TestCase):
    def base(self):
        return {
            "schema_version": 1,
            "receipt_kind": "mistral-failure-triage",
            "window": {"start": "2026-12-15T14:00:00Z", "end": "2026-12-15T15:00:00Z"},
            "records": [],
        }

    def test_rejections(self):
        cases = {
            "not-a-triage-receipt": dict(self.base(), receipt_kind="other"),
            "unsupported-schema-version": dict(self.base(), schema_version=2),
            "window-invalid": dict(
                self.base(), window={"start": "2026-12-15T15:00:00Z", "end": "2026-12-15T14:00:00Z"}
            ),
            "record-outside-window": dict(self.base(), records=[{"ts": "2026-12-15T16:00:00Z", "status": 429}]),
            "record-invalid": dict(self.base(), records=[{"ts": "2026-12-15T14:10:00Z", "status": "429"}]),
        }
        for code, receipt in cases.items():
            with self.subTest(code=code):
                with self.assertRaises(CLASSIFY.ReceiptError) as ctx:
                    CLASSIFY.validate_receipt(receipt)
                self.assertEqual(str(ctx.exception), code)

    def test_empty_window_reports_no_errors(self):
        receipt = dict(self.base(), capture={"finished_at": "2026-12-16T00:00:00Z"})
        packet = PACKET.build(receipt)
        self.assertIsNone(packet["verdict"]["primary_class"])
        self.assertIn("no_errors_in_window", {g["code"] for g in packet["gaps"]})
        self.assertIn("status_not_read", {g["code"] for g in packet["gaps"]})

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{}")
            for module in (CLASSIFY, STATS, BUNDLE, PACKET):
                self.assertEqual(module.main([str(bad)]), 2)


if __name__ == "__main__":
    unittest.main()
