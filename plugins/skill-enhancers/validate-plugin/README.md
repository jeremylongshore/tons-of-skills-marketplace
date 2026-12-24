# Validate Plugin

Audit a Claude Code plugin and get two separate answers: is it valid by Anthropic's
specification, and does it meet the Tons of Skills marketplace tier.

A plugin written only to Anthropic's specification is a valid plugin. The marketplace asks for
more (eight skill fields, a fixed agent field set, a 100-point rubric), and a plugin that
lacks those is below the marketplace tier, not broken. These skills keep the two results
apart so an outside author is never told their working plugin is invalid.

## Skills

| Skill                   | Audits                                                                 |
| ----------------------- | ---------------------------------------------------------------------- |
| `/validate-plugin`      | A whole plugin directory. Runs `claude plugin validate` first, then the marketplace validator, then hands each component to the skill below that owns it |
| `/validate-agent`       | A subagent file: required and banned fields, fields ignored on plugin agents, body calls the allowlist does not grant |
| `/validate-hook`        | Hook configuration: the wrapper, the 35 documented events, handler types and keys, conditional fields, matcher patterns |
| `/validate-mcp`         | MCP server configuration: transport types, entries Claude Code drops, reserved names, credentials written in the file |
| `/validate-marketplace` | A `marketplace.json` catalog: required fields, names, every source form, relative paths, versions set twice |

`/validate-skillmd`, which grades a single SKILL.md, ships in the `intent-labs-pack` plugin.

## Requirements

- `jq`, and Python 3 with `pyyaml`.
- The `claude` CLI, for the official check.
- `/validate-plugin` and `/validate-agent` call the marketplace validator, so they need a
  checkout of [the marketplace repository](https://github.com/jeremylongshore/claude-code-plugins).
  Run them from its root, or set `CCPI_VALIDATOR` to the path of
  `scripts/validate-skills-schema.py`. The hook, MCP and marketplace skills work on the file
  alone.

## Installation

```bash
/plugin install validate-plugin@claude-code-plugins-plus
```

## Usage

```text
/validate-plugin path/to/plugin
/validate-hook path/to/plugin/hooks/hooks.json
/validate-mcp path/to/plugin/.mcp.json
/validate-agent path/to/plugin/agents/reviewer.md
/validate-marketplace .claude-plugin/marketplace.json
```

## Where the rules come from

Anthropic's documentation decides what Claude Code accepts. The marketplace repository records
the page, capture date and content hash behind each rule in `scripts/spec-baseline.json`, and
a test fails when the lists in these skills and the validator's own lists differ.

## License

MIT
