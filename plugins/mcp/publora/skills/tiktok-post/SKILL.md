---
name: tiktok-post
description: Use when the user wants to upload or schedule a TikTok video through Publora, with privacy, comment, duet, stitch and commercial-disclosure settings. Video runs 3 seconds to 10 minutes at 23+ FPS; carousels take up to 35 images. Unaudited apps can publish private videos only. Not for Reels (use instagram-post). Trigger with "post this video to TikTok", "schedule a TikTok" or "make a TikTok photo carousel".
allowed-tools: mcp__plugin_publora_publora__account_context, mcp__plugin_publora_publora__list_connections, mcp__plugin_publora_publora__list_posts, mcp__plugin_publora_publora__get_post, mcp__plugin_publora_publora__post_stats, mcp__plugin_publora_publora__profile_stats, mcp__publora__account_context, mcp__publora__list_connections, mcp__publora__list_posts, mcp__publora__get_post, mcp__publora__post_stats, mcp__publora__profile_stats
version: 1.0.5
author: Publora <support@publora.com>
license: MIT
compatibility: Designed for Claude Code with the Publora MCP server (https://mcp.publora.com/mcp, OAuth sign-in or an API key); if its tools are not available yet, add it with the command claude mcp add --transport http publora https://mcp.publora.com/mcp. Requires a Publora account with the target social account connected; the free Starter plan includes MCP access.
tags:
- publora
- tiktok
- social-media
- scheduling
- mcp
---

# TikTok Post

## Overview

Upload and schedule videos to TikTok using the Publora MCP server. Supports privacy controls, interaction settings (comments, duet, stitch), and commercial content disclosure.

## Prerequisites

- A Publora account. TikTok connected with OAuth in the [Publora dashboard](https://app.publora.com/dashboard).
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

**Critical API limits that differ from native TikTok app:**

#### Video Requirements

| Specification | API Limit | Native App |
|---------------|-----------|------------|
| **Max duration** | **10 minutes** | 60 minutes |
| Min duration | 3 seconds | 3 seconds |
| Max file size | 4 GB | 4 GB |
| Min frame rate | **23 FPS** | 23 FPS |
| Formats | MP4, MOV, WebM | MP4, MOV, WebM |

#### Caption Limits

| Element | API Limit | Native App |
|---------|-----------|------------|
| Caption length | **2,200 characters** | 4,000 characters |
| Hashtags | Included in caption count | Included in caption count |

#### Rate Limits

| Limit | Value |
|-------|-------|
| Posts per day | 15-20 |
| Videos per minute | Max 2 |

### Supported Video Formats

| Format | Recommended | Notes |
|--------|-------------|-------|
| MP4 | Yes | Most reliable |
| MOV | Yes | Apple format |
| WebM | Yes | Web format |
| AVI | Accepted by Publora | May be rejected by TikTok |
| MKV | Accepted by Publora | May be rejected by TikTok |

**Recommendation:** Use MP4 for best compatibility.

## Output

`create_post` returns a `postGroupId` and the post's status: `draft` when no `scheduledTime` was sent, `scheduled` when a future time was sent, and with `publishNow: true` the post is sent right away at server time. Call `get_post` with the `postGroupId` to see the per-platform result, including the published post URL or the platform error.

Tell the user the status, the scheduled time in their timezone, and the `postGroupId` so the post can be edited with `update_post` or removed with `delete_post`.

## Error Handling

### Critical Restrictions

#### 1. Unaudited Apps = PRIVATE Only

**CRITICAL:** If your TikTok app hasn't passed TikTok's review process, you can **ONLY post PRIVATE videos** (`SELF_ONLY`). All other `viewerSetting` values will be overridden to `SELF_ONLY`.

To post public videos, your app must be audited by TikTok.

#### 2. Media Required, Video or Image Carousel

TikTok does NOT support text-only posts: every post needs media.

It does take **image carousels**: up to 35 images, JPEG, PNG or WebP, 20 MB each. A post is either a carousel or a single video, never both.

#### 3. Minimum 23 FPS

Videos below 23 frames per second will be rejected by TikTok.

## Examples

#### Basic Video Post
```
Post this video to TikTok:
"How we built our startup in 60 seconds #startup #tech #coding"
```

#### Private Draft (Testing)
```
Upload this video as a private draft to TikTok (only I can see it):
"Testing new content format"
```
Use `viewerSetting: "SELF_ONLY"` for testing before making public.

#### Branded Content
```
Post this sponsored video to TikTok with proper disclosure:
"Loving this new product from @brand! #ad #sponsored"
```
Set `commercialContent: true` and `brandedContent: true` for paid partnerships.

#### Scheduled Post
```
Schedule this TikTok video for tomorrow at 6 PM:
"Weekend vibes incoming! #weekend #fun"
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
