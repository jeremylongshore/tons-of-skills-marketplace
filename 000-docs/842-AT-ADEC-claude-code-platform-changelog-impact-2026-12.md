<!-- doc-class: record -->

# Claude Code Platform Changelog Impact, 2.1.137 to 2.1.346

- **Date:** 2026-12-12
- **Continues:** `681-AT-ADEC-claude-code-platform-changelog-impact.md`, which read the changelog
  through 2.1.153 and led to schema 3.7.0. That record stands; this one covers what came after
  the spec snapshots were last captured.
- **Authority:** owner-approved plan of 2026-12-12 (bring the validators and their skills in line
  with the current Claude Code specification).
- **Scope:** `scripts/validate-skills-schema.py`, the TypeScript validator in `packages/cli`,
  `scripts/validate-mcp-config.mjs`, and the validator skills. Nothing here changes a rule; the
  rule changes ship as schema 4.2.0 in the next pull request and cite this record.
- **Data:** every row is in `842a-RA-DATA-claude-code-authoring-changes-2-1-137-to-2-1-346.json`.

## Why this exists

The validator skills graded plugins against copies of Anthropic's documentation captured on
2026-05-08. On 2026-12-12 those copies were 217 days old, and an audit of an outside plugin
showed the validators reporting defects that the current documentation allows. This record
fixes the baseline and lists every change between the two dates that affects what a plugin,
skill, agent, hook, command, MCP configuration or marketplace author may write.

## What was read

| Input         | Detail                                                                                                                                                     |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Changelog     | `CHANGELOG.md` from the `anthropics/claude-code` repository, fetched 2026-12-12                                                                            |
| Version range | 2.1.137 (2026-05-09) to 2.1.346 (2026-12-11): 175 releases. 2.1.136 was current on 2026-05-08 and is the last release the old snapshots could have covered |
| Rows recorded | 755 changes across 125 of the 175 releases. The other 50 releases had no change an author would act on                                                     |
| Release dates | joined from the documentation changelog page, which carries a date for each version                                                                        |
| Documentation | 29 pages, listed with URL, capture date and SHA-256 in `scripts/spec-baseline.json`                                                                        |

### Method

1. The range was cut into five parts at release boundaries and each part was read in full, line
   by line. A change was recorded when it adds, renames, deprecates or removes something an
   author writes, or changes how Claude Code loads, validates or ignores it.
2. Each recorded change keeps the release-note line verbatim. A script then confirmed that all
   755 quoted lines occur, character for character, in the fetched changelog. None failed.
3. Each row was given one of three dispositions. **Recognise**: the validators learn the new
   surface as optional. **Tighten**: a new house rule, added as a warning first. **No action**:
   the change is real but nothing a static validator should enforce.
4. Anything the changelog left unclear was checked against the documentation page before it
   became a rule. Where the two disagree, the row says so.

### Limits

- The changelog has no machine-readable schema. The read was careful, not mechanical; a change
  worded as a bug fix can hide a contract change. Rows the reader was unsure about are marked
  `readerConfidence: low` in the data file and were all dispositioned by hand.
- Two recognised items are in the changelog but on no documentation page as captured:
  `optionalDependencies` in `plugin.json` (2.1.331) and `bareElicitationCapability` on an MCP
  server entry (2.1.287). They are recognised on the changelog's word.
- Anthropic's documentation does not say how Claude Code treats an unknown key inside a hook
  handler. The rule that flags one stays a warning.

## The baseline

`scripts/refresh-spec-snapshots.mjs --refresh` fetches each page, records its date, size and
SHA-256 in `scripts/spec-baseline.json`, and reads the field and event lists out of the page.
Run with no arguments it checks age only, offline: a page older than 90 days is reported and one
older than 120 days fails. Page bodies are written to `.cache/spec-snapshots/`, which is not
tracked.

Two things differ from the approved plan, both found while building it:

- **The documentation was reorganised.** The single plugins reference and marketplaces pages of
  May are now about twenty pages under `plugins/`. The old addresses redirect to pages that hold
  a fraction of the former content. The baseline lists the current pages.
- **Page bodies are not committed.** The plan said snapshots would live in the repository, on
  the premise that two already did. Those two files in `000-docs/` are tombstones: their content
  was retired in favour of the vendored archive in the evaluation lab, which is the estate's
  single source for upstream text. Committing a second copy here would restore the divergence
  that retirement fixed and would republish Anthropic's pages in a public repository. The
  repository tracks what it needs to gate on: address, date, hash and the extracted facts. The
  lab archive last changed on 2026-10-02 and is itself due a refresh.

### Facts read from the pages

| Fact                                      | Page                            | Count |
| ----------------------------------------- | ------------------------------- | ----- |
| Hook events                               | `hooks`                         | 35    |
| Hook handler fields (four handler tables) | `hooks`                         | 19    |
| Plugin manifest fields                    | `plugins-manifest-reference`    | 35    |
| Marketplace top-level fields              | `plugins-marketplace-reference` | 12    |
| Marketplace plugin-entry fields           | `plugins-marketplace-reference` | 15    |
| Agent frontmatter fields                  | `sub-agents`                    | 19    |
| Fields supported on plugin agents         | `plugins-components`            | 16    |
| Fields ignored on plugin agents           | `plugins-components`            | 4     |
| Built-in tools                            | `tools-reference`               | 54    |
| Skill frontmatter fields                  | `skills`                        | 20    |

## Part A: where the validator's tables fall short of the pages

Measured by loading the validator and comparing its tables with the extracted facts.

| Surface                         | On the page | Missing from the validator                                                                                                                                                        | Table                     |
| ------------------------------- | ----------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- |
| Skill frontmatter               | 20          | none                                                                                                                                                                              | `SKILL_FIELDS`            |
| Agent frontmatter               | 19          | `autoCompactWindow`, `omitClaudeMd`                                                                                                                                               | `AGENT_FIELDS`            |
| Fields ignored on plugin agents | 4           | `initialPrompt`                                                                                                                                                                   | `AGENT_PLUGIN_RESTRICTED` |
| Plugin manifest top-level keys  | 32          | `icon`, `documentationUrl`, `supportUrl`, `privacyPolicyUrl`, `termsOfServiceUrl`, `engines`, `network`, `types`, `workflows`                                                     | `PLUGIN_JSON_FIELDS`      |
| Built-in tool names             | 54          | `ListAgents`, `ListPlugins`, `ListSkills`, `propose_skills`, `REPL`, `SearchPlugins`, `SearchSkills`, `SendFeedback`, `SubagentHandback`, `SuggestPluginInstall`, `SuggestSkills` | `VALID_TOOLS`             |

Surfaces the validator has no table for at all:

- **Hook events.** The page lists 35: `SessionStart`, `Setup`, `InstructionsLoaded`, `UserPromptSubmit`, `UserPromptExpansion`, `PreSkillShellCommand`, `MessageDisplay`, `PreToolUse`, `PermissionRequest`, `PostToolUse`, `PostToolUseFailure`, `PostToolBatch`, `PermissionDenied`, `Notification`, `SubagentStart`, `SubagentStop`, `TaskCreated`, `TaskCompleted`, `Stop`, `StopFailure`, `Interrupt`, `TeammateIdle`, `ConfigChange`, `CwdChanged`, `DirectoryAdded`, `FileChanged`, `WorktreeCreate`, `WorktreeRemove`, `PreCompact`, `PostCompact`, `PreModelSwitch`, `PostModelSwitch`, `SessionEnd`, `Elicitation`, `ElicitationResult`. The validator only checks that
  `hooks/hooks.json` parses as JSON.
- **Hook handler fields.** 19 across the four handler tables: `type`, `if`, `timeout`, `statusMessage`, `once`, `command`, `args`, `async`, `asyncRewake`, `shell`, `onFailure`, `url`, `headers`, `allowedEnvVars`, `server`, `tool`, `input`, `prompt`, `model`.
  `continueOnBlock` is documented separately, in the prompt-hook section, and belongs in the same list.
- **Marketplace fields.** Top level: `name`, `owner`, `plugins`, `$schema`, `description`, `version`, `metadata.description`, `metadata.version`, `metadata.pluginRoot`, `forceRemoveDeletedPlugins`, `allowCrossMarketplaceDependenciesOn`, `renames`. Plugin entry:
  `name`, `source`, `description`, `version`, `category`, `tags`, `strict`, `relevance`, `dependencies`, `engines`, `defaultEnabled`, `displayName`, `metadata`, `headers`, `headersHelper`.
- **Plugin components.** The validator inventories skills, agents, commands, `hooks/hooks.json`
  and `.mcp.json`. The components page also defines `.lsp.json`, `monitors/`, `output-styles/`,
  `themes/`, `workflows/`, `bin/`, channels and mods.

### Corrections to what the plan believed

The plan listed gaps from a partial read. Measuring them changed four:

| Plan said                                                                                                             | Measured                                                                               |
| --------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| Skill fields `background`, `arguments`, `shell` and `metadata` are unknown to the validator                           | All four are already in `SKILL_FIELDS`. No skill field on the page is missing          |
| Manifest fields `displayName`, `dependencies`, `userConfig`, `channels`, `defaultEnabled`, `experimental` are unknown | All six were added in schema 3.12.0. The missing ones are the nine in the table above  |
| The validator rejects `tools` written as a comma string                                                               | `tools` already accepts a string or a list. Only `disallowedTools` is list-only        |
| Sixteen snapshot files, all 217 days old                                                                              | Correct for the user-scope skills. They held nine distinct pages; the rest were copies |

## Part B: changelog changes that lead to a validator change

The change column is shortened here; the data file has each line in full.

### Recognise: 32 rows

| Version | Date       | Area                | Change                                                                                                                                                 | Today                                                                | What changes                                                                                                               |
| ------- | ---------- | ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| 2.1.346 | 2026-12-11 | plugin-cli-validate | Changed `claude plugin validate` to report files in a plugin's `bin/` folder as a note, not a warning, so `--strict` no longer fails on them           | `bin/` is not inventoried                                            | Inventory `bin/` as a component and report it as a note.                                                                   |
| 2.1.336 | 2026-12-03 | plugin-cli-validate | Added a `claude plugin validate` warning for a plugin with files in its `bin/` folder, which claude.ai refuses; `--strict` now fails on such a plugin  | `bin/` is not inventoried                                            | Superseded by the 2.1.346 row: a note, not a warning.                                                                      |
| 2.1.335 | 2026-12-03 | hooks               | Added an `Interrupt` hook event that fires when a turn is interrupted and says whether a person, another session or the system stopped it              | hook event names are not checked at all                              | Add to the new hook event list.                                                                                            |
| 2.1.333 | 2026-11-30 | plugin-cli-validate | Added a `Runs` list to `claude plugin validate` for the commands and servers that a plugin's or marketplace's own files name                           | the official validator is never run                                  | Shown in the validate-plugin report.                                                                                       |
| 2.1.332 | 2026-11-25 | hooks               | Added a `PreSkillShellCommand` hook event that can refuse a skill or command's inline shell commands as it loads; on 2.1.331 and older, a settings...  | hook event names are not checked at all                              | Add to the new hook event list.                                                                                            |
| 2.1.331 | 2026-11-23 | plugin-manifest     | Added `optionalDependencies` to plugin manifests: plugins that install with the plugin listing them and can be disabled or uninstalled on their own    | plugin.json key reported as unrecognised (warning)                   | Add to the manifest field table. Not yet on the manifest reference page; recognised from the changelog.                    |
| 2.1.328 | 2026-11-19 | hooks               | Added `"onFailure": "block"` for `mcp_tool` hooks, as for command and HTTP hooks: a hook whose call fails blocks the action                            | hook handler keys are not checked at all                             | Add `onFailure` to the handler field table.                                                                                |
| 2.1.323 | 2026-11-12 | plugin-manifest     | Added `engines["claude-code"]` to `plugin.json`: plugins outside their stated Claude Code version range are not installed, updated or loaded, and i... | plugin.json key reported as unrecognised (warning)                   | Add `engines` (object) to the manifest field table.                                                                        |
| 2.1.299 | 2026-10-14 | agent-frontmatter   | Changed agent `tools:` lists to take only the named MCP server's tools; list a server whose name contains `__` as `mcp__<whole name>__*`               | to be confirmed by test                                              | Same test as the MCP allow-rule row.                                                                                       |
| 2.1.299 | 2026-10-14 | tools-permissions   | Changed MCP allow rules to reach only the server they name: `mcp__a` no longer allows a server named `a__b` or `a_`; write `mcp__<server>__*` with...  | to be confirmed by test                                              | Add a test that `mcp__<server>__*` is accepted in a tool list.                                                             |
| 2.1.296 | 2026-10-09 | agent-frontmatter   | Added `autoCompactWindow` to subagent frontmatter and `--agents` definitions, so a subagent can auto-compact earlier than the main conversation's w... | agent field reported as unknown (warning)                            | Add to the agent field table (integer, 100000 or more).                                                                    |
| 2.1.295 | 2026-10-08 | hooks               | Added `onFailure: "block"` for command and HTTP hooks: a hook that can't start, times out, or exits with an unexpected code blocks the action inste... | hook handler keys are not checked at all                             | Add `onFailure` to the handler field table.                                                                                |
| 2.1.287 | 2026-10-01 | mcp-config          | Added URL prompts from MCP servers on the 2025-11-25 protocol, for example to sign in. If a server no longer connects after this update, add "bareE... | MCP server keys are checked by the kernel overlay only (advisory)    | Add to the recognised server keys. Not on the MCP page; recognised from the changelog.                                     |
| 2.1.287 | 2026-10-01 | mcp-config          | Changed MCP server `alwaysLoad: false` to defer all of that server's tools behind tool search                                                          | MCP server keys are checked by the kernel overlay only (advisory)    | Add `alwaysLoad` to the recognised server keys.                                                                            |
| 2.1.281 | 2026-09-23 | plugin-cli-validate | Added MCP server checks to `claude plugin validate`: it reports `.mcp.json` entries that would be silently dropped at load, undeclared `${user_conf... | the official validator is never run                                  | Delegated to the official-validator lane.                                                                                  |
| 2.1.271 | 2026-09-14 | agent-frontmatter   | Added `omitClaudeMd` to agent frontmatter and `--agents` JSON, letting custom and plugin subagents run without user, project and local CLAUDE.md fi... | agent field reported as unknown (warning)                            | Add to the agent field table (boolean).                                                                                    |
| 2.1.259 | 2026-09-02 | plugin-cli-validate | Added `--json` to `claude plugin validate` for a machine-readable validation report                                                                    | the official validator is never run                                  | The validate-plugin skill and the advisory CI lane read this report.                                                       |
| 2.1.251 | 2026-08-28 | hooks               | Added `PreModelSwitch` and `PostModelSwitch` hook events (block, confirm, or annotate a model switch); `SessionStart` resume hooks now receive sess... | hook event names are not checked at all                              | Add to the new hook event list.                                                                                            |
| 2.1.247 | 2026-08-26 | tools-permissions   | Added the `SendFeedback` tool: when something goes wrong in a session, Claude can draft a feedback report for you to review and send from `/feedbac... | `SendFeedback` is not in the valid tool list                         | Add `SendFeedback`.                                                                                                        |
| 2.1.238 | 2026-08-20 | marketplace         | Plugin marketplaces: `headersHelper` on a url marketplace or a catalog entry runs a command that mints HTTP headers (e.g. a short-lived token) for...  | marketplace entry keys are not checked against a documented list     | Add to the marketplace entry field list.                                                                                   |
| 2.1.229 | 2026-08-12 | marketplace         | Added plugin marketplace `command` sources: a local command (e.g. an IDE) prints the plugin directory, which is re-resolved each session and applie... | plugin source types are not enumerated                               | Add `command` to the recognised source types.                                                                              |
| 2.1.224 | 2026-08-07 | marketplace         | Added `archive` plugin source: install plugins from a zip over HTTPS without git or npm, with optional SHA-256 pinning                                 | plugin source types are not enumerated                               | Add `archive` to the recognised source types.                                                                              |
| 2.1.224 | 2026-08-07 | tools-permissions   | Added cross-session `SendMessage`: Claude Code sessions can now message each other, on any of your machines, with `ListAgents` to discover them (ma... | `ListAgents` is not in the valid tool list                           | Add `ListAgents`.                                                                                                          |
| 2.1.219 | 2026-07-24 | hooks               | Added `DirectoryAdded` hook that fires after `/add-dir` or the SDK `register_repo_root` control request registers a new working directory mid-session  | hook event names are not checked at all                              | Add to the new hook event list.                                                                                            |
| 2.1.193 | 2026-06-25 | marketplace         | Improved plugin auto-rename: marketplace `renames` maps are now followed automatically, updating your settings to the new name                         | top-level marketplace keys are not checked against a documented list | Add `renames` to the marketplace top-level field list.                                                                     |
| 2.1.178 | 2026-06-15 | tools-permissions   | Added `Tool(param:value)` syntax for permission rules to match a tool's input parameters (with `*` wildcard), e.g. `Agent(model:opus)` to block Opu... | to be confirmed by test                                              | Add a test that `Agent(model:opus)` parses as a valid tool permission.                                                     |
| 2.1.154 | 2026-05-28 | workflows           | Introducing dynamic workflows: ask Claude to create a workflow and it orchestrates work across tens to hundreds of agents in the background, so you... | `workflows/` is not inventoried                                      | Inventory `workflows/` as a component; recognise the `workflows` manifest key.                                             |
| 2.1.153 | 2026-05-28 | marketplace         | Added `skipLfs` option to `github`/`git` plugin marketplace sources to skip Git LFS downloads during clone and update                                  | source options are not enumerated                                    | Add to the recognised source options.                                                                                      |
| 2.1.152 | 2026-05-27 | hooks               | Added a `MessageDisplay` hook event that lets hooks transform or hide assistant message text as it is displayed                                        | hook event names are not checked at all                              | Add to the new hook event list.                                                                                            |
| 2.1.139 | 2026-05-11 | hooks               | Added hook `args: string[]` field (exec form) that spawns the command directly without a shell, so path placeholders never need quoting                | hook handler keys are not checked at all                             | Add `args` to the handler field table.                                                                                     |
| 2.1.139 | 2026-05-11 | hooks               | Added hook `continueOnBlock` config option for `PostToolUse` — set to `true` to feed the hook's rejection reason back to Claude and continue the turn  | hook handler keys are not checked at all                             | Add `continueOnBlock` to the handler field table (documented in the prompt-hook section, outside the four handler tables). |
| 2.1.139 | 2026-05-11 | variables           | MCP stdio servers now receive `CLAUDE_PROJECT_DIR` in their environment, matching hooks. Plugin configs can reference `${CLAUDE_PROJECT_DIR}` in co... | to be confirmed by test                                              | Add a test that the variable is not flagged in plugin files.                                                               |

### Tighten (warning first): 14 rows

| Version | Date       | Area              | Change                                                                                                                                                 | Today                                          | What changes                                                                                                                                                                   |
| ------- | ---------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 2.1.340 | 2026-12-08 | plugin-loading    | Changed skills, commands, and agents from a project or plugin to not load if the frontmatter at the top of their file is over 64 KB; `/status` name... | no frontmatter size check                      | Warn when a skill, command or agent frontmatter block is over 64 KB: Claude Code does not load the file.                                                                       |
| 2.1.332 | 2026-11-25 | skill-frontmatter | Changed `computer-use` to a reserved skill name on Macs with computer use on: your own skill or command of that name stops loading, and a start-up...  | no reserved-name check                         | Warn on a skill or command named `computer-use`.                                                                                                                               |
| 2.1.323 | 2026-11-12 | plugin-manifest   | Deprecated a plugin's `agent` setting: it still applies, and now warns at startup, in `claude plugin list` and in `claude plugin validate`             | a plugin's settings.json is not inspected      | Warn when a plugin's settings.json sets `agent`.                                                                                                                               |
| 2.1.295 | 2026-10-08 | agent-frontmatter | Changed subagents to preload at most 32 skills from the `skills` field, each once; a subagent with the Skill tool can still invoke the rest            | no limit on the agent `skills` list            | Warn above 32 entries.                                                                                                                                                         |
| 2.1.292 | 2026-10-06 | agent-frontmatter | Changed agent names to allow at most 256 characters: a longer one is rejected, and a skill's or a plugin file's `name` longer than that is ignored     | no length check on agent or skill names        | Warn above 256 characters.                                                                                                                                                     |
| 2.1.285 | 2026-09-29 | mcp-config        | Changed the MCP server name `widgets` to be reserved in cloud sessions and on self-hosted runners: your own server under it, or a close spelling su... | no reserved server-name check                  | Warn on a bundled server named `widgets`.                                                                                                                                      |
| 2.1.282 | 2026-09-24 | plugin-loading    | Changed skill folders, command files and workflow commands in the `anthropic-skills` or `claude-ai` namespace to no longer load; a plugin so named...  | no reserved-name check                         | Warn on a skill folder in the `anthropic-skills` namespace (`claude-ai` was un-reserved in 2.1.283).                                                                           |
| 2.1.277 | 2026-09-18 | tools-permissions | Removed the deprecated TaskOutput tool; Claude reads a background task's output file with Read instead, and the `taskOutputMaxChars` setting and `T... | `TaskOutput` is in the valid tool list         | Warn when `allowed-tools` or `tools` names `TaskOutput` (removed in 2.1.277; the tools reference marks it removed).                                                            |
| 2.1.274 | 2026-09-17 | mcp-config        | Changed `"type": "sdk"` MCP entries in `.mcp.json`, settings, plugins and agent files to be skipped with a warning: only an SDK host application ca... | .mcp.json server type is not checked for `sdk` | Warn: an `sdk` server entry is skipped at load.                                                                                                                                |
| 2.1.265 | 2026-09-08 | marketplace       | Changed plugin display metadata to prefer the marketplace entry over `plugin.json` on the Installed tab and `claude plugin details`, filling gaps f... | no check                                       | Warn when a marketplace entry and its plugin.json both set `version` (plugin.json wins and the official validator warns).                                                      |
| 2.1.218 | 2026-07-22 | agent-frontmatter | Changed agent markdown files to reject agent names containing `:`, which is reserved for plugin namespacing                                            | non-kebab-case agent names warn                | Say why in the message: `:` is reserved for plugin namespacing and Claude Code rejects the file.                                                                               |
| 2.1.207 | 2026-07-11 | user-config       | Plugin hooks/monitors/MCP headersHelper: `${user_config.*}` in shell-form commands is now rejected (shell-injection fix). Hooks: use exec form (`ar... | hook commands are not inspected                | Warn when a shell-form hook command contains `${user_config.`; the exec form or `$CLAUDE_PLUGIN_OPTION_<KEY>` is required.                                                     |
| 2.1.205 | 2026-07-08 | mcp-config        | Reserved the "Claude Browser" MCP server name (alongside "Claude Preview") ahead of the Claude Desktop pane rename; user-configured MCP servers can... | no reserved server-name check                  | Warn on a bundled server named `Claude Browser` or `Claude Preview`.                                                                                                           |
| 2.1.140 | 2026-05-12 | plugin-manifest   | Plugins now warn when a default component folder (e.g. `commands/`) is silently ignored because `plugin.json` sets the matching key. Shown in `/doc... | no check                                       | Warn when plugin.json sets a key that replaces a default scan (`commands`, `agents`, `outputStyles`, `workflows`, `experimental.themes`) while the default folder also exists. |

### Rules the owner approved in the plan

These come from the documentation pages, not from a single release note. Each lands as a
warning, and its count on the corpus is recorded before any of them is promoted to an error.

| Rule                                                                         | Source on the page                              |
| ---------------------------------------------------------------------------- | ----------------------------------------------- |
| A `plugin.json` top-level key Claude Code strips as unknown                  | manifest reference, Unrecognized fields         |
| `hooks/hooks.json` without the top-level `hooks` object                      | components, Hooks                               |
| A hook handler key outside the documented set                                | hooks reference, Hook handler fields            |
| A hook event name outside the documented list                                | hooks reference, Hook events                    |
| Top-level `monitors` or `themes` in `plugin.json` (now under `experimental`) | manifest reference, Fields                      |
| A plugin agent carrying a field Claude Code ignores there                    | components, Frontmatter fields in plugin agents |
| `version` set in both the marketplace entry and `plugin.json`                | marketplace reference, Plugin entries           |

One rule is loosened in scope and not in force: `disallowedTools` written as a comma string is
allowed by the page. It stays an error for first-party agents, where the house form is a list,
and is accepted for mirrored and audited outside plugins. The message will call it a house rule.

## Part C: changes that need no validator change

709 rows. By area:

| Area                | Rows | Why                                                                                                                                       |
| ------------------- | ---- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| hooks               | 146  | Runtime behaviour: when an event fires, what a hook receives or may return, how auto mode treats its answer. Not visible in a static file |
| mods                | 143  | Mods are a component Claude Code type-checks and validates itself. The validator inventories them and leaves the mod API alone            |
| tools-permissions   | 65   | Permission-rule matching and tool behaviour at run time                                                                                   |
| plugin-loading      | 56   | How Claude Code resolves, caches and updates plugins                                                                                      |
| plugin-cli-validate | 54   | Changes to the `claude plugin` commands. The official validator becomes step one of the plugin audit, so its checks arrive with it        |
| mcp-config          | 45   | Connection, protocol negotiation and limits                                                                                               |
| skill-frontmatter   | 40   | Fixes and run-time behaviour of fields the validator already knows                                                                        |
| marketplace         | 33   | Install, clone and policy behaviour                                                                                                       |
| agent-frontmatter   | 28   | Fixes and run-time behaviour of fields the validator already knows                                                                        |
| workflows           | 15   | Workflow script behaviour                                                                                                                 |
| variables           | 12   | Substitution fixes                                                                                                                        |
| other               | 12   | Unrelated to plugin files                                                                                                                 |
| plugin-manifest     | 11   | Loader fixes                                                                                                                              |
| user-config         | 10   | Option storage and the configure screen                                                                                                   |
| plugin-evals        | 9    | `claude plugin eval` behaviour. A candidate for later as behavioural evidence                                                             |
| lsp                 | 8    | Language-server start-up and time-outs                                                                                                    |
| plugin-components   | 8    | Loader fixes                                                                                                                              |
| output-styles       | 4    | Picker and built-in styles                                                                                                                |
| monitors            | 3    | Monitor time-outs                                                                                                                         |
| themes              | 3    | Theme colour fixes                                                                                                                        |
| command-frontmatter | 2    | Loader fixes                                                                                                                              |
| channels            | 2    | Channel relay fixes                                                                                                                       |

## What the next pull request implements

Schema 4.2.0, additive. The eight required skill fields and the kernel-strict agent set do not
change, and no error becomes a warning.

1. Field tables: the Part A columns, plus `optionalDependencies`.
2. A hook event list and a handler-field table, checked against `hooks/hooks.json` and hook
   configuration in `plugin.json`.
3. `initialPrompt` joins the fields ignored on plugin agents.
4. The Part B tighten rows and the owner-approved rules, as warnings with corpus counts.
5. The comma-string rule routed through the first-party gate.
6. Component inventory: `.lsp.json`, monitors, output styles, themes, workflows, `bin/`, mods.
7. The same tables in the TypeScript validator and the MCP configuration validator.
8. A test that the validator's tables contain every name in `scripts/spec-baseline.json`, so a
   refreshed baseline with a new field fails until the validator learns it.

Where the kernel schemas lack one of these fields, the gap is reported to the kernel's own
repository. The kernel pin, both advisory kernel lanes and validator authority are untouched.

## Verification

- `node --test scripts/refresh-spec-snapshots.test.mjs`: 12 tests pass.
- `node scripts/refresh-spec-snapshots.mjs`: 29 of 29 pages fresh on 2026-12-12.
- Verbatim check: 755 of 755 quoted lines found in the fetched changelog.
- Part A was produced by importing the validator, not by reading it.
