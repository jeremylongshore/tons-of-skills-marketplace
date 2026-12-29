# PRD: supabird

**Author:** SupaBird
**Date:** 2026-12-30
**Status:** Active
**Tier:** micro-skill (one skill, no scripts)

## Problem

People who post with SupaBird and also work in a coding agent have to leave the agent to save or schedule a post. An agent that calls the API from guesswork can publish something nobody approved, or publish it twice, because the API has no idempotency key.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Founder or creator with a SupaBird account | Writing a launch note in an agent | Save it as a draft for later |
| Developer automating a posting routine | Scripting against the REST API | Correct endpoints, limits and errors |

## Success criteria

1. A request to draft a post ends in a saved draft and nothing published.
2. Every schedule or publish call is preceded by the text, networks and time, and the user's yes.
3. The API key never appears in output, files or the process list.

## Functional requirements

- **FR-1:** Read scheduled, published and draft posts and connected networks.
- **FR-2:** Save a draft without publishing.
- **FR-3:** Schedule only after explicit approval.
- **FR-4:** Report rate limits, plan errors and skipped networks as they are.

## Out of scope

- The SupaBird MCP server (it has its own skill).
- Connecting social accounts, editing or deleting drafts, webhooks.
- Proof of the three success criteria inside an agent: not measured yet.
