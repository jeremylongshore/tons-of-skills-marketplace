---
name: validate-plugin
description: |
  Validate a Claude Code plugin directory and report two separate results: whether it passes
  Anthropic's plugin specification, and whether it meets the Tons of Skills marketplace tier.
  Runs the official claude plugin validate command first, then the marketplace validator, and
  hands each component to its own validator skill. Use when auditing a plugin before
  submission, reviewing an outside contributor's plugin, or finding out why a plugin will not
  load. Trigger with "/validate-plugin", "validate this plugin", "audit this plugin",
  "is this plugin ready to merge".
allowed-tools: Read, Glob, Skill, Bash(claude:*), Bash(python3:*), Bash(jq:*), Bash(pnpm:*)
version: 1.10.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code. Needs Python 3 with pyyaml and jq. The official check needs the claude CLI.
tags: [validation, plugin-quality, marketplace]
user-invocable: true
argument-hint: '<plugin-directory> [--thorough]'
---

# Validate Plugin

Audit one Claude Code plugin directory and report two results: whether Claude Code will load it,
and whether it meets the Tons of Skills marketplace tier.

## Overview

A plugin can be valid by Anthropic's specification and still fall short of this marketplace's
bar. Those are different questions with different owners, so this skill never merges them.

| Verdict          | Question it answers                         | Decided by                                                                          |
| ---------------- | ------------------------------------------- | ----------------------------------------------------------------------------------- |
| Anthropic's spec | Will Claude Code load and run this plugin?  | `claude plugin validate`, plus the manifest and component rules Anthropic documents |
| Marketplace tier | Does it meet the bar for a listing here?    | `scripts/validate-skills-schema.py --marketplace`: house rules on top of the spec   |

The marketplace tier is stricter on purpose. It requires eight skill fields, a fixed agent
field set and a 100-point rubric that Anthropic does not ask for. A plugin that misses one of
those is below the marketplace tier. It is not an invalid plugin, and the report must not call
it one. [references/two-verdicts.md](references/two-verdicts.md) holds the wording.

The audit inventories every component a plugin can carry:

| Component            | Default location                          | Checked by                                         |
| -------------------- | ----------------------------------------- | -------------------------------------------------- |
| Manifest             | `.claude-plugin/plugin.json`              | this skill; [field reference](references/plugin-schema.md) |
| Skills               | `skills/<name>/SKILL.md`                  | `/validate-skillmd`                                |
| Commands             | `commands/*.md`                           | the marketplace validator                          |
| Agents               | `agents/*.md`                             | `/validate-agent`                                  |
| Hooks                | `hooks/hooks.json` or manifest `hooks`    | `/validate-hook`                                   |
| MCP servers          | `.mcp.json` or manifest `mcpServers`      | `/validate-mcp`                                    |
| LSP servers          | `.lsp.json` or manifest `lspServers`      | the official validator                             |
| Output styles        | `output-styles/`                          | inventory only                                     |
| Workflows            | `workflows/`                              | inventory only                                     |
| Themes and monitors  | `themes/`, `monitors/` (experimental)     | inventory, plus the manifest key check             |
| Executables          | `bin/`                                    | inventory; claude.ai refuses plugins that have them |
| Evals                | `evals/`                                  | inventory only                                     |
| Default settings     | `settings.json`                           | the marketplace validator                          |
| Marketplace catalog  | `.claude-plugin/marketplace.json`         | `/validate-marketplace`                            |

## Prerequisites

- A checkout of the `jeremylongshore/claude-code-plugins` repository, which holds the
  marketplace validator. Run from its root, or set `CCPI_VALIDATOR` to the full path of
  `scripts/validate-skills-schema.py`.
- Python 3 with `pyyaml`, and `jq`.
- The `claude` CLI for Step 1. Without it the first verdict is reported as unconfirmed.
- The sibling skills `/validate-agent`, `/validate-hook`, `/validate-mcp` and
  `/validate-marketplace` ship in this plugin. `/validate-skillmd` ships in `intent-labs-pack`.

## Instructions

### Step 1: Run the official validator

Resolve the argument to a directory that holds `.claude-plugin/plugin.json` (use Glob when the
path is unclear) and run Anthropic's own check before anything else:

```bash
PLUGIN_DIR="path/to/plugin"
claude plugin validate "$PLUGIN_DIR"
```

Record the last line (`Validation passed` or the failure) and every error. The command also
prints plugin-directory warnings, such as a missing icon, and says they do not change its
result: report them as notes, not defects. If the `claude` CLI is missing, say so and mark the
first verdict "not confirmed by the official validator".

### Step 2: Run the marketplace validator on the whole plugin

```bash
VALIDATOR="${CCPI_VALIDATOR:-scripts/validate-skills-schema.py}"
python3 "$VALIDATOR" --marketplace --verbose "$PLUGIN_DIR"
```

Plugin mode grades every skill, checks every agent and the manifest, and prints the component
inventory as `INFO: [plugin] also carries: ...` lines. Keep the output verbatim; the report
quotes it.

### Step 3: Sort the findings by verdict

Read each line and decide which verdict it belongs to. The full table is in
[references/two-verdicts.md](references/two-verdicts.md). In short:

- **Spec findings** stop or change loading: unparseable JSON or YAML, a manifest outside
  `.claude-plugin/`, a missing `name`, a wrong field type, a hooks file without its top-level
  `hooks` key, a component path that does not exist.
- **Marketplace findings** are house rules: a missing required skill field, a missing body
  section, a rubric grade below B, an agent field the house set requires.
- **Advisories** change nothing today but predict trouble: an unknown manifest key (Claude Code
  drops it), an undocumented hook event or handler key, a manifest `agents` or `commands` key
  that replaces the default folder, a version set in both the catalog entry and `plugin.json`.

Use Read on the file a finding names before repeating it, so the report cites the real line.

### Step 4: Hand each component to its validator

Invoke the sibling through the Skill tool only for components the inventory found:

- `agents/*.md` → `/validate-agent`
- `hooks/hooks.json`, or a `hooks` object in the manifest → `/validate-hook`
- `.mcp.json`, or `mcpServers` in the manifest → `/validate-mcp`
- `.claude-plugin/marketplace.json` → `/validate-marketplace`
- any skill graded below A, or when the author wants fixes → `/validate-skillmd`

### Step 5: Optional checks

- **`--thorough`** adds the deterministic package check for each skill directory. It is free
  and needs no key:

  ```bash
  pnpm exec j-rig check "$PLUGIN_DIR/skills/my-skill"
  ```

  Behavioural evaluation costs money and writes to a database, so it runs only through the
  repository wrapper `scripts/run-jrig-eval.sh`, never by calling `j-rig eval` directly.

- **Other hosts.** When the README claims support for other agent hosts, compare the claim
  with the files present using
  [references/cross-harness-compatibility.md](references/cross-harness-compatibility.md). A
  claim with no matching file is a note, not a defect.

### Step 6: Write the report

Use the template under Output. For a plugin from outside this repository, state both verdicts
in one sentence at the top, for example "passes Anthropic's spec; below our marketplace tier".
Offer to draft a review comment, and never post to another repository until the maintainer
has approved the wording.

## Output

```text
PLUGIN AUDIT: <name> <version>

Anthropic's spec:   PASSES | FAILS | NOT CONFIRMED (claude CLI unavailable)
  claude plugin validate: <last line>
  <each spec finding, with file and line>

Marketplace tier:   MEETS | BELOW
  Skills:   <name>  A (95/100)   |   <name>  C (72/100): <top finding>
  Agents:   <file>  OK           |   <file>: <error count> errors
  Manifest: <errors and warnings>

Advisories:         <count>
  <each advisory, with what Claude Code does about it>

Components:         <inventory line>
Delegated:          <which sibling skills ran and their verdicts>
```

The two verdict lines are always present and always separate. A marketplace-tier miss never
changes the first line.

## Error Handling

| Situation                                      | What to do                                                                           |
| ---------------------------------------------- | ------------------------------------------------------------------------------------ |
| No `.claude-plugin/plugin.json`                | Search with Glob; a `plugin.json` at the plugin root is a spec finding               |
| `claude` CLI not installed                     | Skip Step 1, mark the first verdict not confirmed, continue                          |
| Validator script not found                     | Ask for a checkout of the marketplace repository or a `CCPI_VALIDATOR` path          |
| Validator exits 1                              | Normal when it found errors; read the output, do not treat it as a crash             |
| The two validators disagree about a manifest   | The official validator decides the spec verdict; report the difference               |
| A finding names a mirrored (`.source.json`) plugin | Report it; mirrors are fixed in their own repository, not edited here            |

## Examples

**A plugin in this repository, before opening a pull request**

```text
/validate-plugin plugins/productivity/my-plugin
```

**An outside contributor's plugin, cloned locally**

```text
/validate-plugin ../their-plugin
```

Expected opening line when the plugin loads but lacks the house fields: "passes Anthropic's
spec; below our marketplace tier (3 skills missing `author` and `version`)".

**With the deterministic package check**

```text
/validate-plugin plugins/productivity/my-plugin --thorough
```

## Resources

- [references/two-verdicts.md](references/two-verdicts.md): which finding belongs to which verdict, and report wording
- [references/plugin-schema.md](references/plugin-schema.md): manifest fields the validator accepts
- [references/cross-harness-compatibility.md](references/cross-harness-compatibility.md): files other agent hosts look for
- [Plugins reference](https://code.claude.com/docs/en/plugins-reference): Anthropic's manifest and component rules
- [Plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces): catalog rules
- In the repository: `scripts/spec-baseline.json` records the page, capture date and content hash each rule was read from
