# Worked example: Harbor Fabrication Co. (synthetic)

Every number below is from a real run of the bundled scripts on
[`assets/example-inputs.json`](../assets/example-inputs.json). The company, its CIM, term sheets and
data-room files are **synthetic**: they exist to show the workflow, not to describe a business.

## Can I change the assumptions directly in Excel and have everything recalculate?

Yes. The blue cells on the Assumptions sheet are the only inputs in the workbook. Every other
number on every other sheet, including the sensitivity grid, is a formula that traces back to
them, and the file asks Excel to recalculate on open (`fullCalcOnLoad`). There are no Excel data
tables and no circular references, so nothing needs iterative calculation or a manual refresh.

The proof is a command, not a promise:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_lbo.py" harbor-lbo.xlsx --perturb "Assumptions!E14=+1"
```

It reports every number typed onto a calculation sheet and every literal number hidden in a
formula (none here), recomputes all 247 formulas independently and compares them with the values
saved in the file (all match), then raises the exit multiple by one turn and lists the outputs that
moved. One exception: the hold period (grey cell) sets the number of year columns, so changing it
means rebuilding with `build_lbo.py`.

What the verifier has not done: open the file in Excel. Its evaluator implements the formula subset
the builder writes, independently of the builder's own arithmetic, and the two agree. The XML is
deliberately conservative (shared strings, a minimal stylesheet, standard relationships), but the
bundled tests check structure, not a live Excel session.

## 1. Build

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/build_lbo.py" assets/example-inputs.json --output harbor-lbo.xlsx
```

```text
Built harbor-lbo.xlsx (5 sheets, 247 formula cells; USD millions)
  Entry EV        480.0
  Equity cheque   199.6
  Exit equity     478.2
  MOIC            2.40x
  IRR             19.1%
  Inputs: 15 from supplied evidence, 5 labelled assumptions
```

Entry EV is 60 LTM EBITDA × 8.0x = 480.0. Uses add 2% fees (9.6) and 10.0 of cash to the balance
sheet: 499.6. Senior debt (4.0x) is 240.0 and subordinated (1.0x) is 60.0, so the sponsor writes a
199.6 cheque. The five assumptions are fees, hold period, exit multiple, tax rate and the
sensitivity step; the other fifteen inputs cite a (synthetic) document.

| Year | 0 | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Revenue | 400.0 | 424.0 | 449.4 | 471.9 | 495.5 | 515.3 |
| EBITDA | 60.0 | 63.6 | 69.7 | 75.5 | 79.3 | 82.5 |
| Interest | | 27.6 | 25.9 | 24.4 | 22.6 | 20.4 |
| Free cash flow | | 12.5 | 17.4 | 22.7 | 26.1 | 30.0 |
| Senior ending | 240.0 | 220.2 | 202.1 | 180.6 | 155.7 | 127.0 |
| Subordinated ending | 60.0 | 60.0 | 60.0 | 60.0 | 60.0 | 60.0 |
| Ending cash | 10.0 | 2.6 | 2.0 | 3.2 | 4.3 | 5.6 |

Exit: 82.5 EBITDA × 8.0x = 659.6 EV, less 181.4 net debt, is 478.2 of equity: 2.40x and 19.1% over
five years. The subordinated tranche is never swept because senior is still outstanding at exit.

## 2. Verify

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_lbo.py" harbor-lbo.xlsx
```

Exit code 0. Report, with the 28-row `inputs` list omitted:

```json
{
  "status": "LINKED",
  "workbook_settings": { "full_calc_on_load": true, "iterative_calc": false },
  "summary": {
    "formula_cells": 247,
    "input_cells": 28,
    "input_cells_with_input_style": 27,
    "findings": 0,
    "findings_by_code": {}
  },
  "findings": [],
  "recalculation": {
    "status": "MATCH",
    "evaluated": 247,
    "compared_with_cache": 247,
    "no_cached_value": 0,
    "mismatches": 0,
    "unevaluable": 0,
    "max_abs_difference": 0.0
  }
}
```

How to read it: `findings: []` means no typed numbers on calculation sheets, no literal numbers in
formulas beyond 0 and 1, no missing sheets, external links or cycles. `MATCH` with
`compared_with_cache` equal to `evaluated` means every formula was recomputed and agrees with the
number the file displays. 28 input cells, 27 blue: the 28th is the grey hold period.

## 3. Perturb: raise the exit multiple from 8.0x to 9.0x

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_lbo.py" harbor-lbo.xlsx --perturb "Assumptions!E14=+1"
```

65 cells change (Returns 5, Sensitivity 60). The Returns outputs that moved:

| Output | Before | After |
| --- | ---: | ---: |
| Exit enterprise value | 659.6 | 742.1 |
| Exit equity value | 478.2 | 560.7 |
| MOIC | 2.40x | 2.81x |
| IRR | 19.1% | 22.9% |

The equity cheque and debt did not move, which is right: the exit multiple only affects the exit.

## 4. Perturb: add half a turn of senior leverage (4.0x to 4.5x)

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_lbo.py" harbor-lbo.xlsx --perturb "Assumptions!E25=+0.5"
```

151 cells change across all four calculation sheets (Operating Model 25, Debt Schedule 63,
Returns 8, Sensitivity 55):

| Output | Before | After |
| --- | ---: | ---: |
| Sponsor equity cheque | 199.6 | 169.6 |
| Senior debt at exit | 127.0 | 166.3 |
| Net debt at exit | 181.4 | 222.0 |
| Exit equity value | 478.2 | 437.6 |
| Debt repaid over the hold | 113.0 | 103.7 |
| MOIC | 2.40x | 2.58x |
| IRR | 19.1% | 20.9% |

More debt cuts the cheque by 30.0 (0.5 × 60 EBITDA), raises interest so less debt is repaid, and
lifts returns on a smaller cheque: the leverage effect, with the extra risk visible in the higher
exit net debt.

## 5. Sensitivity (IRR, from the Sensitivity sheet)

| Entry \ Exit | 6.0x | 7.0x | 8.0x | 9.0x | 10.0x |
| --- | ---: | ---: | ---: | ---: | ---: |
| 6.0x | 32.3% | 38.7% | 44.0% | 48.7% | 52.8% |
| 7.0x | 17.8% | 23.4% | 28.1% | 32.3% | 36.0% |
| 8.0x | 9.4% | 14.7% | **19.1%** | 22.9% | 26.4% |
| 9.0x | 3.7% | 8.7% | 12.9% | 16.5% | 19.8% |
| 10.0x | −0.5% | 4.2% | 8.2% | 11.7% | 14.8% |

The bold centre equals the Returns IRR; a check cell on the sheet confirms it is 0 apart.

## 6. What to tell the user

Lead with the result and its basis: "At 8.0x in and 8.0x out with 5.0x leverage, the model shows a
2.40x MOIC and 19.1% IRR over five years." Then list the sourced inputs with their documents and
the assumptions with their rationales separately, so the reader can see which numbers are
judgement. Point at the sensitivity grid for the range, and close with the verifier status and the
perturbation that was run.
