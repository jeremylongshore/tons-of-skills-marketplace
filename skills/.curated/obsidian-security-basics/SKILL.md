---
name: obsidian-security-basics
description: 'Implement secure Obsidian plugin development practices. Covers credential

  storage, input validation, XSS prevention, network security, URI handler

  safety, and Electron security. Use when handling user data, storing API keys,

  making network requests, or preparing for community plugin submission.

  Trigger with phrases like "obsidian security", "secure obsidian plugin",

  "obsidian data protection", "obsidian privacy", "obsidian api key storage".

  '
allowed-tools: Read, Write, Edit, Bash(npm:*), Grep
version: 1.17.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- obsidian
- security
- authentication
- privacy
- electron
compatibility: Designed for Claude Code
---
# Obsidian Security Basics

## Overview

Review and fix the security of an Obsidian plugin: secrets, HTML rendering, `obsidian://` links, network requests and desktop-only code. A plugin can read the whole vault and reach the network, so treat every outside input as hostile.

## Prerequisites

- The plugin's TypeScript source and `manifest.json`
- `minAppVersion` from the manifest; secret storage needs 1.11.4 or later
- The [plugin guidelines](https://docs.obsidian.md/Plugins/Releasing/Plugin+guidelines)

## Instructions

### Step 1: Find the risky code

Grep the source folder for each pattern, then Read every match in context:

| Pattern | Risk |
|---------|------|
| `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Script injection |
| `eval(`, `new Function(` | Running untrusted code |
| `apiKey`, `token`, `secret`, `password` near `saveData` | Secrets in a synced file |
| `registerObsidianProtocolHandler` | Actions started by any web page |
| `fetch(`, `requestUrl(` | Undisclosed or unsafe requests |
| `require('electron')`, `child_process`, `fs` | Breaks on mobile; reaches outside the vault |

### Step 2: Move secrets out of `data.json`

`saveData` writes to the vault, where sync tools and Git copy it. Store the value in secret storage and save only its ID:

```typescript
this.app.secretStorage.setSecret('my-plugin-api-key', value);
const key = this.app.secretStorage.getSecret('my-plugin-api-key');
```

If `minAppVersion` is below 1.11.4, raise it or ask for the key each session. After moving a key, tell the user to replace it, because older copies remain in sync history.

### Step 3: Render outside content safely

Use text wherever possible. If HTML is required, use Obsidian's sanitizer. Do not filter HTML with regular expressions; they miss cases.

```typescript
import { sanitizeHTMLToDom } from 'obsidian';

container.createEl('p', { text: untrustedText });
container.append(sanitizeHTMLToDom(untrustedHtml));
```

### Step 4: Lock down `obsidian://` links

Any web page can open one. Accept only named actions, refuse any path containing `..`, and ask the user before writing. `normalizePath` tidies a path but does not make it safe. See the [handler example](references/secure-patterns.md#link-handler).

### Step 5: Restrict network requests

Send requests with `requestUrl` over HTTPS to a fixed list of hosts. List each host and its purpose in the README. Keep keys, note text and full responses out of logs. See the [request wrapper](references/secure-patterns.md#request-wrapper).

### Step 6: Apply the fixes and check again

1. Use Edit to change existing files and Write for a new helper file.
2. Run the plugin's build and its tests.
3. Repeat the searches from Step 1 and explain every remaining match.
4. Test in a separate vault, never the user's own.

## Output

- A findings table: file and line, risk, fix, status
- The edited files
- Keys the user must replace
- Remaining matches, each with the reason it is safe
- What was not tested, such as mobile

## Error Handling

| Issue | Cause | Solution |
|-------|-------|----------|
| `secretStorage` is undefined | Obsidian is older than 1.11.4 | Raise `minAppVersion` or ask each session |
| `setSecret` throws | The ID has capitals or symbols | Use lowercase letters, numbers and dashes |
| Sanitized HTML lost its layout | The sanitizer removed unsafe markup | Build that part with `createEl` |
| Plugin fails on mobile | Electron or Node.js code ran there | Guard it with `Platform.isDesktopApp` |
| Key already committed to Git | It was in `data.json` | Replace the key; deleting the file is not enough |

## Examples

### Fix a stored API key

Input: `await this.saveData({ apiKey: this.key })` in `main.ts`, with `minAppVersion` 1.12.0.

Output: the key moves to `secretStorage`, `data.json` keeps only `apiKeyId`, and the report says: "Replace this key with your provider. The old one is still in your sync history."

### Review before submission

Input: "Is my plugin safe to submit?"

Output: "Two problems. `view.ts:41` puts a web response into `innerHTML`; fixed with `sanitizeHTMLToDom`. `main.ts:88` accepts any path from a link; now limited to the plugin's folder. Not tested on mobile."

## Resources

- [Secure code patterns](references/secure-patterns.md)
- [Obsidian API types](https://github.com/obsidianmd/obsidian-api/blob/master/obsidian.d.ts)
- [Electron security](https://www.electronjs.org/docs/latest/tutorial/security)
- Related skills: `obsidian-prod-checklist`, `obsidian-deploy-integration`
