# Floo

Build and run production web apps with your agent, through the remote
[Floo](https://getfloo.com) MCP server.

Floo lets an agent ship the software a business runs on: hosting, managed
Postgres, auth for people and agents, scheduled jobs, file storage, secrets
and env vars, and logs, all managed through MCP. This plugin wires that
server into Claude Code and ships one skill, `/floo`, for creating,
deploying, and operating an app on Floo.

## Installation

```bash
/plugin marketplace add jeremylongshore/tons-of-skills-marketplace
/plugin install floo@claude-code-plugins-plus
```

## Configuration

The plugin's `.mcp.json` registers one remote server:

| Field   | Value                          |
| ------- | ------------------------------ |
| Type    | HTTP (Streamable HTTP)         |
| URL     | `https://api.getfloo.com/mcp`  |
| Auth    | OAuth, or a Bearer Floo API key |

For key auth, set your Floo API key in the environment before starting
Claude Code:

```bash
export FLOO_KEY=<your Floo API key>
```

The `.mcp.json` sends it as `Authorization: Bearer ${FLOO_KEY}`. Never commit
the key or paste it into chat. Docs: https://getfloo.com/docs/guides/mcp

Floo offers a 7-day free trial.

## Usage

Ask Claude Code to build or run something on Floo, for example:

- "Create a Floo app for this project and deploy it."
- "Add a Postgres table for orders and run the migration on Floo."
- "Show the production logs for my Floo app."
- "Schedule a nightly job on Floo to sync the inventory."

The bundled `floo` skill covers the workflow: confirm the app, make the
change locally, deploy through the Floo MCP tools, then verify with logs
and the live URL before reporting success.

## What's in the plugin

- `.mcp.json` - the remote Floo MCP server (40 tools).
- `skills/floo/SKILL.md` - the `/floo` skill for shipping and running apps.

## License

MIT
