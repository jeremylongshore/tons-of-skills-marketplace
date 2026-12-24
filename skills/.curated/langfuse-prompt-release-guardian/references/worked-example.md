# Worked example: promoting a prompt that adds a variable

Synthetic data throughout. The capture ran against a fake transport (the same fixture as
`tests/test_langfuse_prompt_release_capture.py`); the outputs below are the scripts' actual
output for that fixture, abridged only where marked.

**Situation.** Prompt `support/reply` has `production` on version 2 (`Hello {{user}}.`).
Version 3 (`Welcome {{user}}. Your plan: {{tier}}.`) carries `staging`. The app currently
sends only `user`.

## 1. Probe and capture

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-release.py" --probe-only
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-release.py" \
  --name support/reply --label production --candidate-version 3 \
  --runtime-variables user --runtime-placeholders "" \
  --out release-receipt.json
```

Capture summary (stdout; no prompt text; the `next` path is abridged):

```json
{
  "status": "captured",
  "out": "release-receipt.json",
  "direction": "promotion",
  "observed_current_version": 2,
  "candidate_version": 3,
  "current_type": "text",
  "candidate_type": "text",
  "candidate_already_has_label": false,
  "latest_version": 3,
  "production_version": 2,
  "request_count": 4,
  "still_to_supply": ["policy.review_ref", "policy.current_sha256", "policy.candidate_sha256"],
  "next": "python3 …/scripts/inspect-release.py --fingerprints release-receipt.json"
}
```

Four GET requests: projects, the v3 prompt index, the label read and the version read.

## 2. The receipt (abridged)

```json
{
  "schema_version": 1,
  "receipt_kind": "prompt-release-review",
  "context": {
    "project_id": "proj-1",
    "project_binding_review_ref": "api-probe:cloud.langfuse.com:proj-1:2026-12-15T17:15:32Z",
    "reviewed_at": "2026-12-15T17:15:32Z",
    "maximum_age_seconds": 300
  },
  "policy": {
    "project_id": "proj-1",
    "name": "support/reply",
    "label": "production",
    "current_version": 2,
    "candidate_version": 3,
    "allow_config_change": false,
    "runtime_variables": ["user"],
    "runtime_placeholders": []
  },
  "current": {
    "name": "support/reply",
    "captured_at": "2026-12-15T17:15:32Z",
    "request": { "label": "production", "resolve": true },
    "response": { "name": "support/reply", "version": 2, "type": "text", "labels": ["production"], "prompt": "Hello {{user}}.", "…": "…" }
  },
  "candidate": {
    "name": "support/reply",
    "captured_at": "2026-12-15T17:15:32Z",
    "request": { "version": 3, "resolve": true },
    "response": { "name": "support/reply", "version": 3, "type": "text", "labels": ["staging"], "prompt": "Welcome {{user}}. Your plan: {{tier}}.", "…": "…" }
  },
  "capture": { "tool": "capture-release.py", "auth": "basic", "request_count": 4, "method": "GET only", "index": ["…"] }
}
```

## 3. Fingerprints, review, inspect

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-release.py" --fingerprints release-receipt.json
```

```json
{
  "status": "unreviewed-fingerprints",
  "current_sha256": "4b75e08e66c894673aca1c9f27a49e1f887c0645c05d705924f913540fe48222",
  "candidate_sha256": "01485c03d615d7309bb8694785a3f1c09cecfc1b0ca73d8afb36b4cce2b99cb0",
  "input_sha256": "a039b1443df10095b999943e765c66a79bfdb075598b7a7956668b0a262dc6b0"
}
```

Exit 1: fingerprints alone can never pass the gate. The reviewer read both versions, then
added `"review_ref": "CHG-1042"` and the two hashes to `policy`, and ran the gate within five
minutes of the capture:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-release.py" release-receipt.json
```

```json
{
  "status": "needs-investigation",
  "proposal": "promotion",
  "current_version": 2,
  "candidate_version": 3,
  "current_variable_count": 1,
  "candidate_variable_count": 2,
  "candidate_placeholder_count": 0,
  "current_sha256": "4b75e08e66c894673aca1c9f27a49e1f887c0645c05d705924f913540fe48222",
  "candidate_sha256": "01485c03d615d7309bb8694785a3f1c09cecfc1b0ca73d8afb36b4cce2b99cb0",
  "findings": ["candidate-runtime-variables-unavailable"],
  "limits": ["… five fixed limit statements …"],
  "input_sha256": "ed17f9034730c11a4a11a95a6cf27b3fea792d9690ff0568c6305fc694056ac9"
}
```

Exit 1.

## 4. Reading the proposal

- **Direction:** promotion of `production` from version 2 to version 3. Both hashes match the
  reviewed content, the label was observed on version 2, and version 3 does not already
  carry it.
- **Blocker:** `candidate-runtime-variables-unavailable`. Version 3 uses `tier`, which the
  app does not send. Moving the label now would compile version 3 with no value for `tier`;
what that renders as depends on the app's SDK, so test it rather than assume.
- **Action:** ship the app change that sends `tier` first. When it is live, recapture with
  `--runtime-variables user,tier`, re-run the gate, and the same fixture then returns
  `"status": "reviewable-proposal"` with no findings (exit 0).
- **Still the owner's job, even at exit 0:** re-read the label immediately before moving it
  in Langfuse, allow for SDK prompt caching in running services, and watch traces for
  version 3 after the move. Rolling back means moving the label back to version 2, which this
  same receipt has already checked against the runtime.
