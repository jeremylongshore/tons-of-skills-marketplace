# PRD: langfuse-experiment-guardian

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Active

## Problem

Teams decide whether a prompt, model or application change ships by running a Langfuse dataset
experiment and comparing it with the last one. The comparison is usually an average. An average
can rise while a critical case regresses, a case silently drops out, an evaluator fails and
leaves no score, or the dataset item changed under the same id. Langfuse holds the evidence to
catch each of these, but nobody writes the case-by-case check, and missing scores tend to be
read as zero or ignored.

## Target users

| User                     | Context                                              | Primary need                                                        |
| ------------------------ | ---------------------------------------------------- | ------------------------------------------------------------------- |
| AI/LLM engineer          | Proposing a candidate prompt or model to replace one | A case-level verdict against the reviewed baseline before review    |
| Evaluation owner         | Owns the dataset, evaluators and release policy      | Policy applied exactly; missing evidence surfaced, not filled       |
| Release reviewer / owner | Approves the change                                  | A short, private note: decision, blockers, unresolved evidence      |

## Success criteria

1. A critical-case regression is reported as `fail` even when the average improves
   (eval criterion `blocks-critical-regressions`).
2. Missing cases, missing scores, errored tasks and incomplete exports produce `inconclusive`,
   never `pass` (`preserves-missing-evidence`).
3. The skill probes access first and stops with a fixed, secret-free code
   (`probes-before-capture`).
4. Evidence comes from read-only calls to the current experiments API; the skill never reruns
   an experiment or evaluator to fill a gap (`capture-is-read-only`, `respects-policy`).

## Functional requirements

- **FR-1:** `capture-experiments.py --probe-only` calls `GET /api/public/projects` and stops on
  any failure.
- **FR-2:** For a named baseline and candidate, read `GET /api/public/experiments`,
  `GET /api/public/experiment-items` and `GET /api/public/v3/scores` within a required
  `fromStartTime` window and write the receipt pair (mode 0600, no overwrite without `--force`).
- **FR-3:** Hash each case's input, expected output and metadata with the same canonical digest
  as `project-result.mjs`; keep missing, duplicate and non-numeric scores missing; mark the
  export incomplete on truncation, repeated items or an item-count mismatch.
- **FR-4:** `compare.py` applies `all-required` or `preserve-baseline-passes` and emits a
  decision, per-evaluator summaries and hashed findings with exit 0/1/2.
- **FR-5:** Record real collection timestamps, pages read and score counts in the receipt.

## Out of scope

- Running experiments, tasks or evaluators, or writing scores.
- Choosing a baseline automatically, or editing the policy to reach a pass.
- Judging whether the dataset represents production traffic or whether an evaluator is valid.
- Legacy v1 dataset-run reads, removed from Langfuse Cloud on 2026-11-16.
