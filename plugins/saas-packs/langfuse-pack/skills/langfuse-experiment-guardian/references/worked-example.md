# Worked example: a critical regression behind a passing average

Synthetic data only. The project, dataset, experiments and scores below are the fixtures in
`tests/test_langfuse_experiment_capture.py`; the outputs are what the scripts printed when run
against those fixtures through a fake transport. Nothing here came from a real Langfuse project.

## Situation

A team re-ran its nightly dataset experiment after a prompt change. The candidate
(`nightly-cand`) is to replace the reviewed baseline (`base`, review `review-17`). The dataset
has two required cases; `case-a` is critical. One evaluator, `correctness` (0 to 1, pass at 0.8
or higher), scores each case.

## 1. Policy (reviewed, supplied by the team)

```json
{
  "project_id": "proj-1",
  "dataset_id": "ds-1",
  "dataset_version": "ds-1@2026-11-30",
  "baseline_run_id": "base",
  "baseline_review_ref": "review-17",
  "mode": "all-required",
  "expected_cases": [
    {
      "case_id": "case-a",
      "content_sha256": "a42bcd15cd3c607e7f9da31d2303f58fc14203d5dc8ba25f6138d46000e8abc1",
      "critical": true
    },
    {
      "case_id": "case-b",
      "content_sha256": "c3f2834444565469193a72c76b7aed9ede8de02d6d36e942b233f7371dde0189",
      "critical": false
    }
  ],
  "evaluators": [
    {
      "name": "correctness",
      "version": "judge-v3",
      "minimum": 0,
      "maximum": 1,
      "threshold": 0.8,
      "direction": "higher"
    }
  ]
}
```

The content hashes were produced from the dataset items with the same canonical digest that
`project-result.mjs` `manifestCase()` and `capture-experiments.py` use, so a changed input or
expected output would show up as `case-content-not-comparable`.

The context file supplies what the API does not hold (the candidate's `application_ref` came
from its experiment metadata instead):

```json
{
  "baseline": {
    "dataset_version": "ds-1@2026-11-30",
    "evaluator_versions": { "correctness": "judge-v3" },
    "application_ref": "git-000aaa"
  },
  "candidate": {
    "dataset_version": "ds-1@2026-11-30",
    "evaluator_versions": { "correctness": "judge-v3" }
  }
}
```

## 2. Capture

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-experiments.py" --probe-only
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-experiments.py" \
  --policy policy.json --context context.json \
  --candidate-name nightly-cand --from 2026-12-01T00:00:00Z --out receipt.json
```

Summary line printed by the capture (7 GET requests: probe, then experiments, items and scores
for each run):

```json
{"status": "captured", "requests": 7,
 "baseline": {"run_id": "base", "cases": 2, "export_complete": true, "truncated": false, "missing_scores": 0},
 "candidate": {"run_id": "cand", "cases": 2, "export_complete": true, "truncated": false, "missing_scores": 0}}
```

The candidate half of `receipt.json`, abridged (the baseline has the same shape, both cases at
0.9):

```json
{
  "run_id": "cand",
  "project_id": "proj-1",
  "dataset_id": "ds-1",
  "dataset_version": "ds-1@2026-11-30",
  "application_ref": "git-abc123",
  "export_complete": true,
  "evaluator_versions": { "correctness": "judge-v3" },
  "cases": [
    {
      "case_id": "case-a",
      "content_sha256": "a42bcd15...8abc1",
      "task_state": "ok",
      "evaluations": [{ "name": "correctness", "value": 0.2 }]
    },
    {
      "case_id": "case-b",
      "content_sha256": "c3f28344...dde0189",
      "task_state": "ok",
      "evaluations": [{ "name": "correctness", "value": 0.9 }]
    }
  ],
  "capture": {
    "experiment_name": "nightly-cand",
    "experiment_item_count": 2,
    "item_rows_read": 2,
    "truncated": false,
    "scores_read": 2,
    "missing_scores": 0,
    "context_source": {
      "application_ref": "metadata",
      "dataset_version": "context-file",
      "evaluator_versions": "context-file"
    }
  }
}
```

The item inputs, model outputs and score comments the API returned are not in the receipt.

## 3. Compare

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/compare.py" receipt.json
```

Actual output (exit 1):

```json
{
  "schema_version": 1,
  "mode": "supplied-experiment-receipts",
  "decision": "fail",
  "summaries": [
    {
      "evaluator_sha256": "92d521b76ad162ec17a3f3d0aded5cf9444b75e6929994a72937c27224abf515",
      "required_cases": 2,
      "baseline_passes": 2,
      "candidate_passes": 1,
      "new_failures": 1,
      "candidate_pass_fraction": "0.5"
    }
  ],
  "finding_count": 1,
  "findings": [
    {
      "code": "candidate-required-case-failed",
      "run": "candidate",
      "case_id_sha256": "178f13edf91be156a03cf2413ba6e064fd097fe73d010d326965b11153333002",
      "evaluator_sha256": "92d521b76ad162ec17a3f3d0aded5cf9444b75e6929994a72937c27224abf515"
    }
  ],
  "findings_truncated": false,
  "limits": ["..."],
  "input_sha256": "<sha256 of receipt.json; differs per capture because timestamps differ>"
}
```

## 4. Reading it

- **Decision `fail`, exit 1.** The candidate does not meet the `all-required` policy.
- **Which case:** `sha256("case-a")` is `178f13ed...`, and `sha256("correctness")` is
  `92d521b7...`. Map the hashes back privately with the policy; `case-a` is the critical case.
- **Why an average would mislead:** the candidate's mean correctness is 0.55 against the
  baseline's 0.9, but in a larger dataset a single lost critical case can sit under a rising
  mean. `new_failures: 1` is the number that matters.
- **Review note:** "Candidate `cand` (git-abc123) vs reviewed baseline `base` (review-17),
  dataset ds-1@2026-11-30, evaluator correctness judge-v3: fail. One critical case regressed
  from pass to 0.2. Export complete for both runs. Next check: inspect the candidate trace for
  case-a in Langfuse."

## Variant: one score never arrived

With the candidate's score for `case-b` absent (an evaluator error), the capture keeps
`"evaluations": []` for that case and reports `"missing_scores": 1`. `compare.py` then returns
`decision: inconclusive` (exit 1) with the finding `required-evaluation-missing` and empty
summaries. The missing score is not zero and does not inherit the baseline's pass; the next
check is the evaluator's failure, not a rerun of the experiment.
