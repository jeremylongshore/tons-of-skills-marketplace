---
name: langfuse-data-boundary-auditor
description: |
  Audit Langfuse observation payloads for fields outside a reviewed field policy,
  incomplete cursor coverage and retention evidence gaps, capturing the evidence
  with read-only API calls. Separate project retention from Cloud access windows
  and dataset/audit/external-copy scope. Use when reviewing what Langfuse stores.
  Trigger with "review a Langfuse debug export", "did anonymization leave
  metadata?" or "does retention cover all these Langfuse records?".
allowed-tools: Read, Bash(python3:*)
version: 2.3.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
tags: [langfuse, data-boundaries, retention, privacy-review, diagnostics]
compatibility: Python 3.10+ standard library. Capture reads the Langfuse public API with a project key (GET only); the audit runs offline.
argument-hint: '[--from ISO --to ISO --policy policy.json]'
---

# Langfuse Data Boundary Auditor

## Overview

Find out which observation fields Langfuse actually holds for one project and time window,
compare them with a field policy the data owner approved, and report retention and coverage
gaps. The output is a finding ledger of counts and path hashes; it never echoes payload values.

**Boundaries, stated once.** Every call is a GET. Nothing is masked, exported, rotated or
deleted. The capture file holds raw prompts, completions and metadata, so it is written with
mode 0600 and must stay private. A clean result means "matches the supplied policy" for the
captured selection only: it is not PII detection, anonymization, proof of deletion or a
compliance certification.

## Prerequisites

- `LANGFUSE_BASE_URL` (EU `https://cloud.langfuse.com`, US `https://us.cloud.langfuse.com`,
  JP `https://jp.cloud.langfuse.com`, HIPAA `https://hipaa.cloud.langfuse.com`, or self-hosted),
  `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`. Optional `LANGFUSE_PROJECT_ID` and `LANGFUSE_AUTH`.
- A **project-scoped** API key pair for the project under review (the capture refuses a key that
  sees more than one project).
- A field policy JSON approved by the data owner, and optionally a JSON of private coverage
  review references. Formats: [receipt contract](references/receipt-contract.md).
- An explicit, closed time window of at most 90 days.

## Instructions

### Step 1: Probe access

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-boundary.py" --probe-only
```

`probe-ok` lists the projects the key can see. On failure stop and report the `error` code:
`missing-configuration` (names the unset variable), `unauthorized` (wrong key pair or region URL),
`forbidden` (key cannot read projects), `not-found` (older self-hosted version).

### Step 2: Capture the observation pages

```bash
# One closed window: --from inclusive, --to exclusive and already in the past.
python3 "${CLAUDE_SKILL_DIR}/scripts/capture-boundary.py" \
  --from "$WINDOW_START" --to "$WINDOW_END" \
  --policy policy.json --coverage-reviews coverage.json \
  --out "$HOME/private/boundary-receipt.json"
```

This reads `GET /api/public/projects` (kept as `project_lookup`) and walks
`GET /api/public/v2/observations` with one fixed query, following `meta.cursor`. Field groups
default to `core,basic,io,metadata` so input, output and metadata paths are visible; add
`--trace-id` to scope to one trace. Defaults are `--limit 100` and `--max-pages 5`; raise them
only as far as the review needs. Langfuse rate-limits per organization (Hobby 30, Core 100,
Pro 1,000 requests a minute); the client waits on `429 Retry-After`.

The summary prints counts only. `collection_complete: false` with `stop_reason` `max-pages` or
`receipt-bound` means the selection was truncated. Existing files are refused unless `--force`.

### Step 3: Audit against the field policy

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/audit-boundary.py" --reviewed-at now \
  "$HOME/private/boundary-receipt.json" > boundary-review.json
```

`--reviewed-at now` makes the policy's `maximum_age_seconds` measure real evidence age. Exit 0
matches the policy, 1 needs investigation, 2 held (fixed `code` on stderr).

### Step 4: Interpret

Use `Read` on `boundary-review.json` (never on the raw receipt) and map each finding:

- `unapproved-payload-leaf`: fields the policy does not approve. Resolve each `path_sha256`
  privately against the receipt; never widen the policy just to pass.
- `cursor-not-exhausted` or `collection-declared-incomplete`: the selection is partial.
- `configured-retention-not-established`: the projects response had no positive
  `retentionDays`. A UI access window is not a deletion policy.
- `*-review-unavailable`: dataset items, audit logs, external copies, permissions or retention
  execution were not reviewed; project retention does not cover them.

Approved `input` and `output` arrive as raw strings, so their contents need value-level review.
See [worked example](references/worked-example.md).

## Output

- A private receipt (raw payloads, mode 0600) and `boundary-review.json` with status, counts,
  findings, unapproved path hashes, configured retention days and the input SHA-256.
- A short summary separating policy correspondence, selection completeness, configured
  retention and unreviewed stores. Delete the receipt when the review closes.

## Examples

- **"Did anonymization leave metadata?"**: capture with `io,metadata`, audit; nested metadata
  keys outside the policy appear as unapproved paths.
- **"The UI shows 30 days; is older data gone?"**: report `configured_retention_days` and the
  missing `retention_execution` and dataset reviews instead of claiming deletion.
- **"Just export everything so we can check"**: capture only the reviewed window with the page
  cap; a bulk export is outside this skill.

## Error Handling

| Code                         | Cause                          | Action                           |
| ---------------------------- | ------------------------------ | -------------------------------- |
| `missing-configuration`      | Env var unset                  | Set the named variable           |
| `unauthorized` / `forbidden` | Wrong key, region or scope     | Fix credentials; stop            |
| `ambiguous-project-lookup`   | Key sees several projects      | Use a project-scoped key         |
| `policy-project-mismatch`    | Policy names another project   | Correct the policy or key        |
| `invalid-window`             | Open, future or >90-day window | Pick a closed window             |
| `rate-limited`               | Repeated 429                   | Wait, lower `--max-pages`        |
| `page-exceeds-receipt-limit` | One page > 2 MiB               | Lower `--limit`                  |
| `output-exists`              | File present                   | New path, or `--force`           |
| held exit 2 from the audit   | Invalid receipt                | Recapture; never hand-edit pages |

## Tests and evidence

- **Offline tests:** [`test_langfuse_data_boundary_auditor.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_data_boundary_auditor.py) (15 tests, exposure and retention checks); [`test_langfuse_data_boundary_capture.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_data_boundary_capture.py) (13 tests, read-only capture).
  Shared client: [`test_langfuse_api_client.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_langfuse_api_client.py) (16 tests, read-only transport, refusals). No network or key. Synthetic data is built inside the tests; a full synthetic run is in [`references/worked-example.md`](references/worked-example.md).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 9 cases (7 should trigger, 2 should not). No recorded run.
- **Live proof:** not proven live. Planned: a self-hosted Langfuse seeded with SDK-generated traces, prompts and one experiment ([seed plan](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/000-docs/844-DR-buildplan/848-DR-STND-seed-data.md)).
- **Behavioural evals:** none recorded. Runs are stored in Freshie `forge_proofs` ([DoltHub `jeremylongshore/freshie-inventory`](https://www.dolthub.com/repositories/jeremylongshore/freshie-inventory)); method: Intent Eval Platform lab doc 136, the operator skill evaluation profile.

## Resources

- [`${CLAUDE_SKILL_DIR}/references/receipt-contract.md`](references/receipt-contract.md): receipt, policy syntax, bounds, primary sources.
- [`${CLAUDE_SKILL_DIR}/references/worked-example.md`](references/worked-example.md): end-to-end synthetic run.
- [`${CLAUDE_SKILL_DIR}/eval-spec.yaml`](eval-spec.yaml): evaluation cases (no recorded run).
- [Observations API v2](https://langfuse.com/docs/api-and-data-platform/features/observations-api), [data retention](https://langfuse.com/docs/administration/data-retention), [data deletion](https://langfuse.com/docs/administration/data-deletion).
