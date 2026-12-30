---
name: twinmind-local-dev-loop
description: |
  Build and test a tool on TwinMind meeting notes locally, using TwinMind's read-only MCP server
  and saved, invented fixtures instead of live meetings. Use when starting a TwinMind integration,
  testing offline, or replacing code written for a TwinMind REST API that is not public.
  Trigger with "twinmind dev setup", "twinmind local development", "build with twinmind".
allowed-tools: Read, Write, Bash(claude:*), Bash(node:*), mcp__twinmind__search, mcp__twinmind__summary_search, mcp__twinmind__fetch, mcp__twinmind__todo_search
version: 2.0.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- twinmind
- mcp
- testing
- transcription
compatibility: Designed for Claude Code
---
# TwinMind Local Dev Loop

## Overview

Develop against saved sample answers, and use the real TwinMind account only to check them. This
keeps other people's conversations out of the repository and saves the daily call limit.

TwinMind has one public way in: a read-only MCP server at `https://api.twinmind.com/mcp`. Its speech
API is still behind a waitlist. Both were checked on 2026-12-29. Code that calls addresses such as
`/v1/transcribe` or `/v1/health` was written for an API that TwinMind does not document.

## Prerequisites

- A TwinMind account with at least one saved note
- Claude Code, or another client that supports Streamable HTTP and OAuth
- Node.js 22 or later for the example test

## Authentication

Sign-in uses OAuth in the browser, separately for each person. TwinMind offers no API key and no
service account for MCP, so an unattended server job cannot sign in this way. Tell the user early if
their design depends on one.

## Instructions

### Step 1: Connect

```bash
claude mcp add --transport http twinmind https://api.twinmind.com/mcp
```

Open a new Claude Code session, run `/mcp`, choose TwinMind and select Authenticate.

### Step 2: Learn the real answer shape

TwinMind does not publish the fields that its tools return, so look before writing code:

| Tool | Returns |
| --- | --- |
| `search` | Notes and tasks that match words or a topic |
| `summary_search` | Summaries, filtered by words, topic and dates |
| `fetch` | One memory in full, with its transcript |
| `todo_search` | Tasks with deadline, priority and status |

Ask the user which harmless note to use. Make one `search` call and one `fetch` call. Write down the
structure only, not the content. The daily limit is 5 tool calls on Free, 10 on Pro and none on Max.

### Step 3: Save an invented fixture

Use Write to create `fixtures/fetch.json` with the same structure and made-up people, companies and
words. Never save a real transcript, even with the names removed.

### Step 4: Put one adapter in front

Use the adapter and test in [the fixture reference](references/fixture-adapter.md). The rest of the
program calls the adapter, so a change at TwinMind affects one file.

### Step 5: Work offline, then check live

```bash
node --test
```

Repeat until the tests pass. Then make one live `fetch` call and compare its structure with the
fixture. If they differ, correct the fixture first, see the test fail, and then change the adapter.

## Output

- A connected MCP server, or the exact step where sign-in stopped
- `fixtures/fetch.json` with invented content
- One adapter with offline tests
- A note with the date of the last live check and the number of calls it used

## Error Handling

| Symptom | Cause | Action |
| --- | --- | --- |
| `401` from the server | Not signed in, or the sign-in expired | Run `/mcp` and authenticate again |
| `404` from a `/v1/...` address | That API is not public | Replace the call with an MCP tool |
| No results | Narrow words or the wrong dates | Search with fewer, more general words |
| Calls stop working during the day | The plan's daily limit is used up | Continue with fixtures until it resets |
| The adapter fails on live data only | The structure changed | Update the fixture, then the adapter |

## Examples

**Action items to a tracker.** Call `todo_search` once and record its structure. Build the fixture
with three invented tasks: one overdue, one without a deadline and one finished. Test the mapping
offline, then make one live call to confirm it.

**An existing client that posts audio to `/v1/transcribe`.** Search the project for
`api.twinmind.com/v1`. Report each use and explain that no public API supports it. If the audio is
already in TwinMind, read the transcript with `fetch`. If not, the project needs another speech
service or a place on the waitlist.

## Tests and evidence

- **Offline tests:** [`test_twinmind_pack_contract.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_twinmind_pack_contract.py) (6 tests) extracts the example from the reference and runs its Node.js tests.
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 5 cases (4 should trigger, 1 should not). No recorded run.
- **Live proof:** not proven live. No real TwinMind account has been read.
- **Behavioural evals:** none recorded.

## Resources

- [Fixture and adapter example](references/fixture-adapter.md)
- [TwinMind MCP guide](https://twinmind.com/help-center/connect-twinmind-mcp)
- [TwinMind plans and limits](https://twinmind.com/pricing)
- [Speech API waitlist](https://twinmind.com/transcribe)
