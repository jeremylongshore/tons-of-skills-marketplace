# PRD: granola-consent-readiness

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-17
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-granola-v2-operator-prd.md` § 5.4 (approved 2026-12-17, owner answer 2)

## Problem

Granola records without a bot, so nobody on the call sees a recorder join, and Granola states that the
user is responsible for obtaining consent. Heads Up notice pages exist only on Enterprise. Basic and
Business data may be used for training unless each user opts out. A proposed class action over
recording consent is open. Teams rolling Granola out cannot see which external meetings had no notice
step on record or who has not opted out. The 1.x pack covered this in two prose skills
(`data-handling`, `prod-checklist`) that read no evidence.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Team lead or RevOps owner | Before rolling Granola out to more sellers | Which external meetings have no recorded notice step |
| Compliance or security lead | Preparing a question for counsel | A dated, sourced fact sheet with its gaps |
| Workspace admin (Enterprise) | Checking Heads Up per team | Settings and audit evidence side by side |

## Success criteria

1. A probe runs first and names the missing plan, key or switch.
2. The planted answers in the seed record are reproduced: 3 external meetings with no recorded notice
   step; Business plan with 2 users missing the training opt-out.
3. Audit events and Heads Up are reported as unavailable on Basic and Business, never counted.
4. The report is headed "Evidence for your counsel", gives no verdict, ranks no jurisdiction, quotes
   Granola's consent statement with its source, and names the open litigation as context only.
5. Phone-call notes are counted as external captures when the user lists them, and reported as not
   identifiable otherwise.

## Functional requirements

- **FR-1:** `capture_consent.py --probe-only` probes the scope the plan needs and exits 0 only when it
  answers.
- **FR-2:** Capture reads the notes list (Business) or `transcription.started` audit events
  (Enterprise) for a closed window, adds the supplied files, and writes a mode 0600 receipt it never
  overwrites without `--force`. Basic uses `--source mcp` or `--source csv`.
- **FR-3:** `analyse_consent.py` computes every count and list, with a stated, inferred or unknown
  basis per meeting.
- **FR-4:** `render_report.py` writes the report; quoted source text is set apart as a block quote.
- **FR-5:** Python 3.10+ standard library; tested offline on synthetic fixtures.

## Out of scope

- Legal advice, verdicts, or any comparison of jurisdictions.
- Changing settings, enabling Heads Up or sending notices.
- Reading transcripts: consent evidence does not need transcript text.
