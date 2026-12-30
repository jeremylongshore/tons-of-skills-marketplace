# PRD: twinmind-local-dev-loop

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-29
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-twinmind-v2-operator-prd.md` § 4.2

## Problem

TwinMind's only public access is a read-only connection with 5 or 10 calls a day on the cheaper plans, and its field
names are not published. Testing on live meetings uses up the calls and puts private conversations in a repository.

## Pain evidence

| Source | What it shows |
| --- | --- |
| [TwinMind plans](https://twinmind.com/pricing) | 5 calls a day on Free and 10 on Pro |
| [TwinMind MCP guide](https://twinmind.com/blogs/twinmind-mcp) | No API key, no service account, and no list of fields |
| Version 1 of this pack | 23 skills with code for addresses that TwinMind does not document |

**What this evidence does not show:** how many people build on TwinMind. No public report of that was found.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer starting an integration | No schema, few calls | A test loop that needs neither |
| Owner of code that calls `/v1/...` | Every call fails | What to use instead |

## What the user keeps

An invented fixture, one adapter and its tests in their project, and a dated note of the last live check.

## Success criteria

1. The adapter and tests in the reference run and pass.
2. No real conversation is saved.
3. The user learns early that an unattended job cannot sign in.

## Functional requirements

- **FR-1:** Connect, then record the structure of two real answers without their content.
- **FR-2:** Write an invented fixture, one adapter and tests.
- **FR-3:** Name code that calls an undocumented address, and its replacement.

## Out of scope

- Speech recognition, and anything that writes to TwinMind.
