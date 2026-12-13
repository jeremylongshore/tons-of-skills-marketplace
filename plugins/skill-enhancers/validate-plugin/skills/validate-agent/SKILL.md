---
name: validate-agent
description: |
  Validate a Claude Code subagent file against Anthropic's sub-agents specification and the
  Tons of Skills house rules for agents, and say which of the two each finding belongs to.
  Checks required and banned fields, value ranges, fields Claude Code ignores on plugin
  agents, and whether the body calls tools the allowlist does not grant. Use when reviewing a
  contributor's agent, auditing a plugin's agents folder, or checking an agent before merge.
  Trigger with "/validate-agent", "validate this agent", "check this agent file",
  "audit agent frontmatter".
allowed-tools: Read, Glob, Bash(python3:*)
version: 1.10.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code. Needs Python 3 with pyyaml and a checkout of the marketplace repository.
tags: [validation, agents, plugin-quality]
user-invocable: true
argument-hint: '<agent.md | plugin-directory> [--strict]'
---

# Validate Agent

Check one subagent file, or every agent in a plugin, and report which findings stop Claude Code
from using the agent and which only fall short of the marketplace's house rules.

## Overview

Anthropic requires two fields on a subagent: `name` and `description`. The marketplace asks
for more, and for agents those house rules are errors at every tier.

| Layer             | Fields                                                                   | Who requires it  |
| ----------------- | ------------------------------------------------------------------------ | ---------------- |
| Spec              | `name`, `description`                                                    | Anthropic        |
| House floor       | `tools`, `model`, `color`, `version`, `author`, `tags`                   | this marketplace |
| House live set    | `disallowedTools`, `skills`, `background`                                | this marketplace |
| Standalone agents | `hooks`, `mcpServers`, `permissionMode` as well                          | this marketplace |

Three rules catch most real defects:

- **Plugin agents ignore four fields.** Claude Code drops `hooks`, `mcpServers`,
  `permissionMode` and `initialPrompt` on an agent that ships inside a plugin. Setting one
  there does nothing; the plugin's own hooks and MCP servers are the place for it.
- **String or list.** Anthropic accepts `tools` and `disallowedTools` as a comma-separated
  string or a list. The house form is the list. A first-party agent using the string form
  gets a house-rule error; a mirrored or outside agent does not.
- **The body must match the allowlist.** `tools` is an allowlist. An agent whose body calls
  `mcp__server__tool` without listing it is blocked at run time.

Every field, its type and its limits are in
[references/agent-fields.md](references/agent-fields.md).

## Prerequisites

- A checkout of the `jeremylongshore/claude-code-plugins` repository. Run from its root, or
  set `CCPI_VALIDATOR` to the full path of `scripts/validate-skills-schema.py`.
- Python 3 with `pyyaml`.

## Instructions

### Step 1: Find the agent files

Accept a single `agents/<name>.md` file, or a plugin directory. For a directory, list
`agents/*.md` with Glob and audit each file in turn. An agent with no leading `---`
frontmatter block cannot be validated: report that and move on.

### Step 2: Run the validator

```bash
VALIDATOR="${CCPI_VALIDATOR:-scripts/validate-skills-schema.py}"
AGENT="path/to/agents/my-agent.md"
python3 "$VALIDATOR" --agents-only --verbose "$AGENT"
```

The validator is the authority for every verdict in the report. It knows whether the file is
first-party, a mirror (a `.source.json` sits above it) or outside the repository, and applies
the string-or-list rule accordingly. Exit code 1 means it found errors.

### Step 3: Sort each finding

Use Read on the agent file, then place every line of validator output in one of three groups:

| Group            | Examples                                                                                  |
| ---------------- | ----------------------------------------------------------------------------------------- |
| Spec             | no frontmatter, YAML that does not parse, missing `name` or `description`, a value outside a field's allowed set, `autoCompactWindow` under 100000 |
| House rule       | missing floor or live-set field, a banned field, `disallowedTools` as a string on a first-party agent |
| Advisory         | a plugin agent setting one of the four ignored fields, a `:` in `name`, more than 32 preloaded skills, frontmatter over 64 KB, an unknown tool name |

### Step 4: Check the body against the allowlist

The validator already fails an agent whose body names a fully qualified `mcp__server__tool`
that `tools` does not list. Bodies often use the short name instead, which no script can
match with certainty. Read the body and, for each tool it tells the agent to call, confirm
the allowlist grants it. [references/body-allowlist-check.md](references/body-allowlist-check.md)
has a script that lists candidates and describes the three defect shapes.

### Step 5: Report

For an outside or mirrored agent, lead with both verdicts, for example "valid by Anthropic's
spec; below our house rules for agents (missing `color`, `version`, `tags`)". With
`--strict`, count advisories as failures.

## Output

```text
AGENT AUDIT: <file>   (first-party | mirror | outside)

Anthropic's spec:  PASSES | FAILS
  <spec findings>

House rules:       MEETS | BELOW
  <validator errors, verbatim>

Advisories:        <count>
  <ignored plugin-agent fields, size and count limits>

Body and allowlist:
  Declared MCP tools:      <list>
  Body calls not granted:  none | <tool> (blocked at run time)
  Granted but never used:  none | <tool>
```

The first line always names the file's ownership, because the string-or-list rule depends on
it. Validator lines are quoted verbatim so the author can search for them, and a body call the
allowlist does not grant is listed even when every frontmatter check passes.

## Error Handling

| Situation                               | What to do                                                                    |
| --------------------------------------- | ----------------------------------------------------------------------------- |
| File not found                          | Search `agents/*.md` with Glob; ask which file was meant                      |
| No frontmatter                          | Report as a spec failure; nothing else can be checked                         |
| YAML does not parse                     | Quote the parser's message and line                                           |
| Validator script not found              | Ask for a checkout of the marketplace repository or a `CCPI_VALIDATOR` path   |
| Only warnings                           | The agent passes; list the warnings as advisories                             |
| Agent is a mirror                       | Report the findings; the fix belongs in the agent's own repository            |
| A directory has files that are not agents | A `README.md` in `agents/` has no frontmatter; say so instead of failing it  |

## Examples

**One agent**

```text
/validate-agent plugins/productivity/my-plugin/agents/reviewer.md
```

**Every agent in a plugin**

```text
/validate-agent plugins/productivity/my-plugin
```

**An outside agent that uses the string form**

```text
/validate-agent ../their-plugin/agents/helper.md
```

`disallowedTools: Write, Edit` is reported as valid by the spec, with a note that the house
form is a list. It is not reported as an error.

## Resources

- [references/agent-fields.md](references/agent-fields.md): every field, type and limit
- [references/body-allowlist-check.md](references/body-allowlist-check.md): body and allowlist cross-check
- [Sub-agents](https://code.claude.com/docs/en/sub-agents): Anthropic's reference
- [Plugins reference: agents](https://code.claude.com/docs/en/plugins-reference#agents): what plugin agents ignore
- `/agent-creator` writes a new agent; `/validate-plugin` audits the whole plugin
