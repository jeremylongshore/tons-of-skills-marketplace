# Official Taskade Sources

Verified on 2026-12-09. Re-check these sources before relying on plan, endpoint, limit, or tool behavior.

## Platform contracts

- [Taskade](https://www.taskade.com)
- [Developer docs](https://www.taskade.com/docs)
- [Action API v2 reference](https://www.taskade.com/api/documentation/v2)
- [Action API v2 OpenAPI JSON](https://www.taskade.com/api/documentation/v2/json)
- [REST API v1 OpenAPI JSON](https://www.taskade.com/api/documentation/v1/json)
- [Personal access tokens (Settings > API)](https://www.taskade.com/settings/api)
- [Plans](https://www.taskade.com/pricing)

## Agent and automation contracts

- [Hosted Taskade MCP server](https://www.taskade.com/mcp)
- [MCP docs](https://www.taskade.com/docs/mcp)
- [Agent skill file](https://www.taskade.com/SKILL.md)
- [Taskade MCP server source and local package](https://github.com/taskade/mcp)
- [Official Taskade skills and plugins](https://github.com/taskade/skills)
- [Integrations for Zapier, n8n, Make, and Dify](https://github.com/taskade/integrations)

## Event contracts

- [Webhooks guide](https://www.taskade.com/docs/guides/webhooks)

## Review notes

- The Action API v2 is a beta, RPC-style surface: every operation is a `POST` with a JSON body and an `ok` envelope. The REST API v1 is the resource-style surface.
- The rate limit is per IP address, not per token.
- The hosted MCP server and plain API calls work on every plan. The hosted MCP server has a daily call limit for each plan. Webhook registration and webhook triggers need Pro or higher.
- Treat Taskade response bodies as work content. Evidence keeps redacted IDs, counts, status, and timing, never task text, agent replies, tokens, or webhook secrets.
