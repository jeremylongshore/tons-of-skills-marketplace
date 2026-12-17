---
name: langfuse-experiment-guardian
description: |
  Compare Langfuse experiment baseline and candidate results at case level using
  reviewed dataset, content and evaluator identities. Detect missing cases,
  evaluator errors and critical regressions before proposing a release. Use when
  reviewing whether a candidate experiment can replace a reviewed baseline. Trigger with
  "Langfuse experiment passed on average", "candidate lost evaluation cases" or
  "can this experiment replace our reviewed baseline?".
allowed-tools: Read, Bash(python3:*)
version: 2.3.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
tags: [langfuse, experiments, evaluation, regression, release-review]
compatibility: Python 3.10+ standard library and a Langfuse project API key (Cloud or self-hosted with the experiments API). The optional SDK projector targets @langfuse/client 6.x.
argument-hint: '[baseline-experiment] [candidate-experiment] [policy.json]'
---

# Langfuse Experiment Guardian

## Overview

Decides whether a candidate Langfuse experiment meets a reviewed, case-level release policy
against an explicit baseline, so an improved average cannot hide a missing case, a failed task,
an absent score or a critical regression. It reads existing experiments only.

**Boundaries (stated once).** Every call is a GET under `/api/public/`. Nothing runs a task, an
evaluator or a model; nothing writes scores or changes a baseline. The receipt holds content
hashes, task states and evaluator values, never raw inputs, outputs or comments. A `pass` means
the supplied policy is met; it is not deployment approval.

## Prerequisites

- A Langfuse **project API key pair** for the project that holds both experiments, in
  `LANGFUSE_BASE_URL` (EU `https://cloud.langfuse.com`, US `https://us.cloud.langfuse.com`, JP,
  HIPAA or self-hosted), `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`.
- The baseline and candidate experiment ids (or unique names) and a start date on or before both
  experiments; the experiments API requires `fromStartTime`.
- A reviewed **policy file**: project/dataset identity, the baseline run and its review
  reference, the mode, every required case with its content hash and critical flag, and the
  evaluators with version, range, threshold and direction. Field rules are in the
  [receipt contract](references/receipt-contract.md); a full example is in the
  [worked example](references/worked-example.md).
- Optional **context file** for facts the API does not hold: per run `application_ref`,
  `dataset_version` and `evaluator_versions`. Experiment metadata with the same keys is used first.

## Instructions

### Step 1: Probe access (stop on failure)

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-experiments.py" --probe-only
```

`{"status": "probe-ok", ...}` means the key can read. Otherwise stop and report the printed
code: `missing-configuration` names the unset variable; `unauthorized` means a wrong key pair or
region URL; `forbidden` means the key cannot read this project; `network-unreachable` is the host.

### Step 2: Capture both experiments

```bash
# CANDIDATE: the candidate experiment's name (or use --candidate-id).
# WINDOW_START: ISO-8601 instant with timezone, on or before both experiments started.
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-experiments.py" \
  --policy policy.json --context context.json \
  --candidate-name "$CANDIDATE" --from "$WINDOW_START" \
  --out experiment-receipt.json
```

The baseline defaults to `policy.baseline_run_id`; override it with `--baseline-id` or
`--baseline-name`, never with "the newest run". For each run the script reads
`GET /api/public/experiments` (record and `itemCount`), `GET /api/public/experiment-items`
(case ids and content for hashing) and `GET /api/public/v3/scores` (the policy's evaluators),
then writes the receipt with mode 0600. It refuses to overwrite without `--force`. Missing,
duplicate and non-numeric scores stay missing. `export_complete` is false when a page cap
(`--max-pages`, default 50 x 100 rows) truncated a read, an item ran twice, or the item count
disagrees with the experiment.

### Step 3: Compare under the policy

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/compare.py" experiment-receipt.json > comparison.json
```

Exit 0 is `pass`, 1 is `fail` or `inconclusive`, 2 is an invalid receipt (fixed `held` code).
`all-required` needs every candidate case to pass every evaluator. `preserve-baseline-passes`
needs every baseline pass kept, an exact reviewed exception for each baseline failure, and every
critical case passing. Never edit thresholds, critical flags, hashes or the case list to pass.

### Step 4: Interpret

1. Read `decision` and the exit code first; report them unchanged.
2. `inconclusive` lists why: missing cases or scores, changed content hashes, version or
   identity mismatches, incomplete export, task errors. Name the smallest next check; do not
   rerun the experiment or evaluators to fill the gap.
3. `fail` with `candidate-required-case-failed`: a regression under the policy. Summaries give
   per-evaluator denominators and `new_failures`, so equal pass rates cannot hide a swap.
4. Findings carry hashed case/evaluator ids; map them back privately with the policy.

## Output

- `experiment-receipt.json` (private, 0600): policy, both run receipts, per-run `capture` block
  with collection timestamps, pages read, truncation and score counts.
- `comparison.json`: decision, per-evaluator summaries, hashed findings, input SHA-256.
- A short review note: identities and policy compared, decision and exit code, critical
  blockers, unresolved evidence and the next check. No raw prompts, outputs or secrets.

## Examples

- **Average improved, critical case failed:** `decision: fail`, `new_failures: 1`; the release
  is blocked under the policy. See the [worked example](references/worked-example.md).
- **One score never arrived:** the case keeps no value, `required-evaluation-missing`,
  `decision: inconclusive`. It never inherits the baseline's pass.
- **Candidate used changed case inputs:** `case-content-not-comparable`; same id, different test.
- **Capture hit the page cap:** `export_complete: false`; raise `--max-pages` or narrow `--to`.

## Error Handling

| Code (stdout, exit 2) | Cause | Action |
| --- | --- | --- |
| `missing-configuration` | Env var unset | Set the named variable. |
| `unauthorized` / `forbidden` | Wrong key, region or project | Use a key for the experiments' project and region. |
| `experiment-not-found` | Id/name not started in the window | Widen `--from`/`--to`; check the id. |
| `ambiguous-experiment-name` | Several experiments share the name | Pass `--candidate-id` / `--baseline-id`. |
| `not-found` (HTTP 404) | Self-hosted version without the experiments API | Upgrade Langfuse; removed v1 dataset-run reads are not used. |
| `rate-limited` | Per-organization, per-plan request limit | Retry later; `Retry-After` is honoured up to three times. |
| `output-exists` | `--out` already present | Choose a new path or pass `--force`. |
| `held` (compare.py) | Receipt invalid, duplicated or over 2 MiB | Fix the policy or recapture; never hand-edit scores. |

## Tests and evidence

- **Offline tests:** [`test_langfuse_experiment_guardian.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_experiment_guardian.py) (17 tests, release decisions); [`test_langfuse_experiment_capture.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_experiment_capture.py) (15 tests, read-only capture);
  [`test_langfuse_experiment_projection.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_experiment_projection.py) (1 test, runs the Node adapter suite).
  Shared client: [`test_langfuse_api_client.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_api_client.py) (16 tests, read-only transport, refusals). No network or key. Synthetic data is built inside the tests; a full synthetic run is in [`references/worked-example.md`](references/worked-example.md).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 9 cases (7 should trigger, 2 should not). No recorded run.
- **Live proof:** not proven live. Planned: a self-hosted Langfuse seeded with SDK-generated traces, prompts and one experiment ([seed plan](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/000-docs/844-DR-buildplan/848-DR-STND-seed-data.md)).
- **Behavioural evals:** none recorded. Runs are stored in Freshie `forge_proofs` ([DoltHub `jeremylongshore/freshie-inventory`](https://www.dolthub.com/repositories/jeremylongshore/freshie-inventory)); method: Intent Eval Platform lab doc 136, the operator skill evaluation profile.

## Resources

- [Receipt, policy and SDK projection contract](references/receipt-contract.md)
- [Worked example](references/worked-example.md): policy, abridged receipt, actual compare output.
- `${CLAUDE_SKILL_DIR}/scripts/project-result.mjs`: in-application alternative for an existing
  `@langfuse/client` `ExperimentResult`, described in the contract.
- [Langfuse public API reference](https://api.reference.langfuse.com) and
  [compare experiments](https://langfuse.com/docs/evaluation/experiments/compare-experiments).
- [Evaluation specification](eval-spec.yaml): reviewed cases, not a recorded behavioral run.
