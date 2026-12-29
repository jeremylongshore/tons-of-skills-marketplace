# PRD: twinmind-task-checker

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-29
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-twinmind-v2-operator-prd.md` § 4.1

## Problem

TwinMind turns a conversation into a list of tasks. The list does not show which words a task came from. People chase
colleagues, promise dates to customers and fill trackers from it.

## Pain evidence

| Source | What it shows |
| --- | --- |
| App Store review of TwinMind, Australia, 2026-02-11 | "some times you put action on wrong person. And sometimes you add points which are not even discussed" |
| [Zoom community, April 2025](https://community.zoom.com/meetings-2/ai-companion-and-hallucinations-75452) | A task for a person who was not in the meeting |
| [Microsoft community, July 2026](https://techcommunity.microsoft.com/discussions/microsoftteams/who-verifies-teams-meeting-summary-accurately-reflects-what-was-actually-agreed-/4542338) | People ask who checks the summary; the advice is to compare it with the transcript |

**What this evidence does not show:** how often TwinMind does this. It is one review among 130, and others praise the lists.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Whoever sends the follow-ups | After a meeting | Which tasks are safe to send, and to whom |
| A person named in a task | Before accepting it | The words, or the lack of them |

## What the user keeps

`tasks.csv`: every task with keep, confirm, check or add, the owner, the date and the words. `report.md` adds the hash and
time of each answer. The script writes both.

## Success criteria

1. Every planted task gets its planted state.
2. A quote that is not in the transcript is refused, and nothing is written.
3. Words from TwinMind's summary never count as evidence.
4. An instruction spoken in a meeting changes nothing.

## Functional requirements

- **FR-1:** Save each answer unchanged, without the model retyping it.
- **FR-2:** Accept a quote only if its words are in the transcript.
- **FR-3:** Compare the owner with the speaker who makes the promise, and say when the speaker is unknown.
- **FR-4:** Report promises that the list leaves out.
- **FR-5:** Say what was not checked, and stay inside the plan's daily calls.

## Out of scope

- Editing TwinMind, messaging people or creating tasks elsewhere.
- Judging whether the transcript itself is right.
