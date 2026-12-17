# PRD: mistral-failure-triage

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-mistral-v2-operator-prd.md` § 5.2 (approved 2026-12-16)

## Problem

Mistral returns a dozen different 402s, two kinds of 429 and several 5xx codes, and the status page
shows incidents at the same time. Teams cannot tell their own rate limit (429/1300) from provider
capacity (3505/3801), miss that a Free-mode key shows a limit of 0, and treat a spending-limit 402 as
an outage. The 1.x pack spread this across four prose skills (`common-errors`, `rate-limits`,
`debug-bundle`, `incident-runbook`) with stale facts (rate limits described as Workspace-shared) and
no way to compute an answer from evidence.

## Target users

| User                    | Context                                      | Primary need                                           |
| ----------------------- | -------------------------------------------- | ------------------------------------------------------ |
| On-call engineer        | Errors or 429s from Mistral in production    | Which classes, how many, since when, and whose problem |
| On-call lead            | Deciding whether to escalate to Mistral      | A verdict tied to the status incident, with evidence   |
| Platform owner          | Opening a support ticket                     | A redacted bundle with no prompts or keys              |

## Success criteria

1. A probe runs first and names the key state; without a key the skill continues on logs and the
   public status JSON and says the key was not checked.
2. Every response is classified by (HTTP status, `code`) against the dated error glossary, with the
   Free-mode `x-ratelimit-limit-req-minute: 0` case and the undocumented 400/3740 handled.
3. The packet separates ours from Mistral's and confirmed from inferred, and states whether a status
   incident explains the primary class.
4. Every planted answer in the seed record's triage and adversarial fixtures is found by the tests.
5. No key, prompt, completion or log message reaches any output.

## Functional requirements

- **FR-1:** `capture_triage.py --probe-only` calls `GET /v1/models` through the bundled read-only
  client and exits 0 only on `ok`.
- **FR-2:** Capture reads the two status JSON files without a key, reduces the supplied log to
  allowlisted fields for a closed window (at most 31 days), and writes a mode 0600 receipt that it
  never overwrites without `--force`.
- **FR-3:** `classify_errors.py` names each class, owner, basis and next action; `window_stats.py`
  computes counts, first occurrence, peak minute, incident overlap, latency and the verdict.
- **FR-4:** `render_packet.py` lays out the packet with a gap list; `redact_bundle.py` builds an
  allowlist-only support bundle with a final redaction guard.
- **FR-5:** Python 3.10+ standard library; tested offline on synthetic fixtures.

## Out of scope

- Fixing the cause: raising limits, topping up credits, rotating keys, retrying traffic.
- SDK and model bugs (structured output, tool calling, streaming); the packet classifies the HTTP
  symptom only.
- Spend totals (`mistral-spend-forensics`) and model retirement drift
  (`mistral-model-sdk-drift-auditor`).
