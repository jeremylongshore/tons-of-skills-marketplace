# Taskade Operator Skill Pack

> 8 Claude Code skills for building, testing, and operating Taskade integrations: the Taskade API, the hosted Taskade MCP server, AI agents, automations, and signed webhooks.

Taskade is an AI-native workspace where Taskade Genesis turns one prompt into a live, hosted app with AI agents and automations. The pack is grounded in the live Taskade OpenAPI documents, the hosted MCP tool list, and the webhooks guide. Every skill states its authentication, plan, approval, redaction, failure, and verification boundaries.

**Links:** [Taskade developer docs](https://www.taskade.com/docs) · [API reference](https://www.taskade.com/api/documentation/v2) · [Hosted MCP server](https://www.taskade.com/docs/mcp) · [Webhooks guide](https://www.taskade.com/docs/guides/webhooks)

## Installation

```bash
/plugin install taskade-pack@claude-code-plugins-plus
```

## Current provider contract

- Personal access tokens start with `tskdp_` and go in `Authorization: Bearer`. User-facing apps use OAuth 2.0 Authorization Code.
- The Action API v2 (`https://www.taskade.com/api/v2`, beta) is RPC style: every operation is a `POST` with an `ok` envelope. REST API v1 (`https://www.taskade.com/api/v1`) is resource style. Plain API calls work on every plan.
- The rate limit is 40 requests per 60 seconds for each IP address, with `RateLimit-*` headers and `Retry-After` on `429`.
- Signed webhooks cover 6 events, sign `<timestamp>.<raw body>` with HMAC-SHA256 in `X-Taskade-Signature-V2`, and need the Pro plan or higher.
- The hosted Taskade MCP server (`https://www.taskade.com/mcp`) reaches workspaces on every plan, Free included, up to a daily number of MCP calls. It adds automation runs, automation edits, Taskade Genesis app files, and app builds. `promptAgent`, `run_flow`, and `build_app` spend AI credits or plan runs.

## Skills

| Skill | Operator outcome |
|---|---|
| `taskade-install-auth` | Configure a token, OAuth, or the hosted MCP server and verify the workspace boundary. |
| `taskade-hello-world` | Prove a minimal, read-only connection with zero writes. |
| `taskade-core-workflow-a` | Reconcile projects, tasks, and custom field values with source identity. |
| `taskade-core-workflow-b` | Manage AI agents and knowledge, automations, and Taskade Genesis apps with approval gates. |
| `taskade-webhooks-events` | Register, verify, deduplicate, and reconcile signed webhooks. |
| `taskade-rate-limits` | Size traffic from the per-IP budget and honor `Retry-After`. |
| `taskade-common-errors` | Classify validation, auth, plan, not-found, and throttling failures. |
| `taskade-deploy-integration` | Deploy with server-side secrets, a read-only canary, and rollback. |

The pack leaves out the ClickUp pack's topics that have no documented Taskade contract to ground them, such as enterprise RBAC, cost tuning, and version migration.

## Quality contract

Each `SKILL.md` carries marketplace metadata, tool discipline, a current-contract snapshot, numbered steps, approval boundaries, structured output, failure handling, and an official-source reference file. `tests/test_taskade_pack_contract.py` protects the provider facts most likely to drift.

## License

MIT
