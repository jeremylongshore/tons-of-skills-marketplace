# Files other agent hosts look for

Last reviewed 2026-05-08. Host conventions change; check each host's own documentation before
relying on a row. This page supports one optional check: when a plugin's README claims it
works in other agent hosts, are the files those hosts read actually present?

## Two layers

An MCP server is the portable part of a plugin: every MCP-aware host speaks the same
protocol. Everything else is per-host packaging, a small config or rules file in the place
that host looks.

## Where each host looks

| Host            | MCP configuration                                | Behaviour rules                        |
| --------------- | ------------------------------------------------ | -------------------------------------- |
| Claude Code     | `.mcp.json`, or `mcpServers` in `plugin.json`    | `skills/`, `agents/`, `hooks/`         |
| Cursor          | `.cursor/mcp.json`                               | `.cursor/rules/*.md` or `.cursorrules` |
| Windsurf        | `~/.codeium/windsurf/mcp_config.json`            | `.windsurf/rules/*.md` or `.windsurfrules` |
| Codex CLI       | `.codex/`                                        | `AGENTS.md`                            |
| Gemini CLI      | `~/.gemini/settings.json`                        | `GEMINI.md`                            |
| VS Code Copilot | editor MCP settings                              | `.github/copilot-instructions.md`      |

## Checking a claim

| README says                    | Look for                                                                   |
| ------------------------------ | -------------------------------------------------------------------------- |
| "Works with Claude Code"       | `.claude-plugin/plugin.json` and at least one component                    |
| "Works with Cursor"            | `.cursor/mcp.json`, or an install script that writes it                    |
| "Works with Windsurf"          | a rules file, or an install script that writes the MCP configuration       |
| "Works with Codex CLI"         | `AGENTS.md`, or a `.codex/` template                                       |
| "Works with Gemini CLI"        | `GEMINI.md`, or an install script that writes the settings                 |
| "Works with all agents"        | nothing verifiable; ask which hosts                                        |

A claim with no matching file and no install script is a note in the report: "the README
claims more hosts than the repository wires up". It is never a spec or marketplace finding.
Many plugins write host configuration from an install script at run time, which this check
cannot see.
