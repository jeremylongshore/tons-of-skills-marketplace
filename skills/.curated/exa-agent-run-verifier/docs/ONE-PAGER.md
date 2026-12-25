# Exa Agent Run Verifier

**Says which fields of an Exa Agent run are ready to use.**

## Problem

An Agent run that hits its cost cap is still marked completed and returns what it found. Fields may be
empty, uncited or low in confidence. Someone reading "completed" relies on all of it.

## Solution

A script checks how the run ended, its schema, its citations and its record count, then marks each field.

## W5

| | |
| --- | --- |
| **Who** | Analysts and engineers who use Exa Agent output |
| **What** | A state for every field, and a verdict |
| **When** | Before relying on a run |
| **Where** | Claude Code, on a saved run or by ID |
| **Why** | Completed does not mean complete |

## Stack

| Layer | Choice |
| --- | --- |
| Analysis | `scripts/verify_run.py` |
| Fetch | one GET by run ID, free |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Field by field**, not one score.
2. **Catches early stops** behind a completed status.
3. **Private**: names fields, never values.
4. **Status:** offline-tested on synthetic files; not proven on a live account.
