---
name: validate-hook
description: |
  Validate Claude Code hook configuration, in a plugin's hooks file, a settings file or an
  inline manifest block, against Anthropic's hooks reference. Checks the top-level wrapper,
  the 35 documented event names, the handler type and its required fields, undocumented
  handler keys, conditional fields and matcher patterns. Use when reviewing a contributor's
  hooks, auditing a plugin's hooks before release, or finding out why a hook never fires.
  Trigger with "/validate-hook", "validate this hook", "check hooks.json",
  "why does my hook not run".
allowed-tools: Read, Glob, Bash(jq:*), Bash(python3:*)
version: 1.10.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code. Needs jq and Python 3.
tags: [validation, hooks, plugin-quality]
user-invocable: true
argument-hint: '<hooks.json | settings.json | plugin-directory> [--strict]'
---

# Validate Hook

Check a hook configuration against Anthropic's hooks reference and report what Claude Code will
refuse, what it will silently ignore, and what is only worth a second look.

## Overview

Hooks are the component most likely to fail without a message. A misspelt event never fires,
and an unknown key on a handler does nothing, so a hook meant to enforce a policy can ship
switched off. This skill checks the shape Claude Code documents:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "./scripts/check.sh" }]
      }
    ]
  }
}
```

The three levels are the event, the matcher group, and the handler. Every handler needs a
`type`, and each type has required fields:

| `type`     | Required          | Also accepts                                                     |
| ---------- | ----------------- | ---------------------------------------------------------------- |
| `command`  | `command`         | `args`, `async`, `asyncRewake`, `shell`, `onFailure`             |
| `http`     | `url`             | `headers`, `allowedEnvVars`, `onFailure`                         |
| `mcp_tool` | `server`, `tool`  | `input`, `onFailure`                                             |
| `prompt`   | `prompt`          | `model`, `continueOnBlock`                                       |
| `agent`    | `prompt`          | `model`, `continueOnBlock`                                       |

All types accept `if`, `timeout`, `statusMessage` and `once`. That makes 20 documented handler
keys. The event list and the rules for each conditional field are in
[references/hook-rules.md](references/hook-rules.md).

Findings fall into three levels. **FAIL** is something Claude Code refuses or a handler that
cannot run. **WARN** is something Claude Code ignores, such as an undocumented event or key.
**NOTE** is advice.

## Prerequisites

- `jq`, and Python 3 for the pattern check.
- No repository checkout is needed: every check runs on the file itself. Inside the
  marketplace repository, `/validate-plugin` runs the same event and key checks through
  `scripts/validate-skills-schema.py`.

## Instructions

### Step 1: Find the configuration

Accept a hooks file, a `settings.json`, a `plugin.json` with an inline `hooks` object, or a
plugin directory. For a directory, use Glob to look for `hooks/hooks.json` first, then
a `hooks` key in `.claude-plugin/plugin.json`. In all three files the event map sits under the
top-level `hooks` key. Use Read to see the file before judging it.

### Step 2: Check the JSON and the wrapper

```bash
HOOKS_FILE="${HOOKS_FILE:-path/to/hooks/hooks.json}"
jq empty "$HOOKS_FILE" || echo "FAIL: not valid JSON"
jq -r '
  if (.hooks | type) == "object" then empty
  elif (keys | map(test("^(Pre|Post|Session|Stop|Subagent|User|Notification|Permission)")) | any)
    then "FAIL: the event map is not wrapped in a top-level \"hooks\" object; Claude Code does not load this file"
  else "FAIL: no top-level \"hooks\" object" end
' "$HOOKS_FILE"
```

### Step 3: Check the event names

```bash
EVENTS="SessionStart Setup InstructionsLoaded UserPromptSubmit UserPromptExpansion PreSkillShellCommand MessageDisplay PreToolUse PermissionRequest PostToolUse PostToolUseFailure PostToolBatch PermissionDenied Notification SubagentStart SubagentStop TaskCreated TaskCompleted Stop StopFailure Interrupt TeammateIdle ConfigChange CwdChanged DirectoryAdded FileChanged WorktreeCreate WorktreeRemove PreCompact PostCompact PreModelSwitch PostModelSwitch SessionEnd Elicitation ElicitationResult"
jq -r '.hooks | keys[]' "$HOOKS_FILE" | while read -r event; do
  case " $EVENTS " in
    *" $event "*) ;;
    *) echo "WARN $event: not a documented hook event; a hook under it never fires" ;;
  esac
done
```

### Step 4: Check each matcher group

```bash
jq -r '
  .hooks | to_entries[] | .key as $event | (.value | arrays | to_entries[]) | select(.value | type == "object") |
  [$event, (.key | tostring), (.value.hooks | type), ((.value.hooks | length?) // 0 | tostring)] | join("|")
' "$HOOKS_FILE" | while IFS='|' read -r event index kind count; do
  if [ "$kind" != "array" ]; then
    echo "FAIL $event[$index]: 'hooks' must be an array, got $kind"
  elif [ "$count" -eq 0 ]; then
    echo "WARN $event[$index]: 'hooks' array is empty"
  fi
done
```

### Step 5: Check each handler's type and required fields

```bash
jq -r '
  .hooks | to_entries[] | .key as $event | (.value | arrays | .[] | objects) | (.hooks | arrays | .[] | objects) |
  [$event, (.type // ""), (.command // ""), (.url // ""), (.server // ""), (.tool // ""), (.prompt // "")] | join("|")
' "$HOOKS_FILE" | while IFS='|' read -r event kind command url server tool prompt; do
  case "$kind" in
    "") echo "FAIL $event: handler has no 'type' (command, http, mcp_tool, prompt or agent)" ;;
    command) [ -n "$command" ] || echo "FAIL $event: command-type handler requires 'command'" ;;
    http) [ -n "$url" ] || echo "FAIL $event: http-type handler requires 'url'" ;;
    mcp_tool) { [ -n "$server" ] && [ -n "$tool" ]; } || echo "FAIL $event: mcp_tool-type handler requires 'server' + 'tool'" ;;
    prompt | agent) [ -n "$prompt" ] || echo "FAIL $event: $kind-type handler requires 'prompt'" ;;
    *) echo "FAIL $event: unknown handler type '$kind' (allowed: command, http, mcp_tool, prompt, agent)" ;;
  esac
done
```

### Step 6: Check for undocumented handler keys

```bash
jq -r '
  ["type","if","timeout","statusMessage","once","command","args","async","asyncRewake","shell",
   "onFailure","url","headers","allowedEnvVars","server","tool","input","prompt","model",
   "continueOnBlock"] as $known |
  .hooks | to_entries[] | .key as $event | (.value | arrays | .[] | objects) | (.hooks | arrays | .[] | objects) |
  (keys - $known)[] | "WARN \($event): handler key \"\(.)\" is not documented; Claude Code ignores it"
' "$HOOKS_FILE"
```

A key such as `enabled`, `blocking` or `description` on a handler changes nothing. A hook
marked `"enabled": false` still runs.

### Step 7: Conditional fields, patterns and scripts

Run the checks in [references/hook-rules.md](references/hook-rules.md) for `if`, `args`,
`once`, `onFailure`, `continueOnBlock`, matcher patterns and `${user_config.*}` in shell-form
commands. They are separate because each has its own placement rule.

### Step 8: Report

Give the verdict and every finding with its event name. With `--strict`, count WARN as FAIL.

## Output

```text
HOOKS AUDIT: <file>

JSON and wrapper:     PASS | FAIL
Events:               <count> declared, <count> not documented
Handlers:             <count> checked
  <event>[<group>] type=<type>   PASS | FAIL: <reason>
Undocumented keys:    none | <event>: <key>
Conditional fields:   <findings from the reference checks>
Matcher patterns:     <count> ok, <count> do not compile

VERDICT: PASS | PASS WITH WARNINGS | FAIL (<count> blocking)
```

FAIL lines are things Claude Code refuses or a handler that cannot run. WARN lines are things
it ignores. The report names which is which, because a WARN on a policy hook can matter more
than a FAIL: the hook the author relies on is not running.

## Error Handling

| Situation                                     | What to do                                                                  |
| --------------------------------------------- | --------------------------------------------------------------------------- |
| File not found                                | Search for `hooks/hooks.json` with Glob; ask which file was meant           |
| Not valid JSON                                | Quote the `jq` message with its line; stop                                  |
| Event map at the top level, no `hooks` key    | FAIL: Claude Code does not load the file. Show the wrapped form             |
| Hooks declared in skill or agent frontmatter  | Convert the YAML block to JSON, wrap it in `{"hooks": ...}`, then run the steps |
| A handler's script is not on disk             | Skip the script checks for it and say so                                    |
| Both a hooks file and inline manifest hooks   | Audit both; Claude Code loads them together                                 |
| An event newer than this skill's list         | Check the live hooks reference before calling it undocumented               |

## Examples

**A plugin's hooks file**

```text
/validate-hook plugins/devops/my-plugin/hooks/hooks.json
```

**A plugin directory**

```text
/validate-hook plugins/devops/my-plugin
```

**A hook that never fires**

```text
/validate-hook ../their-plugin/hooks/hooks.json
```

Typical finding: `WARN PreToolUsed: not a documented hook event; a hook under it never fires`.

## Resources

- [references/hook-rules.md](references/hook-rules.md): events, conditional fields and the remaining checks
- [Hooks reference](https://code.claude.com/docs/en/hooks): events, handler fields, exit codes
- [Hooks guide](https://code.claude.com/docs/en/hooks-guide): worked examples, the `if` field
- `/validate-plugin` audits the whole plugin and calls this skill for its hooks
