# PRD: exa-contract-auditor

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-exa-v2-operator-prd.md` § 5.2

## Problem

Exa accepts some request fields and ignores them, has retired others, and keeps legacy search types
working. Code that uses them looks correct and does something else. Version 1.12.0 of this pack gave
outdated advice itself, because its rules were prose nobody could check.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer maintaining an integration | Upgrading an SDK or reviewing code | What will break, and where |
| Engineer debugging | A parameter seems to do nothing | Whether Exa ignores it |

## Success criteria

1. Every planted problem in the fixtures is found, with no other finding.
2. Current fields, including `x-api-key`, are never flagged.
3. A request that cannot be read in full never produces a `clean` verdict.
4. The report shows the age of its rules.

## Functional requirements

- **FR-1:** Parse Python; read JavaScript and TypeScript with a tokenizer and mark those findings.
- **FR-2:** Read saved calls from JSON.
- **FR-3:** Match on endpoint, field position and value, because the same field can be valid on one
  endpoint and deprecated on another.
- **FR-4:** Report file, line, status, replacement and source.
- **FR-5:** Python 3.10+ standard library; no network, no key, no edits.

## Out of scope

- Monitors, Agent runs and Websets.
- Editing code.
- Confirming live how Exa answers each field.
