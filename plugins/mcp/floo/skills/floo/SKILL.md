---
name: floo
description: |
  Ship and run production web apps on Floo through the Floo MCP server:
  create an app, deploy it, use managed Postgres, auth, scheduled jobs,
  file storage, secrets and env vars, and read logs. Use when the user
  asks to deploy on Floo, host an app on Floo, add a database or a cron
  job on Floo, or check a Floo app's logs or status. Trigger with
  "/floo", "deploy this on Floo", or "put this app on Floo".
allowed-tools:
  - Read
  - Bash(curl:*)
version: 0.1.0
author: Floo <https://getfloo.com>
license: MIT
compatibility: "Designed for Claude Code. Requires the Floo MCP server from this plugin's .mcp.json and a Floo account; key auth uses the FLOO_KEY environment variable."
argument-hint: "[create|deploy|logs|status]"
tags: [floo, mcp, hosting, postgres, deployment]
metadata:
  category: mcp
  mcp_url: https://api.getfloo.com/mcp
---

# floo

## Overview

Floo - build and run production web apps with your agent: hosting, Postgres,
auth, scheduled jobs and storage, managed through MCP. The Floo MCP server
at `https://api.getfloo.com/mcp` exposes 40 tools for the full app lifecycle,
so this skill is a workflow, not a wrapper: confirm what to ship, use the
Floo tools to ship it, then verify the result live before reporting it.

## Prerequisites

- The Floo plugin installed, so its `.mcp.json` loads the `floo` MCP server.
- A Floo account, authenticated one of two ways:
  - OAuth, handled by the harness, or
  - a Floo API key in the `FLOO_KEY` environment variable, sent as
    `Authorization: Bearer ${FLOO_KEY}`.
- A project in the working directory that is ready to run in production.

Never read the key into context, print it, or ask the user to paste it into
chat. If it is missing, ask them to set `FLOO_KEY` in their environment and
restart the session.

## Instructions

1. **Confirm the target.** Identify the app (existing Floo app or a new one)
   and what is changing: code deploy, schema change, env var, scheduled job,
   or storage. State the target back to the user before a production write.
2. **Inspect before writing.** Use the Floo MCP tools to list the account's
   apps and read the target app's current state (status, env, recent
   deploys) so the change builds on what is actually live.
3. **Make the change through the Floo tools.** Create the app if needed,
   set required env vars and secrets, apply Postgres schema changes, then
   deploy. Keep each step scoped to the confirmed target.
4. **Verify live.** Read the deploy result and the app logs, and check the
   live URL or the job's status. A queued or started deploy is not a
   finished deploy; report only the state the tools return.
5. **Report plainly.** Name the app, what changed, and the verified live
   state (URL, deploy status, or the log line that proves it works).

## Output

- The Floo app name and its live URL, when one exists.
- What was created or changed (deploy, table, env var, job, file).
- The verification evidence: deploy status and a log or response check.

## Error Handling

- **401 or authentication failure:** `FLOO_KEY` is missing, expired, or not
  set in the session environment. Ask the user to set it and restart; do not
  accept a key pasted into chat.
- **Server unreachable:** retry once, then report that
  `https://api.getfloo.com/mcp` could not be reached and stop; do not fall
  back to a different host.
- **Deploy failure:** read the build and runtime logs through the Floo
  tools, report the failing step and the log excerpt, and fix the local
  project before redeploying. Do not report the app as deployed.
- **Ambiguous app target:** if more than one app could match, list them and
  ask which one; never guess at a production target.

## Examples

- "Deploy this app on Floo" - confirm the app, deploy through the Floo MCP
  tools, then verify with logs and the live URL.
- "Add a Postgres table for orders on Floo" - inspect the app's database,
  apply the schema change, and confirm the table exists.
- "Why is my Floo app failing?" - read the recent deploys and logs first,
  name the failing step, then propose the fix.

## Resources

- Floo MCP guide: https://getfloo.com/docs/guides/mcp
- Floo: https://getfloo.com
- MCP server endpoint: https://api.getfloo.com/mcp (Streamable HTTP)
