# TwinMind Local Dev Loop

**Build on TwinMind notes without live calls or real conversations.**

## Problem

TwinMind has no public REST API, publishes no field names and allows few calls a day. Real answers are private speech.

## Solution

Two live calls to learn the structure, an invented fixture, one adapter with tests, and one live call at the end.

## W5

| | |
| --- | --- |
| **Who** | Engineers who build on TwinMind notes |
| **What** | A fixture, an adapter and tests |
| **When** | At the start, or when old `/v1` code fails |
| **Where** | Claude Code, in the user's project |
| **Why** | Live tests use up the day's calls and leak conversations |

## Stack

| Layer | Choice |
| --- | --- |
| Access | TwinMind's read-only MCP server |
| Tests | Node.js test runner |

## Differentiators

1. **Says what does not exist**, so nobody builds on it.
2. **The example is tested** in this repository.
3. **Status:** offline-tested; not proven on a live account.
