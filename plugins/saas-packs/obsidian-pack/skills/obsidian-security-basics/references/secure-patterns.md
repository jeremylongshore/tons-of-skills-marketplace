# Secure code patterns

Method names and versions were checked against `obsidian.d.ts` on 2026-12-25.

## Secret setting

The setting stores the ID of a secret. Obsidian keeps the value.

```typescript
import { SecretComponent, Setting } from 'obsidian';

new Setting(containerEl)
  .setName('API key')
  .addComponent((el) =>
    new SecretComponent(this.app, el)
      .setValue(this.plugin.settings.apiKeyId)
      .onChange(async (id) => {
        this.plugin.settings.apiKeyId = id ?? '';
        await this.plugin.saveSettings();
      }),
  );
```

`SecretStorage` and these two methods need Obsidian 1.11.4 or later.

## Link handler

```typescript
import { Notice, TFile, normalizePath } from 'obsidian';

const FOLDER = 'My plugin/';

function safePath(input: string | undefined): string | null {
  if (!input || input.split(/[\\/]/).includes('..')) return null;
  const path = normalizePath(input);
  return path.startsWith(FOLDER) ? path : null;
}

this.registerObsidianProtocolHandler('my-plugin', async (params) => {
  const path = safePath(params.path);
  if (!path) {
    new Notice('That link points outside the plugin folder.');
    return;
  }
  const file = this.app.vault.getAbstractFileByPath(path);
  if (file instanceof TFile) {
    await this.app.workspace.getLeaf().openFile(file);
  }
});
```

The path is refused, not repaired: removing `..` from a hostile path can leave another valid one.
This handler only opens files. If yours creates or changes them, show a confirmation first.
`params.action` always holds the registered action name, so use another parameter for sub-actions.

## Request wrapper

```typescript
import { requestUrl } from 'obsidian';

const HOSTS = new Set(['api.example.com']);

async function getJson(address: string, key: string): Promise<unknown> {
  const url = new URL(address);
  if (url.protocol !== 'https:' || !HOSTS.has(url.hostname)) {
    throw new Error(`Blocked request to ${url.hostname}`);
  }
  const response = await requestUrl({
    url: url.href,
    headers: { Authorization: `Bearer ${key}` },
  });
  return response.json;
}
```

`requestUrl` throws on a status of 400 or higher unless you pass `throw: false`. Report the status
and host, never the headers or body.

## Desktop-only code

```typescript
import { FileSystemAdapter, Platform } from 'obsidian';

if (Platform.isDesktopApp && this.app.vault.adapter instanceof FileSystemAdapter) {
  const base = this.app.vault.adapter.getBasePath();
  // Stay inside this folder.
}
```

Set `isDesktopOnly` to `true` in `manifest.json` only when the plugin cannot work without Node.js
or Electron.
