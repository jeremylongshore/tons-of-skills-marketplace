# Troubleshooting (telegram-post)

## Troubleshooting

| Error | Cause | Solution |
|-------|-------|----------|
| "Bot not admin" | Bot missing admin permissions | Add bot as admin with `can_post_messages` |
| "Channel not found" | Wrong channel name/ID, or the bot is not in the channel | Verify `@channelname` or the `-100…` chat ID, and add the bot as an administrator |
| "Invite links cannot identify a channel for a bot" | A `t.me/+…` invite link was entered | Use the channel's `-100…` chat ID or a `t.me/c/…` message link |
| `MEDIA_CAPTION_TOO_LONG` | Caption > 1,024 chars | Shorten caption or use text-only post |
| "Bad Request: file is too big" | File > 50 MB | Compress video/image to under 50 MB |
| "Mixed media not supported" | Images + video in same post | Use one media type per post |
