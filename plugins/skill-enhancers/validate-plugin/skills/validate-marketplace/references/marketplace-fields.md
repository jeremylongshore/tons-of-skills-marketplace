# marketplace.json fields and source forms

Source: [Plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces), read
2026-12-12. In the marketplace repository the same lists live in
`scripts/validate-skills-schema.py` as `MARKETPLACE_TOP_LEVEL_FIELDS` and
`MARKETPLACE_ENTRY_FIELDS`, and a test fails when this skill and those lists differ.

## Top-level fields

`name`, `owner` and `plugins` are required.

| Field                                 | Type             | Notes                                                                  |
| ------------------------------------- | ---------------- | ---------------------------------------------------------------------- |
| `name`                                | string           | Letters, digits, `.`, `_`, `-`; starts with a letter or digit; no `..` |
| `owner`                               | object           | `name` required; `email` and `url` optional                            |
| `plugins`                             | array            | Each entry is validated on its own                                     |
| `$schema`                             | string           | Editor autocomplete only                                               |
| `description`                         | string           | The official validator warns when it is missing                        |
| `version`                             | string           | Version of the catalog itself                                          |
| `metadata`                            | object           | `description`, `version`, and `pluginRoot`                             |
| `forceRemoveDeletedPlugins`           | boolean          | Uninstall a plugin from users' machines when it leaves `plugins`       |
| `allowCrossMarketplaceDependenciesOn` | array of strings | Marketplaces whose plugins may be installed as dependencies            |
| `renames`                             | object           | Former plugin name to current name, or to `null` when removed          |

## Entry fields

`name` and `source` are required. An entry also accepts every `plugin.json` field, such as
`author`, `keywords`, `commands` and `hooks`, apart from the directory listing fields.

| Field            | Type             | Notes                                                                    |
| ---------------- | ---------------- | ------------------------------------------------------------------------ |
| `name`           | string           | Same character rule as the marketplace name. Users type it before `@`    |
| `source`         | string or object | See the next section                                                     |
| `description`    | string           | Shown in the plugin listing                                              |
| `version`        | string           | When `plugin.json` also sets one, `plugin.json` wins and the validator warns |
| `category`       | string           | Free-form                                                                |
| `tags`           | array of strings | Free-form                                                                |
| `strict`         | boolean          | Default `true`: `plugin.json` is the definitive list of components       |
| `relevance`      | object           | Signals for when Claude Code suggests the plugin                         |
| `dependencies`   | array            | Plugins that must be enabled for this one to work                        |
| `engines`        | object           | Claude Code versions the plugin works on                                 |
| `defaultEnabled` | boolean          | Default `true`. The entry value wins over `plugin.json`                  |
| `displayName`    | string           | Name shown in the interface                                              |
| `metadata`       | object           | Free-form. Claude Code does not read it                                  |
| `headers`        | object           | HTTP headers for downloading an archive source                           |
| `headersHelper`  | string           | Command that prints those headers. Needs `"strict": false`               |

## Source forms

A source is a relative path string, or an object whose own `source` key names the type.

| Form          | Written as                                              | Fields                              |
| ------------- | ------------------------------------------------------- | ----------------------------------- |
| Relative path | `"./plugins/formatter"`, or `"."` for the root          | the string itself                   |
| Bare name     | `"formatter"`, only with `metadata.pluginRoot` set      | resolves under `pluginRoot`         |
| `github`      | `{"source": "github", "repo": "owner/repo"}`            | `repo`, optional `ref`, `sha`       |
| `url`         | `{"source": "url", "url": "https://..."}`               | `url`, optional `ref`, `sha`        |
| `git-subdir`  | `{"source": "git-subdir", "url": "...", "path": "..."}` | `url`, `path`, optional `ref`, `sha` |
| `npm`         | `{"source": "npm", "package": "@scope/name"}`           | `package`, optional `version`, `registry` |
| `archive`     | `{"source": "archive", "url": "https://..."}`           | `url` (https only), optional `sha256` |
| `command`     | `{"source": "command", "command": "tool print-path"}`   | `command`, optional `timeout`, `mode` |

Rules that catch real catalogs:

- A relative path must start with `./`. A string that contains `/` without that prefix,
  such as `team-a/formatter`, is not a bare name and not a GitHub shorthand. It is refused.
- A URL written as a plain string is refused. Use the `url` or `github` object form.
- The `url` type takes a full git URL (`https://`, `http://`, `file://` or `git@`) and no
  `owner/repo` shorthand. The `git-subdir` type accepts either.
- An `archive` URL must use `https://`.
- A relative-path source must exist as a directory under the marketplace root.

## House catalog

The Tons of Skills repository keeps two catalog files. The extended file,
`.claude-plugin/marketplace.extended.json`, is the one maintainers edit and carries extra
display fields. `.claude-plugin/marketplace.json` is generated from it and is the file Claude
Code reads. Validate the generated file with this skill; never edit it by hand.
