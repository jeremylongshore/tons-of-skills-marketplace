# Agent frontmatter fields

Source: [Sub-agents](https://code.claude.com/docs/en/sub-agents) and
[Plugins reference](https://code.claude.com/docs/en/plugins-reference), read 2026-12-12. The
enforced list is `AGENT_FIELDS` in `scripts/validate-skills-schema.py` in the marketplace
repository; a test there fails when this page and that list differ.

## Fields Anthropic documents

| Field               | Type            | Allowed values and limits                                                       |
| ------------------- | --------------- | ------------------------------------------------------------------------------- |
| `name`              | string          | Required. Kebab-case; at most 256 characters; no `:`                            |
| `description`       | string          | Required. Tells the dispatcher when to use the agent                            |
| `tools`             | string or list  | Allowlist. Comma-separated string or list. Omitted means every tool             |
| `disallowedTools`   | string or list  | Denylist, applied after `tools`                                                 |
| `model`             | string          | `sonnet`, `haiku`, `opus`, `fable`, `inherit`, or a full model id               |
| `color`             | string          | `red`, `blue`, `green`, `yellow`, `purple`, `orange`, `pink`, `cyan`            |
| `skills`            | list            | Skills preloaded into the agent. More than 32 draws a warning                   |
| `background`        | boolean         | Run as a background agent                                                       |
| `effort`            | string          | `low`, `medium`, `high`, `xhigh`, `max`                                         |
| `maxTurns`          | integer         | Cap on agent turns                                                              |
| `memory`            | string          | `user`, `project`, `local`                                                      |
| `isolation`         | string          | `worktree`                                                                      |
| `permissionMode`    | string          | `default`, `acceptEdits`, `auto`, `dontAsk`, `bypassPermissions`, `plan`, `manual` |
| `hooks`             | object          | Hooks scoped to the agent                                                       |
| `mcpServers`        | object or list  | MCP servers scoped to the agent                                                 |
| `initialPrompt`     | string          | First turn submitted when the agent runs as the main session agent             |
| `autoCompactWindow` | integer         | Token count at which the agent compacts. 100000 or more                         |
| `omitClaudeMd`      | boolean         | Start the agent without the project instruction files                           |
| `experimental`      | object          | Container for fields whose shape may change                                     |

The whole frontmatter block is limited to 64 KB.

## Fields Claude Code ignores on plugin agents

`hooks`, `mcpServers`, `permissionMode`, `initialPrompt`. An agent file inside a plugin cannot
add hooks or MCP servers of its own; the plugin declares them. The validator warns when one of
the four is set on a plugin agent.

## House rules (this marketplace, not Anthropic)

| Rule                                                                          | Level                     |
| ----------------------------------------------------------------------------- | ------------------------- |
| `tools`, `model`, `color`, `version`, `author`, `tags` present                | error                     |
| `disallowedTools`, `skills`, `background` present, empty when unused          | error                     |
| `hooks`, `mcpServers`, `permissionMode` present on a standalone agent         | error                     |
| `tools` and `disallowedTools` written as a list                               | error on first-party agents only |
| None of `capabilities`, `expertise_level`, `activation_priority`, `activation_triggers`, `type`, `category`, `compatible-with`, `when_to_use` | error |
| Body names no `mcp__server__tool` that `tools` does not list                  | error                     |

`effort`, `maxTurns`, `memory`, `isolation`, `initialPrompt` and `experimental` have no empty
value, so house agents carry them as a commented block in the body instead of as empty fields.

An agent in a mirrored plugin (a `.source.json` sits above it) or outside the repository is
graded on the same rules, and its string-form tool lists are accepted, because that form is
valid by Anthropic's specification.
