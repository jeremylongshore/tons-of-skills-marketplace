---
name: threads-post
description: Create and schedule Threads posts, multi-part chains, image carousels and reply control via Publora MCP. Use when the user wants to post to Meta's Threads, including long content that Publora splits into a connected chain of replies past 500 characters. Not for Instagram (use instagram-post) or X threads (use x-post). Trigger with "post this to Threads", "schedule a Threads post" or "turn this into a Threads chain".
allowed-tools: mcp__plugin_publora_publora__account_context, mcp__plugin_publora_publora__list_connections, mcp__plugin_publora_publora__list_posts, mcp__plugin_publora_publora__get_post, mcp__plugin_publora_publora__post_stats, mcp__plugin_publora_publora__profile_stats, mcp__publora__account_context, mcp__publora__list_connections, mcp__publora__list_posts, mcp__publora__get_post, mcp__publora__post_stats, mcp__publora__profile_stats
version: 1.0.5
author: Publora <support@publora.com>
license: MIT
compatibility: Designed for Claude Code with the Publora MCP server (https://mcp.publora.com/mcp, OAuth sign-in or an API key); if its tools are not available yet, add it with the command claude mcp add --transport http publora https://mcp.publora.com/mcp. Requires a Publora account with the target social account connected; the free Starter plan includes MCP access.
tags:
- publora
- threads
- social-media
- scheduling
- mcp
---

# Threads Post

## Overview

Create and schedule posts on Meta's Threads using the Publora MCP server. Supports single posts, multi-part chains (connected replies), image carousels (2-20 images) and reply control.

## Prerequisites

- A Publora account. Threads connected through Instagram OAuth in the [Publora dashboard](https://app.publora.com/dashboard).
- The Publora MCP server (`https://mcp.publora.com/mcp`) connected to your agent. If its tools are not available yet, add it yourself and sign in with OAuth: in Claude Code run `claude mcp add --transport http publora https://mcp.publora.com/mcp`, then `/mcp`.

Read these only when you need them:

- [Setup and REST API fallback](references/setup.md)
- [Publora tools for this skill](references/tools.md)
- [Troubleshooting](references/troubleshooting.md)

**Plans:** Works on the free Starter plan. Current limits and pricing: [publora.com/pricing](https://publora.com/pricing).

## Instructions

### Workflow

1. Call `account_context` to read the plan limits, then `list_connections`. Copy the target `platformId` verbatim; never build one by hand.
2. Check the text and media against the platform limits below.
3. Create the post with `create_post`. Without `scheduledTime` it stays a draft.
4. Show the user the final text, target account and time, and wait for confirmation before scheduling or publishing.
5. Schedule with a future ISO 8601 UTC `scheduledTime`, or publish now with `publishNow: true`, via `create_post` or `update_post`.
6. Confirm the result with `get_post`.

### Platform Limits

| Feature | Limit |
|---------|-------|
| Characters per post | 500 (per part in a chain) |
| Hashtags | 1 per post maximum |
| Links | 5 per post maximum |
| Images per carousel | 2-20 |
| Image size | 8 MB |
| Image formats | JPEG, PNG (WebP auto-converted) |
| Video duration | 5 minutes |
| Video size | 1 GB |
| Video formats | MP4, MOV |
| Posts per day | 250 |
| Replies per day | 1,000 |

### Multi-Part Chains

Put the whole text in one `content` field. Publora publishes it as a chain of connected replies, each part a reply to the previous one.

- **Automatic split:** content over 500 characters is split into a chain instead of being rejected. Splits prefer paragraph breaks, then line breaks, then sentence endings, then word boundaries. Automatically split parts get a ` (1/3)`-style suffix, and 10 of each part's 500 characters are reserved for it, so roughly 490 characters of your text land in each part. Emoji count as 2.
- **Your own breaks:** a line containing only `---` (with a newline before and after) sets a break. A complete set of `[1/3]`, `[2/3]`, `[3/3]` markers works too. Parts you separate yourself are published exactly as written, with no numbering added. An oversized `---` part is re-split automatically; an oversized `[n/m]` part is rejected with `THREAD_PART_TOO_LONG`.
- **Media:** attached to the first part only; later parts are text-only.
- **Permission:** a chain needs `threads_manage_replies` on the connection. Without it the post is rejected with `THREADS_PERMISSION_REQUIRED` **before any part is published**; reconnect the account in Publora Channels and approve every permission. Single posts and carousels don't need it.
- **Checking the result:** `get_post` returns `isThread: true` and one `threadParts[]` entry per part (`index`, `content`, `status`, `publishedId`). If a chain fails part-way (`THREAD_PARTIALLY_PUBLISHED`) or the outcome is unknown, the published parts are live: publish only the missing parts, never recreate the whole chain.

There is no `parts` array and no numbering or threading switch in MCP or REST: `content` is the only input.

### Reply Control

Control who can reply to your posts via REST API `platformSettings`:

| Value | Description |
|-------|-------------|
| `""` (empty) | Default platform behavior (anyone can reply) |
| `"everyone"` | Explicitly allow anyone to reply |
| `"accounts_you_follow"` | Only accounts you follow can reply |
| `"mentioned_only"` | Only mentioned accounts can reply |

Note: `platformSettings` is accepted by the MCP `create_post` and `update_post` tools as well as over REST. The schema is **strict**: a mistyped platform or key is rejected with a validation error rather than silently dropped.

## Output

`create_post` returns a `postGroupId` and the post's status: `draft` when no `scheduledTime` was sent, `scheduled` when a future time was sent, and with `publishNow: true` the post is sent right away at server time. Call `get_post` with the `postGroupId` to see the per-platform result, including the published post URL or the platform error.

Tell the user the status, the scheduled time in their timezone, and the `postGroupId` so the post can be edited with `update_post` or removed with `delete_post`.

## Error Handling

### Important Restrictions

1. **Single hashtag limit**: Threads allows maximum 1 hashtag per post. Additional hashtags are ignored by the platform.

2. **No post editing**: Once posted, Threads posts cannot be edited via API. Delete and repost if needed.

3. **Video carousels not supported**: Publora's carousel implementation supports images only. Standalone video posts work normally.

4. **Chains need `threads_manage_replies`**: connections made before that permission was granted must be reconnected before a multi-part chain can publish. Single posts and carousels are unaffected.

## Examples

#### Simple Text Post
```
Post this to Threads:
"Just discovered an amazing productivity hack that saved me 2 hours today. The key is batching similar tasks together."
```

#### Image Carousel
```
Create a Threads carousel with these 5 product evolution screenshots.
Caption: "From concept to launch - our 6-month journey. #buildinpublic"
```
Note: Requires 2-20 images. Videos in carousels are not supported.

#### Multi-Part Chain

Each `---`-separated block becomes its own reply in the chain, published as written with no numbering added:

```
Post this to Threads as a thread:
"Thread: 7 mistakes I made as a first-time founder

---

1. Hiring too fast. We went from 2 to 15 in 3 months. The culture suffered.

---

2. Ignoring unit economics. Revenue felt great until we calculated CAC..."
```

#### Scheduled Post
```
Schedule this for tomorrow at 10 AM:
"Monday motivation: The best time to start was yesterday. The second best time is now."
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
