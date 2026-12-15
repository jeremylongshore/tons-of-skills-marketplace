# Build LBO Model

Build a formula-linked leveraged buyout workbook from supplied financials, then prove that every
output recalculates from the inputs. This command runs the `excel-lbo-modeler` skill explicitly.

## What This Command Produces

A five-sheet `.xlsx`:

1. **Assumptions**: every input, in blue, with its source or its assumption rationale
2. **Operating Model**: revenue, EBITDA, D&A, taxes, capex, working capital, free cash flow
3. **Debt Schedule**: sources and uses, senior and subordinated tranches, mandatory amortisation,
   cash sweep, interest on beginning balances (no circular reference)
4. **Returns**: exit EV, net debt, exit equity, MOIC and IRR
5. **Sensitivity**: MOIC and IRR across entry and exit multiples, built from formulas

## Instructions for Claude

When the user types `/build-lbo`:

1. **Gather evidence.** Ask for the target's financials (CIM, 10-K, management plan, term sheets).
   For each input in the skill's `references/inputs-schema.md`, record the document and page, or
   agree an assumption and a one-line rationale with the user. Never invent company figures.
2. **Write the inputs JSON**, starting from the skill's `assets/example-inputs.json`.
3. **Build:**

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/excel-lbo-modeler/scripts/build_lbo.py" inputs.json --output target-lbo.xlsx
   ```

   Exit 2 means a named refusal (for example `MISSING_PROVENANCE` or `LEVERAGE_EXCEEDS_ENTRY_EV`):
   fix the input with the user and rebuild. Existing files are never overwritten without `--force`.

4. **Verify:**

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/skills/excel-lbo-modeler/scripts/verify_lbo.py" target-lbo.xlsx --perturb "Assumptions!E14=+1"
   ```

   Only report results when the verifier exits 0 with `"status": "LINKED"`.

5. **Report** the file path; entry EV, equity cheque, exit equity, MOIC and IRR; sourced inputs and
   assumptions as separate lists; the sensitivity range; any warnings; and the verifier result,
   including which outputs moved under the perturbation.

## Example Usage

```text
User: /build-lbo

Claude: Which company, and what financials do you have? A CIM, a 10-K or a management plan,
plus any debt term sheets.

User: CIM attached: FY2025 revenue 400, adjusted EBITDA 60. Paying 8x. Senior 4.0x at 8.5%,
mezz 1.0x at 12%. Five-year hold.

Claude: [writes inputs.json with sources, agrees exit multiple and tax rate as assumptions,
builds and verifies]

Built target-lbo.xlsx: entry EV 480.0, equity cheque 199.6, MOIC 2.40x, IRR 19.1%.
Verifier: LINKED, 247 formulas, cached values match. Raising the exit multiple to 9.0x
moves IRR to 22.9%. Change any blue cell in Excel and every sheet recalculates.
```

The numbers above are from the skill's synthetic worked example.

## Notes

- Not investment advice; the model is only as good as its inputs.
- IRR assumes one entry cheque and one exit; interim dividends are not modelled.
- The hold period sets the number of year columns, so changing it means rebuilding.
