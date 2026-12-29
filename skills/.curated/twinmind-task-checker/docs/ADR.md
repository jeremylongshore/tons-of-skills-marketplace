# ADR: twinmind-task-checker: the model finds the words, a script checks them

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-29
**Status:** Accepted

## Context

Matching "send Northwind the quote" with "I'll get that over to them by Friday" needs a language model. A model can also
invent a quote. TwinMind's field names are not published, and a Free user has 5 calls a day.

## Decision

A hook that is active only with this skill saves each connector answer to a private file. The model writes its proposed
quotes. A script searches for them in the saved text, compares the owner with the speaker, and decides the state. It
refuses the whole file if one quote is not there.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Let the model judge and report | It can support an invented task with an invented quote |
| Fixed rules only, as in the Granola ledger | They miss promises in other words, and they need known fields |
| The model saves the transcript itself | It could change or shorten the words that are then "checked" |
| Read Claude Code's session file | Its format is not a public contract |
| Mark unsupported tasks as wrong | Transcripts have errors; only a person can decide |
| Connect with our own client | TwinMind has no key; each person signs in through their own app |

## Consequences

**Positive:** a quote in the report is really in the transcript. The check does not depend on field names.

**Accepted tradeoffs:** the model can still miss supporting words, so `not-found` shows the closest sentence. The script is
cautious: a “not” anywhere in the sentence, or a speaker it cannot name, asks for a person. The hook runs
only in Claude Code with the plugin installed; elsewhere the answers are copied and the report says so. The saved answers
stay on disk until the user deletes them.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open the saved answers |
| Write | Write `claims.json`, and a copied answer when the hook did not run |
| Bash(python3:*) | Run the check, which writes the files |
| `mcp__twinmind__todo_search`, `summary_search`, `fetch` | Read tasks, find meetings, read transcripts |
