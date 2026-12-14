---
name: instagram-post
description: 'Use when the user wants to post or schedule to Instagram through Publora: a single image, a 2-10 image carousel, a Reel or a Story. Requires a Business account and an image or video; text-only posts are rejected by the API. Not for Threads (use threads-post). Trigger with "post this to Instagram", "schedule an Instagram reel", "make an Instagram carousel" or "share an IG story".'
allowed-tools: mcp__plugin_publora_publora__account_context, mcp__plugin_publora_publora__list_connections, mcp__plugin_publora_publora__list_posts, mcp__plugin_publora_publora__get_post, mcp__plugin_publora_publora__post_stats, mcp__plugin_publora_publora__profile_stats, mcp__publora__account_context, mcp__publora__list_connections, mcp__publora__list_posts, mcp__publora__get_post, mcp__publora__post_stats, mcp__publora__profile_stats
version: 1.0.5
author: Publora <support@publora.com>
license: MIT
compatibility: Designed for Claude Code with the Publora MCP server (https://mcp.publora.com/mcp, OAuth sign-in or an API key); if its tools are not available yet, add it with the command claude mcp add --transport http publora https://mcp.publora.com/mcp. Requires a Publora account with the target social account connected; the free Starter plan includes MCP access.
tags:
- publora
- instagram
- social-media
- scheduling
- mcp
---

# Instagram Post

## Overview

Create and schedule Instagram posts using the Publora MCP server. Supports image posts, carousels (2-10 images), Reels, and Stories. Requires an Instagram Business account.

## Prerequisites

- A Publora account. An Instagram Business account connected with OAuth in the [Publora dashboard](https://app.publora.com/dashboard). Personal and Creator accounts are not supported by the API.
- The Publora MCP server (`https://mcp.publora.com/mcp`) connected to your agent. If its tools are not available yet, add it yourself and sign in with OAuth: in Claude Code run `claude mcp add --transport http publora https://mcp.publora.com/mcp`, then `/mcp`.

Read these only when you need them:

- [Setup and REST API fallback](references/setup.md)
- [Publora tools for this skill](references/tools.md)
- [REST API details](references/rest-api.md)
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

### Platform Limits (API vs Native App)

These limits are specific to the Instagram Graph API and differ from native app limits:

#### Images

| Feature | API Limit |
|---------|-----------|
| **Formats** | JPEG, PNG, WebP (WebP is auto-converted). Animated GIF, BMP and TIFF are rejected. |
| Max file size | 8 MB |
| Carousel images | 2-10 (native app allows 20) |
| Aspect ratios | 4:5 (portrait) to 1.91:1 (landscape) |

#### Videos

| Feature | Reels | Stories | Carousel Videos |
|---------|-------|---------|-----------------|
| Max duration | **15 minutes** (only 5-90s eligible for Reels tab) | 60 seconds | 60 seconds |
| Min duration | 3 seconds | 3 seconds | 3 seconds |
| Max file size | 300 MB | 100 MB | 300 MB |
| Formats | MP4, MOV | MP4, MOV | MP4, MOV |

#### Captions

| Feature | Limit |
|---------|-------|
| Caption length | 2,200 characters |
| Visible before "more" | First 125 characters |
| Hashtags | 30 per post (included in caption) |

#### Rate Limits

- **50 posts per 24 hours** (some accounts report 25)

## Output

`create_post` returns a `postGroupId` and the post's status: `draft` when no `scheduledTime` was sent, `scheduled` when a future time was sent, and with `publishNow: true` the post is sent right away at server time. Call `get_post` with the `postGroupId` to see the per-platform result, including the published post URL or the platform error.

Tell the user the status, the scheduled time in their timezone, and the `postGroupId` so the post can be edited with `update_post` or removed with `delete_post`.

## Error Handling

### Important Restrictions

1. **Animated GIF, BMP and TIFF are rejected.** JPEG, PNG and WebP are accepted, with WebP auto-converted.

2. **Business account required**: Personal and Creator accounts cannot post via API. Only Business accounts work.

3. **Media required on every post**: Instagram does not support text-only posts. Every post needs at least one image or video.

4. **No mixed media in carousels**: A carousel must be either all images OR all videos (via separate posts), not both.

5. **Stories disappear**: Stories are ephemeral and disappear after 24 hours.

6. **Reel is the default**: Videos are published as Reels by default. To post a Story, use the REST API with `videoType: "STORIES"`.

## Examples

#### Single Image Post
```
Post this to Instagram:
"Morning coffee and code. Best way to start the day. #devlife #coding"

[Attach JPEG image]
```
**Formats:** JPEG, PNG and WebP all work; WebP is converted before publishing.

#### Carousel Post
```
Create an Instagram carousel with these 5 product screenshots.
Caption: "Our app evolution over 6 months. Swipe to see the journey! #buildinpublic"
```
Note: Requires 2-10 JPEG images. Cannot mix images and videos in carousels.

#### Reel
```
Post this video as a Reel:
"60-second tutorial on our new feature. #tutorial #app"
```
Videos default to Reels. Set `videoType: "STORIES"` via REST API for Stories.

#### Story
```
Post this 30-second clip as a Story (will disappear after 24 hours).
```
Requires `platformSettings.instagram.videoType: "STORIES"` via REST API.

#### Scheduled Post
```
Schedule this for tomorrow at 10 AM:
"New feature announcement coming soon! Stay tuned."
[Attach JPEG image]
```

## Resources

- [Setup and REST API fallback](references/setup.md)
- [Publora tools for this skill](references/tools.md)
- [REST API details](references/rest-api.md)
- [Troubleshooting](references/troubleshooting.md)
- Publora docs: https://docs.publora.com
- MCP client setup: https://docs.publora.com/mcp/client-setup
- MCP tools reference: https://docs.publora.com/mcp/tools-reference
- Plans and limits: https://publora.com/pricing
- Source skills: https://github.com/publora/skills
