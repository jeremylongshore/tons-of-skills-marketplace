# LBO formulas written by `build_lbo.py`

Every formula below is written into the workbook exactly as shown (cell addresses depend on
the hold period; the structure does not). `A[x]` means the input `x` on the Assumptions sheet,
for example `Assumptions!$E$14` for the exit multiple. Year `t` runs from 1 to the hold period;
Year 0 is the close.

## Sources and uses (Debt Schedule, column B)

```text
Entry EV              = LTM EBITDA × A[entry_multiple]
Transaction fees      = Entry EV × A[transaction_fees_pct]
Total uses            = Entry EV + Fees + A[cash_to_balance_sheet]
Senior debt raised    = LTM EBITDA × A[senior_leverage]
Subordinated debt     = LTM EBITDA × A[sub_leverage]
Sponsor equity cheque = Total uses − Senior − Subordinated
Check                 = Total sources − Total uses        (must be 0)
```

## Operating model (per year t)

```text
Revenue_t     = Revenue_{t−1} × (1 + A[revenue_growth]_t)      Revenue_0 = A[ltm_revenue]
EBITDA_t      = Revenue_t × A[ebitda_margin]_t                  EBITDA_0  = A[ltm_ebitda]
D&A_t         = Revenue_t × A[da_pct_revenue]
EBIT_t        = EBITDA_t − D&A_t
Interest_t    = Debt Schedule total interest_t
Pre-tax_t     = EBIT_t − Interest_t
Taxes_t       = MAX(0, Pre-tax_t) × A[tax_rate]                 (no tax credit on a loss)
Net income_t  = Pre-tax_t − Taxes_t
Capex_t       = Revenue_t × A[capex_pct_revenue]
Change in NWC_t = (Revenue_t − Revenue_{t−1}) × A[nwc_pct_revenue]
FCF_t         = Net income_t + D&A_t − Capex_t − Change in NWC_t
```

## Debt schedule (per year t)

```text
Beginning balances = prior year's ending balances (Year 0 = amounts raised; cash = A[cash_to_balance_sheet])
Senior mandatory   = MIN(Senior beginning, A[senior_amortisation_pct] × Senior raised)
Cash available     = Beginning cash + FCF_t − Senior mandatory
Applied to sweep   = MAX(0, Cash available) × A[cash_sweep_pct]
Senior sweep       = MIN(Applied to sweep, Senior beginning − Senior mandatory)
Subordinated sweep = MIN(Applied to sweep − Senior sweep, Subordinated beginning)
Senior ending      = Senior beginning − Senior mandatory − Senior sweep
Subordinated end   = Subordinated beginning − Subordinated sweep
Ending cash        = Cash available − Senior sweep − Subordinated sweep
Senior interest    = Senior beginning × A[senior_rate]
Sub interest       = Subordinated beginning × A[sub_rate]
```

Interest is charged on **beginning** balances. Interest on average balances would make interest
depend on this year's sweep, which depends on this year's free cash flow, which depends on
interest: a circular reference that needs iterative calculation. Beginning balances slightly
overstate interest in a deleveraging year (the conservative direction) and keep the workbook
acyclic, so it recalculates the same way in every spreadsheet engine. The subordinated tranche
is a bullet with no mandatory amortisation; it is swept only after senior is repaid. No revolver
is modelled: if ending cash goes negative the builder warns `LIQUIDITY_SHORTFALL`.

## Returns

```text
Exit EV          = Exit-year EBITDA × A[exit_multiple]
Net debt at exit = Senior ending + Subordinated ending − Ending cash      (final year)
Exit equity      = Exit EV − Net debt at exit
MOIC             = IF(Equity cheque ≤ 0, "n/a", Exit equity / Equity cheque)
IRR              = IF(Equity cheque ≤ 0, "n/a", IF(MOIC ≤ 0, −1, MOIC^(1/Hold) − 1))
Debt repaid      = SUM(senior mandatory) + SUM(senior sweep) + SUM(subordinated sweep)
```

`MOIC^(1/Hold) − 1` is the exact IRR for one outflow at close and one inflow at exit. It is not
valid when there are interim dividends, recaps or add-on equity; those would need a dated cash-flow
row and `XIRR`, which this builder does not write.

## Sensitivity

Rows are entry multiples, columns exit multiples, each axis centred on its input and stepped by
`A[sensitivity_step]`. Debt and free cash flow do not depend on either multiple, so each cell is
closed-form:

```text
Equity cheque(e) = LTM EBITDA × e × (1 + A[transaction_fees_pct]) + A[cash_to_balance_sheet] − Senior − Sub
MOIC(e, x)       = IF(Equity(e) ≤ 0, "n/a", (Exit-year EBITDA × x − Net debt at exit) / Equity(e))
IRR(e, x)        = IF(Equity(e) ≤ 0, "n/a", IF(MOIC ≤ 0, −1, MOIC^(1/Hold) − 1))
```

These are ordinary formulas, not an Excel What-If data table, so they recalculate everywhere and
the verifier can check them. A check cell confirms the centre IRR equals the Returns IRR.
Leverage sensitivities are not in the grid because changing leverage changes the whole debt
schedule; use `verify_lbo.py --perturb` on the leverage input instead.

## Formula subset

The builder writes only: `+ − × ÷ ^`, unary minus, comparisons, `IF`, `MIN`, `MAX`, `SUM`,
same-sheet and cross-sheet references, and ranges. Literal numbers inside formulas are limited to
`0` and `1`. That is the subset `verify_lbo.py` evaluates.
