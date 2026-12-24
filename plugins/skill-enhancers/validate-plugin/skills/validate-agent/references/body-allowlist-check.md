# Body and allowlist cross-check

An agent's `tools` field is an allowlist. Claude Code blocks any tool the agent tries to call
that the list does not grant. The body and the list have to agree in both directions.

| Shape                                                    | Effect                                                         |
| -------------------------------------------------------- | -------------------------------------------------------------- |
| Body calls an MCP tool the allowlist does not grant      | The call is blocked at run time                                |
| Allowlist grants an MCP tool the body never uses         | Harmless, but the agent holds privilege it does not need       |
| Body describes handling for a tool it cannot call ("if the reservation fails, retry") | Dead instructions; the logic belongs to whatever does call the tool |

The marketplace validator fails the first shape when the body uses the fully qualified name
(`mcp__server__tool`). Bodies more often use the short name, which only a reader can judge.
This script lists the candidates.

## The script

### Step 1: List declared and mentioned tools

```bash
AGENT="${AGENT:-path/to/agents/my-agent.md}"
BODY=$(awk '/^---$/{c++; next} c>=2' "$AGENT")
FRONTMATTER=$(awk '/^---$/{c++; next} c==1' "$AGENT")

# MCP tools the allowlist grants (string form or list form)
DECLARED=$(printf '%s\n' "$FRONTMATTER" | grep -oE 'mcp__[A-Za-z0-9_-]+__[A-Za-z0-9_*-]+' | sort -u)

# Fully qualified MCP tools the body names
MENTIONED=$(printf '%s\n' "$BODY" | grep -oE 'mcp__[A-Za-z0-9_-]+__[A-Za-z0-9_-]+' | sort -u)

for tool in $MENTIONED; do
  server_wildcard="${tool%__*}__*"
  if ! printf '%s\n' "$DECLARED" | grep -qxF -e "$tool" -e "$server_wildcard"; then
    echo "BLOCK: body names $tool but the allowlist does not grant it"
  fi
done

for tool in $DECLARED; do
  case "$tool" in *'*') continue ;; esac
  short="${tool##*__}"
  if ! printf '%s\n' "$BODY" | grep -qF -e "$tool" -e "$short"; then
    echo "WARN: allowlist grants $tool but the body never mentions it"
  fi
done
```

A `BLOCK` line is a defect: add the tool to `tools`, or move the instruction to the skill or
agent that owns the call. A `WARN` line is a question for the author.

## Reading the body by hand

For each short tool name the body tells the agent to call, find the entry in `tools` that
grants it. A server wildcard, `mcp__server__*`, grants every tool on that server. If nothing
grants it, treat it exactly like a `BLOCK` line.
