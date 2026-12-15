"""Tests for the excel-lbo-modeler builder and verifier.

Targets:
  plugins/business-tools/excel-analyst-pro/skills/excel-lbo-modeler/scripts/
    build_lbo.py   - inputs JSON -> formula-linked .xlsx (stdlib OOXML writer)
    verify_lbo.py  - .xlsx -> JSON proof that the workbook is linked and recalculates

Offline, synthetic fixtures only.
Run: .venv/bin/python -m pytest -q tests/test_excel_lbo_modeler.py
"""

from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import math
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SKILL = (
    Path(__file__).resolve().parents[1]
    / "plugins"
    / "business-tools"
    / "excel-analyst-pro"
    / "skills"
    / "excel-lbo-modeler"
)


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SKILL / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build_lbo = _load("build_lbo", "build_lbo.py")
verify_lbo = _load("verify_lbo", "verify_lbo.py")


def _src(value, note="test fixture"):
    return {"value": value, "source": note}


def simple_inputs(**overrides):
    """A deliberately simple deal whose numbers can be checked by hand."""
    inputs = {
        "ltm_revenue": _src(100),
        "ltm_ebitda": _src(20),
        "entry_multiple": _src(5),
        "transaction_fees_pct": _src(0),
        "cash_to_balance_sheet": _src(0),
        "hold_years": _src(1),
        "exit_multiple": _src(5),
        "revenue_growth": _src(0),
        "ebitda_margin": _src(0.2),
        "da_pct_revenue": _src(0),
        "capex_pct_revenue": _src(0),
        "nwc_pct_revenue": _src(0),
        "tax_rate": _src(0),
        "senior_leverage": _src(2),
        "senior_rate": _src(0.1),
        "senior_amortisation_pct": _src(0),
        "sub_leverage": _src(0),
        "sub_rate": _src(0),
        "cash_sweep_pct": _src(0),
    }
    for key, value in overrides.items():
        if value is None:
            inputs.pop(key)
        else:
            inputs[key] = value
    return {"company": "Test Co (synthetic)", "synthetic": True, "inputs": inputs}


def run_cli(main, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def rewrite_part(src: Path, dst: Path, part: str, edit) -> None:
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info)
            if info.filename == part:
                new = edit(data.decode("utf-8"))
                assert new != data.decode("utf-8"), f"edit did not change {part}"
                data = new.encode("utf-8")
            zout.writestr(info, data)


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write_inputs(self, doc, name="inputs.json") -> Path:
        path = self.tmp / name
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def build(self, doc=None, name="model.xlsx") -> Path:
        out = self.tmp / name
        build_lbo.build(self.write_inputs(doc or simple_inputs()), out)
        return out

    def build_example(self) -> Path:
        out = self.tmp / "example.xlsx"
        build_lbo.build(SKILL / "assets" / "example-inputs.json", out)
        return out

    def verify(self, path: Path, perturb=()):
        return verify_lbo.verify(path, ["Assumptions"], [0.0, 1.0], list(perturb), "Returns")


class BuildPackageTests(TempDirCase):
    def test_package_has_parts_and_parses(self):
        out = self.build_example()
        with zipfile.ZipFile(out) as archive:
            names = set(archive.namelist())
            self.assertTrue(
                {
                    "[Content_Types].xml",
                    "_rels/.rels",
                    "xl/workbook.xml",
                    "xl/_rels/workbook.xml.rels",
                    "xl/styles.xml",
                    "xl/sharedStrings.xml",
                    *(f"xl/worksheets/sheet{i}.xml" for i in range(1, 6)),
                }
                <= names
            )
            self.assertEqual(archive.namelist()[0], "[Content_Types].xml")
            for name in names:
                ET.fromstring(archive.read(name))  # every part is well-formed XML
            workbook = archive.read("xl/workbook.xml").decode()
            content_types = archive.read("[Content_Types].xml").decode()
        self.assertIn('fullCalcOnLoad="1"', workbook)
        self.assertNotIn("iterate", workbook)
        for i in range(1, 6):
            self.assertIn(f"/xl/worksheets/sheet{i}.xml", content_types)
        self.assertEqual(
            re.findall(r'<sheet name="([^"]+)"', workbook),
            ["Assumptions", "Operating Model", "Debt Schedule", "Returns", "Sensitivity"],
        )

    def test_inputs_are_blue_and_only_on_assumptions(self):
        report = self.verify(self.build_example())
        styled = {i["cell"]: i["input_style"] for i in report["inputs"]}
        self.assertTrue(all(i["cell"].startswith("Assumptions!") for i in report["inputs"]))
        not_blue = [cell for cell, blue in styled.items() if not blue]
        # The hold period is the one structural, deliberately grey cell.
        self.assertEqual(not_blue, ["Assumptions!E11"])
        self.assertEqual(len(styled), 28)

    def test_summary_numbers_for_example(self):
        result = build_lbo.build(SKILL / "assets" / "example-inputs.json", self.tmp / "ex.xlsx")
        self.assertAlmostEqual(result["entry_ev"], 480.0)
        self.assertAlmostEqual(result["equity_cheque"], 199.6)
        self.assertEqual(result["inputs"], {"sourced": 15, "assumptions": 5})
        self.assertEqual(result["warnings"], [])

    def test_cli_summary_and_exit_code(self):
        path = self.write_inputs(simple_inputs())
        code, out, _ = run_cli(build_lbo.main, [str(path), "-o", str(self.tmp / "m.xlsx")])
        self.assertEqual(code, 0)
        for word in ("Entry EV", "Equity cheque", "Exit equity", "MOIC", "IRR"):
            self.assertIn(word, out)


class MirrorTests(unittest.TestCase):
    def values(self, doc):
        return build_lbo.validate_inputs(doc)["values"]

    def test_one_year_hand_checked(self):
        # EV 20 x 5 = 100, debt 40, equity 60. Year 1: EBITDA 20, interest 4,
        # FCF 16 kept as cash. Exit EV 100, net debt 40 - 16 = 24, equity 76.
        m = build_lbo.compute_model(self.values(simple_inputs()))
        self.assertAlmostEqual(m["entry"]["entry_ev"], 100)
        self.assertAlmostEqual(m["entry"]["equity"], 60)
        self.assertAlmostEqual(m["years"]["interest"][1], 4)
        self.assertAlmostEqual(m["years"]["fcf"][1], 16)
        self.assertAlmostEqual(m["returns"]["net_debt"], 24)
        self.assertAlmostEqual(m["returns"]["exit_equity"], 76)
        self.assertAlmostEqual(m["returns"]["moic"], 76 / 60)
        self.assertAlmostEqual(m["returns"]["irr"], 76 / 60 - 1)

    def test_two_years_with_tax_amortisation_and_sweep(self):
        doc = simple_inputs(
            hold_years=_src(2),
            tax_rate=_src(0.25),
            senior_amortisation_pct=_src(0.1),
            cash_sweep_pct=_src(1),
        )
        m = build_lbo.compute_model(self.values(doc))
        y = m["years"]
        # Year 1: interest 4, tax 4, FCF 12, mandatory 4, sweep 8 -> senior 28.
        self.assertAlmostEqual(y["taxes"][1], 4)
        self.assertAlmostEqual(y["fcf"][1], 12)
        self.assertAlmostEqual(y["senior_mand"][1], 4)
        self.assertAlmostEqual(y["senior_sweep"][1], 8)
        self.assertAlmostEqual(y["senior_end"][1], 28)
        self.assertAlmostEqual(y["cash_end"][1], 0)
        # Year 2: interest 2.8 on the BEGINNING balance, tax 4.3, FCF 12.9.
        self.assertAlmostEqual(y["interest"][2], 2.8)
        self.assertAlmostEqual(y["fcf"][2], 12.9)
        self.assertAlmostEqual(y["senior_end"][2], 15.1)
        self.assertAlmostEqual(m["returns"]["exit_equity"], 84.9)
        self.assertAlmostEqual(m["returns"]["irr"], math.sqrt(84.9 / 60) - 1)

    def test_no_tax_on_a_loss_and_negative_ebitda_warns(self):
        doc = simple_inputs(ebitda_margin=_src(-0.05))
        m = build_lbo.compute_model(self.values(doc))
        self.assertEqual(m["years"]["taxes"][1], 0)
        warnings = build_lbo.model_warnings(m)
        self.assertTrue(any(w.startswith("NEGATIVE_EBITDA") for w in warnings))
        self.assertTrue(any(w.startswith("EXIT_EQUITY_NOT_POSITIVE") for w in warnings))
        self.assertEqual(m["returns"]["irr"], -1)

    def test_sensitivity_centre_equals_returns(self):
        doc = json.loads((SKILL / "assets" / "example-inputs.json").read_text())
        m = build_lbo.compute_model(self.values(doc))
        self.assertAlmostEqual(m["sensitivity"]["irr"][2][2], m["returns"]["irr"], places=12)
        self.assertGreater(m["sensitivity"]["irr"][2][3], m["sensitivity"]["irr"][2][2])
        self.assertLess(m["sensitivity"]["irr"][3][2], m["sensitivity"]["irr"][2][2])


class RefusalTests(TempDirCase):
    def assert_refused(self, doc, code):
        with self.assertRaises(build_lbo.InputError) as ctx:
            build_lbo.validate_inputs(doc)
        codes = [c for c, _ in ctx.exception.errors]
        self.assertIn(code, codes)
        return codes

    def test_missing_provenance(self):
        self.assert_refused(simple_inputs(entry_multiple={"value": 5}), "MISSING_PROVENANCE")

    def test_assumption_needs_rationale(self):
        self.assert_refused(
            simple_inputs(exit_multiple={"value": 5, "assumption": True}),
            "ASSUMPTION_WITHOUT_RATIONALE",
        )

    def test_source_and_assumption_is_ambiguous(self):
        self.assert_refused(
            simple_inputs(exit_multiple={"value": 5, "source": "x", "assumption": True, "rationale": "y"}),
            "AMBIGUOUS_PROVENANCE",
        )

    def test_missing_and_unknown_inputs(self):
        self.assert_refused(simple_inputs(tax_rate=None), "MISSING_INPUT")
        self.assert_refused(simple_inputs(irr_target=_src(0.25)), "UNKNOWN_INPUT")

    def test_bad_values(self):
        self.assert_refused(simple_inputs(senior_rate=_src(-0.01)), "NEGATIVE_RATE")
        self.assert_refused(simple_inputs(tax_rate=_src(25)), "RATE_ABOVE_100_PCT")
        self.assert_refused(simple_inputs(hold_years=_src(0)), "HOLD_PERIOD_INVALID")
        self.assert_refused(simple_inputs(hold_years=_src(2.5)), "HOLD_PERIOD_INVALID")
        self.assert_refused(simple_inputs(ltm_ebitda=_src(-5)), "ENTRY_EBITDA_NOT_POSITIVE")
        self.assert_refused(simple_inputs(exit_multiple=_src(0)), "NON_POSITIVE_VALUE")
        self.assert_refused(simple_inputs(sub_leverage=_src(-1)), "NEGATIVE_VALUE")
        self.assert_refused(simple_inputs(ltm_revenue=_src("100")), "NOT_A_NUMBER")
        self.assert_refused(simple_inputs(revenue_growth=_src([0.1, 0.1])), "PER_YEAR_LENGTH_MISMATCH")

    def test_leverage_at_or_above_entry_ev(self):
        self.assert_refused(
            simple_inputs(senior_leverage=_src(4), sub_leverage=_src(1)),
            "LEVERAGE_EXCEEDS_ENTRY_EV",
        )

    def test_cli_exit_2_and_named_error(self):
        path = self.write_inputs(simple_inputs(senior_rate=_src(-0.5)))
        out = self.tmp / "m.xlsx"
        code, _, err = run_cli(build_lbo.main, [str(path), "-o", str(out)])
        self.assertEqual(code, 2)
        self.assertIn("ERROR NEGATIVE_RATE", err)
        self.assertFalse(out.exists())

    def test_refuses_overwrite_without_force(self):
        out = self.build()
        before = out.read_bytes()
        path = self.write_inputs(simple_inputs(exit_multiple=_src(6)), "other.json")
        code, _, err = run_cli(build_lbo.main, [str(path), "-o", str(out)])
        self.assertEqual(code, 2)
        self.assertIn("OUTPUT_EXISTS", err)
        self.assertEqual(out.read_bytes(), before)
        code, _, _ = run_cli(build_lbo.main, [str(path), "-o", str(out), "--force"])
        self.assertEqual(code, 0)
        self.assertNotEqual(out.read_bytes(), before)


class VerifyGoodWorkbookTests(TempDirCase):
    def test_example_is_linked_and_cache_matches(self):
        report = self.verify(self.build_example())
        self.assertEqual(report["status"], "LINKED")
        self.assertEqual(report["findings"], [])
        recalc = report["recalculation"]
        self.assertEqual(recalc["status"], "MATCH")
        self.assertEqual(recalc["mismatches"], 0)
        self.assertEqual(recalc["evaluated"], report["summary"]["formula_cells"])
        self.assertEqual(recalc["compared_with_cache"], recalc["evaluated"])
        self.assertTrue(report["workbook_settings"]["full_calc_on_load"])

    def test_negative_ebitda_case_still_linked(self):
        out = self.build(simple_inputs(ebitda_margin=_src([-0.05, 0.1]), hold_years=_src(2)))
        report = self.verify(out)
        self.assertEqual(report["status"], "LINKED", report["findings"])

    def test_cli_exit_0(self):
        code, out, _ = run_cli(verify_lbo.main, [str(self.build())])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "LINKED")


class VerifyBrokenWorkbookTests(TempDirCase):
    SHEET_OP = "xl/worksheets/sheet2.xml"

    def broken(self, part, edit) -> Path:
        good = self.build_example()
        bad = self.tmp / "broken.xlsx"
        rewrite_part(good, bad, part, edit)
        return bad

    def codes(self, report):
        return {f["code"] for f in report["findings"]}

    def test_value_pasted_over_formula(self):
        bad = self.broken(
            self.SHEET_OP,
            lambda xml: re.sub(r'(<c r="C4"[^>]*>)<f>[^<]*</f>(<v>[^<]*</v></c>)', r"\1\2", xml),
        )
        report = self.verify(bad)
        self.assertEqual(report["status"], "FINDINGS")
        hits = [f for f in report["findings"] if f["code"] == "HARDCODED_CONSTANT"]
        self.assertEqual([f["cell"] for f in hits], ["'Operating Model'!C4"])
        code, _, _ = run_cli(verify_lbo.main, [str(bad)])
        self.assertEqual(code, 1)

    def test_literal_number_in_formula(self):
        bad = self.broken(
            self.SHEET_OP,
            lambda xml: re.sub(r'(<c r="C11"[^>]*><f>MAX\(0,C10\)\*)[^<]*(</f>)', r"\g<1>0.25\2", xml),
        )
        report = self.verify(bad)
        literal = [f for f in report["findings"] if f["code"] == "LITERAL_IN_FORMULA"]
        self.assertEqual(len(literal), 1)
        self.assertIn("0.25", literal[0]["detail"])
        # Same value as the input it replaced, so the cache still matches.
        self.assertEqual(report["recalculation"]["status"], "MATCH")

    def test_circular_reference(self):
        bad = self.broken(
            self.SHEET_OP,
            lambda xml: re.sub(r'(<c r="C4"[^>]*><f>)[^<]*(</f>)', r"\1D4\2", xml),
        )
        report = self.verify(bad)
        self.assertIn("CIRCULAR_REFERENCE", self.codes(report))
        self.assertEqual(report["recalculation"]["status"], "NOT_RUN")

    def test_stale_cached_value(self):
        bad = self.broken(
            "xl/worksheets/sheet4.xml",
            lambda xml: re.sub(r'(<c r="B14"[^>]*><f>[^<]*</f><v>)[^<]*(</v>)', r"\g<1>0.25\2", xml),
        )
        report = self.verify(bad)
        self.assertIn("CACHED_VALUE_MISMATCH", self.codes(report))

    def test_missing_sheet_and_external_link(self):
        bad = self.broken(
            "xl/worksheets/sheet4.xml",
            lambda xml: xml.replace("<f>Assumptions!$E$14</f>", "<f>Inputs!$E$14+[1]Deal!A1</f>"),
        )
        codes = self.codes(self.verify(bad))
        self.assertIn("MISSING_SHEET_REFERENCE", codes)
        self.assertIn("EXTERNAL_LINK", codes)

    def test_iterative_calc_flagged(self):
        bad = self.broken(
            "xl/workbook.xml",
            lambda xml: xml.replace('fullCalcOnLoad="1"', 'fullCalcOnLoad="1" iterate="1"'),
        )
        self.assertIn("ITERATIVE_CALCULATION_ENABLED", self.codes(self.verify(bad)))

    def test_unreadable_input_exit_2(self):
        junk = self.tmp / "junk.xlsx"
        junk.write_bytes(b"not a zip")
        code, out, _ = run_cli(verify_lbo.main, [str(junk)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"]["code"], "UNREADABLE_WORKBOOK")


class PerturbationTests(TempDirCase):
    def output(self, report, label_start):
        for entry in report["perturbation"]["changed_outputs"]:
            if entry["label"].startswith(label_start):
                return entry
        return None

    def test_raising_exit_multiple_raises_irr(self):
        report = self.verify(self.build_example(), ["Assumptions!E14=+1"])
        change = report["perturbation"]["changes"][0]
        self.assertEqual(change["label"], "Exit EV / exit-year EBITDA")
        irr = self.output(report, "IRR")
        self.assertGreater(irr["after"], irr["before"])
        self.assertIsNone(self.output(report, "Sponsor equity cheque"))
        self.assertGreater(report["perturbation"]["changed_by_sheet"]["Sensitivity"], 0)

    def test_adding_leverage_changes_equity_cheque(self):
        report = self.verify(self.build_example(), ["Assumptions!E25=+0.5"])
        cheque = self.output(report, "Sponsor equity cheque")
        self.assertIsNotNone(cheque)
        self.assertAlmostEqual(cheque["after"] - cheque["before"], -30.0)
        by_sheet = report["perturbation"]["changed_by_sheet"]
        for sheet in ("Operating Model", "Debt Schedule", "Returns", "Sensitivity"):
            self.assertGreater(by_sheet.get(sheet, 0), 0, sheet)

    def test_perturbing_a_formula_cell_is_refused(self):
        code, out, _ = run_cli(verify_lbo.main, [str(self.build_example()), "--perturb", "Returns!B14=+1"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"]["code"], "BAD_ARGUMENT")


class EvaluatorTests(unittest.TestCase):
    def ev(self, formula, cells=None):
        evaluator = verify_lbo.Evaluator(cells or {}, ["S"])
        return evaluator.evaluate(verify_lbo.Parser(formula, "S").parse())

    def test_excel_precedence(self):
        self.assertEqual(self.ev("-2^2"), 4)  # unary minus binds tighter than ^ in Excel
        self.assertEqual(self.ev("2^3^2"), 64)  # ^ is left-associative in Excel
        self.assertEqual(self.ev("1+2*3"), 7)
        self.assertEqual(self.ev('IF(1<=0,"n/a",5%)'), 0.05)

    def test_errors(self):
        self.assertEqual(self.ev("1/0"), verify_lbo.XLError("#DIV/0!"))
        self.assertEqual(self.ev("(-8)^0.5"), verify_lbo.XLError("#NUM!"))

    def test_ranges_and_functions(self):
        cells = {("S", r, 1): {"formula": None, "value": float(r), "style": 0} for r in range(1, 4)}
        self.assertEqual(self.ev("SUM(A1:A3)+MIN(A1:A3)*MAX(A2,A3)", copy.deepcopy(cells)), 9)

    def test_shared_formula_shift(self):
        self.assertEqual(
            verify_lbo.shift_formula("B4*(1+Assumptions!$E$17)+$B5", 0, 1),
            "C4*(1+Assumptions!$E$17)+$B5",
        )


if __name__ == "__main__":
    unittest.main()
