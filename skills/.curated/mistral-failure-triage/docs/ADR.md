# ADR: mistral-failure-triage: classify supplied logs, read status publicly, change nothing

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Accepted

## Context

The evidence for a Mistral failure lives in the application, not at Mistral: no API returns an
Organization's past errors, and the rate-limit and usage views below Enterprise are UI-only
(pack research 002, § 1). The public status JSON answers scripts with 200 while the HTML page
answers 403. Whether `GET /v1/models` carries `x-ratelimit-*` headers is unknown (research Q3), and
the Free-mode limit of 0 is documented only on chat responses. The error glossary keys failures on
an HTTP status plus a four-digit string `code`; 401 carries no code; one OCR code (3740) appears in
SDK issues but not in the docs.

## Decision

Five standard-library scripts around one receipt:

- `capture_triage.py` probes the key, reads the status JSON and normalises the supplied log into a
  private receipt. It keeps an allowlist of fields per record (time, status, code, type, model,
  rate-limit headers, latency, request ID) and validates each value against a strict pattern, so
  free text cannot pass through.
- `classify_errors.py` keys on (status, code) with the shared client's `classify_error`, adds the
  issue-reported 3740 class and owner and next-action tables, and cross-checks `type`.
- `window_stats.py`, `render_packet.py` and `redact_bundle.py` compute and lay out the numbers.

A missing key does not stop the capture: the probe records `missing_api_key` and the packet lists
`key_absent`. Triage is most needed when keys are in doubt, and the log plus public status still
answer most questions.

## Alternatives considered

| Alternative                                     | Why rejected                                                                  |
| ----------------------------------------------- | ----------------------------------------------------------------------------- |
| Send a test completion to reproduce the error   | Costs money and adds traffic during an incident; the PRD forbids it          |
| Classify on `type` instead of `code`            | The glossary documents `code` as the stable key; `type` varies by endpoint   |
| Keep the redacted error message in the receipt  | Messages can carry planted instructions and keys; nothing needs them after parsing |
| Stop when no key is set                         | Leaves the on-call engineer with nothing when the key itself may be the fault |
| Use the `mistralai` SDK                         | Extra dependency with a 2026 supply-chain compromise (MAI-2026-002)          |

## Consequences

**Positive:** one receipt reproduces every number; ours versus Mistral's is decided by documented
codes, not judgement; nothing in the logs can reach the packet as text.

**Accepted tradeoffs:**

- The log record shape is our contract; teams must export it. Fields not present are reported as
  absent, not guessed.
- The status feed holds only the latest 50 incidents; older windows are flagged
  `status_feed_may_miss_window`.
- The error table is dated 2026-12-16 and flagged stale 30 days after it. Header names and the 3505
  status variant are doc-only until the live rung confirms them.

## Tool-permission scope

| Tool              | Why it's needed                                                                      |
| ----------------- | ------------------------------------------------------------------------------------ |
| `Read`            | Load references, the receipt and the packet                                          |
| `Bash(python3:*)` | Run the bundled scripts; the capture makes GET requests only through `mistral_api.py` |
| `Bash(rg:*)`      | Find the application's log export or response middleware before capture            |
