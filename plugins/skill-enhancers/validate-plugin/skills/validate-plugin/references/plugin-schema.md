# plugin.json fields the validator accepts

Source: [Plugins reference](https://code.claude.com/docs/en/plugins-reference), read
2026-12-12. In the marketplace repository, `scripts/spec-baseline.json` records the capture
date and content hash of each page, and `PLUGIN_JSON_FIELDS` in
`scripts/validate-skills-schema.py` is the list the validator enforces. A test in that
repository fails when this page and that list differ.

## Required

`name` is the only key Anthropic requires. Use kebab-case; every component is namespaced
under it.

## Identity and listing

| Field               | Type             | Notes                                                              |
| ------------------- | ---------------- | ------------------------------------------------------------------ |
| `$schema`           | string           | Editor autocomplete only. Claude Code ignores it                   |
| `name`              | string           | Required                                                           |
| `displayName`       | string           | Shown in place of `name` in the interface                          |
| `version`           | string           | Setting it pins users to that version until it changes             |
| `description`       | string           |                                                                    |
| `author`            | object           | `name` required, `email` and `url` optional                        |
| `homepage`          | string           | Must parse as a URL                                                |
| `repository`        | string           |                                                                    |
| `license`           | string           | SPDX identifier                                                    |
| `keywords`          | array of strings |                                                                    |
| `metadata`          | object           | Free-form. Claude Code does not read it                            |
| `icon`              | string           | Listing icon for Anthropic's directory. Not read at load time      |
| `documentationUrl`  | string           | Directory listing link                                             |
| `supportUrl`        | string           | Directory listing link                                             |
| `privacyPolicyUrl`  | string           | Directory listing link                                             |
| `termsOfServiceUrl` | string           | Directory listing link                                             |

## Behaviour and configuration

| Field                  | Type                        | Notes                                                                    |
| ---------------------- | --------------------------- | ------------------------------------------------------------------------ |
| `defaultEnabled`       | boolean                     | Whether the plugin starts enabled. Defaults to `true`                    |
| `engines`              | object                      | Claude Code versions the plugin works on, as a semver range under `claude-code`. Versions before 2.1.76 reject a manifest that has it |
| `dependencies`         | array of strings or objects | Plugins that must be enabled for this one to work                        |
| `optionalDependencies` | array of strings or objects | Plugins this one can use when present                                    |
| `network`              | object                      | Hosts the plugin reaches, under `hosts`. Declares; does not allow or block |
| `userConfig`           | object                      | Values Claude Code asks the user for when the plugin is enabled          |
| `channels`             | array of objects            | Message channels, each bound to one of the plugin's MCP servers          |
| `types`                | path                        | A `.d.ts` file for a mod                                                 |

## Component keys

A path is a string relative to the plugin root, such as `./custom/commands`.

| Field          | Accepts                            | Relation to the default folder                 |
| -------------- | ---------------------------------- | ---------------------------------------------- |
| `skills`       | path, or array of paths            | Adds to the `skills/` scan                     |
| `commands`     | path, array of paths, or object    | **Replaces** the `commands/` scan              |
| `agents`       | path, or array of paths (files)    | **Replaces** the `agents/` scan                |
| `hooks`        | path, object, or array of either   | Loaded together with `hooks/hooks.json`        |
| `mcpServers`   | path, object, or array of either   | Loaded together with `.mcp.json`               |
| `lspServers`   | path, object, or array of either   | Loaded together with `.lsp.json`               |
| `outputStyles` | path, or array of paths            | **Replaces** the `output-styles/` scan         |
| `workflows`    | path, or array of paths            | **Replaces** the `workflows/` scan             |
| `experimental` | object                             | Holds `themes`, `monitors` and `evals`         |

The validator warns when a key that replaces a default folder is set while that folder
exists, because the folder is then ignored. It also warns on a top-level `monitors` or
`themes` key: both still load, and both belong under `experimental`.

## Keys outside this list

Claude Code strips a top-level key it does not recognise and loads the rest, and
`claude plugin validate` reports it as a warning. The marketplace validator does the same
and promotes the warning to an error only under `--strict`. A field with the wrong type is
always an error. Common slips: `category` and `tags` (catalog fields, not manifest fields),
`mcp_servers` and `lsp_servers` (wrong case).

## Default layout

```text
plugin-root/
├── .claude-plugin/plugin.json
├── skills/<name>/SKILL.md
├── commands/*.md
├── agents/*.md
├── hooks/hooks.json
├── .mcp.json
├── .lsp.json
├── output-styles/
├── workflows/
├── themes/            (experimental)
├── monitors/          (experimental)
├── evals/
├── bin/
└── settings.json
```

Only `plugin.json` belongs in `.claude-plugin/`. A manifest at the plugin root is not found.
