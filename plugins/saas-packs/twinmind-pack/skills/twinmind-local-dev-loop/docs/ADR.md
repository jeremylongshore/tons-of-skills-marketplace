# ADR: twinmind-local-dev-loop: invented fixtures behind one adapter

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-29
**Status:** Accepted

## Context

TwinMind does not publish what its tools return, and can change it. Calls are limited, and answers hold private speech.

## Decision

Make two live calls to learn the structure. Work on an invented copy. Keep every TwinMind detail in one adapter that has
its own tests.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Record real answers and remove the names | Conversations stay recognisable without names |
| Ship a guessed schema | Version 1 did this, and it was wrong |
| A local server that imitates TwinMind | More to maintain than one file, and no more certain |

## Consequences

**Positive:** tests run offline, and a change at TwinMind affects one file.

**Accepted tradeoffs:** a fixture can fall behind the real answers, so the last step is one live comparison.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read, Write | Read the project; write the fixture, adapter and tests |
| Bash(claude:*) | Add the MCP server |
| Bash(node:*) | Run the tests |
| `mcp__twinmind__*` (four tools) | Learn the structure and compare it at the end |
