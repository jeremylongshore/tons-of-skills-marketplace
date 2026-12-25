# Exa Spend Reconciler

**Shows where Exa money goes, and what a larger volume would cost.**

## Problem

The price of an Exa call varies with type, results, page summaries and Agent effort. Teams count calls
and are surprised by the bill. Exa also gives several figures that are easy to mistake for each other.

## Solution

A script adds up saved calls by endpoint and type and shows list price, estimate and billed usage side by
side.

## W5

| | |
| --- | --- |
| **Who** | Whoever owns the Exa bill |
| **What** | A cost breakdown and forecast |
| **When** | When a bill surprises, or before scaling |
| **Where** | Claude Code, on saved calls |
| **Why** | Calls that look alike can differ several-fold in price |

## Stack

| Layer | Choice |
| --- | --- |
| Prices | `references/prices.json`, dated |
| Analysis | `scripts/reconcile_spend.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Three figures, never merged.**
2. **Gaps are listed**, not counted as zero.
3. **The key stays out**: usage is read by public ID and kept in memory.
4. **Status:** offline-tested on synthetic files; not proven on a live account.
