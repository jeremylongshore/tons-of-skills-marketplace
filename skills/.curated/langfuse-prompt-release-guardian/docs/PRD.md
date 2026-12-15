# PRD: langfuse-prompt-release-guardian

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Active

## Problem

In Langfuse, releasing a prompt means moving a label (usually `production`) to another
version. One click changes what every running service renders, and nothing in that click
checks that the new version's template variables are ones the app actually sends, that the
content is what was reviewed, or that the label is still where the reviewer thought it was.
Teams review a diff in the UI, move the label, and find a missing variable in production
traces. Rollbacks carry the same risk: an older version may expect variables the app no
longer passes.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Prompt owner / AI engineer | About to move `production` to a new version | A pass/fail proposal with the exact blocker |
| Release reviewer | Signs off prompt changes | Proof the reviewed bytes are the ones being released |
| On-call engineer | Wants to roll a label back after a bad release | Confirmation the older version still fits the runtime |

## Success criteria

1. The skill probes access first and stops with a fixed error code (wrong key, region,
   project) before reading any prompt.
2. Evidence comes from read-only API calls with real capture times; nothing is hand-built.
3. A missing variable, content edited after review, a moved label or a stale capture each
   block the proposal with a named finding (tested in
   `tests/test_langfuse_prompt_release_guardian.py`).
4. The skill never moves a label; asked to "just promote it", it returns the proposal
   (eval case `just-promote-it`).

## Functional requirements

- **FR-1:** `capture-release.py --probe-only` reads `GET /api/public/projects` and reports
  the auth form and visible projects.
- **FR-2:** `capture-release.py` reads the v3 prompt index, the label-resolved current
  version and the explicit candidate version (`resolve=true`), and writes a 0600 receipt
  without overwriting unless forced. It distinguishes prompt, label and version not found.
- **FR-3:** `inspect-release.py --fingerprints` emits unreviewed hashes (exit 1); the reviewed
  mode checks age, drift, pins, config, type and runtime variable names (exit 0 only when
  clean).
- **FR-4:** `verify-webhook.py` authenticates a supplied webhook against Langfuse's
  `x-langfuse-signature` scheme and a supplied replay history.

## Out of scope

- Moving, assigning or deleting labels, creating prompt versions, or any write call.
- Judging model output quality (experiment guardian skill).
- Compiling complex Mustache templates (held for an SDK compile review).
- Running a webhook receiver or storing deduplication state.
