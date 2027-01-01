# PRD: rizamo

**Author:** Rizamo
**Date:** 2026-12-31
**Status:** Active
**Related records:** [ADR](ADR.md)

## Problem

Each social network has its own rules, choices and file limits. An agent with the right tools can still publish words nobody read, guess a setting that only the person can choose, or answer a customer with a fact it made up. All of that happens in public.

We saw it in our own tests, with made-up people on a demo server. Without these skills, Claude scheduled a week of posts before the person had seen the texts.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Small teams | They post for their own brand, between other work | A checked post they approve once |
| Agencies | Several clients, one profile each | The right brand every time, and a report to send |
| Developers | They announce releases from the terminal | One short post on the right accounts |

## Success criteria

1. A new user goes from install to a checked draft with only the steps in the README.
2. No post, reply or deletion runs without a permission prompt under Claude Code's default settings.
3. A number that a network does not give is reported as missing, never as zero.

## Functional requirements

- **FR-1:** Check a post against each network's rules before creating it.
- **FR-2:** Ask the user for every choice that has no default.
- **FR-3:** Schedule at a named time or the next free posting time, in the brand's time zone.
- **FR-4:** Compare a period with the one before and name the posts behind the change.
- **FR-5:** Draft replies and send only the ones the user approves.

## Out of scope

- Posting without a person's yes.
- Answering refunds, legal matters or health questions for the user.
- Installing or configuring the MCP server for the user.
