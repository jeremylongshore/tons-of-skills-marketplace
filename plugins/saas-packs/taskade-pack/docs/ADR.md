# ADR: taskade-pack: document-first operator skills

**Document ID / template revision:** taskade-pack-adr / operator extension 1.0
**Author:** John Xie
**Date:** 2026-12-09
**Status:** Accepted
**Owner / reviewers:** John Xie; unassigned
**Classification / related PRD / sources:** public; FR-1 to FR-5; Taskade OpenAPI v1 and v2, hosted MCP tool list, MCP docs, webhooks guide
**Assumptions / unknowns / review / supersedes:** none beyond the sources; webhook redelivery schedule unknown; review on the next Taskade API change; none

## Context

Taskade has two API surfaces (REST v1 and the beta Action API v2) and a hosted MCP server whose tools reach further than the API (automation runs, automation edits, app files, app builds). A pack that mixes them without stating which surface owns which job would send users to calls that do not exist.

## Decision

We ship eight instruction-only skills in the shape of the existing SaaS packs. Each skill names the surface for each job: the Action API v2 for projects, tasks, agents, and webhooks, and the hosted MCP server for automations and Taskade Genesis apps. Each skill keeps approval boundaries before any write, credit spend, or automation run.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Mirror all 24 skills of the ClickUp pack | Several topics (enterprise RBAC, cost tuning, version migration) have no documented Taskade contract to ground them |
| Ship scripts or an SDK wrapper | The pack is guidance; scripts add an execution surface that the marketplace reviews separately |

## Consequences

**Positive:**

- Each fact cites a public source and a verification date.
- Users get approval gates before credit spend and automation runs.

**Negative / accepted tradeoffs:**

- The pack has 8 skills, fewer than the peer packs.
- Facts drift when Taskade changes the API; the contract test pins the facts most likely to drift.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| Read, Glob, Grep | Inspect the integration code, configuration names, and tests |
| WebFetch | Read the current Taskade docs and OpenAPI document |
| Write, Edit | Change integration code after the target and mode are confirmed |
