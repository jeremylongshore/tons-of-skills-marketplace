# REST API details (telegram-post)

## Post Options (via REST API)

Telegram-specific options available via REST API `platformSettings.telegram`:

| Option | Description |
|--------|-------------|
| `disableNotification` | Send silently (no sound) |
| `disableWebPagePreview` | No link preview cards |
| `protectContent` | Prevent forwarding/saving |

Caption-above-media is **not** settable: `showCaptionAboveMedia` is not an accepted key and sending it returns `400 PLATFORM_SETTING_UNKNOWN`.

Note: `platformSettings` is accepted by the MCP `create_post` and `update_post` tools as well as over REST. The schema is **strict**: a mistyped platform or key is rejected with a validation error rather than silently dropped.
