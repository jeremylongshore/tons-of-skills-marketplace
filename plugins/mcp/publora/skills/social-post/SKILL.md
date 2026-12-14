---
name: social-post
description: Use when the user wants to post or schedule to YouTube, a Facebook Page or Mastodon through Publora. YouTube needs a video on every post, Facebook publishes to Pages only, Mastodon caps at 500 characters. Not for the platforms that have their own skill. Trigger with "upload this video to YouTube", "post to my Facebook page" or "toot this on Mastodon".
allowed-tools: mcp__plugin_publora_publora__account_context, mcp__plugin_publora_publora__list_connections, mcp__plugin_publora_publora__list_posts, mcp__plugin_publora_publora__get_post, mcp__plugin_publora_publora__post_stats, mcp__plugin_publora_publora__profile_stats, mcp__publora__account_context, mcp__publora__list_connections, mcp__publora__list_posts, mcp__publora__get_post, mcp__publora__post_stats, mcp__publora__profile_stats
version: 1.0.5
author: Publora <support@publora.com>
license: MIT
compatibility: Designed for Claude Code with the Publora MCP server (https://mcp.publora.com/mcp, OAuth sign-in or an API key); if its tools are not available yet, add it with the command claude mcp add --transport http publora https://mcp.publora.com/mcp. Requires a Publora account with the target social account connected; the free Starter plan includes MCP access.
tags:
- publora
- youtube
- facebook
- mastodon
- social-media
- mcp
---

# Social Post (YouTube, Facebook, Mastodon)

## Overview

Create and schedule posts to YouTube, Facebook Pages, and Mastodon using the Publora MCP server. This skill covers platforms that work through standard posting without platform-specific complexity.

## Prerequisites

- A Publora account. The target account connected with OAuth in the [Publora dashboard](https://app.publora.com/dashboard): a YouTube channel, a Facebook Page (not a personal profile) or a Mastodon account.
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

### YouTube

**Video-only platform** - every post requires a video file.

#### Platform Limits

| Feature | Limit |
|---------|-------|
| Video title | 100 characters |
| Video description | 5,000 characters |
| Video duration | 12 hours |
| Video size | 256 GB |
| Video formats | MP4, MOV, AVI, WebM |

#### Platform Settings (via REST API)

```json
{
  "platformSettings": {
    "youtube": {
      "privacy": "public",
      "title": "My Video Title"
    }
  }
}
```

| Setting | Values | Default |
|---------|--------|---------|
| `privacy` | `"public"`, `"unlisted"`, `"private"` | `"public"` |
| `title` | string | Derived from first 70 chars of content |

Note: `platformSettings` is accepted by the MCP `create_post` and `update_post` tools as well as over REST. The schema is **strict**: a mistyped platform or key is rejected with a validation error rather than silently dropped.

### Facebook

**Pages only** - posts go to Facebook Pages, not personal profiles.

#### Platform Limits

| Feature | Limit |
|---------|-------|
| Post text | 2,200 characters (frontend) / 63,206 (API) |
| Images | Up to 10 per post |
| Image size | 10 MB |
| Video duration | 45 minutes |
| Video size | 2 GB |

#### Multi-Page Support

If you manage multiple Facebook Pages, each gets its own platform ID:
- `facebook-112233445566` (Page 1)
- `facebook-778899001122` (Page 2)

You can post to multiple pages in a single request.

### Mastodon

**Fediverse platform** - posts federate across the decentralized network.

#### Platform Limits

| Feature | Limit |
|---------|-------|
| Post text | 500 characters |
| Images | Up to 4 per post |
| Image size | 16 MB |
| Video size | ~99 MB |
| Image formats | JPEG, PNG, GIF, WebP |
| Video formats | MP4, WebM, MOV |

### Cross-Platform Posting

Post to multiple platforms at once:

```
Post this video to YouTube and this text to Facebook and Mastodon:
"Announcing our new feature - watch the demo!"
```

Publora handles platform-specific requirements automatically:
- YouTube gets the video with title/description
- Facebook gets the text + video
- Mastodon gets the text (500 char limit applies)

Before cross-posting or scheduling a batch, call `account_context` to check your remaining post quota and the latest date you can schedule.

---

## Output

`create_post` returns a `postGroupId` and the post's status: `draft` when no `scheduledTime` was sent, `scheduled` when a future time was sent, and with `publishNow: true` the post is sent right away at server time. Call `get_post` with the `postGroupId` to see the per-platform result, including the published post URL or the platform error.

Tell the user the status, the scheduled time in their timezone, and the `postGroupId` so the post can be edited with `update_post` or removed with `delete_post`.

## Error Handling

### YouTube Restrictions

1. **Video required**: YouTube does not support text-only or image posts
2. **Single video only**: One video per post
3. **Processing time**: Videos take seconds to minutes to process after upload
4. **Token refresh**: YouTube tokens expire after ~6 months, reconnect if needed

---

### Facebook Restrictions

1. **Pages only**: Cannot post to personal profiles via API
2. **WebP auto-converted**: WebP images become JPEG automatically
3. **59-day token**: Tokens auto-refresh, but may need reconnection if it fails
4. **No mixed media**: A post can have images OR video, not both

---

### Mastodon Restrictions

1. **mastodon.social only**: Currently connects only to mastodon.social instance
2. **Public visibility**: All posts are public by default
3. **No auto-threading**: Unlike X/Twitter and Threads, Mastodon doesn't split long content
4. **500-char strict**: Content over 500 characters will be rejected

---

## Examples

### YouTube Examples

```
Upload this tutorial video to YouTube:
"How to Build a REST API in 10 Minutes - Complete guide for beginners"
```

```
Upload this as an unlisted video (for internal sharing):
"Internal demo - Q1 dashboard features"
```

### Facebook Examples

```
Post this announcement to my Facebook Page:
"We're thrilled to announce our new product launch! Visit our website to learn more."
```

```
Post this to both my Facebook Pages:
"Holiday notice: Our offices will be closed on Monday."
```

```
Share these event photos on Facebook:
"Highlights from our company retreat! Great team, great memories."
```

### Mastodon Examples

```
Post this to Mastodon:
"Hello fediverse! We just shipped a major update to our open-source project. #opensource"
```

```
Share this screenshot on Mastodon:
"New feature: dark mode is here! #ui #darkmode"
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
