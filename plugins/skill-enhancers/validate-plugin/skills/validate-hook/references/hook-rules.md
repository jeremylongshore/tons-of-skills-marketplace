# Hook rules and the remaining checks

Source: [Hooks reference](https://code.claude.com/docs/en/hooks) and
[Hooks guide](https://code.claude.com/docs/en/hooks-guide), read 2026-12-12. In the
marketplace repository the same lists live in `scripts/validate-skills-schema.py` as
`HOOK_EVENTS` and `HOOK_HANDLER_FIELDS`, and a test fails when this skill and those lists
differ.

## The 35 events

| Group        | Events                                                                                           |
| ------------ | ------------------------------------------------------------------------------------------------ |
| Session      | `SessionStart`, `Setup`, `InstructionsLoaded`, `SessionEnd`                                      |
| Prompt       | `UserPromptSubmit`, `UserPromptExpansion`, `PreSkillShellCommand`, `MessageDisplay`              |
| Tools        | `PreToolUse`, `PermissionRequest`, `PostToolUse`, `PostToolUseFailure`, `PostToolBatch`, `PermissionDenied` |
| Turn         | `Notification`, `Stop`, `StopFailure`, `Interrupt`                                               |
| Agents       | `SubagentStart`, `SubagentStop`, `TaskCreated`, `TaskCompleted`, `TeammateIdle`                  |
| Environment  | `ConfigChange`, `CwdChanged`, `DirectoryAdded`, `FileChanged`, `WorktreeCreate`, `WorktreeRemove` |
| Context      | `PreCompact`, `PostCompact`, `PreModelSwitch`, `PostModelSwitch`                                 |
| MCP          | `Elicitation`, `ElicitationResult`                                                               |

Event names are case-sensitive. An event outside this list is not an error to Claude Code; it
simply never fires.

## Conditional fields

| Field             | Rule                                                                                                   |
| ----------------- | ------------------------------------------------------------------------------------------------------ |
| `if`              | One permission rule, such as `Bash(git *)`. Evaluated only on `PreToolUse`, `PostToolUse`, `PostToolUseFailure`, `PermissionRequest`, `PermissionDenied` and `PreSkillShellCommand`. On any other event the handler does not run |
| `args`            | List of strings. With it, `command` is an executable spawned directly, with no shell. `command` is still required |
| `once`            | Honoured only for hooks declared in skill frontmatter. Ignored in settings files, hooks files and agent frontmatter |
| `onFailure`       | `continue` or `block`. On `command`, `http` and `mcp_tool` handlers                                     |
| `continueOnBlock` | Boolean, on `prompt` and `agent` handlers                                                              |
| `async`, `asyncRewake` | Booleans, on `command` handlers. Ignored on `Interrupt`                                           |
| `shell`           | `bash` or `powershell`, on `command` handlers                                                          |

A shell-form command (no `args`) that references `${user_config.*}` fails instead of running.
Use the exec form, or the `CLAUDE_PLUGIN_OPTION_<KEY>` environment variable.

## Matcher patterns

A matcher made only of letters, digits, `_`, `-`, spaces, `,` and `|` is an exact name or a
list of exact names. Anything else is a JavaScript regular expression, unanchored: `Edit.*`
also matches `NotebookEdit`. An omitted matcher, `""` and `"*"` match everything.

## The checks

Each block reads `$HOOKS_FILE`, the same variable the skill's steps use.

### Check: if

```bash
TOOL_EVENTS="PreToolUse PostToolUse PostToolUseFailure PermissionRequest PermissionDenied PreSkillShellCommand"
jq -r '
  .hooks | to_entries[] | .key as $event | (.value | arrays | .[] | objects) | (.hooks | arrays | .[] | objects) |
  select(has("if")) | "\($event)|\(.if)"
' "$HOOKS_FILE" | while IFS='|' read -r event rule; do
  printf '%s\n' "$rule" | grep -qE '^[A-Za-z_][A-Za-z0-9_]*(\(.*\))?$' ||
    echo "FAIL $event: 'if' value '$rule' is not a permission rule (expected Tool or Tool(pattern))"
  case " $TOOL_EVENTS " in
    *" $event "*) ;;
    *) echo "FAIL $event: 'if' is only evaluated on tool events; on $event this handler never runs" ;;
  esac
done
```

### Check: args

```bash
jq -r '
  .hooks | to_entries[] | .key as $event | (.value | arrays | .[] | objects) | (.hooks | arrays | .[] | objects) |
  select(has("args")) |
  [$event, (.args | type), ((.args | if type == "array" then all(type == "string") else false end) | tostring), (has("command") | tostring)] | join("|")
' "$HOOKS_FILE" | while IFS='|' read -r event kind strings has_command; do
  if [ "$kind" != "array" ]; then
    echo "FAIL $event: 'args' must be a list of strings, got $kind"
  elif [ "$strings" != "true" ]; then
    echo "FAIL $event: every 'args' element must be a string"
  fi
  [ "$has_command" = "true" ] || echo "FAIL $event: 'args' needs 'command', the executable to spawn"
done
```

### Check: typed fields

```bash
jq -r '
  .hooks | to_entries[] | .key as $event | (.value | arrays | .[] | objects) | (.hooks | arrays | .[] | objects) |
  (if has("onFailure") and (.onFailure | IN("continue", "block") | not)
     then "FAIL \($event): \"onFailure\" must be \"continue\" or \"block\"" else empty end),
  (if has("continueOnBlock") and (.continueOnBlock | type) != "boolean"
     then "FAIL \($event): \"continueOnBlock\" must be a boolean" else empty end),
  (if has("continueOnBlock") and ((.type // "") | IN("prompt", "agent") | not)
     then "WARN \($event): \"continueOnBlock\" is documented for prompt and agent handlers only" else empty end),
  (if has("once")
     then "NOTE \($event): \"once\" is honoured only in skill frontmatter; ignored in a hooks or settings file" else empty end),
  (if (.type // "") == "command" and (has("args") | not) and ((.command // "") | contains("${user_config."))
     then "FAIL \($event): a shell-form command cannot use ${user_config.*}; use args or CLAUDE_PLUGIN_OPTION_<KEY>" else empty end)
' "$HOOKS_FILE"
```

### Check: matcher patterns

Python's regular expressions are close to JavaScript's but not identical, so a pattern this
check rejects is worth testing in Claude Code before calling it broken.

```bash
jq -r '
  .hooks | to_entries[] | (.value | arrays | .[] | objects) | (.matcher // "") | strings |
  select(test("^[A-Za-z0-9_, |-]*$") | not) | select(. != "*")
' "$HOOKS_FILE" | while read -r pattern; do
  python3 -c 'import re, sys; re.compile(sys.argv[1])' "$pattern" 2>/dev/null ||
    echo "WARN: matcher '$pattern' does not compile as a regular expression"
done
```

## Reading the hook scripts

Two things no script can decide, worth a look when a handler runs a file in the plugin:

- A `PreToolUse` command that exits with code 2 blocks the tool call. The script should say
  so near the top, and the README should tell users what it blocks.
- A hook that enforces a policy lets everything through when it fails to start, unless the
  handler sets `"onFailure": "block"`.
