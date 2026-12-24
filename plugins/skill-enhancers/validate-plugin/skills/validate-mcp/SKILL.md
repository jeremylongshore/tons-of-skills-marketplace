---
name: validate-mcp
description: |
  Validate the MCP server configuration a Claude Code plugin or project declares, in a
  .mcp.json file or an inline mcpServers block, against Anthropic's MCP reference. Checks the
  transport type and its required fields, entries Claude Code would drop at load time,
  reserved server names, field types and credentials written in plain text. Use when
  reviewing a contributor's MCP configuration, auditing a plugin before release, or finding
  out why a server does not appear. Trigger with "/validate-mcp", "validate this MCP config",
  "check .mcp.json", "why is my MCP server missing".
allowed-tools: Read, Glob, Bash(jq:*), Bash(claude:*)
version: 1.10.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code. Needs jq. The official check needs the claude CLI.
tags: [validation, mcp, plugin-quality]
user-invocable: true
argument-hint: '<.mcp.json | plugin.json | plugin-directory> [--strict]'
---

# Validate MCP

Check an MCP server configuration and report which entries Claude Code will drop, which will
load with a warning, and which hold credentials that should not be in the file.

## Overview

A plugin declares MCP servers in `.mcp.json` at its root, or under `mcpServers` in
`plugin.json`. Claude Code loads both together, and a manifest server replaces a `.mcp.json`
server of the same name. The `.mcp.json` file may wrap its servers in a top-level `mcpServers`
object or list them at the top level; both are valid.

| `type`                        | Required  | Also accepts                                          |
| ----------------------------- | --------- | ----------------------------------------------------- |
| omitted, or `stdio`           | `command` | `args` (list), `env` (object)                         |
| `http` (or `streamable-http`) | `url`     | `headers`, `headersHelper`, `oauth`, `timeout`, `alwaysLoad` |
| `sse` (deprecated)            | `url`     | the same fields as `http`                             |
| `ws`                          | `url`     | `headers`, `headersHelper`, `timeout`, `alwaysLoad`   |

Two rules cause most missing servers. An entry with a `url` and no `type` is read as a stdio
server and dropped, because it has no `command`. An entry with `"type": "sdk"` is skipped:
only an SDK host application can register one.

Authentication is part of the configuration: a remote server takes credentials through
`headers`, `headersHelper` or `oauth`, and a local server through `env`. Values belong in
environment variables or plugin `userConfig`, never in the file.
[references/mcp-rules.md](references/mcp-rules.md) lists the reserved names, the substitution
forms and what the official validator checks.

## Prerequisites

- `jq`.
- The `claude` CLI, for the official check in Step 5 when the target is a plugin.
- No repository checkout is needed: every other check runs on the file itself.

## Instructions

### Step 1: Find the configuration

Accept a `.mcp.json`, a `plugin.json`, or a plugin directory. For a directory, use Glob to
find `.mcp.json` and `.claude-plugin/plugin.json`, and audit each one that declares servers.
Use Read to see the file before judging it.

### Step 2: Check the JSON and find the server map

The server map is `.mcpServers` when that key holds an object, and the whole file otherwise.

```bash
MCP_FILE="${MCP_FILE:-path/to/.mcp.json}"
jq empty "$MCP_FILE" || echo "FAIL: not valid JSON"
jq -r '
  (if (.mcpServers | type) == "object" then .mcpServers else . end) as $servers |
  if ($servers | type) != "object" then "FAIL: the server map must be an object"
  else "servers: \($servers | keys | join(", "))" end
' "$MCP_FILE"
```

In a `plugin.json`, a `mcpServers` value that is a string or a list names other files or
bundles: follow each path and audit the file it points to.

### Step 3: Check each server's type and required fields

```bash
jq -r '
  (if (.mcpServers | type) == "object" then .mcpServers else . end) | to_entries[] |
  select(.value | type == "object") |
  [.key, (.value.type // ""), (.value.command // ""), (.value.url // "")] | join("|")
' "$MCP_FILE" | while IFS='|' read -r name kind command url; do
  case "$kind" in
    "")
      if [ -n "$url" ] && [ -z "$command" ]; then
        echo "FAIL $name: has a 'url' but no 'type'; Claude Code reads it as stdio and drops it. Add \"type\": \"http\", \"sse\" or \"ws\""
      elif [ -z "$command" ]; then
        echo "FAIL $name: a stdio server requires 'command'"
      fi
      ;;
    stdio) [ -n "$command" ] || echo "FAIL $name: a stdio server requires 'command'" ;;
    http | streamable-http | ws) [ -n "$url" ] || echo "FAIL $name: a $kind server requires 'url'" ;;
    sse)
      [ -n "$url" ] || echo "FAIL $name: an sse server requires 'url'"
      echo "WARN $name: the sse transport is deprecated; use http where the server supports it"
      ;;
    sdk) echo "FAIL $name: \"type\": \"sdk\" is skipped by Claude Code; only an SDK host can register one" ;;
    *) echo "FAIL $name: unknown type '$kind' (stdio, http, sse, ws)" ;;
  esac
done
```

### Step 4: Check names, field types and credentials

```bash
jq -r '
  ["workspace", "claude-in-chrome", "computer-use", "Claude Preview", "Claude Browser", "widgets"] as $reserved |
  (if (.mcpServers | type) == "object" then .mcpServers else . end) | to_entries[] |
  .key as $name | .value as $server |
  (if ($reserved | index($name)) then "FAIL \($name): the name is reserved by Claude Code" else empty end),
  (if ($server | type) != "object" then "FAIL \($name): the entry must be an object" else
    (if ($server | has("args")) and ($server.args | type) != "array" then "FAIL \($name): args must be a list" else empty end),
    (if ($server | has("env")) and ($server.env | type) != "object" then "FAIL \($name): env must be an object" else empty end),
    (if ($server | has("headers")) and ($server.headers | type) != "object" then "FAIL \($name): headers must be an object" else empty end),
    (($server.url // "") | if test("^(http|ws)://") and (test("^(http|ws)://(localhost|127\\.0\\.0\\.1|\\[::1\\])") | not)
       then "WARN \($name): unencrypted URL to a host that is not this machine" else empty end),
    ((($server.env // {}) | if type == "object" then . else {} end) + (($server.headers // {}) | if type == "object" then . else {} end)
      | to_entries[] | select(.value | type == "string")
      | select(.value | test("\\$\\{|^\\$[A-Za-z_]") | not)
      | select(.value | test("(?i)^(bearer |basic |sk-|ghp_|xox[a-z]-)|^[A-Za-z0-9_\\-]{24,}$"))
      | "WARN \($name): \(.key) looks like a credential written in the file; use an environment variable or userConfig")
  end)
' "$MCP_FILE"
```

A credential warning never prints the value. With `--strict`, count it as a failure.

### Step 5: Run the official check on a plugin

When the target sits inside a plugin, Anthropic's validator checks every server entry the
plugin declares and reports the ones Claude Code would drop:

```bash
claude plugin validate "path/to/plugin"
```

Its errors decide the result when they differ from the steps above.

### Step 6: Report

One line per server, then the verdict. With `--strict`, count WARN as FAIL.

## Output

```text
MCP AUDIT: <file>

JSON and server map:  PASS | FAIL
Servers:              <count>
  <name>  type=<stdio|http|sse|ws>   PASS | FAIL: <reason> | WARN: <reason>
Credentials:          none | <name>: <key> looks like a credential
Official validator:   passed | failed: <error> | not run

VERDICT: PASS | PASS WITH WARNINGS | FAIL (<count> blocking)
```

A FAIL is an entry Claude Code drops or refuses. A WARN loads, and names what to change.

## Error Handling

| Situation                                    | What to do                                                                    |
| -------------------------------------------- | ----------------------------------------------------------------------------- |
| File not found                               | Search with Glob for `.mcp.json`; ask which file was meant                    |
| Not valid JSON                               | Quote the `jq` message with its line; stop                                    |
| `mcpServers` is a path or a list of paths    | Audit each file it names; a `.mcpb` or `.dxt` bundle is outside this skill    |
| `mcpServers` is empty                        | Report "no servers declared"; that is not a failure                           |
| A value is a reference such as `${API_KEY}`  | Correct form; no credential warning                                           |
| The `claude` CLI is not installed            | Skip Step 5 and mark the official validator "not run"                         |
| The same server name in both files           | Note that the manifest entry replaces the `.mcp.json` entry                   |

## Examples

**A plugin's `.mcp.json`**

```text
/validate-mcp plugins/mcp/my-server/.mcp.json
```

**Servers declared inline in a manifest**

```text
/validate-mcp plugins/mcp/my-server/.claude-plugin/plugin.json
```

**A remote server that does not appear**

```text
/validate-mcp ../their-plugin
```

Typical finding: `FAIL api: has a 'url' but no 'type'; Claude Code reads it as stdio and drops it`.

## Resources

- [references/mcp-rules.md](references/mcp-rules.md): reserved names, substitutions, what the official validator checks
- [Claude Code MCP reference](https://code.claude.com/docs/en/mcp): transports, authentication, scopes
- [Plugins reference: MCP servers](https://code.claude.com/docs/en/plugins-reference#mcp-servers): the manifest key
- [Model Context Protocol specification](https://modelcontextprotocol.io/specification): the open protocol
- `/validate-plugin` audits the whole plugin and calls this skill for its servers
