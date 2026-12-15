# Inputs JSON for `build_lbo.py`

```json
{
  "company": "Target name",
  "synthetic": false,
  "currency": "USD",
  "units": "millions",
  "inputs": {
    "ltm_ebitda": { "value": 60, "source": "CIM p.14, adjusted EBITDA bridge" },
    "exit_multiple": { "value": 8.0, "assumption": true, "rationale": "Exit at entry multiple." }
  }
}
```

Each input is an object with `value` and exactly one provenance:

- `"source": "..."`: a fact from supplied material. Name the document and the page, table,
  clause or data-room file.
- `"assumption": true` with `"rationale": "..."`: a judgement the user agreed to.

Both, or neither, is refused. Rates and percentages are decimals (`0.085` = 8.5%). Monetary values
are in the stated `units`. `synthetic: true` adds a "SYNTHETIC DATA" label to the workbook title.

| Input | Unit | Allowed | Per year |
| --- | --- | --- | --- |
| `ltm_revenue` | currency | > 0 | no |
| `ltm_ebitda` | currency | > 0 and ≤ revenue | no |
| `entry_multiple` | x LTM EBITDA | > 0 | no |
| `transaction_fees_pct` | fraction of entry EV | 0 to 1 | no |
| `cash_to_balance_sheet` | currency | ≥ 0 | no |
| `hold_years` | years | whole number 1 to 10 | no (structural) |
| `exit_multiple` | x exit-year EBITDA | > 0 | no |
| `revenue_growth` | fraction | above −1, at most 10 | yes |
| `ebitda_margin` | fraction | −1 to 1 | yes |
| `da_pct_revenue` | fraction | 0 to 1 | no |
| `capex_pct_revenue` | fraction | 0 to 1 | no |
| `nwc_pct_revenue` | fraction | −1 to 1 | no |
| `tax_rate` | fraction | 0 to 1 | no |
| `senior_leverage` | x LTM EBITDA | ≥ 0 | no |
| `senior_rate` | fraction | 0 to 1 | no |
| `senior_amortisation_pct` | fraction of original senior per year | 0 to 1 | no |
| `sub_leverage` | x LTM EBITDA | ≥ 0 | no |
| `sub_rate` | fraction | 0 to 1 | no |
| `cash_sweep_pct` | fraction of excess cash | 0 to 1 | no |
| `sensitivity_step` | turns of EBITDA | > 0 (optional, default 1.0 as a labelled assumption) | no |

Per-year inputs take one number (used for every year) or a list with one value per year of the
hold. `senior_leverage + sub_leverage` must be below `entry_multiple`.

## Refusal codes (exit 2)

| Code | Meaning |
| --- | --- |
| `MISSING_INPUT`, `UNKNOWN_INPUT`, `INVALID_INPUT`, `MISSING_FIELD` | Shape problems; unknown keys are refused so typos are not silently ignored |
| `MISSING_PROVENANCE`, `AMBIGUOUS_PROVENANCE`, `ASSUMPTION_WITHOUT_RATIONALE` | Provenance problems |
| `NOT_A_NUMBER`, `NON_POSITIVE_VALUE`, `NEGATIVE_VALUE`, `NEGATIVE_RATE`, `RATE_ABOVE_100_PCT`, `RATE_OUT_OF_RANGE`, `GROWTH_OUT_OF_RANGE`, `MARGIN_OUT_OF_RANGE` | Value range problems |
| `HOLD_PERIOD_INVALID`, `PER_YEAR_LENGTH_MISMATCH` | Hold period problems |
| `ENTRY_EBITDA_NOT_POSITIVE`, `EBITDA_EXCEEDS_REVENUE`, `LEVERAGE_EXCEEDS_ENTRY_EV`, `SENSITIVITY_STEP_TOO_LARGE` | Deal-level impossibilities |
| `UNREADABLE_INPUTS`, `BAD_OUTPUT_PATH`, `OUTPUT_EXISTS` | File problems |

Every problem is reported at once, one `ERROR CODE: message` line each on stderr; `--json` also
prints them as JSON on stdout.

## Warnings (exit 0)

`NEGATIVE_EBITDA` (a projected year loses money), `LIQUIDITY_SHORTFALL` (ending cash negative; no
revolver is modelled) and `EXIT_EQUITY_NOT_POSITIVE` (the sponsor loses the whole cheque). The
workbook is still built and still linked; the numbers say the plan does not work as structured.
