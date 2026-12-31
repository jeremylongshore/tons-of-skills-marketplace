# ADR: rizamo, plain skills over a server the user adds

**Author:** Rizamo
**Date:** 2026-12-31
**Status:** Accepted
**Related records:** [PRD](PRD.md)

## Context

The skills need Rizamo's hosted MCP server, which can publish, reply and delete on real accounts. Whoever installs the plugin should know which server it talks to, and should see a prompt before anything changes.

## Decision

We ship three Markdown skills and nothing that runs. The user adds the server with one command and signs in through the browser. `allowed-tools` lists only Rizamo tools that read.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Bundle the server in `.mcp.json` | It would connect to a remote host without the user choosing it |
| Allow the writing tools too | Claude Code would stop asking before it publishes, replies or deletes |
| One large skill | Publishing, reporting and answering people need different rules, and each would load all of them |
| A script that calls the REST API | It would need a key on disk and Bash access, for the same result |

## Consequences

**Positive:**

- The plugin can be read in full in a few minutes.
- Every change on a real account keeps Claude Code's own prompt.

**Negative / accepted tradeoffs:**

- Setup takes one more command and a sign-in.
- The skills work only when the server is named `rizamo`.
- "Show it first" is an instruction, not something code enforces. A user who allows every tool loses the prompt.

## Tool-permission scope

All of these only read. The names carry the prefix `mcp__rizamo__`.

| Tools | Why they are needed |
| --- | --- |
| `list_profiles`, `list_accounts` | Find the brand and its accounts, in every skill |
| `get_queue`, `list_posts`, `list_network_posts`, `get_post`, `list_events` | See the posting times, what is planned, the brand's voice and what happened to a post |
| `validate_post` | Check a post without creating it |
| `get_tiktok_creator_info`, `list_pinterest_boards`, `list_discord_channels`, `list_slack_channels` | Offer the choices only the user can make |
| `get_billing` | Say what one more account costs before the user connects it |
| `get_analytics`, `list_post_performance`, `get_network_post`, `get_audience` | Write the report |
| `list_threads`, `get_thread`, `list_commented_posts`, `list_members` | Read the inbox and know who can answer |
