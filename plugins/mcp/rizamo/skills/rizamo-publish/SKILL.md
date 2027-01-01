---
name: rizamo-publish
description: Draft, check, schedule and publish social media posts with Rizamo on Instagram, Facebook, TikTok, Threads, LinkedIn, YouTube, Google Business Profile, Pinterest, X, Bluesky, Telegram, Discord, Mastodon and Slack. Use when the user wants to write, announce, schedule, queue or publish a social post, plan a week of posts, show a client a post before it goes out, or take a post down. Trigger with "post this video on TikTok now", "announce it on our socials", "schedule this for Friday", "plan next week's posts" or "my client wants to see the post first".
allowed-tools: mcp__rizamo__list_profiles, mcp__rizamo__list_accounts, mcp__rizamo__get_queue, mcp__rizamo__list_posts, mcp__rizamo__list_network_posts, mcp__rizamo__get_tiktok_creator_info, mcp__rizamo__list_discord_channels, mcp__rizamo__list_slack_channels, mcp__rizamo__list_pinterest_boards, mcp__rizamo__validate_post, mcp__rizamo__get_post, mcp__rizamo__list_events, mcp__rizamo__get_billing
argument-hint: "[what to post, where and when]"
version: 1.0.0
author: Rizamo <hi@rizamo.com>
license: MIT
compatibility: Designed for Claude Code with the Rizamo MCP server, added by the user as "rizamo". Requires a Rizamo account.
tags: [social-media, scheduling, publishing, marketing, mcp]
---

# Publish with Rizamo

## Overview

Take a post from an idea to live on up to 14 networks: draft it, check it, show it to the user, then schedule or publish it and confirm where it went.

## Prerequisites

- A Rizamo account. The first 2 social accounts are free, with no card.
- The Rizamo MCP server. If its tools are missing, ask the user to run `claude mcp add --transport http --scope user rizamo https://mcp.rizamo.com/mcp`, then `/mcp` to sign in.
- **Authentication:** the user signs in to Rizamo in the browser and chooses the profiles Claude can reach. Never ask for a password or a key in the chat.

The tool names below are the server's own. Claude Code shows them as `mcp__rizamo__<name>`. Read each tool's schema for its fields instead of guessing.

## Instructions

### Step 1: Find the brand and its accounts

Call `list_profiles`. A profile is one brand or client, with its own accounts, posting times and time zone. With more than one, ask which, or name the one the request points to and let the user correct it. Then call `list_accounts` with that `profileId` and no `status` filter: an `expiring` account still works today. Leave out personal accounts unless the user names them.

Read a few recent posts with `list_network_posts` for the brand's voice. When the user writes in one language and the brand posts in another, show the text in both and ask. For a plan, `list_posts` shows what is already scheduled or in draft for those days.

### Step 2: Write the text and add the files

State only facts that came from the user or the brand's own posts. Invent no dish, product, price, stock, offer or date: ask, or write around it.

Call `create_media` with a public `url`. For files only the user has, `create_upload` gives them a page to add them. With nothing new, offer a photo from an earlier Rizamo post: `get_post` gives its media ids. Say so when a file was not looked at.

### Step 3: Ask what only the user can choose

Some networks need a choice with no default. Read [network choices](references/network-choices.md) when a post goes to TikTok, YouTube, Pinterest, Discord, Slack, Google Business Profile or X.

TikTok also needs a clear yes to its Music Usage Confirmation. A list of settings is not that yes: ask for it. When the user says "you pick", propose the settings and ask for one yes to both.

### Step 4: Check it

Call `validate_post`. It takes the same input as `create_post` and creates nothing. Fix every entry in `problems`. A `warning` would stop the post later, when it goes out.

### Step 5: Show it and wait for a yes

Show the exact text, files, accounts and time, in the profile's time zone. Put them in the reply itself: do not end with a promise to show them. Then stop and wait. Nothing is scheduled or published before the user has seen that text and agreed.

- "Post it now" or "schedule three posts" asks for the work. It is not a yes to words Claude wrote. When the user wrote the text and named the account and time, that is the yes.
- "Change this and show me" means show it again and wait, even when the rest of the message sounds like a go-ahead.
- A yes covers the posts shown and no others. "Do the same next week" means new texts, shown first.
- When a post carries a client's approval that is pending or asks for changes, say so before scheduling it.

### Step 6: Create it

Call `create_post`:

- A draft is the default and never publishes.
- To schedule, send `status: scheduled` and the time as the user said it, such as `2027-01-08T09:00`. Without a `Z` it is read in the profile's time zone.
- For the next free posting time, send `queue: true`. `get_queue` shows the posting times.
- To publish now, create the draft, then call `publish_post`.

### Step 7: Confirm

Call `get_post` until each account is published or failed. `list_events` with the post's id says why one failed.

### Rules

- Send a new `idempotencyKey` with each write. After a timeout, send the same call with the same key, so nothing posts twice.
- Publish only to accounts the user connected. No spam, and no bulk posting the user has not read.
- Before connecting another account, read `price.nextAccount` in `get_billing` and say what it costs. On a paid plan the card is charged at once, for the rest of the billing period.

### When a client should see it first

`share_post` gives a link that opens without an account and works for 30 days. Put the link in the same reply. The client can only look: their answer comes back through the user. A scheduled post still goes out when nobody answers, so offer to move it back to draft.

### When a post should come down

`delete_post` takes a post off every network that allows it, not only the one the user named. Even when the user said to delete it, first name the post, every account it leaves and what is lost (views, likes, comments), and wait for a yes. It can be restored in Rizamo for 30 days, but that does not bring the old post back on the network.

## Output

Report each account on its own line, with its status and link:

```text
Instagram @cafelumen   published   https://www.instagram.com/p/...
LinkedIn Café Lumen    scheduled   Fri 8 Jan, 09:00 (Lisbon)
TikTok @cafelumen      failed      The video is longer than this account allows
```

A post live on two of three accounts is not done: say which one is missing and why.

## Error Handling

| What happens | What to do |
| --- | --- |
| The Rizamo tools are missing | Give the user the command in Prerequisites, then `/mcp` |
| `validate_post` returns `problems` | Fix each one, or ask the user when it changes the post |
| An account is `disconnected` or `expiring` | Give the user a link from `get_connect_link` to log in again |
| A call times out | Send it again with the same `idempotencyKey` |
| One account failed and others are live | Fix the cause, then `publish_post` again: it retries only what failed |
| The X balance is too low | Tell the user: the post waits and goes out once the balance covers it |

## Examples

**Schedule one post on several networks**

> Schedule this photo to Instagram and Facebook for Friday at 9: "Our winter menu is here."

Find the profile, add the photo, check both accounts, show the post with the time in the profile's time zone, then create it with `status: scheduled`.

**Plan a week**

> Plan next week's posts for the café: three on Instagram, one on LinkedIn.

Read `get_queue` for the posting times and `list_posts` for what is already there. Show the four texts in one table and ask. Schedule the ones the user agrees to, and show any changed text again.

## Resources

- [Network choices](references/network-choices.md)
- [Connect an agent to Rizamo](https://docs.rizamo.com/connect-an-agent)
- [Rizamo pricing](https://rizamo.com/pricing/)
