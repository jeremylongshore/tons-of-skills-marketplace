# Network choices

What to ask the user before a post goes to each of these networks. None of them has a safe default. The other networks need no choice.

| Network | Ask the user | Where the answer comes from |
| --- | --- | --- |
| TikTok | Comments, Duet and Stitch on or off, whether it promotes their own business or a paid partnership, whether a video was made with AI, and who can see a photo post | `get_tiktok_creator_info`, before every post |
| YouTube | Whether the video is made for kids | The user: it is their own declaration |
| Pinterest | Which board | `list_pinterest_boards` |
| Discord | Which channel. A forum channel also needs a title | `list_discord_channels` |
| Slack | Which channel. In a private channel, someone types `/invite @Rizamo` first | `list_slack_channels` |
| Google Business Profile | For an event or an offer: its title, start and end | The user |
| X | Nothing to choose, but each post is paid from the team's prepaid balance | `validate_post` says what it costs: tell the user first |

## TikTok consent

Set `consent` to true only after the user saw the post, the account's name and these choices, and agreed to TikTok's Music Usage Confirmation in their own words. An answer that only lists the settings is not consent. For a paid partnership, that includes TikTok's Branded Content Policy.

## Choices the user can add

The schema of `create_post` lists every option under the network's name, such as a cover, a poll, a first comment or an AI label. Offer one when the post calls for it. Do not list them all.
