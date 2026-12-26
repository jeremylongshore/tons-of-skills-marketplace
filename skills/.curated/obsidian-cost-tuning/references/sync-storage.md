# Free Up Sync Storage

Checked against Obsidian's help pages on 2026-12-26. Back up the vault before any of these.

## Contents

- [Fixes, least risky first](#fixes-least-risky-first)
- [Facts that are often wrong](#facts-that-are-often-wrong)
- [Sync without a paid plan](#sync-without-a-paid-plan)

## Fixes, least risky first

| Fix | How | What it loses |
| --- | --- | --- |
| Stop syncing a type or folder | **Settings → Sync → Selective sync** or **Excluded folders**, on each device | Nothing, but space already used is not freed |
| Prune | Delete large files, wait for Sync, then **Prune** beside **Vault size over limit** | The deleted files |
| Wait two weeks | Remove attachments from the vault, then wait | The attachments; note history stays |
| Start a new remote vault | Set the exclusions first, then connect | All version history |

The **Prune** and **View largest files** buttons appear only when the account is over its limit.

## Facts that are often wrong

- There is no `sync-exclude.json`. Exclusions are set in the app, and Sync settings do not sync between devices.
- Hidden files and folders, such as `.git`, are never synced. The settings folder `.obsidian` is.
- A plugin's `data.json` holds its settings. It is not a cache, and deleting it can lose the user's configuration.
- Compressing an image in place replaces the original on every device.

## Sync without a paid plan

Use only one sync method for each vault. Two at once can create conflicts and duplicates.

| Method | Suits | Watch for |
| --- | --- | --- |
| Git with the Obsidian Git plugin | People who already use Git | Conflicts are fixed by hand; ignore `.obsidian/workspace.json` |
| Syncthing | Computers that are often on together | Both devices must be online at the same time |
| iCloud Drive | Apple devices only | Files may be offloaded until they are opened |
