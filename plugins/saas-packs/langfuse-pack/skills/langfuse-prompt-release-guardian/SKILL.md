---
name: langfuse-prompt-release-guardian
description: |
  Review Langfuse prompt promotions or rollbacks using explicit versions, fresh
  label snapshots, reviewed content hashes and runtime template-variable contracts.
  Capture the evidence with read-only API calls and verify supplied prompt webhooks
  without treating signatures as release approval. Use when reviewing a prompt
  release. Trigger with "promote this Langfuse prompt", "check a prompt rollback" or
  "is this signed prompt update enough to deploy?".
allowed-tools: Read, Edit, Bash(python3:*)
version: 2.3.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
tags: [langfuse, prompts, release-review, rollback, webhooks]
compatibility: Python 3.10+ standard library. Capture needs a Langfuse project API key pair in the environment; analysis and webhook verification run offline.
argument-hint: '[prompt-name] [candidate-version]'
---

# Langfuse Prompt Release Guardian

## Overview

Turn "move the `production` label to version N" into a reviewed proposal: capture the
label's current version and the candidate by exact number, pin both by content hash, and
check the template variables against what the app actually sends. The output is a
proposal with findings, never a release.

**Boundary (stated once):** every script is read-only. The capture sends GET requests only,
nothing here assigns or moves a label, deploys, triggers CI or calls a model, and an exit 0
means "reviewable proposal", not approval. The owner moves the label in Langfuse.

## Prerequisites

- Python 3.10+. No packages to install.
- `LANGFUSE_BASE_URL` (EU `https://cloud.langfuse.com`, US `https://us.cloud.langfuse.com`,
  JP `https://jp.cloud.langfuse.com`, HIPAA `https://hipaa.cloud.langfuse.com`, or a
  self-hosted origin; `LANGFUSE_HOST` is accepted), `LANGFUSE_PUBLIC_KEY` and
  `LANGFUSE_SECRET_KEY` for the project under review. Set `LANGFUSE_PROJECT_ID` when the key
  sees more than one project or Basic auth is refused (`LANGFUSE_AUTH=bearer`).
- From the app owner: the prompt name, target label, candidate version, and the template
  variable and chat message slot names the app passes at runtime.

## Instructions

### Step 1: Probe access

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-release.py" --probe-only
```

This reads `GET /api/public/projects`. If it prints an `error`, stop and report it:
`missing-configuration` names the unset variable, `unauthorized` means a wrong key pair or
region URL, `forbidden` means the key cannot read the project, `network-unreachable` means
the host is wrong or blocked. Continue only on `probe-ok`.

### Step 2: Capture the release evidence

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-release.py" \
  --name support/reply --label production --candidate-version 3 \
  --runtime-variables user,locale --runtime-placeholders history \
  --out release-receipt.json
```

It reads `GET /api/public/v3/prompts?name=…`, then
`GET /api/public/v2/prompts/{promptName}` with `label=production&resolve=true` and with
`version=3&resolve=true`, stamping each with its real capture time. The receipt (mode 0600,
never overwritten without `--force`) holds prompt text; stdout shows only versions and types.
`--current-version N` records the version you expect the label on. Pass
`--runtime-placeholders ""` for text prompts. On `label-not-found`, ask the owner which label
is meant; never substitute `latest` or another label.

### Step 3: Pin the reviewed content and inspect

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-release.py" --fingerprints release-receipt.json
```

Use `Read` to show the reviewer both versions in the receipt, then `Edit` in
`policy.review_ref` and the two `*_sha256` values printed above. Run the gate within
`maximum_age_seconds` (default 300) of the capture:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/inspect-release.py" release-receipt.json
```

It checks evidence age, label and version drift, the content pins, config changes
(`--allow-config-change` at capture records the owner's permission), prompt type changes
and that both versions' variable names are supplied by the runtime, so a rollback is
checked too. Field rules: [release receipt contract](references/release-receipt-contract.md).

### Step 4 (optional): Verify a supplied webhook

Only when someone offers a Langfuse prompt-version webhook as evidence:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/verify-webhook.py" body.json \
  --header-file signature.txt --secret-env LANGFUSE_WEBHOOK_SECRET \
  --project-id <project-id> --seen-receipt processed-events.json
```

A valid signature proves origin, not current state: recapture (Step 2) before relying on
it. Details: [webhook verification](references/webhook-verification.md).

### Step 5: Interpret and hand off

Map each finding to an action. `*-runtime-variables-unavailable`: the app must send the new
name first, or the prompt must drop it. `*-reviewed-content-drift`: someone edited the
version after review; re-review. `current-version-drift` or `current-label-not-observed`:
the label moved; recapture. `*-template-needs-sdk-compile-review`: compile that template with
the app's pinned SDK before release. `config-change-not-approved`: get the owner's decision.
Quality evidence (experiment results per case) comes from the experiment guardian skill.

## Output

The receipt (`release-receipt.json`, private: it holds prompt text) and the inspect report:
`status`, `proposal` (`promotion` or `rollback`), both versions, variable counts, both
content hashes, `findings` and `limits`. Present a short proposal: direction and versions,
findings with their action, and the remaining owner steps (re-read the label immediately
before moving it, account for SDK caching, watch traces after the move). Worked example:
[worked-example.md](references/worked-example.md).

## Examples

- **Candidate adds a variable the app never sends:** inspect reports
  `candidate-runtime-variables-unavailable`; the proposal is blocked until the app ships it.
- **Rollback to an older chat prompt:** capture with `--candidate-version 1`; inspect checks
  its chat message slots and type, so "it worked before" is tested, not assumed.
- **"Just promote it to production for me":** run Steps 1 to 3 and hand back the proposal;
  the label move stays with the owner.
- **Signed webhook arrived twice:** Step 4 reports the duplicate or unchecked replay; recapture.

## Error Handling

| Exit | Script | Meaning |
| --- | --- | --- |
| 0 | capture | Probe passed (`--probe-only`) or receipt written |
| 2 | capture | `missing-configuration`, `unauthorized`, `forbidden`, `project-ambiguous`, `prompt-not-found`, `label-not-found`, `candidate-version-not-found`, `output-exists`, `rate-limited` |
| 0 / 1 / 2 | inspect | Reviewable proposal / findings or unreviewed fingerprints / malformed receipt (`held`) |
| 0 / 1 / 2 | verify-webhook | Authenticated new event / duplicate or replay unchecked / held input |

Fix `project-ambiguous` with `LANGFUSE_PROJECT_ID`; fix `*-stale-or-from-future` by recapturing.

## Tests and evidence

- **Offline tests:** [`test_langfuse_prompt_release_guardian.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_prompt_release_guardian.py) (17 tests, release proposals); [`test_langfuse_prompt_release_capture.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_prompt_release_capture.py) (11 tests, read-only capture);
  [`test_langfuse_prompt_webhook.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_prompt_webhook.py) (15 tests, webhook verification).
  Shared client: [`test_langfuse_api_client.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_api_client.py) (16 tests, read-only transport, refusals). No network or key. Synthetic data is built inside the tests; a full synthetic run is in [`references/worked-example.md`](references/worked-example.md).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 8 cases (7 should trigger, 1 should not). No recorded run.
- **Live proof:** not proven live. Planned: a self-hosted Langfuse seeded with SDK-generated traces, prompts and one experiment ([seed plan](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/000-docs/844-DR-buildplan/848-DR-STND-seed-data.md)).
- **Behavioural evals:** none recorded. Runs are stored in Freshie `forge_proofs` ([DoltHub `jeremylongshore/freshie-inventory`](https://www.dolthub.com/repositories/jeremylongshore/freshie-inventory)); method: Intent Eval Platform lab doc 136, the operator skill evaluation profile.

## Resources

- [`${CLAUDE_SKILL_DIR}/references/release-receipt-contract.md`](references/release-receipt-contract.md): receipt fields, fingerprint rules, runtime checks.
- [`${CLAUDE_SKILL_DIR}/references/webhook-verification.md`](references/webhook-verification.md): signature format and replay limits.
- [`${CLAUDE_SKILL_DIR}/references/worked-example.md`](references/worked-example.md): synthetic end-to-end run.
- [Langfuse prompt version control](https://langfuse.com/docs/prompt-management/features/prompt-version-control) and the [Public API reference](https://api.reference.langfuse.com/).
- [Evaluation specification](eval-spec.yaml): behavioural criteria, not recorded evaluation evidence.
