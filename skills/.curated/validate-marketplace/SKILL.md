---
name: validate-marketplace
description: |
  Validate a Claude Code marketplace catalog, the .claude-plugin/marketplace.json file,
  against Anthropic's marketplace reference. Checks the required top-level fields, the
  marketplace and plugin names, every plugin source form, relative paths that must exist on
  disk, unknown keys and versions set in two places. Use when publishing a marketplace,
  reviewing a contributor's catalog, or finding out why a plugin will not install from a
  marketplace. Trigger with "/validate-marketplace", "validate this marketplace.json",
  "audit this catalog", "check my marketplace".
allowed-tools: Read, Glob, Skill, Bash(jq:*), Bash(claude:*)
version: 1.10.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code. Needs jq. The official check needs the claude CLI.
tags: [validation, marketplace, plugin-quality]
user-invocable: true
argument-hint: '<marketplace.json | repository-directory> [--deep] [--strict]'
---

# Validate Marketplace

Check a marketplace catalog and report which entries Claude Code cannot install, which keys it
will ignore, and which sources do not resolve.

## Overview

A marketplace is a repository with a `.claude-plugin/marketplace.json` that lists plugins and
says where to fetch each one. Three top-level fields are required, and each entry needs two.

```json
{
  "name": "my-marketplace",
  "owner": { "name": "Maintainer" },
  "plugins": [
    { "name": "formatter", "source": "./plugins/formatter" },
    { "name": "linter", "source": { "source": "github", "repo": "your-org/linter" } }
  ]
}
```

| Level     | Required                    | Common optional fields                                              |
| --------- | --------------------------- | ------------------------------------------------------------------- |
| Top level | `name`, `owner`, `plugins`  | `description`, `version`, `metadata`, `renames`                     |
| `owner`   | `name`                      | `email`, `url`                                                      |
| Entry     | `name`, `source`            | `description`, `version`, `category`, `tags`, `strict`, any `plugin.json` field |

The `source` is where catalogs most often go wrong. It is either a **relative path string**
that starts with `./`, or an **object** whose own `source` key names a type: `github`, `url`,
`git-subdir`, `npm`, `archive` or `command`. A bare `owner/repo` string or a URL string is
not a source. Every form and its fields are in
[references/marketplace-fields.md](references/marketplace-fields.md).

Claude Code validates each entry on its own, so one bad entry does not break the catalog; it
only makes that plugin impossible to install.

## Prerequisites

- `jq`.
- The `claude` CLI, for the official check in Step 6.
- For `--deep`, the sibling skill `/validate-plugin`, which ships in this plugin.

## Instructions

### Step 1: Find the catalog

Accept the catalog file or a repository directory. For a directory, use Glob to find
`.claude-plugin/marketplace.json`. The marketplace root is the directory that holds
`.claude-plugin/`; relative sources resolve from it. Use Read to see the file first.

### Step 2: Check the JSON and the top level

```bash
CATALOG="${CATALOG:-.claude-plugin/marketplace.json}"
jq empty "$CATALOG" || echo "FAIL: not valid JSON"
jq -r '
  (if (.name | type) != "string" then "FAIL: top-level \"name\" is required"
   elif (.name | test("^[A-Za-z0-9][A-Za-z0-9._-]*$") | not) or (.name | contains(".."))
     then "FAIL: marketplace name \"\(.name)\" must be letters, digits, . _ - and start with a letter or digit" else empty end),
  (if (.owner | type) != "object" then "FAIL: top-level \"owner\" must be an object"
   elif (.owner.name | type) != "string" then "FAIL: \"owner.name\" is required" else empty end),
  (if (.plugins | type) != "array" then "FAIL: top-level \"plugins\" must be an array" else "plugins: \(.plugins | length)" end),
  (if (has("description") or (.metadata | type == "object" and has("description"))) then empty
   else "WARN: no marketplace description" end),
  ((keys - ["$schema","name","owner","plugins","description","version","metadata","forceRemoveDeletedPlugins","allowCrossMarketplaceDependenciesOn","renames"])[]
   | "WARN: top-level key \"\(.)\" is not documented; Claude Code ignores it")
' "$CATALOG"
```

### Step 3: Check each entry's name and source

```bash
jq -r '
  .plugins | to_entries[] | .key as $i | .value as $p |
  ($p.name // "") as $name |
  (if ($p.name | type) != "string" then "FAIL plugins[\($i)]: \"name\" is required"
   elif ($name | test("^[A-Za-z0-9][A-Za-z0-9._-]*$") | not)
     then "FAIL \($name): the name must be letters, digits, . _ - and start with a letter or digit" else empty end),
  (if ($p | has("source") | not) then "FAIL \($name): \"source\" is required"
   elif ($p.source | type) == "string" then
     (if ($p.source == "." or ($p.source | startswith("./"))) then empty
      elif ($p.source | test("^(https?|git|ssh|file)://|^git@")) then "FAIL \($name): a URL string is not a source; use {\"source\": \"url\", \"url\": ...}"
      elif ($p.source | contains("/")) then "FAIL \($name): source \"\($p.source)\" must start with ./ ; for a GitHub repository use {\"source\": \"github\", \"repo\": ...}"
      else "NOTE \($name): bare source \"\($p.source)\" resolves only under metadata.pluginRoot" end)
   elif ($p.source | type) == "object" then
     ($p.source.source // "") as $kind |
     (if $kind == "github" then (if ($p.source.repo // "" | test("^[^/ ]+/[^/ ]+$")) then empty else "FAIL \($name): a github source needs \"repo\" as owner/repo" end)
      elif $kind == "url" then (if ($p.source.url | type) == "string" then empty else "FAIL \($name): a url source needs \"url\"" end)
      elif $kind == "git-subdir" then (if (($p.source.url | type) == "string") and (($p.source.path | type) == "string") then empty else "FAIL \($name): a git-subdir source needs \"url\" and \"path\"" end)
      elif $kind == "npm" then (if ($p.source.package | type) == "string" then empty else "FAIL \($name): an npm source needs \"package\"" end)
      elif $kind == "archive" then (if ($p.source.url // "" | startswith("https://")) then empty else "FAIL \($name): an archive source needs an https \"url\"" end)
      elif $kind == "command" then (if ($p.source.command | type) == "string" then empty else "FAIL \($name): a command source needs \"command\"" end)
      else "FAIL \($name): unknown source type \"\($kind)\" (github, url, git-subdir, npm, archive, command)" end)
   else "FAIL \($name): \"source\" must be a string or an object" end)
' "$CATALOG"
```

### Step 4: Check that relative sources exist

```bash
ROOT="$(cd "$(dirname "$CATALOG")/.." && pwd)"
PLUGIN_ROOT="$(jq -r '.metadata.pluginRoot // ""' "$CATALOG")"
jq -r '.plugins[] | select(.source | type == "string") | "\(.name)|\(.source)"' "$CATALOG" |
  while IFS='|' read -r name source; do
    case "$source" in
      . | ./*) target="$ROOT/$source" ;;
      */*) continue ;;
      *) target="$ROOT/${PLUGIN_ROOT:-.}/$source" ;;
    esac
    [ -d "$target" ] || echo "FAIL $name: source '$source' is not a directory under the marketplace root"
  done
```

### Step 5: Check duplicates and versions

```bash
ROOT="$(cd "$(dirname "$CATALOG")/.." && pwd)"
jq -r '.plugins | group_by(.name)[] | select(length > 1) | "FAIL \(.[0].name): listed \(length) times"' "$CATALOG"
jq -r '.plugins[] | select((.source | type == "string") and has("version")) | "\(.name)|\(.source)|\(.version)"' "$CATALOG" |
  while IFS='|' read -r name source version; do
    manifest="$ROOT/$source/.claude-plugin/plugin.json"
    [ -f "$manifest" ] || continue
    own="$(jq -r '.version // ""' "$manifest")"
    if [ -n "$own" ] && [ "$own" != "$version" ]; then
      echo "WARN $name: the entry says version $version and plugin.json says $own; plugin.json wins"
    fi
  done
```

### Step 6: Run the official validator

```bash
claude plugin validate "$(cd "$(dirname "$CATALOG")/.." && pwd)"
```

Run against the marketplace root, it checks the catalog and each entry. Its errors decide the
result when they differ from the steps above.

### Step 7: Optional deep audit, then report

With `--deep`, invoke `/validate-plugin` through the Skill tool for each relative-path entry.
A large catalog takes a long time: say how many plugins there are and confirm before starting.
Then give one verdict for the catalog. With `--strict`, count WARN as FAIL.

## Output

```text
MARKETPLACE AUDIT: <file>

JSON and top level:   PASS | FAIL
Plugins:              <count>
Names:                <count> ok, <count> refused
Sources:              <count> relative, <count> github, <count> other
  FAIL <name>: <reason>
Relative paths:       <count> resolve, <count> missing
Duplicates:           none | <name>
Version set twice:    none | <name>: entry <x>, plugin.json <y>
Official validator:   passed | failed: <error> | not run
Deep audit:           skipped | <name>: <both verdicts from /validate-plugin>

VERDICT: PASS | PASS WITH WARNINGS | FAIL (<count> entries cannot install)
```

A FAIL names an entry Claude Code cannot install, or a catalog it cannot read. A WARN is
something it ignores or overrides.

## Error Handling

| Situation                                   | What to do                                                                     |
| ------------------------------------------- | ------------------------------------------------------------------------------ |
| Catalog not found                           | Search with Glob for `.claude-plugin/marketplace.json`; ask which was meant    |
| Not valid JSON                              | Quote the `jq` message with its line; stop                                     |
| A `source` is an `owner/repo` string        | FAIL, and show the object form: `{"source": "github", "repo": "owner/repo"}`   |
| A bare source name with no `pluginRoot`     | FAIL in Step 4: the directory does not exist under the marketplace root        |
| An entry carries extra keys                 | Entries accept every `plugin.json` field; only a wrong type is a defect        |
| The `claude` CLI is not installed           | Skip Step 6 and mark the official validator "not run"                          |
| `--deep` on a catalog with hundreds of entries | State the count and confirm before running                                  |

## Examples

**The catalog in the current repository**

```text
/validate-marketplace .claude-plugin/marketplace.json
```

**A contributor's marketplace, cloned locally**

```text
/validate-marketplace ../their-marketplace
```

Typical finding: `FAIL linter: source 'your-org/linter' must start with ./ ; for a GitHub
repository use {"source": "github", "repo": ...}`.

**Catalog plus every plugin it lists**

```text
/validate-marketplace .claude-plugin/marketplace.json --deep
```

## Resources

- [references/marketplace-fields.md](references/marketplace-fields.md): every field and source form
- [Plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces): Anthropic's reference
- [Plugins reference](https://code.claude.com/docs/en/plugins-reference): the manifest fields an entry may carry
- `/validate-plugin` audits one plugin; this skill audits the catalog that lists many
