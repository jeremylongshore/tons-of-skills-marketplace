# PRD: mistral-model-sdk-drift-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-mistral-v2-operator-prd.md` § 5.1 (approved 2026-12-16)

## Problem

Mistral's surface moves monthly. Codestral 25.08 retires on 2026-12-31 with no documented
replacement; Medium 3.5 follows on 2027-04-30; the Python SDK shipped three breaking majors in
2026 and the TypeScript SDK two; the Agents and Conversations API is announced as about to be
deprecated; and MAI-2026-002 published ten compromised SDK versions. A team that gets a retirement
email has no way to list what in its own code is affected, which of those facts the API itself
confirms, and how many days it has.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer or platform owner | A retirement notice, SDK major or advisory arrived | Every affected file and line, with status and date |
| Engineering manager | Planning the migration | Days left per finding, confirmed versus at-risk |
| Security reviewer | Supply-chain advisory | Whether a compromised version is in any lock or manifest |

## Success criteria

1. The probe runs first and names the missing piece (no key, invalid key, no API budget,
   inactive Organization); without a key the audit still runs on the dated table and says so.
2. Every planted answer in the seed record's `drift/*` and `adversarial/` rows is found, with no
   false positive on the decoy (`tests/test_mistral_model_sdk_drift_auditor.py`).
3. Every date and day count comes from `classify_drift.py` for a supplied `--as-of` date.
4. Confirmed findings (live list, lockfile) are reported apart from table-only and at-risk ones.
5. A retiring model with no documented replacement says "no documented replacement".

## Functional requirements

- **FR-1:** `capture_models.py --probe-only` reads `GET /v1/models` and reports the named state;
  `--out` writes a 0600 receipt with the native body, capture time and every request's status and
  rate-limit observation. GET only, through the shared client.
- **FR-2:** `scan_repo.py` records model IDs, SDK pins (requirements, pyproject, uv, poetry,
  Pipfile, package.json, npm, pnpm, yarn locks), old and legacy imports, removed chat tools, beta
  Agents and Conversations calls, `safe_prompt`, fine-tuning calls, and OpenAI clients pointed at
  a Mistral host; only matched tokens are stored.
- **FR-3:** `classify_drift.py` joins usages to the live list and the dated table, computes status,
  retirement date, days left, certainty and replacement, flags MAI-2026-002 versions, and warns when
  the table is more than 30 days old.
- **FR-4:** `render_report.py` renders the classification as a Markdown report without computing.

## Out of scope

- Editing code, bumping dependencies, opening pull requests.
- Calling any model, including retired ones to see whether they reroute.
- Fixing SDK or model bugs (structured output, tool calling, streaming); those belong upstream.
- Model IDs built at run time; the report states this limit.
