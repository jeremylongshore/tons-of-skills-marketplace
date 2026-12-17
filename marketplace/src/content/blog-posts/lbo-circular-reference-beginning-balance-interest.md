---
title: "LBO Circular Reference in Excel: Beginning Balance Interest"
description: "Average-balance interest makes an LBO workbook circular. Beginning-balance interest removes the loop, so a separate checker can recompute every formula."
date: "2026-12-15"
tags: ["excel", "financial-modeling", "lbo", "claude-code", "agent-skills", "verification"]
featured: false
canonical: "https://startaitools.com/posts/lbo-circular-reference-beginning-balance-interest/"
---
An LBO model that charges interest on average debt balances cannot be proven to recalculate correctly, because the debt schedule contains a circular reference that only iterative calculation can resolve. This post shows the one modelling change that removes the loop, and the verification it makes possible: every formula recomputed by a separate checker program that did not write the workbook, plus a check that changing one input moves exactly the outputs it should.

The work was a rebuild of excel-lbo-modeler, a Claude Code skill (packaged instructions and scripts an AI coding agent runs) that generates LBO workbooks. Someone asked publicly whether you could change its assumptions in Excel and have everything recalculate.

The old skill was a 69-line prompt template with no scripts. Nobody could prove the answer was yes.

## Why average-balance interest creates a circular reference

An LBO (a buyout financed mostly with debt) model has a debt schedule. Each year, free cash flow (FCF, the cash left after taxes, capital spending and working capital) pays down debt through a cash sweep (excess cash applied automatically to debt repayment). Interest is charged on the debt.

The textbook choice is to charge interest on the average of the beginning and ending balance. That is closer to economic reality when debt is being repaid through the year.

Follow the dependencies for one year (simplified, with taxes as a flat rate):

```text
Interest_t      = rate * (Beginning_t + Ending_t) / 2
Ending_t        = Beginning_t - Mandatory_t - Sweep_t
Sweep_t         = f(FCF_t)
FCF_t           = Net income_t + D&A_t - Capex_t - Change in NWC_t
Net income_t    = (EBIT_t - Interest_t) * (1 - tax)
```

Interest reads the ending balance, which is set by the sweep. The sweep is sized from FCF, and FCF comes from net income, which already subtracted interest. That is a cycle.

Excel's answer to a circular reference is to turn on iterative calculation and let the engine loop until values stop moving. That works in the sense that numbers appear. It fails in three ways that matter if you want to prove the model:

- It needs the `iterate` flag on the workbook, which hides every circular reference, including the accidental ones.
- Different spreadsheet engines converge differently, so the same file can show different numbers in different tools.
- An independent checker has to reimplement iteration and convergence tolerances before it can say anything at all.

If an AI agent is generating the workbook, the third point matters most. A model you cannot recompute is a model you are trusting on faith.

## How do you remove the circular reference in an LBO model?

Charge interest on beginning-of-year debt balances, not average balances. Average-balance interest reads the ending balance, which the cash sweep sets, and the sweep depends on free cash flow that already subtracted interest. Beginning balances break that loop, so the workbook needs no iterative calculation. The cost is slightly higher interest in repayment years, which makes returns conservative.

The rebuilt skill charges interest on the balance at the start of the year. Here is the debt schedule, written in the reference file's notation, where `A[...]` is an input cell on the Assumptions sheet:

```text
Senior mandatory   = MIN(Senior beginning, A[senior_amortisation_pct] * Senior raised)
Cash available     = Beginning cash + FCF_t - Senior mandatory
Applied to sweep   = MAX(0, Cash available) * A[cash_sweep_pct]
Senior sweep       = MIN(Applied to sweep, Senior beginning - Senior mandatory)
Subordinated sweep = MIN(Applied to sweep - Senior sweep, Subordinated beginning)

Senior interest    = Senior beginning * A[senior_rate]
Sub interest       = Subordinated beginning * A[sub_rate]
```

The fix lives in the last two lines. `Senior beginning` is last year's ending balance, a value already settled before this year starts.

Interest no longer reads anything this year's sweep produces. The circular reference is gone. The dependency graph becomes a DAG (a directed graph with no cycles), and every cell has a well-defined evaluation order. Year one reads the debt raised at close. Year two reads year one's ending balance. Nothing points backward.

The cost is known and bounded. In a year where debt is being repaid, beginning balances overstate interest slightly compared with an average-balance model. That is the conservative direction: lower net income, lower free cash flow, slightly lower returns.

The architecture decision record lists that as a consequence, alongside one other: changing the hold period requires a rebuild.

I would rather present a model that is a little pessimistic and provably consistent than one that is a little more accurate and cannot be checked.

## Why not the obvious approaches?

The decision record names what was rejected. Each rejection is worth reading, because each is a path a builder would reasonably try first.

**Average-balance interest with iterative calculation.** Needs `iterate`, converges differently across engines, and lets genuine circular errors hide. The verifier now treats `iterate="1"` on a workbook as a finding in its own right, because that flag is how circularity gets hidden.

**openpyxl or xlsxwriter.** Neither was installed, and neither writes cached values for formulas. A file written by them shows blank cells until something recalculates it.

The builder instead is a standard-library OOXML writer. A Python mirror of the model (`compute_model()`) writes cached values so the file shows numbers on open. The workbook also sets `fullCalcOnLoad`, so a real spreadsheet engine recalculates on open anyway.

**Check formulas with the builder's own mirror.** The record's phrasing is blunt: this "would prove nothing: the same code would check itself." The verifier is written separately from the mirror, so agreement means two implementations agreeing.

**A full Excel formula engine, such as the `formulas` package.** A third-party dependency for a skill that should run anywhere Python runs.

**An Excel What-If data table for the sensitivity grid.** Needs Excel's data-table engine, which cannot be checked offline. A closed-form grid works instead, because debt and free cash flow do not depend on the entry or exit multiple.

**XIRR.** Not written. IRR is computed as `MOIC^(1/Hold) - 1`, which is exact for one outflow at close and one inflow at exit. It is not valid with interim dividends or recaps. That limit is stated in the reference, not hidden.

## What the Excel formula verifier checks

`verify_lbo.py` (1,077 lines) reads the `.xlsx` and does four things:

1. Flags hardcoded numbers in calculated cells, literal constants inside formulas, circular references and external references.
2. Parses every formula into an expression tree.
3. Evaluates in dependency order and compares with the cached values.
4. With `--perturb`, changes one input and reports which outputs move.

The builder writes a deliberately small formula subset: `+ - * / ^`, unary minus, comparisons, `IF`, `MIN`, `MAX`, `SUM`, references and ranges. The verifier's evaluator covers that subset plus `%`, `&`, `AVERAGE` and `ABS`, and a user who edits the workbook in Excel can re-run the verifier on it. Literal numbers inside the builder's formulas are limited to 0 and 1, so every rate, multiple and percentage has to live in an input cell.

Precedence follows Excel, including the two rules people get wrong:

```text
-2^2      -> Excel evaluates (-2)^2 = 4    (unary minus binds tighter than ^)
2^3^2     -> Excel evaluates (2^3)^2 = 64  (^ is left-associative)
```

Anything outside the subset is reported as `UNEVALUABLE_FORMULA`. It is never silently accepted.

That rule matters more than the subset itself. A checker that skips what it cannot parse produces a green result that covers less than it claims.

The builder is the other half. `build_lbo.py` (1,209 lines) turns a sourced inputs JSON into a five-sheet workbook: Assumptions, Operating Model, Debt Schedule, Returns, Sensitivity. Every calculated cell is a formula tracing back to blue input cells. Every input must carry a source, or be labelled an assumption with a rationale.

## Worked LBO example: returns and debt paydown

The reference ships a synthetic company, Harbor Fabrication Co., in USD millions. Last-twelve-months (LTM) EBITDA is 60.0; at an 8.0x entry multiple, enterprise value (EV) is 480.0. Senior debt is 4.0x EBITDA (240.0) and subordinated debt is 1.0x (60.0). The inputs file has 20 fields: 15 cite supplied evidence and 5 are labelled assumptions. Two of the fields (revenue growth and EBITDA margin) hold one value per year, so the workbook has 28 input cells.

Interest for years one to five runs 27.6, 25.9, 24.4, 22.6, 20.4. Senior debt goes from 240.0 to 127.0. Interest falls because debt is repaid, and each year's charge is the rate times the debt outstanding when that year opened.

The returns: equity cheque 199.6, exit equity 478.2, MOIC (multiple on invested capital) 2.40x, IRR (internal rate of return) 19.1%.

The verifier's report on the built file, condensed from its nested JSON output:

```text
status                LINKED
full_calc_on_load     true
iterative_calc        false
formula_cells         247
input_cells           28
findings              0
recalculation         MATCH
  evaluated           247
  compared_with_cache 247
  mismatches          0
  max_abs_difference  0.0
```

`iterative_calc false` with zero findings is the claim the whole design exists to support. All 247 formulas were evaluated by code that did not write them, and every one agreed with the cached value exactly.

## Perturbation test: does one input move only the right outputs?

Recomputation proves the formulas agree with their cached values. It does not prove the formulas are wired to the right inputs. A model can be perfectly consistent and still have exit EV hardcoded to the entry multiple. The perturbation check covers that:

```text
python3 verify_lbo.py harbor-lbo.xlsx --perturb "Assumptions!E14=+1"
```

That raises the exit multiple from 8x to 9x. Result: 65 cells change, 5 on Returns and 60 on Sensitivity. Exit EV goes 659.6 to 742.1, MOIC 2.40x to 2.81x, IRR 19.1% to 22.9%. The equity cheque and the debt did not move.

The cells that did not move are the evidence. The exit multiple should not touch the debt schedule, and it does not. That is also why the closed-form sensitivity grid is valid.

A second perturbation, senior debt up 0.5x EBITDA (`Assumptions!E25=+0.5`), changes 151 cells. The cheque drops from 199.6 to 169.6 and IRR rises from 19.1% to 20.9%. More senior debt reaches into the debt schedule, interest, free cash flow and returns, so a much larger cell count is what you should see.

## What was and was not checked

The session ran on Claude Opus 5.5, which dispatched a subagent to rebuild the skill. Before any code was written, Claude Opus 5.5 stated the limit: "Nobody can open the file in Excel or LibreOffice on this machine, so that check is structural only; I'll say so when I report back."

Later it closed part of that gap. It uploaded the workbook through the Microsoft 365 connector and read it back. Microsoft's own Excel parser read all five sheets with formulas intact and values matching. That is a third implementation agreeing with the builder and the verifier.

Getting there was not clean. The rebuild hit a `FileNotFoundError` on a skill path and two CI `AssertionError`s, all fixed before merge. The final state: 33 tests pass.

Two things were not run. Desktop Excel never opened or edited the file. The behavioural evals for the skill were not run either.

The read-back proves the file parses and the values match. It does not prove a person editing a cell in desktop Excel sees what the verifier predicts, although `fullCalcOnLoad` plus an acyclic graph make that the expected outcome.

## Frequently asked questions

### Why does average-balance interest make an LBO model circular?

Average-balance interest reads the year's ending debt, and the ending debt is set by the cash sweep. The sweep is sized from free cash flow, and free cash flow comes from net income, which has already subtracted interest. The usual Excel answer is iterative calculation, which lets the loop run without showing it.

### Does charging interest on beginning balances make the returns wrong?

Not wrong, but a little pessimistic. In years when debt is being repaid, beginning balances overstate interest slightly compared with an average-balance model, which lowers net income, free cash flow and returns. The post treats that as the conservative direction and accepts it in exchange for a model that can be recomputed.

### How do you confirm an LBO workbook recalculates without iterative calculation?

Recompute every formula with a checker that did not write the workbook, and confirm the file has iterative calculation off. The verifier, verify_lbo.py, evaluated all 247 formulas in the worked example workbook with a maximum difference of 0.0, and it treats a workbook with the iterate flag turned on as a finding. Then perturb one input to confirm that only the expected outputs move.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Why does average-balance interest make an LBO model circular?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Average-balance interest reads the year's ending debt, and the ending debt is set by the cash sweep. The sweep is sized from free cash flow, and free cash flow comes from net income, which has already subtracted interest. The usual Excel answer is iterative calculation, which lets the loop run without showing it."
      }
    },
    {
      "@type": "Question",
      "name": "Does charging interest on beginning balances make the returns wrong?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Not wrong, but a little pessimistic. In years when debt is being repaid, beginning balances overstate interest slightly compared with an average-balance model, which lowers net income, free cash flow and returns. The post treats that as the conservative direction and accepts it in exchange for a model that can be recomputed."
      }
    },
    {
      "@type": "Question",
      "name": "How do you confirm an LBO workbook recalculates without iterative calculation?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Recompute every formula with a checker that did not write the workbook, and confirm the file has iterative calculation off. The verifier, verify_lbo.py, evaluated all 247 formulas in the worked example workbook with a maximum difference of 0.0, and it treats a workbook with the iterate flag turned on as a finding. Then perturb one input to confirm that only the expected outputs move."
      }
    }
  ]
}
</script>

## Use this

- In any LBO debt schedule you build or generate, compute interest from the beginning-of-period balance and confirm the workbook has iterative calculation off.
- Treat `iterate="1"` in a generated workbook as a defect to explain, not a setting to accept.
- After any recompute check, perturb one input and confirm both which outputs moved and which did not. The excel-lbo-modeler skill does both: https://github.com/jeremylongshore/tons-of-skills-marketplace/tree/main/plugins/business-tools/excel-analyst-pro/skills/excel-lbo-modeler

## Related Posts

- [Every Verdict Carries the Scope It Actually Ran](https://startaitools.com/posts/a-green-result-only-covers-what-it-ran/)
- [Make the Guard Prove It Can Fail](https://startaitools.com/posts/the-gate-that-could-not-fail/)
- [Every Claim Needs a Shipped Source and an Executable Proof](https://startaitools.com/posts/working-is-not-proven/)
