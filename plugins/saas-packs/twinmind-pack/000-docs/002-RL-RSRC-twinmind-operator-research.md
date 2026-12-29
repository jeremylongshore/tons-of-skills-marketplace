# TwinMind Operator Research

**Status:** accepted research input for the version 2 rebuild
**Date:** 2026-12-29 (all sources read this date)
**Feeds:** `003-PR-PRDC-twinmind-v2-operator-prd.md`
**Method step:** 1, Frame (`000-docs/844-DR-buildplan/846-DR-STND-frame-research.md`)

## Method

Read: TwinMind's MCP guide, pricing page, FAQ, changelog, privacy page and speech API page, and the public answers of
its MCP server without signing in. For pain: 130 App Store reviews from 5 countries (March 2025 to December 2026) and
forum threads about the same fault in other products. The newest page of United States reviews did not load, so recent ones are missing. Hacker News had one post and no
discussion. Reddit was not
reached. **No TwinMind account was used**, so nothing here confirms what a signed-in call returns.

## 1. Access paths

| Path | Official? | Sign-in | Limits |
| --- | --- | --- | --- |
| [MCP server](https://twinmind.com/blogs/twinmind-mcp), `https://api.twinmind.com/mcp` | Yes, generally available, read-only | OAuth in the browser, for each person. No API key and no service account | [5 tool calls a day on Free, 10 on Pro, unlimited on Max](https://twinmind.com/pricing) |
| [Speech API](https://twinmind.com/transcribe) | Announced | Waitlist | Not published |
| REST addresses such as `/v1/transcribe` and `/v1/health` | **No.** TwinMind documents none of them | None | None |

The FAQ says in one answer that Pro has unlimited MCP. The pricing table says 10 calls a day. We use the table.

## 2. Product surface

| Tool | What TwinMind says it does |
| --- | --- |
| `search` | Search notes and tasks by keyword or topic |
| `summary_search` | Browse summaries by keyword, topic and dates |
| `fetch` | One memory in full, including the transcript |
| `todo_search` | Tasks with deadline, priority and status |

The field names are not published. Nothing can be created, edited or deleted. There is no bulk export yet.

## 3. Plans

Pro is $11.99 and Max $29.99 a month, billed yearly. Speaker labels are listed for Max only.

## 4. What users report

25 of the 130 reviews give 3 stars or fewer. We read all 25.

| Cluster | Evidence | Can a read-only skill help? |
| --- | --- | --- |
| Recording lost, blank or not saved | 6 reviews, for example 2025-08-19 (US), 2025-12-02 (CA), 2026-03-16 and 2026-11-27 (IN) | Only by noticing a nearly empty transcript |
| Free offer and price | 7 reviews | No |
| App does not open or respond | 4 reviews | No |
| **Tasks wrong or invented** | 1 review, 2026-02-11 (AU): "some times you put action on wrong person. And sometimes you add points which are not even discussed" | **Yes** |
| Hard to find everything about one project | 1 review, 2025-07-08 (US) | Partly |

Several 4 and 5 star reviews praise the task lists. The fault is real but we cannot say how common it is.

The same fault in other meeting tools:

| Source | What it shows |
| --- | --- |
| [Zoom community, April 2025](https://community.zoom.com/meetings-2/ai-companion-and-hallucinations-75452) | A task was given to a person who was not in the meeting or the transcript |
| [Zoom community, September 2025](https://community.zoom.com/meetings-2/content-and-format-are-incorrect-in-the-zoom-ai-recording-next-step-75597) | Next steps were made for somebody who said nothing |
| [Microsoft community, July 2026](https://techcommunity.microsoft.com/discussions/microsoftteams/who-verifies-teams-meeting-summary-accurately-reflects-what-was-actually-agreed-/4542338) | "Who verifies" the summary? The advice is to compare every decision, owner and deadline with the transcript |

The usual advice is to check each item against the transcript by hand. That is the work this pack does.

## 5. What version 1 got wrong

23 of its 24 skills described a REST API, API keys, webhooks, on-premise hosting or limits that TwinMind does not
document. Code written from them could not work. One skill, `twinmind-local-dev-loop`, was corrected on 2026-12-26.

## 6. Open questions that need a live account

1. Which fields do `todo_search` and `fetch` return, and is the transcript marked as such?
2. Does a task name the meeting it came from?
3. Are speaker names in the transcript text?
4. What does a call return after the daily limit?
