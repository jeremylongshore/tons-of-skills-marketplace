# Publora for Claude Code

Draft, schedule and publish social posts from Claude Code to LinkedIn, X, Instagram, Threads, TikTok, YouTube, Facebook, Bluesky, Mastodon and Telegram.

The plugin works with the hosted [Publora](https://publora.com) MCP server (`https://mcp.publora.com/mcp`) and has nine skills that know each platform's limits and formatting rules. You sign in to Publora with OAuth the first time a tool runs. No API key to paste.

## Install

```bash
claude plugin marketplace add publora-team/claude-code-publora
claude plugin install publora@publora
```

Then run `/mcp`, select the Publora server and sign in in the browser window that opens.

Installed the skills from another marketplace that does not ship `.mcp.json`? Add the server yourself, then run `/mcp` and sign in:

```bash
claude mcp add --transport http publora https://mcp.publora.com/mcp
```

Headless machine? Create an API key at [app.publora.com/dashboard/api](https://app.publora.com/dashboard/api) and add the server with `Authorization: Bearer sk_...` instead, as shown in the [client setup docs](https://docs.publora.com/mcp/client-setup).

## Requirements

- A Publora account with at least one social account connected. The free Starter plan includes MCP access; plans and limits: [publora.com/pricing](https://publora.com/pricing)
- Claude Code with plugin support

## Skills

| Skill | Use it for |
|---|---|
| `linkedin-post` | Text, images, video, PDF documents and @mentions |
| `linkedin-analytics` | Post and account statistics, reactions, comments, reshares |
| `x-post` | Tweets and auto-threaded long posts |
| `instagram-post` | Images, carousels, reels and stories |
| `threads-post` | Posts, carousels and multi-part chains |
| `tiktok-post` | Videos and photo carousels with privacy settings |
| `bluesky-post` | Posts up to 300 characters with images or video |
| `telegram-post` | Channel and group posts through a bot |
| `social-post` | YouTube, Facebook Pages and Mastodon |

Posts are created as drafts unless you ask for a time or to publish now. The skills ask Claude to show you the final text and target account before scheduling or publishing. Only read-only Publora tools are pre-approved in `allowed-tools` (under both the plugin's server name and a server you added yourself as `publora`), so Claude Code asks for your permission before any create, update, delete or engagement call.

## What the plugin touches

- Network: `https://mcp.publora.com/mcp` only. Installed from this repository, the plugin adds that server for you; from another marketplace, you add it yourself with `claude mcp add`.
- No scripts, hooks or local files

## Source

The skill text follows the official [publora/skills](https://github.com/publora/skills) repository, restructured into the Overview / Prerequisites / Instructions / Output / Error Handling / Examples / Resources layout.

## Support

support@publora.com · [docs.publora.com](https://docs.publora.com)

## License

MIT
