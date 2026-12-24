# Taskade Operator Skill Pack

**Eight Claude Code skills that connect code and agents to Taskade projects, AI agents, automations, and webhooks, with approval gates.**

## Problem

Taskade integrations fail on a few repeatable details: token handling, required task fields, Select option IDs, webhook signature checks, and the per-IP rate limit.

## Solution

The pack gives Claude Code the current Taskade contract for each job, numbered steps, approval boundaries, and error handling, grounded in the live OpenAPI document, the hosted MCP tool list, and the webhooks guide.

## W5

| | |
| --- | --- |
| **Who** | Developers and operators who connect systems or agents to Taskade |
| **What** | Auth, projects and tasks, AI agents, automations, apps, webhooks, rate limits, errors, deployment |
| **When** | When building, testing, or running a Taskade integration |
| **Where** | Claude Code, in the repository of the integration |
| **Why** | Each skill states what the API enforces, so fewer calls fail |

## Stack

| Layer | Choice |
| --- | --- |
| Skill runtime | Claude Code SKILL.md |
| External APIs | Taskade Action API v2, REST API v1, hosted Taskade MCP server |
| Scripts | none |

## Differentiators

1. Names which surface owns each job: the API for data and webhooks, the hosted MCP server for automations and apps.
2. Approval gates before AI credit spend, automation runs, and app file writes.
3. Examples that ran against a live test account on the verification date.
