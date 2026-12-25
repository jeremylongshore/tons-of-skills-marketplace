# ADR: exa-contract-auditor: generate the rules from Exa's spec

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-25
**Status:** Accepted

## Context

Exa's OpenAPI spec marks fields with `x-exa-lifecycle` and often `x-exa-replacement`. Its deprecations
page adds facts the spec omits, such as the retired `/research` endpoint.

## Decision

`shared/build_contract_rules.py`, a maintainer tool, turns the markers into `contract-rules.json` with
the spec's date and SHA-256. Five facts the spec omits are listed in that tool with their source. The
installed skill only reads the table.

Python is parsed with the standard `ast` module. JavaScript has no parser in Python's standard library,
so a tokenizer reads literal arguments and the report marks those findings `pattern`.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Hand-written rule list | It goes stale unseen; that is how 1.12.0 failed |
| Text search for field names | Flags comments, other libraries and fields that are valid on another endpoint |
| Fetch the spec on every run | Needs a network and a YAML parser, and makes results change between runs |
| Send test requests | Costs money and needs a key |

## Consequences

**Positive:** results are repeatable, and refreshing the rules is one command with a reviewable diff.

**Accepted tradeoffs:** values built at run time are listed as not checked. A client hidden behind a
wrapper is not recognised. Rules are only as current as the last refresh, so they are called stale after
90 days.

## Tool-permission scope

| Tool | Why it's needed |
| --- | --- |
| Read | Open the lines a finding points to |
| Glob | Find files that call Exa |
| Bash(python3:*) | Run the audit script |
