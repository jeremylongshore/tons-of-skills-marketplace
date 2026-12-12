# MCP configuration rules

Source: [Claude Code MCP reference](https://code.claude.com/docs/en/mcp) and
[Plugins reference](https://code.claude.com/docs/en/plugins-reference), read 2026-12-12. In
the marketplace repository, `scripts/validate-skills-schema.py` and
`scripts/validate-mcp-config.mjs` carry the same rules.

## Where a plugin declares servers

| Place                        | Form                                                                        |
| ---------------------------- | --------------------------------------------------------------------------- |
| `.mcp.json` at the plugin root | Servers under a top-level `mcpServers` object, or directly at the top level |
| `mcpServers` in `plugin.json` | An inline server map, a path to a JSON file, a `.mcpb` or `.dxt` bundle, or a list of those |

Both are loaded. A server declared later replaces an earlier one of the same name, so a
manifest server wins over a `.mcp.json` server.

## Reserved server names

Claude Code reserves the names of its built-in servers, including `workspace`,
`claude-in-chrome`, `computer-use`, `Claude Preview`, `Claude Browser` and `widgets`. A
configured server with one of these names is not loaded.

## Placeholders

| Placeholder                   | Resolves to                                             |
| ----------------------------- | ------------------------------------------------------- |
| `${CLAUDE_PLUGIN_ROOT}`       | The plugin's installation directory                     |
| `${CLAUDE_PLUGIN_DATA}`       | The plugin's persistent data directory                  |
| `${CLAUDE_PROJECT_DIR}`       | The project root                                        |
| `${user_config.KEY}`          | A value the user gave when enabling the plugin          |
| `${VAR}` or `${VAR:-default}` | An environment variable, with an optional default       |

Path placeholders are substituted in `command`, `args` and `env` of a stdio server, and in
`url`, `headers` and `headersHelper` of a remote one. A `headersHelper` cannot use
`${user_config.*}`, because it runs through a shell. A `${user_config.KEY}` reference to an
option the manifest does not declare is an error in the official validator.

## Hooks that call a plugin's server

A hook handler of type `mcp_tool` names a plugin-bundled server by its scoped name,
`plugin:<plugin-name>:<server-name>`, not by the bare name in `.mcp.json`.

## What `claude plugin validate` checks

For every server a plugin declares, in `.mcp.json`, in a JSON file `mcpServers` names, or
inline:

- **Errors**: an entry Claude Code would drop at load time, an undeclared `${user_config.KEY}`
  reference, a remote `url` that is not a valid absolute URL.
- **Warnings**: an `http://` or `ws://` URL to a host other than this machine, and a header
  value that looks like a literal credential.

The skill's own checks cover the same ground on a bare file, where the official command has
no plugin to load. Inside a plugin the official result decides.

## Large tool results

A server can raise the size at which Claude Code moves one tool's result to a file by setting
`_meta["anthropic/maxResultSizeChars"]` on that tool in its `tools/list` response. This lives
in the server's code, not in `.mcp.json`, so there is nothing to check in a configuration
file. The platform caps the value at 500,000 characters.
