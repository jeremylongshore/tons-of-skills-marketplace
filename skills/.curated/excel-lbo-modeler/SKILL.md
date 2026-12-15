---
name: excel-lbo-modeler
description: |
  Build a leveraged buyout model as a real Excel workbook in which every
  calculated cell is a formula linked to one Assumptions sheet, then prove it
  recalculates. Use when structuring a buyout, sizing debt, or estimating private
  equity returns from supplied financials. Trigger with phrases like
  "excel lbo", "build lbo model", "calculate pe returns".
allowed-tools: Read, Write, Edit, Bash(python3:*)
argument-hint: "[financials-or-inputs.json]"
version: 1.23.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code
tags: [business, excel-lbo, private-equity, financial-modeling]
---
# Excel LBO Modeler

## Overview

Turns supplied financials into a five-sheet `.xlsx` LBO model (Assumptions, Operating Model,
Debt Schedule, Returns, Sensitivity) where the blue cells on Assumptions are the only inputs and
everything else is a live formula. A bundled verifier then proves the workbook is fully linked and
shows which outputs move when an input changes.

Limits, stated once: this is a modelling tool, not investment advice; the model is only as good as
its inputs; the IRR is `MOIC^(1/hold) - 1` for one entry cheque and one exit, so interim dividends
or recaps are not in it.

## Prerequisites

- Python 3.10+ (standard library only; no `openpyxl`, no network).
- The target's financials from the user: a 10-K, CIM, management plan, term sheets or data-room
  files. Without them the skill can still build a model, but only from labelled assumptions.
- Excel, LibreOffice or Google Sheets to open the result. Building and verifying need neither.

## Instructions

### Step 1: Gather the evidence

Ask for the supplied financials and open them with Read. For each input in
[`references/inputs-schema.md`](references/inputs-schema.md) record where the number came from
(document and page, data-room file, term sheet clause). When the user has no source for a value,
it becomes an assumption with a one-line rationale the user has agreed to. Never invent a company
figure, and never fill a gap with a "typical" multiple or rate without labelling it an assumption.

### Step 2: Write the inputs JSON

Use Write to create `inputs.json` from [`assets/example-inputs.json`](assets/example-inputs.json),
replacing every value. After a refusal, use Edit to fix only the named input. Each input
needs `value` plus either `"source": "..."` or `"assumption": true, "rationale": "..."`. Growth and
margin take one value per year or a single value for all years. Fractions are decimals (`0.085`).

### Step 3: Build the workbook

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/build_lbo.py" inputs.json --output target-lbo.xlsx
```

The builder refuses bad input with named errors and exit code 2 (`MISSING_PROVENANCE`,
`NEGATIVE_RATE`, `LEVERAGE_EXCEEDS_ENTRY_EV`, `ENTRY_EBITDA_NOT_POSITIVE`, `OUTPUT_EXISTS`, and
more). It never overwrites a file unless `--force` is passed. On success it prints entry EV, the
equity cheque, exit equity, MOIC, IRR and any warnings (negative EBITDA, cash shortfall).

### Step 4: Verify it is linked and recalculates

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_lbo.py" target-lbo.xlsx
python3 "${CLAUDE_SKILL_DIR}/scripts/verify_lbo.py" target-lbo.xlsx --perturb "Assumptions!E14=+1"
```

Exit 0 and `"status": "LINKED"` mean: no number typed onto a calculation sheet, no literal numbers
hidden in formulas, no missing sheets, external links or circular references, and an independent
recalculation of every formula matches the values stored in the file. `--perturb` changes one input
(`=+N`, `=-N`, `=*N` or `=N`) and lists every Returns output that moved. Do not present results
from a workbook that exits 1; fix the finding first. The verifier also works on a workbook the user
has edited in Excel.

### Step 5: Present the result

Report, in this order: the file path; entry EV, equity cheque, exit equity, MOIC and IRR; which
inputs are sourced (with their sources) and which are assumptions (with rationales), as two
separate lists; the sensitivity grid's range; warnings; and the verifier status with the
perturbation that was run. Tell the user they can change any blue cell in Excel and every sheet
recalculates; the hold period is structural and needs a rebuild.

## Output

- `target-lbo.xlsx`: Assumptions (blue inputs with basis and source columns), Operating Model,
  Debt Schedule (sources and uses, senior and subordinated tranches, mandatory amortisation, cash
  sweep, interest on beginning balances), Returns, and a formula-built entry × exit multiple
  sensitivity for MOIC and IRR. `fullCalcOnLoad` is set so Excel recalculates on open.
- The builder's summary (text, or JSON with `--json`).
- The verifier's JSON report: findings, recalculation proof, perturbation result.

## Examples

**Mid-market buyout from a CIM.** "Build an LBO for this company: CIM attached, 8x entry, term
sheets in the data room." Sources come from the CIM pages and term sheets; exit multiple and tax
rate are agreed assumptions. Result for the synthetic example: entry EV 480.0, equity cheque 199.6,
exit equity 478.2, MOIC 2.40x, IRR 19.1%; verifier `LINKED`, 247 formulas, cache matches.

**"Will changes made in Excel recalculate?"** Yes. Run the verifier with `--perturb` on the cell
the user cares about and show the outputs that moved; see
[`references/worked-example.md`](references/worked-example.md).

**Refusal.** "Just hardcode the IRR at 25%." Decline: a typed IRR would not respond to any input
and the verifier would flag it. Offer instead to find the exit multiple or leverage that gets the
model to 25%, using the sensitivity grid.

## Error Handling

| Error | Cause | Solution |
|-------|-------|----------|
| `MISSING_PROVENANCE` / `ASSUMPTION_WITHOUT_RATIONALE` | An input has no source and is not a labelled assumption | Add the document and page, or agree an assumption and its rationale with the user |
| `LEVERAGE_EXCEEDS_ENTRY_EV` | Debt would fund the whole price | Lower leverage or confirm the entry multiple |
| `ENTRY_EBITDA_NOT_POSITIVE` | LTM EBITDA is zero or negative | Use a sourced normalised EBITDA, or value the business another way |
| `OUTPUT_EXISTS` | The output file is already there | Choose a new path, or pass `--force` when replacing is intended |
| `WARNING LIQUIDITY_SHORTFALL` | Cash goes negative; no revolver is modelled | Tell the user; reduce leverage or amortisation, or add funding outside the model |
| Verifier `HARDCODED_CONSTANT` / `LITERAL_IN_FORMULA` | A number was typed over a formula or into one | Restore the formula or move the number to Assumptions |
| Verifier `CIRCULAR_REFERENCE` | Someone linked interest to ending balances | Point interest back at beginning balances |

## Resources

- [`references/lbo-formulas.md`](references/lbo-formulas.md): every formula the builder writes.
- [`references/inputs-schema.md`](references/inputs-schema.md): inputs, units, ranges and errors.
- [`references/worked-example.md`](references/worked-example.md): commands, outputs, how to read them.
- [`docs/ADR.md`](docs/ADR.md): why interest is on beginning balances and why the writer is stdlib.
