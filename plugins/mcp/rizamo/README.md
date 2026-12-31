# Rizamo for Claude Code

Run your social accounts from Claude Code. Draft, check and schedule posts, see how they did, and answer comments, messages and reviews.

Works with Instagram, Facebook, TikTok, Threads, LinkedIn, YouTube, Google Business Profile, Pinterest, X, Bluesky, Telegram, Discord, Mastodon and Slack.

The official [Rizamo](https://rizamo.com) plugin: three skills, in plain Markdown. No scripts, no hooks and no keys.

## Install

1. Install the plugin:

   ```text
   /plugin marketplace add rizamohq/claude-code-rizamo
   /plugin install rizamo@rizamo
   ```

2. Add Rizamo's MCP server. The plugin does not add it for you:

   ```bash
   claude mcp add --transport http --scope user rizamo https://mcp.rizamo.com/mcp
   ```

3. Run `/mcp`, choose rizamo and sign in. Choose the profiles Claude can reach.

Keep the name `rizamo` for the server: the skills use it. Rizamo is free for 2 social accounts, with no card. Posts and replies on X are paid from a prepaid balance.

## Skills

| Skill | What it does | Try |
| --- | --- | --- |
| `rizamo-publish` | Draft, check, schedule and publish | "Schedule this photo to Instagram and Facebook for Friday at 9" |
| `rizamo-report` | Compare a period with the one before, rank the posts | "How did our posts do this week?" |
| `rizamo-inbox` | Read what is open, draft the replies, send the approved ones | "Which comments still need a reply?" |

## You stay in charge

- The skills allow only Rizamo tools that read. Claude Code asks you before it creates, publishes, replies or deletes, unless your own settings allow it.
- The skills also tell Claude to show you each post or reply first. That is an instruction, not something code enforces.

## What it contacts

- `mcp.rizamo.com`: every tool call, with what you ask for, such as a post's text or a reply.
- `app.rizamo.com`: the sign-in, in your browser.
- `api.rizamo.com`: only when Claude uploads a file from your computer.

Rizamo then publishes to the networks you connected. You can remove Claude's access at any time in Rizamo.

## Links

- [Setup](https://docs.rizamo.com/connect-an-agent), [privacy](https://rizamo.com/legal/privacy/) and [terms](https://rizamo.com/legal/terms/)
- Support: hi@rizamo.com

The files here are under the [MIT license](LICENSE). The Rizamo name and logo are not.
