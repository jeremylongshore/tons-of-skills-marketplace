---
name: linkedin-post
description: 'Use when the user wants to publish or schedule a LinkedIn post through Publora: text, a multi-image grid, a video, a PDF document, or @mentions. Not for analytics, reactions, comments or reshares (use linkedin-analytics), and not for other platforms. Trigger with "post this to LinkedIn", "schedule a LinkedIn post" or "share this PDF on LinkedIn".'
allowed-tools: mcp__plugin_publora_publora__account_context, mcp__plugin_publora_publora__list_connections, mcp__plugin_publora_publora__list_posts, mcp__plugin_publora_publora__get_post, mcp__plugin_publora_publora__post_stats, mcp__plugin_publora_publora__profile_stats, mcp__publora__account_context, mcp__publora__list_connections, mcp__publora__list_posts, mcp__publora__get_post, mcp__publora__post_stats, mcp__publora__profile_stats
version: 1.0.5
author: Publora <support@publora.com>
license: MIT
compatibility: Designed for Claude Code with the Publora MCP server (https://mcp.publora.com/mcp, OAuth sign-in or an API key); if its tools are not available yet, add it with the command claude mcp add --transport http publora https://mcp.publora.com/mcp. Requires a Publora account with the target social account connected; the free Starter plan includes MCP access.
tags:
- publora
- linkedin
- social-media
- scheduling
- mcp
---

# LinkedIn Post

## Overview

Create and schedule LinkedIn posts using the Publora MCP server. Supports text posts, single images, multi-image posts (grid layout), videos, and PDF documents.

## Prerequisites

- A Publora account. LinkedIn connected with OAuth in the [Publora dashboard](https://app.publora.com/dashboard).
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
| Characters | 3,000 max |
| Visible before "see more" | First 210 characters |
| Images | Up to 10 (grid layout, not swipeable carousel) |
| Image size | 36,152,320 pixels is the primary gate; 50 MB ceiling |
| Image formats | JPEG, PNG, GIF, WebP (WebP auto-converted) |
| Video duration | 30 minutes |
| Video size | 500 MB max |
| Video format | MP4 only |

### Mentioning People and Companies

LinkedIn posts support @mentions using URN syntax:

```
@{urn:li:person:MEMBER_ID|Display Name}       # Mention a person
@{urn:li:organization:ORG_ID|Company Name}    # Mention a company
```

**Example:**
```
Great insights from @{urn:li:person:4986615|Serge Bulaev} at @{urn:li:organization:107107343|Creative Content Crafts Inc}!
```

**Important:** The display name must exactly match the LinkedIn profile name (case-sensitive), including company suffixes like "Inc", "LLC", etc.

**Do not hand-write member ids.** The `linkedin_list_mentionables` MCP tool resolves a name to the correct URN; see the `linkedin-analytics` skill.

## Output

`create_post` returns a `postGroupId` and the post's status: `draft` when no `scheduledTime` was sent, `scheduled` when a future time was sent, and with `publishNow: true` the post is sent right away at server time. Call `get_post` with the `postGroupId` to see the per-platform result, including the published post URL or the platform error.

Tell the user the status, the scheduled time in their timezone, and the `postGroupId` so the post can be edited with `update_post` or removed with `delete_post`.

## Error Handling

### Important API Restrictions

1. **No organic carousels**: Swipeable multi-image carousels are NOT available via API (only for sponsored content). Multi-image posts appear as a grid layout.

2. **No mixed media**: Cannot combine images with videos or documents in the same post.

3. **No rich text**: LinkedIn API does not support bold, italic, or other formatting. Use plain text or Unicode characters for emphasis.

4. **PDF alternative for carousels**: To share multi-page swipeable content, upload a PDF document instead.

## Examples

#### Simple Text Post
```
Schedule a LinkedIn post for tomorrow at 9 AM:
"We're thrilled to announce the release of our AI writing assistant. After 18 months of development, we're ready to help teams write better content faster."
```

#### Post with Mention
```
Create a LinkedIn post mentioning our CEO:
"Excited to share insights from @{urn:li:person:4986615|Serge Bulaev} on the future of AI in content creation."
```

#### Multi-Image Post
```
Create a LinkedIn post with 4 product screenshots showing our new dashboard features.
```
Note: Images will appear in a grid layout, not as a swipeable carousel.

#### PDF Document Post
```
Share our Q4 report as a PDF on LinkedIn with a summary caption.
```
This is the best way to share multi-page carousel-like content.

## Resources

- [Setup and REST API fallback](references/setup.md)
- [Publora tools for this skill](references/tools.md)
- [Troubleshooting](references/troubleshooting.md)
- Publora docs: https://docs.publora.com
- MCP client setup: https://docs.publora.com/mcp/client-setup
- MCP tools reference: https://docs.publora.com/mcp/tools-reference
- Plans and limits: https://publora.com/pricing
- Source skills: https://github.com/publora/skills
