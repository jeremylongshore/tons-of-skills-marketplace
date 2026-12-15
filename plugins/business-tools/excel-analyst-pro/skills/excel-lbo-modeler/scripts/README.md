# Scripts

Python 3.10+, standard library only, no network.

| Script | Does | Exit codes |
| --- | --- | --- |
| `build_lbo.py INPUTS.json --output MODEL.xlsx [--force] [--json]` | Validates inputs and their provenance, computes the model, writes a formula-linked `.xlsx` with cached values | 0 built, 2 refused |
| `verify_lbo.py MODEL.xlsx [--perturb "Assumptions!E14=+1"]` | Read-only: finds typed constants, literal numbers in formulas, missing sheets, external links and cycles; recomputes every formula against the cache; optionally changes one input and lists what moved | 0 linked, 1 findings, 2 unreadable or bad arguments |

Tests: `tests/test_excel_lbo_modeler.py` at the repository root.
