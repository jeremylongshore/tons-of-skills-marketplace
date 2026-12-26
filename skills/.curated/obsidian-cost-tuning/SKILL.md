---
name: obsidian-cost-tuning
description: 'Work out which Obsidian Sync plan a vault needs, why Sync storage is full, and which plugins may call paid APIs.
  Use when choosing between Sync Standard and Plus, when Sync stops because storage is full, or when checking Obsidian costs.
  Trigger with phrases like "obsidian costs", "obsidian sync storage", "sync storage full", "reduce obsidian costs",
  "obsidian publish costs".

  '
allowed-tools: Read, Bash(du:*), Bash(find:*), Bash(sort:*), Bash(head:*), Grep
argument-hint: '[path to the vault]'
version: 1.17.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- obsidian
- cost-optimization
- sync
- publish
- storage
compatibility: Designed for Claude Code
---
# Obsidian Cost Tuning

## Overview

Measure a vault, find the cheapest Sync plan that fits, and explain what is filling the storage. This skill only reads.
Deleting, moving or compressing files stays with the user, because Sync copies those changes to every device.

## Prerequisites

- The path to the vault on this computer
- The user's current Sync plan and storage use, from **Settings → Sync**
- No API key or sign-in. This skill does not contact Obsidian.

## Instructions

### Step 1: Measure the vault

Replace the path. These commands change nothing.

```bash
VAULT="$HOME/MyVault"
du -sh "$VAULT"
# Standard refuses files over 5 MB; Plus refuses files over 200 MB
find "$VAULT" -type f -size +5M -not -path '*/.trash/*' -exec du -h {} + | sort -rh | head -20
```

### Step 2: Choose the plan

| Check | Standard | Plus |
| --- | --- | --- |
| Synced vaults | 1 | 10 |
| Largest file | 5 MB | 200 MB |
| Storage for the whole account | 1 GB | 10 GB, up to 100 GB for more money |
| Version history | 1 month | 12 months |

Every row must fit. A 300 MB vault with one 40 MB PDF needs Plus, or that PDF must stay out of Sync.

The size on disk is a **lower limit**. Version history also counts, and so do other vaults on the account. Use the figure in
**Settings → Sync → Storage usage** for the decision. It can be 30 minutes behind.

Prices change. Read them at [obsidian.md/pricing](https://obsidian.md/pricing) and state the date.

### Step 3: Find why storage is full

1. Ask for the list under **View largest files**. It shows the remote vault, which can hold files already deleted here.
2. Check **Selective sync**: images, audio, videos and PDFs are on by default.
3. Check **Excluded folders**. Excluding a file does not remove a copy that is already on the server.
4. Suggest a fix from [sync-storage.md](references/sync-storage.md) and explain what it loses.

### Step 4: Find plugins that may cost money

Use Grep to search `.obsidian/plugins/*/main.js` for `requestUrl` or `fetch(`, and list the plugin names. A match means only
that the plugin can use the network. Most are free. Ask which ones have a paid API key.

Do not open `data.json` files. They hold plugin settings and can hold API keys.

### Step 5: Check Publish

Publish is priced per site, not per page or by traffic. Fewer pages do not lower the bill. Fewer sites do. Each site can
hold 4 GB, with files up to 50 MB. Put large videos on a video host.

## Output

- Vault size, and each file over the limit of the plan
- The cheapest plan that fits, with the row that decided it
- What fills the storage, and one suggested fix with what it loses
- Plugins that can use the network, marked "paid" only when the user confirmed it
- What was not checked, such as storage use that the user did not provide

## Error Handling

| Problem | Cause | Action |
| --- | --- | --- |
| Storage is full but the vault is small | Version history, another vault, or old files on the server | Compare with **View largest files** |
| Storage did not fall after deleting | Attachments stay in version history for up to two weeks | Prune, or wait |
| A file never syncs | It is over the plan's file limit, or its type is off | Check the size, then **Selective sync** |
| `find` prints nothing | No file over 5 MB, or a wrong path | Confirm that `du` shows a real size |

## Examples

**A small vault that does not fit Standard.** `du` shows 640 MB, and one lecture recording is 85 MB. Storage fits
Standard, but the recording is over 5 MB. Answer: use Standard and keep the recording outside the vault, or pay for Plus.

**Sync stopped at 1 GB.** The vault is 400 MB, but the server also holds videos that were deleted yesterday. Answer: use
**Prune**. The plan does not need to change.

## Resources

- [Free up Sync storage, and sync without a plan](references/sync-storage.md)
- [Plans and storage limits](https://obsidian.md/help/sync/plans)
- [Sync settings and selective syncing](https://obsidian.md/help/sync/settings)
- [Media files on Publish](https://obsidian.md/help/publish/media)
