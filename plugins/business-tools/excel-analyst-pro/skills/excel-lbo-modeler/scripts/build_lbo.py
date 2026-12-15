#!/usr/bin/env python3
"""Build a formula-linked leveraged buyout workbook (.xlsx) from an inputs JSON.

Standard library only. The workbook is written as OOXML with zipfile:

* every input lives on the Assumptions sheet, styled with a blue font;
* every other number in the workbook is a formula that traces back to it;
* interest is charged on each tranche's BEGINNING balance, so there is no
  circular reference and no iterative calculation;
* cached values come from a Python mirror of the same model, and
  ``fullCalcOnLoad`` asks Excel to recalculate everything when the file opens.

Usage:
    build_lbo.py INPUTS.json --output model.xlsx [--force] [--json]

Exit codes: 0 built, 2 bad input or refused overwrite.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

MAX_HOLD_YEARS = 10

# key, label, unit, section, per_year, check
INPUT_SPECS: list[tuple[str, str, str, str, bool, str]] = [
    ("ltm_revenue", "LTM revenue", "ccy", "Transaction", False, "positive"),
    ("ltm_ebitda", "LTM EBITDA", "ccy", "Transaction", False, "entry_ebitda"),
    ("entry_multiple", "Entry EV / LTM EBITDA", "x", "Transaction", False, "positive"),
    (
        "transaction_fees_pct",
        "Transaction fees, % of entry EV",
        "%",
        "Transaction",
        False,
        "rate",
    ),
    (
        "cash_to_balance_sheet",
        "Cash funded to balance sheet at close",
        "ccy",
        "Transaction",
        False,
        "non_negative",
    ),
    (
        "hold_years",
        "Hold period, years (structural: rebuild to change)",
        "years",
        "Transaction",
        False,
        "hold",
    ),
    ("exit_multiple", "Exit EV / exit-year EBITDA", "x", "Exit", False, "positive"),
    ("revenue_growth", "Revenue growth", "%", "Operating", True, "growth"),
    ("ebitda_margin", "EBITDA margin", "%", "Operating", True, "margin"),
    ("da_pct_revenue", "D&A, % of revenue", "%", "Operating", False, "rate"),
    ("capex_pct_revenue", "Capex, % of revenue", "%", "Operating", False, "rate"),
    (
        "nwc_pct_revenue",
        "Net working capital, % of revenue",
        "%",
        "Operating",
        False,
        "signed_rate",
    ),
    ("tax_rate", "Cash tax rate on pre-tax income", "%", "Operating", False, "rate"),
    (
        "senior_leverage",
        "Senior debt / LTM EBITDA",
        "x",
        "Financing",
        False,
        "non_negative",
    ),
    ("senior_rate", "Senior interest rate", "%", "Financing", False, "rate"),
    (
        "senior_amortisation_pct",
        "Senior mandatory amortisation, % of original principal per year",
        "%",
        "Financing",
        False,
        "rate",
    ),
    (
        "sub_leverage",
        "Subordinated debt / LTM EBITDA",
        "x",
        "Financing",
        False,
        "non_negative",
    ),
    ("sub_rate", "Subordinated interest rate", "%", "Financing", False, "rate"),
    (
        "cash_sweep_pct",
        "Cash sweep, % of excess cash (senior first)",
        "%",
        "Financing",
        False,
        "rate",
    ),
    (
        "sensitivity_step",
        "Sensitivity grid step (turns of EBITDA)",
        "x",
        "Sensitivity",
        False,
        "positive",
    ),
]
SPEC_BY_KEY = {spec[0]: spec for spec in INPUT_SPECS}
OPTIONAL_DEFAULTS = {
    "sensitivity_step": {
        "value": 1.0,
        "assumption": True,
        "rationale": "Presentation default: one turn of EBITDA per grid step.",
    }
}


class InputError(Exception):
    def __init__(self, errors: list[tuple[str, str]]):
        super().__init__("; ".join(f"{c}: {m}" for c, m in errors))
        self.errors = errors


# --------------------------------------------------------------------------
# Input validation
# --------------------------------------------------------------------------


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_value(key: str, check: str, value: float) -> list[tuple[str, str]]:
    errors: list[tuple[str, str]] = []
    label = SPEC_BY_KEY[key][1]
    if check == "positive" and value <= 0:
        errors.append(("NON_POSITIVE_VALUE", f"{key} ({label}) must be > 0, got {value}"))
    elif check == "entry_ebitda" and value <= 0:
        errors.append(
            (
                "ENTRY_EBITDA_NOT_POSITIVE",
                f"{key} is {value}: an EV / EBITDA entry valuation needs positive "
                "LTM EBITDA. Value the business another way, or supply a "
                "normalised EBITDA with its source.",
            )
        )
    elif check == "non_negative" and value < 0:
        errors.append(("NEGATIVE_VALUE", f"{key} ({label}) must be >= 0, got {value}"))
    elif check == "rate":
        if value < 0:
            errors.append(("NEGATIVE_RATE", f"{key} ({label}) must be >= 0, got {value}"))
        elif value > 1:
            errors.append(
                (
                    "RATE_ABOVE_100_PCT",
                    f"{key} ({label}) is a fraction (0.08 = 8%), got {value}",
                )
            )
    elif check == "signed_rate" and not -1 <= value <= 1:
        errors.append(("RATE_OUT_OF_RANGE", f"{key} ({label}) must be between -1 and 1, got {value}"))
    elif check == "growth" and not -1 < value <= 10:
        errors.append(
            (
                "GROWTH_OUT_OF_RANGE",
                f"{key} must be a fraction above -1 (-100%) and at most 10, got {value}",
            )
        )
    elif check == "margin" and not -1 <= value <= 1:
        errors.append(("MARGIN_OUT_OF_RANGE", f"{key} must be between -1 and 1, got {value}"))
    elif check == "hold" and (not float(value).is_integer() or not 1 <= value <= MAX_HOLD_YEARS):
        errors.append(
            (
                "HOLD_PERIOD_INVALID",
                f"hold_years must be a whole number from 1 to {MAX_HOLD_YEARS}, got {value}",
            )
        )
    return errors


def validate_inputs(doc: Any) -> dict[str, Any]:
    """Return a normalised model description or raise InputError with every problem."""
    errors: list[tuple[str, str]] = []
    if not isinstance(doc, dict):
        raise InputError([("INVALID_DOCUMENT", "inputs file must hold a JSON object")])
    company = doc.get("company")
    if not isinstance(company, str) or not company.strip():
        errors.append(("MISSING_FIELD", "company (non-empty string) is required"))
    raw = doc.get("inputs")
    if not isinstance(raw, dict):
        raise InputError(errors + [("MISSING_FIELD", "inputs (object) is required")])

    for key in sorted(set(raw) - set(SPEC_BY_KEY)):
        errors.append(("UNKNOWN_INPUT", f"{key} is not a recognised input"))

    entries: dict[str, dict[str, Any]] = {}
    for key, _label, _unit, _section, _per_year, _check in INPUT_SPECS:
        entry = raw.get(key, OPTIONAL_DEFAULTS.get(key))
        if entry is None:
            errors.append(("MISSING_INPUT", f"{key} is required"))
            continue
        if not isinstance(entry, dict) or "value" not in entry:
            errors.append(("INVALID_INPUT", f"{key} must be an object with a value and provenance"))
            continue
        source = entry.get("source")
        has_source = isinstance(source, str) and bool(source.strip())
        is_assumption = entry.get("assumption") is True
        rationale = entry.get("rationale")
        if has_source and is_assumption:
            errors.append(
                (
                    "AMBIGUOUS_PROVENANCE",
                    f"{key} has both a source and assumption: true; choose one",
                )
            )
        elif not has_source and not is_assumption:
            errors.append(
                (
                    "MISSING_PROVENANCE",
                    f"{key} needs a source (document and page) or assumption: true with a rationale",
                )
            )
        elif is_assumption and not (isinstance(rationale, str) and rationale.strip()):
            errors.append(("ASSUMPTION_WITHOUT_RATIONALE", f"{key} is an assumption with no rationale"))
        entries[key] = entry

    hold = None
    hold_entry = entries.get("hold_years")
    if hold_entry is not None:
        if not _is_number(hold_entry["value"]):
            errors.append(("NOT_A_NUMBER", "hold_years value must be a number"))
        else:
            hold_errors = _check_value("hold_years", "hold", hold_entry["value"])
            errors.extend(hold_errors)
            if not hold_errors:
                hold = int(hold_entry["value"])

    values: dict[str, Any] = {}
    for key, _label, _unit, _section, per_year, check in INPUT_SPECS:
        entry = entries.get(key)
        if entry is None:
            continue
        value = entry["value"]
        if per_year:
            series = value if isinstance(value, list) else [value]
            if not series or not all(_is_number(v) for v in series):
                errors.append(("NOT_A_NUMBER", f"{key} must be a number or list of numbers"))
                continue
            if hold is not None:
                if len(series) == 1:
                    series = series * hold
                elif len(series) != hold:
                    errors.append(
                        (
                            "PER_YEAR_LENGTH_MISMATCH",
                            f"{key} has {len(series)} values for a {hold}-year hold",
                        )
                    )
                    continue
            for v in series:
                errors.extend(_check_value(key, check, v))
            values[key] = [float(v) for v in series]
        else:
            if not _is_number(value):
                errors.append(("NOT_A_NUMBER", f"{key} value must be a number"))
                continue
            if key != "hold_years":
                errors.extend(_check_value(key, check, value))
            values[key] = int(value) if key == "hold_years" else float(value)

    if not errors:
        if values["ltm_ebitda"] > values["ltm_revenue"]:
            errors.append(("EBITDA_EXCEEDS_REVENUE", "ltm_ebitda is larger than ltm_revenue"))
        leverage = values["senior_leverage"] + values["sub_leverage"]
        if leverage >= values["entry_multiple"]:
            errors.append(
                (
                    "LEVERAGE_EXCEEDS_ENTRY_EV",
                    f"total leverage {leverage:g}x LTM EBITDA is at or above the "
                    f"{values['entry_multiple']:g}x entry multiple: debt would fund the "
                    "whole purchase price and the sponsor equity cheque would be "
                    "zero or negative",
                )
            )
        lowest_entry = values["entry_multiple"] - 2 * values["sensitivity_step"]
        if lowest_entry <= 0:
            errors.append(
                (
                    "SENSITIVITY_STEP_TOO_LARGE",
                    "entry_multiple minus two sensitivity steps must stay above 0",
                )
            )

    if errors:
        raise InputError(errors)

    provenance = {
        key: {
            "basis": "Source" if entries[key].get("assumption") is not True else "Assumption",
            "detail": (
                entries[key]["source"] if entries[key].get("assumption") is not True else entries[key]["rationale"]
            ),
            "defaulted": key not in raw,
        }
        for key in SPEC_BY_KEY
    }
    return {
        "company": company.strip(),
        "synthetic": doc.get("synthetic") is True,
        "currency": str(doc.get("currency", "USD")),
        "units": str(doc.get("units", "millions")),
        "values": values,
        "provenance": provenance,
    }


# --------------------------------------------------------------------------
# Python mirror of the workbook model
# --------------------------------------------------------------------------


def compute_model(v: dict[str, Any]) -> dict[str, Any]:
    """Compute every number the workbook shows, in the same order as its formulas."""
    n = v["hold_years"]
    m: dict[str, list[Any]] = {
        k: [None] * (n + 1)
        for k in (
            "revenue",
            "ebitda",
            "margin",
            "da",
            "ebit",
            "interest",
            "ebt",
            "taxes",
            "net_income",
            "capex",
            "dnwc",
            "fcf",
            "cash_beg",
            "senior_beg",
            "senior_mand",
            "cash_avail",
            "sweep_avail",
            "senior_sweep",
            "senior_end",
            "sub_beg",
            "sub_sweep",
            "sub_end",
            "cash_end",
            "senior_int",
            "sub_int",
            "total_debt",
        )
    }
    ebitda0 = v["ltm_ebitda"]
    entry_ev = ebitda0 * v["entry_multiple"]
    fees = entry_ev * v["transaction_fees_pct"]
    cash_bs = v["cash_to_balance_sheet"]
    uses = entry_ev + fees + cash_bs
    senior0 = ebitda0 * v["senior_leverage"]
    sub0 = ebitda0 * v["sub_leverage"]
    equity = uses - senior0 - sub0
    sources = senior0 + sub0 + equity

    m["revenue"][0] = v["ltm_revenue"]
    m["ebitda"][0] = ebitda0
    m["margin"][0] = m["ebitda"][0] / m["revenue"][0]
    m["senior_end"][0] = senior0
    m["sub_end"][0] = sub0
    m["cash_end"][0] = cash_bs
    m["total_debt"][0] = m["senior_end"][0] + m["sub_end"][0]

    for t in range(1, n + 1):
        rev = m["revenue"][t - 1] * (1 + v["revenue_growth"][t - 1])
        m["revenue"][t] = rev
        m["ebitda"][t] = rev * v["ebitda_margin"][t - 1]
        m["margin"][t] = m["ebitda"][t] / rev
        m["da"][t] = rev * v["da_pct_revenue"]
        m["ebit"][t] = m["ebitda"][t] - m["da"][t]

        m["cash_beg"][t] = m["cash_end"][t - 1]
        m["senior_beg"][t] = m["senior_end"][t - 1]
        m["sub_beg"][t] = m["sub_end"][t - 1]
        m["senior_int"][t] = m["senior_beg"][t] * v["senior_rate"]
        m["sub_int"][t] = m["sub_beg"][t] * v["sub_rate"]
        m["interest"][t] = m["senior_int"][t] + m["sub_int"][t]

        m["ebt"][t] = m["ebit"][t] - m["interest"][t]
        m["taxes"][t] = max(0, m["ebt"][t]) * v["tax_rate"]
        m["net_income"][t] = m["ebt"][t] - m["taxes"][t]
        m["capex"][t] = rev * v["capex_pct_revenue"]
        m["dnwc"][t] = (rev - m["revenue"][t - 1]) * v["nwc_pct_revenue"]
        m["fcf"][t] = m["net_income"][t] + m["da"][t] - m["capex"][t] - m["dnwc"][t]

        m["senior_mand"][t] = min(m["senior_beg"][t], v["senior_amortisation_pct"] * senior0)
        m["cash_avail"][t] = m["cash_beg"][t] + m["fcf"][t] - m["senior_mand"][t]
        m["sweep_avail"][t] = max(0, m["cash_avail"][t]) * v["cash_sweep_pct"]
        m["senior_sweep"][t] = min(m["sweep_avail"][t], m["senior_beg"][t] - m["senior_mand"][t])
        m["senior_end"][t] = m["senior_beg"][t] - m["senior_mand"][t] - m["senior_sweep"][t]
        m["sub_sweep"][t] = min(m["sweep_avail"][t] - m["senior_sweep"][t], m["sub_beg"][t])
        m["sub_end"][t] = m["sub_beg"][t] - m["sub_sweep"][t]
        m["cash_end"][t] = m["cash_avail"][t] - m["senior_sweep"][t] - m["sub_sweep"][t]
        m["total_debt"][t] = m["senior_end"][t] + m["sub_end"][t]

    exit_ebitda = m["ebitda"][n]
    exit_ev = exit_ebitda * v["exit_multiple"]
    net_debt = m["senior_end"][n] + m["sub_end"][n] - m["cash_end"][n]
    exit_equity = exit_ev - net_debt
    moic = exit_equity / equity
    irr = -1 if moic <= 0 else moic ** (1 / n) - 1
    debt_repaid = sum(m["senior_mand"][1:]) + sum(m["senior_sweep"][1:]) + sum(m["sub_sweep"][1:])

    step = v["sensitivity_step"]
    exit_axis = [None] * 5
    exit_axis[2] = v["exit_multiple"]
    exit_axis[1] = exit_axis[2] - step
    exit_axis[0] = exit_axis[1] - step
    exit_axis[3] = exit_axis[2] + step
    exit_axis[4] = exit_axis[3] + step
    entry_axis = [None] * 5
    entry_axis[2] = v["entry_multiple"]
    entry_axis[1] = entry_axis[2] - step
    entry_axis[0] = entry_axis[1] - step
    entry_axis[3] = entry_axis[2] + step
    entry_axis[4] = entry_axis[3] + step
    grid_equity = [ebitda0 * e * (1 + v["transaction_fees_pct"]) + cash_bs - senior0 - sub0 for e in entry_axis]
    grid_moic: list[list[Any]] = []
    grid_irr: list[list[Any]] = []
    for i in range(5):
        moic_row: list[Any] = []
        irr_row: list[Any] = []
        for j in range(5):
            if grid_equity[i] <= 0:
                moic_row.append("n/a")
                irr_row.append("n/a")
                continue
            cell = (exit_ebitda * exit_axis[j] - net_debt) / grid_equity[i]
            moic_row.append(cell)
            irr_row.append(-1 if cell <= 0 else cell ** (1 / n) - 1)
        grid_moic.append(moic_row)
        grid_irr.append(irr_row)

    return {
        "years": m,
        "entry": {
            "ebitda0": ebitda0,
            "entry_multiple": v["entry_multiple"],
            "entry_ev": entry_ev,
            "fees": fees,
            "cash_bs": cash_bs,
            "uses": uses,
            "senior0": senior0,
            "sub0": sub0,
            "equity": equity,
            "sources": sources,
            "su_check": sources - uses,
        },
        "returns": {
            "exit_ebitda": exit_ebitda,
            "exit_multiple": v["exit_multiple"],
            "exit_ev": exit_ev,
            "senior_exit": m["senior_end"][n],
            "sub_exit": m["sub_end"][n],
            "cash_exit": m["cash_end"][n],
            "net_debt": net_debt,
            "exit_equity": exit_equity,
            "equity": equity,
            "moic": "n/a" if equity <= 0 else moic,
            "hold": n,
            "irr": "n/a" if equity <= 0 else irr,
            "debt_repaid": debt_repaid,
        },
        "sensitivity": {
            "exit_axis": exit_axis,
            "entry_axis": entry_axis,
            "equity": grid_equity,
            "moic": grid_moic,
            "irr": grid_irr,
            "base_check": grid_irr[2][2] - irr if grid_equity[2] > 0 else 0,
        },
    }


def model_warnings(model: dict[str, Any]) -> list[str]:
    warnings = []
    years = model["years"]
    n = model["returns"]["hold"]
    for t in range(1, n + 1):
        if years["ebitda"][t] < 0:
            warnings.append(f"NEGATIVE_EBITDA: projected EBITDA is negative in Year {t}")
        if years["cash_end"][t] < 0:
            warnings.append(
                f"LIQUIDITY_SHORTFALL: ending cash is negative in Year {t}; "
                "no revolver is modelled, so the plan needs funding it does not show"
            )
    if model["returns"]["exit_equity"] <= 0:
        warnings.append("EXIT_EQUITY_NOT_POSITIVE: the sponsor loses its whole cheque")
    return warnings


# --------------------------------------------------------------------------
# Workbook layout
# --------------------------------------------------------------------------

S_DEFAULT, S_BOLD, S_NUM, S_PCT, S_MULT = 0, 1, 2, 3, 4
S_IN_NUM, S_IN_PCT, S_IN_MULT, S_STRUCT, S_NOTE = 5, 6, 7, 8, 9
UNIT_INPUT_STYLE = {"ccy": S_IN_NUM, "%": S_IN_PCT, "x": S_IN_MULT, "years": S_STRUCT}

SHEET_ASSUMPTIONS = "Assumptions"
SHEET_OPERATING = "Operating Model"
SHEET_DEBT = "Debt Schedule"
SHEET_RETURNS = "Returns"
SHEET_SENS = "Sensitivity"
VALUE_COL = 5  # column E on the Assumptions sheet holds scalars and Year 1

OP = {
    "revenue": 4,
    "ebitda": 5,
    "margin": 6,
    "da": 7,
    "ebit": 8,
    "interest": 9,
    "ebt": 10,
    "taxes": 11,
    "net_income": 12,
    "capex": 13,
    "dnwc": 14,
    "fcf": 15,
}
DS = {
    "ebitda0": 3,
    "entry_multiple": 4,
    "entry_ev": 5,
    "fees": 6,
    "cash_bs": 7,
    "uses": 8,
    "senior0": 9,
    "sub0": 10,
    "equity": 11,
    "sources": 12,
    "su_check": 13,
    "fcf": 16,
    "cash_beg": 17,
    "senior_beg": 18,
    "senior_mand": 19,
    "cash_avail": 20,
    "sweep_avail": 21,
    "senior_sweep": 22,
    "senior_end": 23,
    "sub_beg": 24,
    "sub_sweep": 25,
    "sub_end": 26,
    "cash_end": 27,
    "senior_int": 28,
    "sub_int": 29,
    "interest": 30,
    "total_debt": 31,
}
RT = {
    "exit_ebitda": 3,
    "exit_multiple": 4,
    "exit_ev": 5,
    "senior_exit": 6,
    "sub_exit": 7,
    "cash_exit": 8,
    "net_debt": 9,
    "exit_equity": 10,
    "equity": 11,
    "moic": 12,
    "hold": 13,
    "irr": 14,
    "debt_repaid": 15,
}


def col(n: int) -> str:
    letters = ""
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def quote_sheet(name: str) -> str:
    return f"'{name}'" if " " in name else name


class Sheet:
    def __init__(self, name: str, widths: dict[int, float]):
        self.name = name
        self.widths = widths
        self.cells: dict[tuple[int, int], tuple[str, Any, Any, int]] = {}
        self.formula_count = 0

    def text(self, row: int, column: int, value: str, style: int = S_DEFAULT) -> None:
        self.cells[(row, column)] = ("s", value, None, style)

    def number(self, row: int, column: int, value: float, style: int) -> None:
        self.cells[(row, column)] = ("n", value, None, style)

    def formula(self, row: int, column: int, formula: str, cached: Any, style: int) -> None:
        self.cells[(row, column)] = ("f", formula, cached, style)
        self.formula_count += 1


def build_sheets(spec: dict[str, Any], model: dict[str, Any]) -> list[Sheet]:
    v = spec["values"]
    n = v["hold_years"]
    prov = spec["provenance"]
    unit_word = f"{spec['currency']} {spec['units']}"

    # ---- Assumptions ----------------------------------------------------
    assumptions = Sheet(
        SHEET_ASSUMPTIONS,
        {1: 58, 2: 12, 3: 64, 4: 12} | {VALUE_COL + i: 11 for i in range(n)},
    )
    title = f"{spec['company']}: LBO model"
    if spec["synthetic"]:
        title += " (SYNTHETIC DATA, not a real company)"
    assumptions.text(1, 1, title, S_BOLD)
    assumptions.text(
        2,
        1,
        f"Figures in {unit_word}. Blue cells are the only inputs: change any of them "
        "and every other sheet recalculates. The grey cell is structural.",
        S_NOTE,
    )
    for column, header in enumerate(["Input", "Basis", "Source or rationale", "Unit"], start=1):
        assumptions.text(3, column, header, S_BOLD)
    for t in range(1, n + 1):
        assumptions.text(3, VALUE_COL + t - 1, f"Year {t}" if t > 1 else "Value / Year 1", S_BOLD)

    address: dict[str, int] = {}
    row = 4
    section = None
    for key, label, unit, sec, per_year, _check in INPUT_SPECS:
        if sec != section:
            row += 1
            assumptions.text(row, 1, sec, S_BOLD)
            section = sec
            row += 1
        address[key] = row
        assumptions.text(row, 1, label)
        assumptions.text(row, 2, prov[key]["basis"])
        assumptions.text(row, 3, prov[key]["detail"])
        assumptions.text(row, 4, unit_word if unit == "ccy" else unit)
        style = UNIT_INPUT_STYLE[unit]
        if per_year:
            for t in range(1, n + 1):
                assumptions.number(row, VALUE_COL + t - 1, v[key][t - 1], style)
        else:
            assumptions.number(row, VALUE_COL, v[key], style)
        row += 1

    def a(key: str) -> str:
        return f"{SHEET_ASSUMPTIONS}!${col(VALUE_COL)}${address[key]}"

    def ay(key: str, t: int) -> str:
        return f"{SHEET_ASSUMPTIONS}!${col(VALUE_COL + t - 1)}${address[key]}"

    yc = [col(2 + t) for t in range(n + 1)]  # Year t column letter on calc sheets
    years = model["years"]
    op_q = quote_sheet(SHEET_OPERATING)
    ds_q = quote_sheet(SHEET_DEBT)

    # ---- Operating Model --------------------------------------------------
    op = Sheet(SHEET_OPERATING, {1: 44} | {2 + t: 12 for t in range(n + 1)})
    op.text(1, 1, f"Operating model ({unit_word})", S_BOLD)
    op.text(3, 1, "Year", S_BOLD)
    op.text(3, 2, "Year 0 (LTM)", S_BOLD)
    for t in range(1, n + 1):
        op.text(3, 2 + t, f"Year {t}", S_BOLD)
    labels = {
        "revenue": "Revenue",
        "ebitda": "EBITDA",
        "margin": "EBITDA margin",
        "da": "Depreciation & amortisation",
        "ebit": "EBIT",
        "interest": "Interest expense (from Debt Schedule)",
        "ebt": "Pre-tax income",
        "taxes": "Cash taxes (none on a loss)",
        "net_income": "Net income",
        "capex": "Capex",
        "dnwc": "Increase in net working capital",
        "fcf": "Free cash flow after interest and tax",
    }
    for key, r in OP.items():
        op.text(r, 1, labels[key], S_BOLD if key in ("ebitda", "fcf") else S_DEFAULT)
    op.formula(OP["revenue"], 2, a("ltm_revenue"), years["revenue"][0], S_NUM)
    op.formula(OP["ebitda"], 2, a("ltm_ebitda"), years["ebitda"][0], S_NUM)
    op.formula(OP["margin"], 2, f"B{OP['ebitda']}/B{OP['revenue']}", years["margin"][0], S_PCT)
    for t in range(1, n + 1):
        c, p = yc[t], yc[t - 1]
        R = OP
        rows = {
            "revenue": (f"{p}{R['revenue']}*(1+{ay('revenue_growth', t)})", S_NUM),
            "ebitda": (f"{c}{R['revenue']}*{ay('ebitda_margin', t)}", S_NUM),
            "margin": (f"{c}{R['ebitda']}/{c}{R['revenue']}", S_PCT),
            "da": (f"{c}{R['revenue']}*{a('da_pct_revenue')}", S_NUM),
            "ebit": (f"{c}{R['ebitda']}-{c}{R['da']}", S_NUM),
            "interest": (f"{ds_q}!{c}{DS['interest']}", S_NUM),
            "ebt": (f"{c}{R['ebit']}-{c}{R['interest']}", S_NUM),
            "taxes": (f"MAX(0,{c}{R['ebt']})*{a('tax_rate')}", S_NUM),
            "net_income": (f"{c}{R['ebt']}-{c}{R['taxes']}", S_NUM),
            "capex": (f"{c}{R['revenue']}*{a('capex_pct_revenue')}", S_NUM),
            "dnwc": (f"({c}{R['revenue']}-{p}{R['revenue']})*{a('nwc_pct_revenue')}", S_NUM),
            "fcf": (
                f"{c}{R['net_income']}+{c}{R['da']}-{c}{R['capex']}-{c}{R['dnwc']}",
                S_NUM,
            ),
        }
        for key, (formula, style) in rows.items():
            op.formula(R[key], 2 + t, formula, years[key][t], style)

    # ---- Debt Schedule ----------------------------------------------------
    ds = Sheet(SHEET_DEBT, {1: 52} | {2 + t: 12 for t in range(n + 1)})
    e = model["entry"]
    ds.text(1, 1, f"Sources & uses and debt schedule ({unit_word})", S_BOLD)
    ds.text(2, 1, "Sources & uses at close", S_BOLD)
    su_rows = [
        ("ebitda0", "LTM EBITDA", a("ltm_ebitda"), S_NUM),
        ("entry_multiple", "Entry multiple", a("entry_multiple"), S_MULT),
        ("entry_ev", "Entry enterprise value", f"B{DS['ebitda0']}*B{DS['entry_multiple']}", S_NUM),
        ("fees", "Transaction fees", f"B{DS['entry_ev']}*{a('transaction_fees_pct')}", S_NUM),
        ("cash_bs", "Cash to balance sheet", a("cash_to_balance_sheet"), S_NUM),
        (
            "uses",
            "Total uses",
            f"B{DS['entry_ev']}+B{DS['fees']}+B{DS['cash_bs']}",
            S_NUM,
        ),
        ("senior0", "Senior debt raised", f"B{DS['ebitda0']}*{a('senior_leverage')}", S_NUM),
        ("sub0", "Subordinated debt raised", f"B{DS['ebitda0']}*{a('sub_leverage')}", S_NUM),
        (
            "equity",
            "Sponsor equity cheque",
            f"B{DS['uses']}-B{DS['senior0']}-B{DS['sub0']}",
            S_NUM,
        ),
        (
            "sources",
            "Total sources",
            f"B{DS['senior0']}+B{DS['sub0']}+B{DS['equity']}",
            S_NUM,
        ),
        ("su_check", "Check: sources minus uses (must be 0)", f"B{DS['sources']}-B{DS['uses']}", S_NUM),
    ]
    for key, label, formula, style in su_rows:
        ds.text(DS[key], 1, label, S_BOLD if key == "equity" else S_DEFAULT)
        ds.formula(DS[key], 2, formula, e[key], style)

    ds.text(14, 1, "Debt schedule: interest on BEGINNING balances (no circular reference)", S_BOLD)
    ds.text(15, 1, "Year", S_BOLD)
    ds.text(15, 2, "Year 0 (close)", S_BOLD)
    for t in range(1, n + 1):
        ds.text(15, 2 + t, f"Year {t}", S_BOLD)
    ds_labels = {
        "fcf": "Free cash flow (from Operating Model)",
        "cash_beg": "Beginning cash",
        "senior_beg": "Senior: beginning balance",
        "senior_mand": "Senior: mandatory amortisation",
        "cash_avail": "Cash available after mandatory amortisation",
        "sweep_avail": "Cash applied to sweep",
        "senior_sweep": "Senior: cash sweep repayment",
        "senior_end": "Senior: ending balance",
        "sub_beg": "Subordinated: beginning balance",
        "sub_sweep": "Subordinated: cash sweep repayment",
        "sub_end": "Subordinated: ending balance",
        "cash_end": "Ending cash",
        "senior_int": "Senior interest (beginning balance x rate)",
        "sub_int": "Subordinated interest (beginning balance x rate)",
        "interest": "Total interest expense",
        "total_debt": "Total debt outstanding",
    }
    for key, label in ds_labels.items():
        ds.text(DS[key], 1, label, S_BOLD if key in ("senior_end", "sub_end", "cash_end") else S_DEFAULT)
    ds.formula(DS["senior_end"], 2, f"$B${DS['senior0']}", years["senior_end"][0], S_NUM)
    ds.formula(DS["sub_end"], 2, f"$B${DS['sub0']}", years["sub_end"][0], S_NUM)
    ds.formula(DS["cash_end"], 2, a("cash_to_balance_sheet"), years["cash_end"][0], S_NUM)
    ds.formula(
        DS["total_debt"],
        2,
        f"B{DS['senior_end']}+B{DS['sub_end']}",
        years["total_debt"][0],
        S_NUM,
    )
    for t in range(1, n + 1):
        c, p = yc[t], yc[t - 1]
        D = DS
        rows = {
            "fcf": f"{op_q}!{c}{OP['fcf']}",
            "cash_beg": f"{p}{D['cash_end']}",
            "senior_beg": f"{p}{D['senior_end']}",
            "senior_mand": f"MIN({c}{D['senior_beg']},{a('senior_amortisation_pct')}*$B${D['senior0']})",
            "cash_avail": f"{c}{D['cash_beg']}+{c}{D['fcf']}-{c}{D['senior_mand']}",
            "sweep_avail": f"MAX(0,{c}{D['cash_avail']})*{a('cash_sweep_pct')}",
            "senior_sweep": f"MIN({c}{D['sweep_avail']},{c}{D['senior_beg']}-{c}{D['senior_mand']})",
            "senior_end": f"{c}{D['senior_beg']}-{c}{D['senior_mand']}-{c}{D['senior_sweep']}",
            "sub_beg": f"{p}{D['sub_end']}",
            "sub_sweep": f"MIN({c}{D['sweep_avail']}-{c}{D['senior_sweep']},{c}{D['sub_beg']})",
            "sub_end": f"{c}{D['sub_beg']}-{c}{D['sub_sweep']}",
            "cash_end": f"{c}{D['cash_avail']}-{c}{D['senior_sweep']}-{c}{D['sub_sweep']}",
            "senior_int": f"{c}{D['senior_beg']}*{a('senior_rate')}",
            "sub_int": f"{c}{D['sub_beg']}*{a('sub_rate')}",
            "interest": f"{c}{D['senior_int']}+{c}{D['sub_int']}",
            "total_debt": f"{c}{D['senior_end']}+{c}{D['sub_end']}",
        }
        for key, formula in rows.items():
            ds.formula(D[key], 2 + t, formula, years[key][t], S_NUM)

    # ---- Returns ----------------------------------------------------------
    ret = model["returns"]
    rt = Sheet(SHEET_RETURNS, {1: 46, 2: 14})
    last = yc[n]
    rt.text(1, 1, f"Sponsor returns ({unit_word}; single entry and exit cash flow)", S_BOLD)
    first, end = yc[1], yc[n]
    rt_rows = [
        ("exit_ebitda", "Exit-year EBITDA", f"{op_q}!{last}{OP['ebitda']}", S_NUM),
        ("exit_multiple", "Exit multiple", a("exit_multiple"), S_MULT),
        ("exit_ev", "Exit enterprise value", f"B{RT['exit_ebitda']}*B{RT['exit_multiple']}", S_NUM),
        ("senior_exit", "Senior debt at exit", f"{ds_q}!{last}{DS['senior_end']}", S_NUM),
        ("sub_exit", "Subordinated debt at exit", f"{ds_q}!{last}{DS['sub_end']}", S_NUM),
        ("cash_exit", "Cash at exit", f"{ds_q}!{last}{DS['cash_end']}", S_NUM),
        (
            "net_debt",
            "Net debt at exit",
            f"B{RT['senior_exit']}+B{RT['sub_exit']}-B{RT['cash_exit']}",
            S_NUM,
        ),
        ("exit_equity", "Exit equity value", f"B{RT['exit_ev']}-B{RT['net_debt']}", S_NUM),
        ("equity", "Sponsor equity cheque at entry", f"{ds_q}!B{DS['equity']}", S_NUM),
        (
            "moic",
            "MOIC (exit equity / equity cheque)",
            f'IF(B{RT["equity"]}<=0,"n/a",B{RT["exit_equity"]}/B{RT["equity"]})',
            S_MULT,
        ),
        ("hold", "Hold period (years)", a("hold_years"), S_DEFAULT),
        (
            "irr",
            "IRR = MOIC^(1/hold) - 1",
            f'IF(B{RT["equity"]}<=0,"n/a",IF(B{RT["moic"]}<=0,-1,B{RT["moic"]}^(1/B{RT["hold"]})-1))',
            S_PCT,
        ),
        (
            "debt_repaid",
            "Debt repaid over the hold",
            f"SUM({ds_q}!{first}{DS['senior_mand']}:{end}{DS['senior_mand']})"
            f"+SUM({ds_q}!{first}{DS['senior_sweep']}:{end}{DS['senior_sweep']})"
            f"+SUM({ds_q}!{first}{DS['sub_sweep']}:{end}{DS['sub_sweep']})",
            S_NUM,
        ),
    ]
    for key, label, formula, style in rt_rows:
        rt.text(RT[key], 1, label, S_BOLD if key in ("moic", "irr") else S_DEFAULT)
        rt.formula(RT[key], 2, formula, ret[key], style)

    # ---- Sensitivity ------------------------------------------------------
    sens = model["sensitivity"]
    sv = Sheet(SHEET_SENS, {1: 40, 2: 12, 3: 10, 4: 10, 5: 10, 6: 10, 7: 10, 8: 16})
    sv.text(1, 1, "Sensitivity: entry multiple (rows) x exit multiple (columns)", S_BOLD)
    sv.text(
        2,
        1,
        "Plain formulas, not an Excel data table: the grid recalculates with the "
        "rest of the workbook. Debt and cash flows do not depend on either multiple.",
        S_NOTE,
    )
    step = a("sensitivity_step")
    xcols = [3, 4, 5, 6, 7]
    mrows = [5, 6, 7, 8, 9]
    irows = [12, 13, 14, 15, 16]
    sv.text(4, 1, "MOIC", S_BOLD)
    sv.text(4, 2, "Entry \\ Exit", S_BOLD)
    sv.text(4, 8, "Equity cheque", S_BOLD)
    sv.text(11, 1, "IRR", S_BOLD)
    sv.text(11, 2, "Entry \\ Exit", S_BOLD)
    exit_f = {
        2: a("exit_multiple"),
        1: f"E4-{step}",
        0: f"D4-{step}",
        3: f"E4+{step}",
        4: f"F4+{step}",
    }
    entry_f = {
        2: a("entry_multiple"),
        1: f"B7-{step}",
        0: f"B6-{step}",
        3: f"B7+{step}",
        4: f"B8+{step}",
    }
    for j in range(5):
        sv.formula(4, xcols[j], exit_f[j], sens["exit_axis"][j], S_MULT)
        sv.formula(11, xcols[j], f"{col(xcols[j])}4", sens["exit_axis"][j], S_MULT)
    for i in range(5):
        r, ir = mrows[i], irows[i]
        sv.formula(r, 2, entry_f[i], sens["entry_axis"][i], S_MULT)
        sv.formula(ir, 2, f"B{r}", sens["entry_axis"][i], S_MULT)
        sv.formula(
            r,
            8,
            f"{ds_q}!$B${DS['ebitda0']}*$B{r}*(1+{a('transaction_fees_pct')})"
            f"+{a('cash_to_balance_sheet')}-{ds_q}!$B${DS['senior0']}-{ds_q}!$B${DS['sub0']}",
            sens["equity"][i],
            S_NUM,
        )
        for j in range(5):
            c = col(xcols[j])
            sv.formula(
                r,
                xcols[j],
                f'IF($H{r}<=0,"n/a",(Returns!$B${RT["exit_ebitda"]}*{c}$4-Returns!$B${RT["net_debt"]})/$H{r})',
                sens["moic"][i][j],
                S_MULT,
            )
            sv.formula(
                ir,
                xcols[j],
                f'IF($H{r}<=0,"n/a",IF({c}{r}<=0,-1,{c}{r}^(1/Returns!$B${RT["hold"]})-1))',
                sens["irr"][i][j],
                S_PCT,
            )
    sv.text(18, 1, "Check: centre IRR minus Returns IRR (must be 0)")
    sv.formula(18, 2, f"E14-Returns!$B${RT['irr']}", sens["base_check"], S_PCT)

    return [assumptions, op, ds, rt, sv]


# --------------------------------------------------------------------------
# OOXML writer
# --------------------------------------------------------------------------

NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

STYLES_XML = (
    XML_DECL + f'<styleSheet xmlns="{NS_MAIN}">'
    '<numFmts count="3">'
    '<numFmt numFmtId="164" formatCode="#,##0.0;(#,##0.0)"/>'
    '<numFmt numFmtId="165" formatCode="0.0%"/>'
    '<numFmt numFmtId="166" formatCode="0.00&quot;x&quot;"/>'
    "</numFmts>"
    '<fonts count="4">'
    '<font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
    '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
    '<font><sz val="11"/><color rgb="FF0000FF"/><name val="Calibri"/><family val="2"/></font>'
    '<font><i/><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
    "</fonts>"
    '<fills count="3">'
    '<fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill>'
    '<fill><patternFill patternType="solid"><fgColor rgb="FFD9D9D9"/><bgColor indexed="64"/></patternFill></fill>'
    "</fills>"
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="10">'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
    '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
    '<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
    '<xf numFmtId="166" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
    '<xf numFmtId="164" fontId="2" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>'
    '<xf numFmtId="165" fontId="2" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>'
    '<xf numFmtId="166" fontId="2" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1"/>'
    '<xf numFmtId="1" fontId="0" fillId="2" borderId="0" xfId="0" applyNumberFormat="1" applyFill="1"/>'
    '<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
    "</cellXfs>"
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    "</styleSheet>"
)


def _num(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"not a number: {value!r}")
    if not math.isfinite(value):
        raise ValueError("non-finite value in model")
    if isinstance(value, int) or float(value).is_integer() and abs(value) < 1e15:
        return str(int(value))
    return repr(float(value))


def _sheet_xml(sheet: Sheet, strings: dict[str, int]) -> str:
    def sst(text: str) -> int:
        if text not in strings:
            strings[text] = len(strings)
        return strings[text]

    rows: dict[int, list[str]] = {}
    for (r, c), (kind, value, cached, style) in sorted(sheet.cells.items()):
        ref = f"{col(c)}{r}"
        s_attr = f' s="{style}"' if style else ""
        if kind == "s":
            xml = f'<c r="{ref}"{s_attr} t="s"><v>{sst(value)}</v></c>'
        elif kind == "n":
            xml = f'<c r="{ref}"{s_attr}><v>{_num(value)}</v></c>'
        elif isinstance(cached, str):
            xml = f'<c r="{ref}"{s_attr} t="str"><f>{escape(value)}</f><v>{escape(cached)}</v></c>'
        else:
            xml = f'<c r="{ref}"{s_attr}><f>{escape(value)}</f><v>{_num(cached)}</v></c>'
        rows.setdefault(r, []).append(xml)
    cols = "".join(f'<col min="{c}" max="{c}" width="{w}" customWidth="1"/>' for c, w in sorted(sheet.widths.items()))
    data = "".join(f'<row r="{r}">{"".join(cells)}</row>' for r, cells in sorted(rows.items()))
    return (
        XML_DECL + f'<worksheet xmlns="{NS_MAIN}" xmlns:r="{NS_R}">'
        '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'
        '<sheetFormatPr defaultRowHeight="15"/>'
        f"<cols>{cols}</cols><sheetData>{data}</sheetData>"
        '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
        "</worksheet>"
    )


def workbook_parts(sheets: list[Sheet], title: str) -> dict[str, str]:
    strings: dict[str, int] = {}
    parts: dict[str, str] = {}
    for index, sheet in enumerate(sheets, start=1):
        parts[f"xl/worksheets/sheet{index}.xml"] = _sheet_xml(sheet, strings)
    count = len(sheets)
    sheet_entries = "".join(
        f'<sheet name="{escape(s.name, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>'
        for i, s in enumerate(sheets, start=1)
    )
    parts["xl/workbook.xml"] = (
        XML_DECL + f'<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_R}">'
        '<bookViews><workbookView activeTab="0"/></bookViews>'
        f"<sheets>{sheet_entries}</sheets>"
        '<calcPr calcId="191029" fullCalcOnLoad="1"/>'
        "</workbook>"
    )
    rels = "".join(
        f'<Relationship Id="rId{i}" Type="{NS_R}/worksheet" Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, count + 1)
    )
    rels += (
        f'<Relationship Id="rId{count + 1}" Type="{NS_R}/styles" Target="styles.xml"/>'
        f'<Relationship Id="rId{count + 2}" Type="{NS_R}/sharedStrings" '
        'Target="sharedStrings.xml"/>'
    )
    parts["xl/_rels/workbook.xml.rels"] = XML_DECL + f'<Relationships xmlns="{NS_PKG}">{rels}</Relationships>'
    ordered = sorted(strings.items(), key=lambda item: item[1])
    sst_items = "".join(f'<si><t xml:space="preserve">{escape(text)}</t></si>' for text, _ in ordered)
    parts["xl/sharedStrings.xml"] = (
        XML_DECL + f'<sst xmlns="{NS_MAIN}" count="{len(ordered)}" uniqueCount="{len(ordered)}">{sst_items}</sst>'
    )
    parts["xl/styles.xml"] = STYLES_XML
    parts["_rels/.rels"] = (
        XML_DECL + f'<Relationships xmlns="{NS_PKG}">'
        f'<Relationship Id="rId1" Type="{NS_R}/officeDocument" Target="xl/workbook.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
        'Target="docProps/core.xml"/>'
        f'<Relationship Id="rId3" Type="{NS_R}/extended-properties" Target="docProps/app.xml"/>'
        "</Relationships>"
    )
    parts["docProps/core.xml"] = (
        XML_DECL + "<cp:coreProperties "
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{escape(title)}</dc:title><dc:creator>excel-lbo-modeler</dc:creator>"
        "</cp:coreProperties>"
    )
    parts["docProps/app.xml"] = (
        XML_DECL + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/'
        'extended-properties"><Application>excel-lbo-modeler</Application></Properties>'
    )
    overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, count + 1)
    )
    parts["[Content_Types].xml"] = (
        XML_DECL + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        f"{overrides}"
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '<Override PartName="/xl/sharedStrings.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
        '<Override PartName="/docProps/core.xml" '
        'ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        "</Types>"
    )
    return parts


PART_ORDER = ["[Content_Types].xml", "_rels/.rels", "docProps/core.xml", "docProps/app.xml"]


def write_xlsx(path: Path, parts: dict[str, str]) -> None:
    names = PART_ORDER + sorted(name for name in parts if name not in PART_ORDER)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    os.close(descriptor)
    try:
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in names:
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(info, parts[name].encode("utf-8"))
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def build(inputs_path: Path, output: Path, force: bool = False) -> dict[str, Any]:
    """Validate, compute, and write the workbook. Raises InputError on refusal."""
    if output.suffix.lower() != ".xlsx":
        raise InputError([("BAD_OUTPUT_PATH", f"output must end in .xlsx: {output}")])
    if output.exists() and not force:
        raise InputError([("OUTPUT_EXISTS", f"{output} exists; pass --force to overwrite it")])
    if not output.parent.is_dir():
        raise InputError([("BAD_OUTPUT_PATH", f"directory does not exist: {output.parent}")])
    try:
        doc = json.loads(inputs_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError([("UNREADABLE_INPUTS", f"{inputs_path}: {exc}")]) from exc
    spec = validate_inputs(doc)
    model = compute_model(spec["values"])
    sheets = build_sheets(spec, model)
    write_xlsx(output, workbook_parts(sheets, f"{spec['company']} LBO model"))
    ret = model["returns"]
    sourced = sum(1 for p in spec["provenance"].values() if p["basis"] == "Source")
    return {
        "status": "BUILT",
        "output": str(output),
        "company": spec["company"],
        "synthetic": spec["synthetic"],
        "units": f"{spec['currency']} {spec['units']}",
        "sheets": [s.name for s in sheets],
        "formula_cells": sum(s.formula_count for s in sheets),
        "inputs": {"sourced": sourced, "assumptions": len(spec["provenance"]) - sourced},
        "entry_ev": model["entry"]["entry_ev"],
        "equity_cheque": model["entry"]["equity"],
        "exit_equity": ret["exit_equity"],
        "moic": ret["moic"],
        "irr": ret["irr"],
        "warnings": model_warnings(model),
    }


def _summary_text(result: dict[str, Any]) -> str:
    moic = result["moic"]
    irr = result["irr"]
    lines = [
        f"Built {result['output']} ({len(result['sheets'])} sheets, "
        f"{result['formula_cells']} formula cells; {result['units']})",
        f"  Entry EV        {result['entry_ev']:,.1f}",
        f"  Equity cheque   {result['equity_cheque']:,.1f}",
        f"  Exit equity     {result['exit_equity']:,.1f}",
        f"  MOIC            {moic:.2f}x" if isinstance(moic, float) else f"  MOIC  {moic}",
        f"  IRR             {irr:.1%}" if isinstance(irr, (int, float)) else f"  IRR   {irr}",
        f"  Inputs: {result['inputs']['sourced']} from supplied evidence, "
        f"{result['inputs']['assumptions']} labelled assumptions",
    ]
    lines += [f"WARNING {w}" for w in result["warnings"]]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("inputs", type=Path, help="inputs JSON")
    parser.add_argument("--output", "-o", type=Path, required=True, help="output .xlsx")
    parser.add_argument("--force", action="store_true", help="overwrite an existing output")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    try:
        result = build(args.inputs, args.output, force=args.force)
    except InputError as exc:
        for code, message in exc.errors:
            print(f"ERROR {code}: {message}", file=sys.stderr)
        if args.json:
            print(
                json.dumps(
                    {
                        "status": "REFUSED",
                        "errors": [{"code": c, "message": m} for c, m in exc.errors],
                    },
                    indent=2,
                )
            )
        return 2
    print(json.dumps(result, indent=2) if args.json else _summary_text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
