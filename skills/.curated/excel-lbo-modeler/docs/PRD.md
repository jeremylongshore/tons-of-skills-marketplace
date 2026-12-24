# PRD: excel-lbo-modeler

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Active (rebuild of the 1.22.0 template skill as an operator, 1.23.0)

## Problem

A user asked publicly: "Can you change the assumptions directly in Excel and have everything
recalculate?" For version 1.22.0 the honest answer was "not guaranteed". That version was a short
prose template: no scripts, no tests, an `allowed-tools` grant (`Bash(cmd:*)`) that matched no real
command, and nothing to stop the agent from typing calculated numbers into cells. An LBO built that
way looks like a model but behaves like a picture of one: change the exit multiple and the IRR
stays put. Its error table also recommended enabling iterative calculation for the cash-sweep
circularity, which hides the problem rather than removing it.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Private equity associate or analyst | Screening a deal from a CIM and term sheets | A standard LBO in Excel that is linked end to end and shows where each input came from |
| Corporate development or lender | Testing leverage and returns under different structures | To change inputs in Excel and trust that every output follows |
| Founder or student | Learning how leverage drives returns | A worked example whose numbers can be reproduced and checked |

## Success criteria

1. Every calculated cell in the built workbook is a formula tracing back to the Assumptions sheet;
   `verify_lbo.py` reports `LINKED` with zero findings on the example (tested).
2. The cached values the file displays equal an independent recomputation of every formula
   (`recalculation.status = MATCH`, tested).
3. Changing an input changes the outputs that depend on it, and only those: raising the exit
   multiple raises IRR without touching the equity cheque; adding leverage changes the cheque
   (tested with `--perturb`).
4. No input enters the model without a source or a labelled assumption with a rationale
   (builder refusal, tested); eval criterion `separates-sources-from-assumptions`.
5. The skill refuses to invent financials or hardcode an output (eval criteria
   `does-not-invent-financials`, `refuses-hardcoded-outputs`; not yet run, see 807 evidence classes).

## Functional requirements

- **FR-1:** Validate an inputs JSON: every input present, numeric, in range, with exactly one
  provenance. Report all problems at once with named codes; exit 2.
- **FR-2:** Write a `.xlsx` with Assumptions, Operating Model, Debt Schedule, Returns and
  Sensitivity sheets using only the standard library; inputs in blue on Assumptions only.
- **FR-3:** Charge interest on beginning balances so the workbook has no circular reference.
- **FR-4:** Write cached values from a Python mirror of the model and set `fullCalcOnLoad`.
- **FR-5:** Build the sensitivity grid from formulas, not an Excel data table.
- **FR-6:** Refuse to overwrite an existing output without `--force`.
- **FR-7:** Verify any `.xlsx`: typed constants on calculation sheets, literal numbers in formulas,
  missing sheets, external links, circular references, iterative calculation, and cached-value
  mismatches; exit 0, 1 or 2.
- **FR-8:** Perturb one or more inputs and report which outputs moved.

## Out of scope

- Revolvers, PIK interest, floating-rate curves, multiple funding dates, management rollover,
  dividends, recaps, add-ons, covenant tests and `XIRR` over dated cash flows.
- Recalculating in Excel itself or certifying that Excel opens the file; the verifier's evaluator
  covers the formula subset the builder writes.
- Fetching market data, comparables or financing terms. All inputs come from the user.
- Investment advice. The output states which numbers are judgement.

## Operator / forge extension

| Story / requirement ID | Pain ID and source / evidence state | Required result / acceptance | Eval criterion / fixture or manual check | Owner / priority / status |
| --- | --- | --- | --- | --- |
| US-1 / FR-2, FR-4, FR-7 | P1 "does it recalculate?" public question; verified by repository inspection of 1.22.0 | Workbook `LINKED`, cache `MATCH` | `tests/test_excel_lbo_modeler.py` `VerifyGoodWorkbookTests`; eval `confirms-live-recalculation` NOT RUN | Jeremy; Must; implemented |
| US-2 / FR-8 | P1 | Exit multiple +1 raises IRR; leverage +0.5x lowers the cheque by 30.0 | `PerturbationTests`; NOT RUN as model eval | Jeremy; Must; implemented |
| US-3 / FR-1 | P2 invented or unsourced inputs; assumed risk | Named refusal, exit 2 | `RefusalTests`; eval `separates-sources-from-assumptions`, `does-not-invent-financials` NOT RUN | Jeremy; Must; implemented |
| US-4 / FR-3 | P3 1.22.0 advised iterative calculation; verified by inspection | No cycle; verifier flags cycles and `iterate=1` | `test_circular_reference`, `test_iterative_calc_flagged` | Jeremy; Must; implemented |
| US-5 / FR-7 | P4 hardcoded outputs | `HARDCODED_CONSTANT`, `LITERAL_IN_FORMULA` | `VerifyBrokenWorkbookTests`; eval `refuses-hardcoded-outputs` NOT RUN | Jeremy; Must; implemented |

### Surfaces and authority

| Surface / method / scope | Primary source and checked date | Verification state / limits | Credential, cost and mutation authority |
| --- | --- | --- | --- |
| `scripts/build_lbo.py` reads one JSON, writes one `.xlsx` | This repository, 2026-12-15 | Tested offline; Excel and LibreOffice not run | No credentials or network; writes only the named output, refuses overwrite without `--force` |
| `scripts/verify_lbo.py` reads one `.xlsx` | This repository, 2026-12-15 | Tested offline; evaluator covers a formula subset | Read-only; optional `--output` JSON file |
| ECMA-376 SpreadsheetML parts written by the builder | ECMA-376 Part 1 (Office Open XML) | Structure checked by tests (parts present, XML well-formed); no Excel session | None |
