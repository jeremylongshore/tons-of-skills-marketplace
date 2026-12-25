# PRD: exa-spend-reconciler

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-exa-v2-operator-prd.md` § 5.3

## Problem

The price of an Exa call varies with type, results, page summaries and Agent effort. Teams count calls
and are surprised by the bill. Exa also gives several figures that are easy to mistake for each other.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Whoever owns the bill | Spend is higher than expected | Which calls cost the most |
| Engineer planning growth | A larger volume is coming | A forecast with its assumption |

## Success criteria

1. Totals match the known answers exactly.
2. List price, estimate and billed usage are never added or merged.
3. A missing cost is reported as missing, never as zero.
4. The live key in a usage response never reaches output.

## Functional requirements

- **FR-1:** Group cost by endpoint and search type or Agent effort.
- **FR-2:** Price calls from a dated table and mark it stale after 90 days.
- **FR-3:** Read billed usage from a file or by public key ID.
- **FR-4:** Forecast a volume from the sample's average estimate.
- **FR-5:** List every call left out, with the reason.

## Out of scope

- Changing budgets, keys or limits.
- Invoices, taxes and plan discounts.
- Prices for contact lookups and connected data sources.
