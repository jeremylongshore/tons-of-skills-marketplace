# TwinMind Task Checker

**Says which of your TwinMind tasks were really agreed, and by whom.**

## Problem

TwinMind makes a task list from every meeting. Sometimes a task goes to the wrong person, comes from a passing idea or
was never discussed. The list looks the same either way.

## Solution

Claude finds the words behind each task. A script accepts them only if they are in the transcript, checks who said them,
and writes the result.

## W5

| | |
| --- | --- |
| **Who** | Anyone who follows up after meetings |
| **What** | Keep, confirm, check or add for every task |
| **When** | Before chasing people or filling a tracker |
| **Where** | Claude Code, with TwinMind connected |
| **Why** | A wrong task costs trust, and the list shows no evidence |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/save_answer.py`, a hook that is active only with the skill |
| Analysis | `scripts/check_tasks.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **No invented quotes:** the script refuses words that are not in the transcript.
2. **Finds the wrong owner** when somebody else says "I'll do it".
3. **Finds promises the list left out.**
4. **Status:** offline-tested; not proven on a live account.
