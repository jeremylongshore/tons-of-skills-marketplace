# Excel LBO Modeler

**Builds an LBO workbook where every number is a live formula tied to one sheet of sourced inputs,
then proves it recalculates.**

## Problem

LBO models built by hand or by an AI often contain typed numbers where formulas should be, a
circular cash sweep held together by iterative calculation, and inputs with no visible source.
Change an assumption and some outputs follow while others do not, and nobody can tell which
numbers are facts and which are guesses.

## Solution

The user's financials become an inputs JSON in which every value carries a source or is labelled
an assumption with a rationale. `build_lbo.py` writes a five-sheet `.xlsx`: blue inputs on
Assumptions, an operating model, a debt schedule with mandatory amortisation and a cash sweep
(interest on beginning balances, so no circularity), returns (MOIC and IRR) and a formula-built
entry × exit sensitivity. `verify_lbo.py` then recomputes every formula independently, checks it
against what the file shows, and changes an input to show exactly which outputs move.

## W5

| | |
| --- | --- |
| **Who** | PE associates, corporate development teams, lenders, and anyone learning LBO mechanics |
| **What** | A linked, sourced LBO workbook plus a JSON proof that it recalculates |
| **When** | Screening a deal, testing a capital structure, or answering "what if the exit multiple is 9x?" |
| **Where** | Claude Code, any machine with Python 3.10+; the workbook opens in Excel, LibreOffice or Sheets |
| **Why** | So that changing a blue cell in Excel is guaranteed to change every number that depends on it |

## Stack

| Layer | Choice |
| --- | --- |
| Skill runtime | Claude Code `SKILL.md` |
| Builder | `build_lbo.py`, Python standard library OOXML writer |
| Verifier | `verify_lbo.py`, standard library reader and formula-subset evaluator |
| Tests | `tests/test_excel_lbo_modeler.py`, 33 offline cases |

## Differentiators

- **Provably linked.** The verifier reports zero typed constants, zero literal numbers in formulas
  and an exact cache match on the example: 247 formulas.
- **No circular reference.** Beginning-balance interest removes the loop instead of hiding it.
- **Sources kept apart from judgement.** The builder refuses any input without one or the other.
- **Honest limits.** Single entry and exit IRR, no revolver, hold period fixed per build, and no
  claim that the file was opened in Excel unless someone did.
