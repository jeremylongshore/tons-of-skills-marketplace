# Jeremy Plugin Tool

A meta-plugin for building plugins in the Tons of Skills marketplace repository. It ships 4 Agent Skills and 2 slash commands that create, validate, audit and version plugins to the marketplace standard.

[![Skills](https://img.shields.io/badge/skills-4-blue)](.)
[![Type](https://img.shields.io/badge/type-meta--plugin-purple)](.)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Formerly published as `skills-powerkit`. That name is retired and no longer installs; see [CHANGELOG.md](CHANGELOG.md) for the migration note.

---

## Installation

```bash
# Add the marketplace (once)
/plugin marketplace add jeremylongshore/claude-code-plugins

# Install the plugin
/plugin install jeremy-plugin-tool@claude-code-plugins-plus
```

All 4 skills and both commands are available after install.

---

## What it is for

The skills know this repository's layout and rules: the two-catalog system, the `plugins/[category]/[plugin-name]/` structure, the required files, and the marketplace validator. They are written for work **inside a checkout of the marketplace repository**. The validation steps call scripts at the repository root, so they do not run from an unrelated project.

---

## Usage

Run one of the two commands, or describe the task and let the matching skill pick it up.

### `/create-plugin`

An interactive plugin creator. It asks three questions (plugin type, purpose, category), generates the plugin with a marketplace-compliant `SKILL.md` template, validates the result, and adds the catalog entry.

```
You: /create-plugin

1. What type of plugin?      → Commands only, Agent only, Skills only, or Full plugin
2. What should it do?        → purpose, trigger phrases, key features
3. Which category?           → productivity, security, devops, testing, ...

Result: plugins/[category]/[plugin-name]/ created, validated, and added to the catalog
```

### `/demo-skills`

A walkthrough of the four skills with example requests for each.

---

## The 4 skills

Skills are model-invoked: describe the task and the matching skill activates.

### 1. Plugin Creator

Scaffolds a new plugin: directory structure, `plugin.json`, `README.md`, `LICENSE`, component files with correct frontmatter, the catalog entry, and a validation run.

- "Create a new security plugin called 'owasp-scanner' with commands"
- "Scaffold a skills plugin for code review"

### 2. Plugin Validator

Checks a plugin before you commit: required files, `plugin.json` schema, frontmatter, directory structure, script permissions, secrets and dangerous-command patterns, catalog consistency, README sections and hook paths. Reports each failure with a fix command.

- "Validate the jeremy-plugin-tool plugin"
- "Is my plugin ready to commit?"
- "Why is my plugin failing CI?"

### 3. Plugin Auditor

Produces a scored audit across eight categories: security, best practices, repository-standard compliance, marketplace compliance, git hygiene, MCP-specific checks, performance and UX.

- "Audit the security-scanner plugin"
- "Is this plugin safe to publish?"

### 4. Version Bumper

Applies a semantic version bump to `plugin.json` and the catalog entry, regenerates `marketplace.json`, and confirms all three agree. Can prepare a git tag.

- "Bump the security-scanner plugin to patch version"
- "Release version 2.0.0 of plugin-name"

---

## Tool access

| Skill | Allowed tools |
|-------|---------------|
| Plugin Creator | Write, Read, Grep, Bash(cmd:*) |
| Plugin Validator | Read, Grep, Bash(cmd:*) |
| Plugin Auditor | Read, Grep, Bash(cmd:*) |
| Version Bumper | Read, Write, Edit, Grep, Bash(cmd:*) |

The validator and the auditor are not granted the Write or Edit tools.

---

## What the validation enforces

`/create-plugin` and the Plugin Creator generate skills that are meant to pass the marketplace tier of the repository validator:

- A description with a "Use when ..." phrase and a "Trigger with ..." phrase, in third person
- Scoped Bash permissions such as `Bash(git:*)`, never bare `Bash`
- The required body sections: Overview, Prerequisites, Instructions, Output, Error Handling, Examples, Resources
- Numbered, non-empty instructions and a body under 500 lines
- A kebab-case name that matches the folder, and a semver version

Run the validator yourself at any time from the repository root:

```bash
python3 scripts/validate-skills-schema.py --marketplace plugins/[category]/[plugin-name]/
```

The bundled `skills/plugin-validator/scripts/validate_plugin_marketplace.py` is a thin wrapper around that same script, kept for older instructions that call it.

---

## Repository knowledge the skills rely on

- **Two catalogs**: `.claude-plugin/marketplace.extended.json` is the source you edit; `.claude-plugin/marketplace.json` is generated and never edited by hand
- **Sync command**: `pnpm run sync-marketplace`
- **Layout**: `plugins/[category]/[plugin-name]/` with `.claude-plugin/plugin.json`, `README.md` and `LICENSE`
- **Validator**: `scripts/validate-skills-schema.py`, the same script CI runs

---

## Requirements

- Claude Code with Agent Skills support
- A checkout of the marketplace repository, with Node.js and `pnpm` for the sync command
- Python 3 with PyYAML for the validator
- `jq` for JSON checks

---

## Troubleshooting

### A skill does not activate

Confirm the plugin is installed with `/plugin list`, and phrase the request with the task in it ("create a plugin", "validate", "audit", "bump version").

### Marketplace sync fails

Run `pnpm run sync-marketplace` yourself and read the error. Check `.claude-plugin/marketplace.extended.json` with `jq empty`, and look for a duplicate plugin name.

### Validation fails

Run the validator command above against the plugin directory. Each error names the file and the rule.

---

## Contributing

Report issues at https://github.com/jeremylongshore/claude-code-plugins/issues. To improve a skill, edit its `SKILL.md` and open a pull request.

## License

MIT. See [LICENSE](LICENSE).

## Changelog

See [CHANGELOG.md](CHANGELOG.md).
