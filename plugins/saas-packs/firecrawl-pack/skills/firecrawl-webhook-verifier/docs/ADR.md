# ADR: firecrawl-webhook-verifier: probe local receivers only

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

A receiver acts on what it accepts. Sending forged events to a live one could change real data, or test someone else's system without permission.

## Decision

Send only to loopback addresses, with a test secret from the environment. Scan code separately, without running it.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Allow any address with a warning | A warning does not protect live data |
| Import the handler and call it | Runs unknown code inside this process and skips the web framework, where raw-body faults live |
| Only scan the code | Cannot show whether the signature check works |

## Consequences

**Positive:** the check covers the framework and the handler together.

**Accepted tradeoffs:** the receiver must run locally. The scan reads one file at a time, so a check in another file is reported as missing.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open the files and the report |
| Glob | Find the files to check |
| Bash(python3:*) | Run the scan and the probe |
