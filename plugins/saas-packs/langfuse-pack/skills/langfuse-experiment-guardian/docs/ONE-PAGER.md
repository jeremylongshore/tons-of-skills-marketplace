# Langfuse Experiment Guardian

**Checks a candidate Langfuse experiment against a reviewed baseline case by case, so an average
cannot hide a critical regression, a lost case or a missing score.**

## Problem

Release decisions for prompts and models lean on experiment averages. Averages hide the cases
that matter: a critical case that regressed, a case that dropped out, an evaluator that failed
and left no score, or an item whose content changed under the same id.

## Solution

A probe → capture → compare pipeline. A read-only script probes the API key, reads both
experiments, their items and their v3 scores from the current Langfuse experiments API, and
writes a private receipt of hashes, task states and scores. A deterministic comparator applies
the team's reviewed policy and returns `pass`, `fail` or `inconclusive` with per-evaluator
denominators and hashed findings.

## W5

|           |                                                                                                  |
| --------- | ------------------------------------------------------------------------------------------------ |
| **Who**   | AI engineers proposing a change, evaluation owners, release reviewers                            |
| **What**  | Case-level baseline vs candidate comparison under an explicit release policy                     |
| **When**  | Before a prompt, model or application change replaces the reviewed baseline                     |
| **Where** | Claude Code, against Langfuse Cloud (EU, US, JP, HIPAA) or a self-hosted instance                |
| **Why**   | Missing evidence stays missing, critical cases cannot be averaged away, and nothing is rerun     |

## Stack

| Layer       | Choice                                                                          |
| ----------- | ------------------------------------------------------------------------------- |
| Capture     | `scripts/capture-experiments.py` on the pack's read-only `langfuse_api.py`      |
| API surface | `/api/public/experiments`, `/api/public/experiment-items`, `/api/public/v3/scores` |
| Decision    | `scripts/compare.py` (Python standard library)                                  |
| Optional    | `scripts/project-result.mjs` for an in-application `@langfuse/client` result     |

## Differentiators

1. **Read-only by construction** — GET requests only; no task, evaluator or score write.
2. **Missing is never zero** — absent, duplicate or non-numeric scores stay missing and make the
   decision `inconclusive`.
3. **Private receipts** — content hashes instead of inputs and outputs; the file is mode 0600.
