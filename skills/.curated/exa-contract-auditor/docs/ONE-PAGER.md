# Exa Contract Auditor

**Finds Exa request fields in your code that are removed, ignored, misplaced or outdated, with the line
and the replacement.**

## Problem

Exa ignores some fields without failing and has retired others. The code looks right and does something
else.

## Solution

A script reads the code, finds the Exa calls and checks each field against rules generated from Exa's own
API spec. No key, no network, no edits.

## W5

| | |
| --- | --- |
| **Who** | Engineers who maintain code that calls Exa |
| **What** | A report of outdated fields by file and line |
| **When** | Before an upgrade, in review, or when a parameter has no effect |
| **Where** | Claude Code, on local files |
| **Why** | Silent changes are found before users find them |

## Stack

| Layer | Choice |
| --- | --- |
| Rules | `references/contract-rules.json`, generated from Exa's OpenAPI spec |
| Analysis | `scripts/audit_contract.py`, offline |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **Rules from the source**, with a date and hash, and a warning when they are old.
2. **Position-aware**: `subpages` is fine on `/contents` and flagged on `/search`.
3. **Honest coverage**: anything it could not read is listed, never counted as clean.
4. **Status:** offline-tested on synthetic files; not checked against the live API.
