# ADR: langfuse-experiment-guardian — read-only capture into a policy-bound receipt

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Accepted

## Context

Version 2.0.0 compared a hand-built receipt but never said how to collect it, which fails rule
2a of the operator skill standard (`000-docs/843`). Three forces shaped the fix. (1) Langfuse
Cloud removed the v1 dataset-run reads on 2026-11-16; the current surface is
`/api/public/experiments`, `/api/public/experiment-items` and `/api/public/v3/scores`, and the
first two require a `fromStartTime` lower bound. (2) A release check is only as good as its
missing-evidence handling: a capture that zero-fills an absent score or quietly truncates a page
walk would turn the comparator's careful `inconclusive` into a false `pass`. (3) Experiment items
carry raw inputs and outputs that may be customer data.

## Decision

Add `scripts/capture-experiments.py`, built on the pack's shared read-only client
(`langfuse_api.py`). It probes first, resolves each experiment by id or unique name inside an
explicit window, reads items and v3 scores, and writes the existing receipt contract so
`compare.py` is unchanged. Only hashes, task states and selected evaluator values are written.
The content digest is a Python port of `project-result.mjs` `caseContentDigest()`, pinned by a
test that compares both implementations on the same items. All interpretation of Langfuse
response fields sits in one function, `map_experiment_item()`, plus `score_target()` and
`score_value()`. Facts the API does not hold (application revision, dataset version label,
evaluator versions) come from experiment metadata or a caller-supplied context file; when
neither supplies one it stays empty and the comparator reports it.

## Alternatives considered

| Alternative                                                      | Why rejected                                                                                                             |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Rerun the experiment with the SDK to get a fresh, complete result | Runs tasks and paid evaluators and creates a new run; it changes the evidence instead of reading it.                     |
| Item scores from `experiment-items?fields=scores` only            | Capped at 50 scores per item and mixes trace scores; v3 scores filtered by experiment and evaluator name are narrower.   |
| Infer evaluator versions or dataset version from the API         | The API does not hold them; guessing would fake comparability that `compare.py` exists to check.                         |
| Keep raw item content in the receipt for later review            | Copies customer data into a file meant to be shared with reviewers; hashes are enough to detect changed cases.           |

## Consequences

**Positive:** the skill now shows how to get its evidence; missing evidence stays visible end to
end; the comparator and its tests are untouched.

**Accepted tradeoffs and open points:**

- The OpenAPI spec (read 2026-12-15) defines the field names used, but not every meaning. The
  mapping assumes `experimentItemId` is the dataset item id, `experimentItemMetadata` is the
  dataset item metadata, and `v3/scores?experimentId=` returns the item and trace scores of that
  experiment. If a live project disproves one, only the mapping functions change; a wrong
  assumption shows up as missing scores or changed hashes (inconclusive), not as a pass.
- Task state comes from the observation `level` and `endTime` Langfuse recorded, not from the
  application's own execution boundary. Teams that need the stronger evidence use
  `captureTask()` in `project-result.mjs`.
