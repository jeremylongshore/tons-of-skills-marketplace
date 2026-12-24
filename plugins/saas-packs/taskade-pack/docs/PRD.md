# PRD: taskade-pack

**Document ID / template revision:** taskade-pack-prd / operator extension 1.0
**Author:** John Xie
**Date:** 2026-12-09
**Status:** Active
**Owner / reviewers:** John Xie; unassigned
**Classification / sources / assumptions / unknowns:** public; Taskade OpenAPI v1 and v2, hosted MCP tool list, MCP docs, webhooks guide; no assumptions beyond those sources; webhook redelivery schedule is not documented
**Related records / review / supersedes:** docs/ADR.md, docs/ONE-PAGER.md; review on the next Taskade API change; none

## Problem

Teams that connect code or an agent to Taskade hit the same failures: a token in the wrong place, a `createTask` call without `placement`, a Select value sent as a label, a webhook receiver that parses JSON before it checks the signature, and a retry loop that ignores the per-IP rate limit. The marketplace has ClickUp, Linear, and Notion packs and no Taskade pack.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Integration developer | Syncs records into Taskade projects | Correct task, field, and project calls |
| Automation builder | Starts Taskade automations from other systems | Safe webhook triggers and signed events |
| Agent operator | Connects Claude Code to a Taskade workspace | MCP setup, agent and automation tools with approval gates |

## Success criteria

1. Every endpoint, field, header, and limit in the pack matches the live OpenAPI document or the public docs on the verification date.
2. Every runnable example in the pack ran once against a live test account, or the pack names why it did not.
3. The pack passes the marketplace-tier validator and its contract test.

## Functional requirements

- **FR-1:** Configure a token, OAuth, or the hosted MCP server and prove the workspace boundary with zero writes.
- **FR-2:** Create and reconcile projects, tasks, and field values without duplicates.
- **FR-3:** Manage AI agents, automations, and Taskade Genesis apps with approval before credit spend.
- **FR-4:** Register and verify signed webhooks with replay protection.
- **FR-5:** Handle rate limits and errors, and deploy with rollback.

## Out of scope

- Prices and plan comparisons beyond the plan gates that the API enforces.
- Undocumented behavior such as a webhook redelivery schedule or an idempotency key.
