---
name: obsidian-hello-world
description: 'Create a minimal working Obsidian plugin with commands, settings, modals,
  and ribbon icons.

  Use when building your first plugin feature, testing your setup,

  or learning basic Obsidian plugin patterns.

  Trigger with phrases like "obsidian hello world", "first obsidian plugin",

  "obsidian quick start", "simple obsidian plugin".

  '
allowed-tools: Read, Write, Edit, Bash(npm:*), Glob
version: 1.17.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- obsidian
- testing
- getting-started
compatibility: Designed for Claude Code
---
# Obsidian Hello World

## Overview

Build a minimal working Obsidian plugin demonstrating the five core building blocks: commands (palette + editor + checkCallback), settings tab with typed config, ribbon icons, modals, and status bar. Every snippet uses real Obsidian API.

## Prerequisites

- Completed `obsidian-install-auth` setup (symlinked dev vault, `npm run dev` working)
- Build pipeline producing `main.js` from `src/main.ts`

## Instructions

### Step 1: Read the project

Use Glob to find `manifest.json` and `src/main.ts`, then Read both. Keep the existing plugin `id` and class name. If `src/main.ts` already holds working code, show the user what would change before replacing it.

### Step 2: Write the plugin source

Write `src/main.ts` from [the complete source](references/plugin-source.md). It has five parts:

1. **Settings:** an interface, defaults, and `Object.assign({}, DEFAULT_SETTINGS, await this.loadData())`.
2. **Plugin class:** ribbon icon, status bar and commands, all registered in `onload()`.
3. **Settings tab:** text, toggle and dropdown controls that save on change.
4. **Modal:** builds its content in `onOpen()` and empties it in `onClose()`.
5. **Vault events:** wrapped in `registerEvent()` so Obsidian removes them on unload.

Pick the command type by when the command should be available:

```typescript
this.addCommand({
  id: 'insert-date',
  name: "Insert today's date",
  editorCallback: (editor: Editor) => {
    editor.replaceSelection(moment().format(this.settings.dateFormat));
  },
});
```

Use `callback` for commands that always work, `editorCallback` for ones that need an open note, and `checkCallback` to show a command only under a condition.

### Step 3: Adjust to the request

Edit the greeting, icon and command names to match what the user asked for. Remove any part they do not need.

### Step 4: Build and Test

```bash
set -euo pipefail
npm run build

# In Obsidian:
# 1. Settings > Community plugins > Enable your plugin
# 2. Click the sparkles icon in the ribbon
# 3. Ctrl+P > "Show greeting"
# 4. Ctrl+P > "Count words in current note" (open a .md file first)
# 5. Ctrl+P > "Show greeting modal"
# 6. Settings > My Plugin > change the greeting
# 7. Check the status bar at bottom for word count
```

## Output

- Working plugin with:
  - Three command types: `callback`, `editorCallback`, `checkCallback`
  - Settings tab with text, toggle, and dropdown controls
  - Ribbon icon with click handler
  - Modal dialog with interactive button
  - Status bar widget with live word count
  - Event listeners for file-open and file-create

## Error Handling

| Error | Cause | Solution |
|-------|-------|----------|
| Plugin not loading | Build errors or bad manifest | Check console (Ctrl+Shift+I) for red errors |
| Settings not saving | Missing `await` on `saveData` | Always `await this.saveSettings()` in `onChange` |
| Command greyed out | `editorCallback` needs active editor | Open a markdown note, or use `callback` instead |
| Ribbon icon missing | Invalid icon name | Use Lucide icon names: `sparkles`, `file-text`, `search` |
| Status bar not updating | Event not registered | Wrap in `this.registerEvent()` for auto-cleanup |
| "New file" notice for every note at startup | `create` fires while the vault loads | Register it inside `workspace.onLayoutReady()` |
| Settings reset on restart | Forgot `saveData` call | `loadData` returns null on first run — `Object.assign` handles this |

## Examples

**Request:** "Make a first plugin that inserts today's date."

**Result:** `src/main.ts` with the settings, the `insert-date` command and a settings tab for the date format. Running it at 9 pm local time inserts today's local date, not the UTC date.

See [more examples](references/examples.md) for icon names, a command type table and a hotkey-ready command.

## Resources

- [Obsidian Plugin API](https://docs.obsidian.md/Reference/TypeScript+API)
- [Plugin Development Workflow](https://docs.obsidian.md/Plugins/Getting+started/Development+workflow)
- [Lucide Icons](https://lucide.dev/icons/) — icon names for `addRibbonIcon`
- [Obsidian Hub](https://publish.obsidian.md/hub/) — community knowledge base

## Next Steps

- Set up hot-reload development: `obsidian-local-dev-loop`
- Build advanced UI (views, fuzzy search, context menus): `obsidian-core-workflow-b`
- Apply production patterns: `obsidian-sdk-patterns`
