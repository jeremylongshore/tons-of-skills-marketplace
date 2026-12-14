---
name: x-post
description: Use when the user wants to post or schedule to X (Twitter) through Publora, including threads auto-split past 280 characters, up to 4 images, or a video up to 140 seconds. X needs a paid Publora plan. Not for Threads or Bluesky (each has its own skill). Trigger with "tweet this", "post this to X", "schedule an X thread" or "turn this into a Twitter thread".
allowed-tools: mcp__plugin_publora_publora__account_context, mcp__plugin_publora_publora__list_connections, mcp__plugin_publora_publora__list_posts, mcp__plugin_publora_publora__get_post, mcp__plugin_publora_publora__post_stats, mcp__plugin_publora_publora__profile_stats, mcp__publora__account_context, mcp__publora__list_connections, mcp__publora__list_posts, mcp__publora__get_post, mcp__publora__post_stats, mcp__publora__profile_stats
version: 1.0.5
author: Publora <support@publora.com>
license: MIT
compatibility: Designed for Claude Code with the Publora MCP server (https://mcp.publora.com/mcp, OAuth sign-in or an API key); if its tools are not available yet, add it with the command claude mcp add --transport http publora https://mcp.publora.com/mcp. Requires a Publora account with the target social account connected; X posting needs a paid Publora plan (X is not on the free Starter plan).
tags:
- publora
- x
- twitter
- social-media
- scheduling
- mcp
---

# X/Twitter Post

## Overview

Create and schedule posts to X (Twitter) using the Publora MCP server. Supports text posts, images (up to 4), videos, and automatic thread splitting for long-form content.

## Prerequisites

- A Publora account. A paid Publora plan (X is not on the free Starter plan) and X connected with OAuth in the [Publora dashboard](https://app.publora.com/dashboard).
- The Publora MCP server (`https://mcp.publora.com/mcp`) connected to your agent. If its tools are not available yet, add it yourself and sign in with OAuth: in Claude Code run `claude mcp add --transport http publora https://mcp.publora.com/mcp`, then `/mcp`.

Read these only when you need them:

- [Setup and REST API fallback](references/setup.md)
- [Publora tools for this skill](references/tools.md)
- [Troubleshooting](references/troubleshooting.md)

**Plans:** Requires a paid plan (X API costs are passed through). Current limits and pricing: [publora.com/pricing](https://publora.com/pricing).

**Important:** X/Twitter is NOT available on the free Starter plan due to Twitter API costs.

## Instructions

### Workflow

1. Call `account_context` to read the plan limits, then `list_connections`. Copy the target `platformId` verbatim; never build one by hand.
2. Check the text and media against the platform limits below.
3. Create the post with `create_post`. Without `scheduledTime` it stays a draft.
4. Show the user the final text, target account and time, and wait for confirmation before scheduling or publishing.
5. Schedule with a future ISO 8601 UTC `scheduledTime`, or publish now with `publishNow: true`, via `create_post` or `update_post`.
6. Confirm the result with `get_post`.

### Platform Limits

| Feature | API Limit | Notes |
|---------|-----------|-------|
| Characters | 280 | Emojis count as 2 characters |
| Images | Up to 4 | Auto-converted to PNG (max 1000px width) |
| Video duration | **2 min 20 s (140 s)** | Publora validates X videos at 140 s |
| Video size | 512 MB | MP4, MOV formats |
| Threading | Automatic | Content over 280 chars split with `(1/N)` markers |

### Character Counting

X has specific character counting rules that Publora handles automatically:

- Standard characters = 1
- **Emojis = 2 characters**
- URLs counted by literal length
- Thread markers reserve 10 characters per tweet

### Auto-Threading

When content exceeds 280 characters, Publora automatically creates a connected thread:

1. Content split at paragraph breaks, then sentence boundaries, then word boundaries
2. Each part numbered with `(1/N)`, `(2/N)` format
3. Tweets connected via X's `reply_to_id` parameter

#### Manual Thread Breaks

Use `---` on its own line to force a thread break:

```
This is my first tweet in the thread.

---

This is my second tweet in the thread.

---

And this is my third tweet!
```

## Output

`create_post` returns a `postGroupId` and the post's status: `draft` when no `scheduledTime` was sent, `scheduled` when a future time was sent, and with `publishNow: true` the post is sent right away at server time. Call `get_post` with the `postGroupId` to see the per-platform result, including the published post URL or the platform error.

Tell the user the status, the scheduled time in their timezone, and the `postGroupId` so the post can be edited with `update_post` or removed with `delete_post`.

## Error Handling

### Important Restrictions

1. **Paid plan required**: X/Twitter is excluded from the free Starter plan due to Twitter API costs.

2. **140-second video limit**: Publora validates X videos at 2 minutes 20 seconds (140 seconds). Longer videos fail validation.

3. **Image auto-conversion**: All images are converted to PNG (max 1000px width) before upload. Animated GIFs lose animation.

4. **No image+video mix**: A tweet can have images OR video, not both.

5. **Media on first tweet only**: In threads, images/video attach to the first tweet only.

## Examples

#### Simple Tweet
```
Post this to X:
"Just shipped our new API documentation. Check it out!"
```

#### Tweet with Images
```
Post this to Twitter with screenshots of the new dashboard:
"Before and after our redesign. What do you think?"
```
Note: Up to 4 images allowed. All images auto-converted to PNG.

#### Long-Form Thread
```
Create a Twitter thread:
"Thread: 5 lessons from building our startup

---

1. Ship early, iterate fast. We launched with a buggy MVP and improved based on real feedback.

---

2. Talk to users daily. Our best features came from customer conversations.

---

3. Focus beats features. We killed 3 products to focus on the one that worked."
```

#### Scheduled Tweet
```
Schedule this for tomorrow at 9 AM:
"Monday motivation: Start before you're ready."
```

## Resources

- [Setup and REST API fallback](references/setup.md)
- [Publora tools for this skill](references/tools.md)
- [Troubleshooting](references/troubleshooting.md)
- Publora docs: https://docs.publora.com
- MCP client setup: https://docs.publora.com/mcp/client-setup
- MCP tools reference: https://docs.publora.com/mcp/tools-reference
- Plans and limits: https://publora.com/pricing
- Source skills: https://github.com/publora/skills
