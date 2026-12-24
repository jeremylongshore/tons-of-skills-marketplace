# ADR: langfuse-data-boundary-auditor — read-only capture, separate offline audit

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Accepted

## Context

Operator standard 843 rule 2a requires each skill to show how its evidence is collected, with an
access probe first. The audit script already enforced a strict receipt contract (fixed query,
cursor chain, window, project correspondence). The question was how to collect that evidence
without the collection step becoming the data leak the skill is meant to find.

## Decision

1. **Two scripts.** `capture-boundary.py` talks to Langfuse; `audit-boundary.py` stays offline
   and unchanged in its rules. The audit can run on a receipt from any source, and its tests need
   no network.
2. **Shared read-only client.** Capture imports the pack's `langfuse_api.py` (GET only, paths
   under `/api/public/`, credentials from the environment, 429 handling).
3. **Probe first.** `client.probe()` runs before anything else; a failure exits 2 with the
   client's fixed code and no file is written.
4. **Native responses kept verbatim.** The projects response becomes `project_lookup`; each
   observation page keeps its request and response. Nothing is reshaped, so the audit judges what
   Langfuse returned.
5. **Bounded by the auditor's limits.** The capture stops before the receipt would exceed the
   audit's 2 MiB, 10,000-row or 50,000-leaf bounds and marks the capture incomplete, so every
   written receipt can be audited.
6. **Private by construction.** Mode 0600 via `os.open`, `O_EXCL` unless `--force`, counts-only
   stdout, `contains_raw_payloads: true` inside the file.
7. **Review time at audit time.** `audit-boundary.py --reviewed-at now` lets the evidence-age
   bound measure real age instead of trusting a timestamp written at capture.
8. **Null terminal cursor accepted.** A terminal page with `"cursor": null` ends the chain, as an
   omitted cursor does.

## Alternatives considered

- **Use the SDK (`langfuse>=5`).** Rejected: adds a dependency, and the SDK's objects are not the
  native response the audit needs.
- **Redact while capturing.** Rejected: the audit must see the real field paths; redaction would
  hide the very leaks being looked for. Privacy is handled by file handling instead.
- **Legacy v1 `/api/public/observations`.** Not possible: removed on Langfuse Cloud 2026-11-16.
- **`expandMetadata`.** Not sent: key paths are visible without it, and untruncated values would
  only enlarge the private copy.

## Consequences

The capture is an additional raw copy of production data; the skill says so in its summary,
receipt and docs. `input` and `output` are raw strings in v2, so the policy judges them as whole
fields and value review remains a human step.
