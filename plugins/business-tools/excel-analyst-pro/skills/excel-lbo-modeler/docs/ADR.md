# ADR: excel-lbo-modeler — linked workbook, no circularity, stdlib writer, subset evaluator

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Accepted

## Context

The skill must let a user change any assumption in Excel and have every output follow, and it must
be able to prove that without Excel. Three forces shaped the design. An LBO cash sweep naturally
creates a circular reference when interest depends on average balances. The marketplace runs
skills on machines where `openpyxl` and spreadsheet engines are not installed and must not be
added. And a claim that a workbook "recalculates" is worthless unless something independent of the
builder recomputes it.

## Decision

1. **Interest on beginning balances.** Each tranche's interest is its beginning balance times its
   rate. Interest then depends only on last year's balances, so free cash flow, the sweep and
   ending balances form a chain with no loop. No iterative calculation is needed and none is
   enabled; the verifier flags `iterate="1"` as a finding because it is how circularity gets hidden.
2. **A standard-library OOXML writer.** `build_lbo.py` writes the package with `zipfile`: content
   types, relationships, workbook with `<calcPr fullCalcOnLoad="1"/>`, a minimal `styles.xml`
   (one blue-font input style per number format, a grey structural style), shared strings and five
   worksheets. Entries are written in a fixed order with fixed timestamps, so a build is
   reproducible.
3. **Cached values from a Python mirror.** `compute_model()` computes every number the workbook
   shows, in the same order as the formulas, and the writer stores them as cached values so the
   file shows numbers before any recalculation.
4. **A formula-subset evaluator in the verifier.** `verify_lbo.py` parses formulas into an
   expression tree (Excel precedence: unary minus above `^`, `^` left-associative), evaluates
   arithmetic, comparisons, `&`, `%`, `IF`, `SUM`, `MIN`, `MAX`, `AVERAGE`, `ABS`, cross-sheet
   references and ranges, in dependency order, and compares the result with the cached values.
   It is written independently of the mirror, so agreement is two implementations agreeing.
   Anything outside the subset is reported as `UNEVALUABLE_FORMULA`, never silently accepted.
5. **Hold period is structural.** The number of year columns is fixed at build time. The hold
   cell is grey, not blue, and labelled "rebuild to change".

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Average-balance interest with iterative calculation | Needs `iterate`, converges differently across engines, and lets genuine circular errors hide. Beginning balances overstate interest slightly in a deleveraging year, the conservative direction. |
| `openpyxl` or `xlsxwriter` | Not installed, may not be added, and neither writes cached values for formulas, so the file would show blanks until recalculated. |
| Evaluate formulas with the builder's own mirror | Would prove nothing: the same code would check itself. |
| A full Excel formula engine (for example the `formulas` package) | Third-party dependency, far larger surface than the dozen constructs the builder emits. |
| Excel What-If data table for sensitivities | Needs Excel's data-table engine, does not recalculate in every tool, and cannot be checked offline. A closed-form grid is possible because debt and free cash flow do not depend on entry or exit multiples. |
| `XIRR` over dated cash flows | The model has one entry cheque and one exit, for which `MOIC^(1/hold) − 1` is exact and evaluable. Interim cash flows are out of scope and stated as a limit. |

## Consequences

- The workbook opens with numbers and recalculates live in any engine that supports the basic
  functions; nobody has opened it in Excel on the build machine, which the worked example says.
- Interest is a little higher than an average-balance model in years where debt is repaid.
- A user who edits the workbook in Excel can re-run the verifier on it; shared formulas written by
  Excel are expanded, but functions outside the subset are reported as unevaluable.
- Changing the hold period requires a rebuild.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| `Read` | Read supplied financials, the inputs JSON and the references |
| `Write` | Write the inputs JSON |
| `Edit` | Correct an input after a refusal |
| `Bash(python3:*)` | Run `build_lbo.py` and `verify_lbo.py`; nothing else |

## Operator / forge extension

### Requirement decisions, data flow and trust boundaries

| Decision ID / PRD requirement | Component / input → processing → output | Alternatives / rationale | Trust boundary, failure and residual risk |
| --- | --- | --- | --- |
| ADR-1 / FR-3 | Beginning balances → interest → FCF → sweep → ending balances | Average balances rejected (circularity) | None; residual: interest slightly conservative |
| ADR-2 / FR-2, FR-4 | inputs JSON → validate → mirror → OOXML zip | `openpyxl` rejected | Input JSON is user-supplied: validated, unknown keys refused; output written atomically, never overwritten without `--force` |
| ADR-4 / FR-7, FR-8 | `.xlsx` → safe zip/XML read (DTD refused, size-capped) → evaluator → JSON | Self-check and full engine rejected | Workbook is untrusted: no macros run, no external links followed, ranges capped; residual: subset only |

### Progressive disclosure

| Level | When selected / artifact | Content and safety information retained |
| --- | --- | --- |
| L1 | Default: `SKILL.md` and the builder's text summary | Result, sources vs assumptions, warnings, verifier status, limits |
| L2 | Detail: `references/lbo-formulas.md`, `references/inputs-schema.md`, verifier JSON | Every formula, range and refusal code; findings with cells |
| L3 | Deep inspection: `references/worked-example.md`, `--perturb`, the tests | Full recalculation and perturbation evidence |

### Evaluation hooks and release limits

`eval-spec.yaml` carries positive, negative, edge and adversarial cases. It is E0 evidence only
until a recorded j-rig run exists (807). The script tests are offline, synthetic and deterministic.
