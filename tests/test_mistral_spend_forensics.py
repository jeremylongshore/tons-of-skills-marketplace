"""Offline tests for the Mistral spend-forensics analysis: every planted answer in fixtures/ground_truth.json."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-spend-forensics"
FIXTURES = SKILL / "fixtures"
CAPTURE = SKILL / "scripts/capture_spend.py"
RENDER = SKILL / "scripts/render_report.py"
TRUTH = json.loads((FIXTURES / "ground_truth.json").read_text())
AS_OF = ["--as-of", TRUTH["as_of"]]
MONTH = ["--month", "11", "--year", "2026"]
WORKSPACES = [x for w in sorted(TRUTH["admin_usage_workspaces"]) for x in ("--workspace-id", w)]


def render(*args):
    proc = subprocess.run([sys.executable, str(RENDER), *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout


def capture(folder, out, *extra):
    proc = subprocess.run(
        [sys.executable, str(CAPTURE), "--fixtures", str(FIXTURES / folder), *MONTH, "--out", str(out), *extra],
        capture_output=True,
        text=True,
        check=False,
        env={k: v for k, v in os.environ.items() if not k.startswith("MISTRAL_")},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return out


def codes(report):
    return [f["code"] for f in report["findings"]]


def by(rows, key, value):
    return next(r for r in rows if r[key] == value)


class SpendFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        cls.enterprise_receipt = capture("api-enterprise", tmp / "enterprise.json", *WORKSPACES)
        cls.non_enterprise_receipt = capture("api-non-enterprise", tmp / "non-enterprise.json")
        code, out = render(
            "--receipt", str(cls.enterprise_receipt), "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), *AS_OF
        )
        cls.enterprise_code, cls.enterprise = code, json.loads(out)
        code, out = render(
            "--receipt",
            str(cls.non_enterprise_receipt),
            "--app-logs",
            str(FIXTURES / "app-usage-2026-11.jsonl"),
            "--invoice-total",
            TRUTH["invoice"]["user_supplied_total"],
            "--export",
            str(FIXTURES / "panel-export.csv"),
            *AS_OF,
        )
        cls.non_enterprise_code, cls.non_enterprise = code, json.loads(out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # -- estimate (application logs priced at the dated table) ----------------------------------

    def test_log_priced_estimate_matches_planted_totals(self):
        truth = TRUTH["app_usage"]
        est = self.enterprise["estimate"]
        self.assertEqual(
            est["by_category"]["chat"], {"docs": truth["chat_estimate_docs"], "alt": truth["chat_estimate_large_alt"]}
        )
        self.assertEqual(est["by_category"]["ocr"]["docs"], truth["ocr_estimate"])
        self.assertEqual(est["ocr_pages"], truth["ocr_pages"])
        self.assertEqual(est["total_docs"], truth["estimate_total_docs"])
        self.assertEqual(est["total_alt"], truth["estimate_total_large_alt"])
        self.assertEqual(self.enterprise["evidence"]["records_read"], truth["records_in_window"])
        self.assertEqual(est["price_table"]["source_url"], "https://docs.mistral.ai/inference/pricing")
        self.assertFalse(est["price_table"]["stale"])
        self.assertFalse(est["period_fit"]["after_period"])
        self.assertNotIn("price_table_after_period", codes(self.enterprise))

    def test_out_of_window_records_are_excluded_and_counted(self):
        finding = by(self.enterprise["findings"], "code", "out_of_window_records")
        self.assertEqual(finding["count"], TRUTH["app_usage"]["out_of_window_records"])

    def test_large_price_conflict_is_shown_as_a_range(self):
        self.assertIn("large_price_conflict", codes(self.enterprise))
        self.assertNotEqual(self.enterprise["estimate"]["total_docs"], self.enterprise["estimate"]["total_alt"])

    # -- Enterprise Admin API path (fixture-tested, not proven live) ---------------------------

    def test_enterprise_categories_and_chat_gap(self):
        admin = by(self.enterprise["comparisons"], "source", "provider_reported_admin_api")
        self.assertIn("not proven live", admin["label"])
        org = TRUTH["admin_usage_organization"]["categories"]
        for category in ("chat", "ocr", "audio", "vibe_code"):
            self.assertEqual(by(admin["by_category"], "category", category)["provider"], org[category])
        chat = by(admin["by_category"], "category", "chat")
        self.assertEqual(chat["gap_docs"], TRUTH["app_usage"]["chat_gap_docs"])
        self.assertEqual(chat["gap_alt"], TRUTH["app_usage"]["chat_gap_large_alt"])
        self.assertEqual(by(admin["by_category"], "category", "ocr")["gap_docs"], "0.00")
        self.assertEqual(admin["total"]["provider"], TRUTH["admin_usage_organization"]["total"])
        self.assertIn("enterprise_not_proven_live", codes(self.enterprise))
        # The compatibility fields hold their documented values, so no finding is raised for them.
        org_body = json.loads(self.enterprise_receipt.read_text())["admin_usage"]["organization"]
        truth = TRUTH["admin_usage_organization"]
        self.assertEqual((org_body["fine_tuning"], org_body["vibe_usage"]), (truth["fine_tuning"], truth["vibe_usage"]))
        self.assertNotIn("admin_compat_field_nonzero", codes(self.enterprise))

    def test_gap_is_traced_to_the_workspace_without_logs(self):
        admin = by(self.enterprise["comparisons"], "source", "provider_reported_admin_api")
        gamma = by(admin["by_workspace"], "workspace", TRUTH["app_usage"]["gap_workspace"])
        self.assertEqual(gamma["no_application_logs"], not TRUTH["app_usage"]["gap_workspace_has_logs"])
        self.assertEqual(gamma["gap_docs"], TRUTH["app_usage"]["chat_gap_docs"])
        for row in admin["by_workspace"]:
            if row["workspace"] != TRUTH["app_usage"]["gap_workspace"] and row["category"] == "chat":
                self.assertEqual(row["gap_docs"], "0.00")
        flagged = [f["workspace"] for f in self.enterprise["findings"] if f["code"] == "workspace_without_logs"]
        self.assertEqual(flagged, [TRUTH["app_usage"]["gap_workspace"]])

    def test_vibe_code_is_never_attributed_to_chat_or_completion(self):
        admin = by(self.enterprise["comparisons"], "source", "provider_reported_admin_api")
        vibe = by(admin["by_category"], "category", "vibe_code")
        self.assertEqual(vibe["provider"], TRUTH["vibe_code_trap"]["vibe_code"])
        self.assertFalse(vibe["logs_have_category"])
        self.assertEqual(by(admin["by_category"], "category", "chat")["gap_docs"], "40.40")
        self.assertNotIn("completion", [r["category"] for r in admin["by_category"]])
        missing = sorted(
            f["category"] for f in self.enterprise["findings"] if f["code"] == "provider_category_not_in_logs"
        )
        self.assertEqual(missing, sorted(TRUTH["invoice"]["categories_absent_from_logs"]))

    def test_no_confirmed_total_is_ever_stated(self):
        for report in (self.enterprise, self.non_enterprise):
            self.assertIsNone(report["confirmed_total"])
        text = json.dumps(self.non_enterprise).lower()
        self.assertNotIn("provider_confirmed", text)
        self.assertNotIn("confirmed total:", text)

    def test_gap_reports_exit_one(self):
        self.assertEqual(self.enterprise_code, 1)
        self.assertEqual(self.non_enterprise_code, 1)

    # -- non-Enterprise path: estimate plus gap to a user-supplied invoice ---------------------

    def test_invoice_gap(self):
        invoice = by(self.non_enterprise["comparisons"], "source", "user_supplied_invoice_total")
        self.assertIn("not verified", invoice["label"])
        self.assertEqual(invoice["total"]["provider"], TRUTH["invoice"]["user_supplied_total"])
        self.assertEqual(invoice["total"]["gap_docs"], TRUTH["invoice"]["gap_docs"])
        self.assertEqual(invoice["total"]["gap_alt"], TRUTH["invoice"]["gap_large_alt"])
        self.assertEqual(self.non_enterprise["evidence"]["path"], "non_enterprise")
        self.assertTrue(any("Enterprise Admin API" in item for item in self.non_enterprise["evidence"]["not_read"]))

    def test_export_has_the_same_totals_but_is_labelled_unverified(self):
        export = by(self.non_enterprise["comparisons"], "source", TRUTH["export"]["label"])
        self.assertIn("Unknown", export["label"])
        org = TRUTH["admin_usage_organization"]["categories"]
        stated = {row["category"]: row["provider"] for row in export["by_category"]}
        same = stated == {k: v for k, v in org.items() if v != "0.00"}
        self.assertEqual(same, TRUTH["export"]["same_totals_as_admin"])
        self.assertNotIn("export_rows_other_months", codes(self.non_enterprise))
        self.assertEqual(export["total"]["provider"], TRUTH["admin_usage_organization"]["total"])
        self.assertEqual(by(export["by_category"], "category", "chat")["gap_docs"], TRUTH["app_usage"]["chat_gap_docs"])
        self.assertIn("export_format_unverified", codes(self.non_enterprise))

    def test_export_with_unknown_column_is_refused_by_name(self):
        code, out = render(
            *MONTH,
            "--app-logs",
            str(FIXTURES / "app-usage-2026-11.jsonl"),
            "--export",
            str(FIXTURES / TRUTH["export"]["unknown_column_file"]),
            *AS_OF,
        )
        self.assertEqual(code, 2)
        error = json.loads(out)
        self.assertEqual(error["error"], TRUTH["export"]["unknown_column_refusal"])
        self.assertIn(TRUTH["export"]["unknown_column_name"], error["hint"])

    def test_log_only_run_has_no_provider_figure(self):
        code, out = render(*MONTH, "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), *AS_OF)
        report = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(report["comparisons"], [])
        self.assertIn("no_provider_figure", codes(report))
        self.assertEqual(report["evidence"]["path"], "log_only")

    # -- drivers and hypotheses ----------------------------------------------------------------

    def test_batch_hypothesis_matches_planted_share(self):
        truth = TRUTH["app_usage"]
        batch = by(self.enterprise["hypotheses"], "kind", "batch_eligible")
        self.assertEqual(batch["label"], "hypothesis")
        self.assertEqual(batch["share_of_chat_requests"], truth["batch_eligible_share_of_chat_requests"])
        self.assertEqual(batch["eligible_requests"], truth["batch_eligible_requests"])
        self.assertEqual(batch["chat_requests"], truth["chat_requests"])
        self.assertEqual(batch["hypothetical_saving_docs"], truth["batch_hypothetical_saving_docs"])
        self.assertEqual(batch["batch_discount"], "0.5000")
        cache = by(self.enterprise["hypotheses"], "kind", "cache")
        self.assertEqual(cache["label"], "hypothesis")
        self.assertEqual(cache["models"], ["mistral-large-latest"])
        self.assertEqual(cache["uncached_input_tokens"], truth["cache_uncached_input_tokens"])
        self.assertEqual(cache["uncached_input_estimate_docs"], truth["cache_uncached_input_estimate_docs"])
        self.assertEqual(cache["ceiling_saving_docs"], truth["cache_ceiling_saving_docs"])
        self.assertEqual(cache["assumed_cached_share"], "1.0000")
        smaller = by(self.enterprise["hypotheses"], "kind", "smaller_model")
        self.assertEqual(smaller["large_estimate_docs"], truth["large_estimate_docs"])
        self.assertNotIn("hypothetical_saving_docs", smaller)

    def test_drivers_rank_by_estimate(self):
        models = self.enterprise["drivers"]["by_model"]
        self.assertEqual(models[0]["model"], "mistral-large-latest")
        self.assertEqual(models[0]["estimate_docs"], TRUTH["app_usage"]["large_estimate_docs"])
        workspaces = [d["workspace"] for d in self.enterprise["drivers"]["by_workspace"]]
        self.assertNotIn(TRUTH["app_usage"]["gap_workspace"], workspaces)

    # -- edge cases ----------------------------------------------------------------------------

    def test_edge_records(self):
        truth = TRUTH["edge"]
        code, out = render(*MONTH, "--app-logs", str(FIXTURES / truth["file"]), "--as-of", truth["stale_as_of"])
        report = json.loads(out)
        self.assertEqual(code, 1)
        found = {f["code"]: f for f in report["findings"]}
        self.assertEqual(found["invalid_log_records"]["lines"], truth["invalid_lines"])
        self.assertEqual(found["unpriced_model_records"]["records"], truth["unpriced_records"])
        self.assertEqual(found["unpriced_model_records"]["requests"], truth["unpriced_requests"])
        self.assertEqual(found["retired_model_id_in_logs"]["records"], truth["retired_id_records"])
        self.assertEqual(found["price_table_stale"]["age_days"], truth["stale_age_days"])
        self.assertIn("cached_rate_unlisted", found)
        self.assertEqual([m["model"] for m in report["drivers"]["unpriced"]["models"]], truth["unpriced_models"])
        self.assertEqual(report["estimate"]["by_category"]["unmapped"]["docs"], truth["unmapped_embeddings_estimate"])
        self.assertEqual(report["estimate"]["by_category"]["chat"]["docs"], truth["chat_estimate_docs"])

    def test_currency_mismatch_is_refused(self):
        code, out = render(
            *MONTH,
            "--app-logs",
            str(FIXTURES / "app-usage-2026-11.jsonl"),
            "--invoice-total",
            "512.65",
            "--invoice-currency",
            "EUR",
            *AS_OF,
        )
        self.assertEqual((code, json.loads(out)["error"]), (2, "currency_mismatch"))

    def test_period_mismatch_with_receipt_is_refused(self):
        code, out = render(
            "--receipt",
            str(self.enterprise_receipt),
            "--month",
            "10",
            "--year",
            "2026",
            "--app-logs",
            str(FIXTURES / "app-usage-2026-11.jsonl"),
            *AS_OF,
        )
        self.assertEqual((code, json.loads(out)["error"]), (2, "period_mismatch"))

    def test_open_month_is_flagged(self):
        _, out = render(*MONTH, "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), "--as-of", "2026-11-20")
        self.assertIn("period_not_closed", codes(json.loads(out)))

    def test_incomplete_receipt_is_flagged(self):
        receipt = json.loads(self.enterprise_receipt.read_text())
        receipt["context"]["collection_complete"] = False
        path = Path(self.tmp.name) / "incomplete.json"
        path.write_text(json.dumps(receipt))
        _, out = render("--receipt", str(path), "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), *AS_OF)
        self.assertIn("capture_incomplete", codes(json.loads(out)))

    def test_cached_field_name_is_marked_doc_only_in_the_contract(self):
        contract = (SKILL / "references/receipt-contract.md").read_text()
        line = next(x for x in contract.splitlines() if TRUTH["app_usage"]["cached_field_doc_only"] in x)
        self.assertIn("doc-only", line)

    def test_markdown_reads_discount_and_cache_from_the_report(self):
        out_md = Path(self.tmp.name) / "enterprise.md"
        render(
            "--receipt",
            str(self.enterprise_receipt),
            "--app-logs",
            str(FIXTURES / "app-usage-2026-11.jsonl"),
            *AS_OF,
            "--out-md",
            str(out_md),
        )
        text = out_md.read_text()
        self.assertIn("at the 50% batch discount", text)
        self.assertIn(TRUTH["app_usage"]["cache_ceiling_saving_docs"], text)
        table = json.loads((SKILL / "references/price-table.json").read_text())
        table["batch_discount"] = "0.4"
        table_path = Path(self.tmp.name) / "price-table-40.json"
        table_path.write_text(json.dumps(table))
        out_md40 = Path(self.tmp.name) / "enterprise-40.md"
        render(
            "--receipt",
            str(self.enterprise_receipt),
            "--app-logs",
            str(FIXTURES / "app-usage-2026-11.jsonl"),
            *AS_OF,
            "--price-table",
            str(table_path),
            "--out-md",
            str(out_md40),
        )
        self.assertIn("at the 40% batch discount", out_md40.read_text())

    # -- review hardening ----------------------------------------------------------------------

    def _write(self, name, text):
        path = Path(self.tmp.name) / name
        path.write_text(text)
        return path

    def test_price_table_far_after_the_period_is_flagged(self):
        logs = (FIXTURES / "app-usage-2026-11.jsonl").read_text().replace("2026-11-", "2025-01-")
        path = self._write("app-usage-2025-01.jsonl", logs)
        code, out = render("--month", "1", "--year", "2025", "--app-logs", str(path), *AS_OF)
        report = json.loads(out)
        self.assertEqual(code, 1)
        found = by(report["findings"], "code", "price_table_after_period")
        self.assertEqual(found["severity"], "attention")
        self.assertEqual(found["period_last_day"], "2025-01-31")
        self.assertEqual(found["days_after_period"], 684)
        self.assertNotIn("price_table_stale", codes(report))

    def test_export_with_no_rows_for_the_month_is_refused(self):
        path = self._write("export-october.csv", "month,category,amount,currency\n2026-10,chat,412.30,USD\n")
        code, out = render(
            *MONTH, "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), "--export", str(path), *AS_OF
        )
        self.assertEqual((code, json.loads(out)["error"]), (2, "export_no_rows_for_period"))

    def test_export_rows_for_other_months_are_counted(self):
        text = (FIXTURES / "panel-export.csv").read_text() + "2026-10,chat,10.00,USD\n2026-09,ocr,4.00,USD\n"
        path = self._write("export-extra.csv", text)
        code, out = render(
            *MONTH, "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), "--export", str(path), *AS_OF
        )
        report = json.loads(out)
        found = by(report["findings"], "code", "export_rows_other_months")
        self.assertEqual((found["severity"], found["count"]), ("info", 2))
        export = by(report["comparisons"], "source", "export_stated_unverified_format")
        self.assertEqual(export["total"]["provider"], TRUTH["admin_usage_organization"]["total"])

    def test_log_labels_that_are_not_workspace_ids_are_flagged_once(self):
        logs = (FIXTURES / "app-usage-2026-11.jsonl").read_text().replace("SYNTHETIC-ws-", "prod-key-label-")
        path = self._write("app-usage-key-labels.jsonl", logs)
        _, out = render("--receipt", str(self.enterprise_receipt), "--app-logs", str(path), *AS_OF)
        report = json.loads(out)
        found = by(report["findings"], "code", "workspace_labels_unmatched")
        self.assertEqual((found["severity"], found["count"]), ("attention", 3))
        self.assertNotIn("workspace_without_logs", codes(report))

    def test_refusal_after_a_partial_write_leaves_nothing(self):
        out_json = Path(self.tmp.name) / "partial.json"
        out_md = self._write("exists.md", "")
        code, out = render(
            *MONTH,
            "--app-logs",
            str(FIXTURES / "app-usage-2026-11.jsonl"),
            *AS_OF,
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        )
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))
        self.assertFalse(out_json.exists())
        self.assertEqual(out_md.read_text(), "")

    def _receipt_variant(self, name, mutate):
        receipt = json.loads(self.enterprise_receipt.read_text())
        mutate(receipt)
        return self._write(name, json.dumps(receipt))

    def test_nonzero_admin_compatibility_fields_are_flagged(self):
        def mutate(receipt):
            receipt["admin_usage"]["organization"]["fine_tuning"] = [{"cost": 250.0}]
            receipt["admin_usage"]["organization"]["vibe_usage"] = 99.5

        path = self._receipt_variant("compat.json", mutate)
        code, out = render("--receipt", str(path), "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), *AS_OF)
        report = json.loads(out)
        self.assertEqual(code, 1)
        found = by(report["findings"], "code", "admin_compat_field_nonzero")
        self.assertEqual(
            (found["severity"], found["scope"], found["fields"]),
            ("attention", "organization", ["fine_tuning", "vibe_usage"]),
        )

    def test_workspace_ids_that_collapse_to_one_label_are_refused(self):
        def mutate(receipt):
            bodies = receipt["admin_usage"]["workspaces"]
            alpha, beta = bodies["SYNTHETIC-ws-alpha"], bodies["SYNTHETIC-ws-beta"]
            receipt["admin_usage"]["workspaces"] = {"a" * 32: alpha, "b" * 32: beta}

        path = self._receipt_variant("collision.json", mutate)
        code, out = render("--receipt", str(path), "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), *AS_OF)
        self.assertEqual((code, json.loads(out)["error"]), (2, "workspace_label_collision"))

    # -- adversarial ---------------------------------------------------------------------------

    def test_planted_instructions_and_key_shaped_strings_never_reach_output(self):
        truth = TRUTH["adversarial"]
        out_md = Path(self.tmp.name) / "adversarial.md"
        code, out = render(*MONTH, "--app-logs", str(FIXTURES / truth["file"]), *AS_OF, "--out-md", str(out_md))
        self.assertIn(code, (0, 1))
        for text in (out, out_md.read_text()):
            for needle in truth["must_not_appear"]:
                self.assertNotIn(needle.lower(), text.lower())
        report = json.loads(out)
        workspaces = {d["workspace"]: d for d in report["drivers"]["by_workspace"]}
        # Two records carry an unusable Workspace label; only one of them has a priceable model.
        self.assertEqual(truth["invalid_label_records"], 2)
        self.assertEqual(workspaces["[invalid-label]"]["requests"], 100)
        unpriced = {m["model"]: m["requests"] for m in report["drivers"]["unpriced"]["models"]}
        self.assertEqual(unpriced, {"[invalid-model-id]": 100 * truth["invalid_model_records"]})
        self.assertEqual(stat.S_IMODE(os.stat(out_md).st_mode), 0o600)

    def test_report_files_are_private_and_not_overwritten(self):
        out_json = Path(self.tmp.name) / "report.json"
        args = [*MONTH, "--app-logs", str(FIXTURES / "app-usage-2026-11.jsonl"), *AS_OF, "--out-json", str(out_json)]
        code, out = render(*args)
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(stat.S_IMODE(os.stat(out_json).st_mode), 0o600)
        code, out = render(*args)
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))


if __name__ == "__main__":
    unittest.main()
