---
name: rizamo-report
description: Analyze how a brand's social media did with Rizamo, compare a period with the one before, rank its posts and describe its audience. Use when the user asks for a social media report, wants to know which posts worked, or asks why views or followers changed. Trigger with "how did each client do last week", "write the monthly social report", "which post did best" or "why did we lose followers".
allowed-tools: mcp__rizamo__list_profiles, mcp__rizamo__list_accounts, mcp__rizamo__get_analytics, mcp__rizamo__list_post_performance, mcp__rizamo__get_network_post, mcp__rizamo__get_audience
argument-hint: "[brand and period]"
version: 1.0.0
author: Rizamo <hi@rizamo.com>
license: MIT
compatibility: Designed for Claude Code with the Rizamo MCP server, added by the user as "rizamo". Requires a Rizamo account.
tags: [social-media, analytics, reporting, marketing, mcp]
---

# Report with Rizamo

## Overview

Turn a brand's social numbers into a short report a person can act on: what changed, which posts caused it and what to try next. This skill only reads. It changes nothing.

## Prerequisites

- A Rizamo account with at least one connected social account.
- The Rizamo MCP server. If its tools are missing, ask the user to run `claude mcp add --transport http --scope user rizamo https://mcp.rizamo.com/mcp`, then `/mcp` to sign in.
- **Authentication:** the user signs in to Rizamo in the browser and chooses the profiles Claude can reach. Never ask for a password or a key in the chat.

The tool names below are the server's own. Claude Code shows them as `mcp__rizamo__<name>`.

## Instructions

### Step 1: Pick the brand and the period

Call `list_profiles` and use the brand the user named. Ask when it is not clear. `list_accounts` shows its networks and any account that needs a new login. A period of `days` ends yesterday, the last complete day.

### Step 2: Read the period against the one before

Call `get_analytics` with the `profileId` and `days`. For a long period, send `interval: week` or `month`. Read `notes` first: it says which numbers a network does not give. See [reading the numbers](references/reading-the-numbers.md) when two numbers seem to disagree.

### Step 3: Find the posts behind the change

Call `list_post_performance` for the same period. Look at the top three and at any post far below the rest. When the total barely moved, compare each network: one can hide the fall of another. `get_network_post` gives one post in detail, where its network does.

### Step 4: Add the audience when it helps

Call `get_audience` when the user asks who follows them or when to post. An account without this data says why.

### Step 5: Write the report

- Lead with what changed and the most likely cause. Then the numbers.
- Say what the data shows and what is a guess. One good post is not a trend.
- When the question assumes something the numbers do not show, such as a loss or someone's fault, say so first, with the numbers.
- In a text meant for a client, leave out logins to renew and doubts about the data. Put those next to it, for the user.
- A missing number is missing, not zero. Never add up networks that count differently without saying so.
- End with one or two things to try next, each tied to a post in the report.

## Output

```text
Café Lumen, 1 to 7 January, against the 7 days before

Views 18,240 (+32%). Most of the rise came from one reel, "How we fold a pastel de nata".
Reach 11,900 (+21%). Engagements 940 (-4%). Followers +61.

Best post: the pastel de nata reel, 9,800 views.
Weakest: the opening hours photo, 210 views.

Try next: a second short reel from the kitchen, at the same time of day.
```

The numbers above are an example of the format, not a benchmark.

## Error Handling

| What happens | What to do |
| --- | --- |
| The Rizamo tools are missing | Give the user the command in Prerequisites, then `/mcp` |
| A network has no numbers yet | Say so and quote the reason in `notes`. Do not report zero |
| The account was connected during the period | Say the comparison is not complete |
| The answer is too long | Send `interval: week`, or a shorter period |

## Examples

**Weekly check**

> How did our posts do this week, against last week?

Call `get_analytics` with `days: 7`, then `list_post_performance` for the same 7 days, and answer in the format above.

**One campaign**

> How did the winter menu campaign do?

When the team tags its posts with custom fields, send `fields` to both tools, such as `{ "campaign": "Winter menu" }`. Say that posts made outside Rizamo have no fields, so they are left out.

## Resources

- [Reading the numbers](references/reading-the-numbers.md)
- [Connect an agent to Rizamo](https://docs.rizamo.com/connect-an-agent)
- [Rizamo documentation](https://docs.rizamo.com)
