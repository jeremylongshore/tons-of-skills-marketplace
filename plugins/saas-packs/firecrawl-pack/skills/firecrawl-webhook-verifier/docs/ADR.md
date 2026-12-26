# ADR: firecrawl-webhook-verifier: probe local receivers only, and leave a test

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

A receiver acts on what it accepts. Sending forged events to a live one could change real data, or test someone else's system without permission. A one-time check also says nothing about next month's change.

## Decision

Send only to loopback addresses, with a test secret from the environment. Scan code separately, without running it. Ship a test file for the project to keep, which runs through the project's own test client and has no network code.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Allow any address with a warning | A warning does not protect live data |
| Import the handler and call it | Runs unknown code inside this process and skips the web framework, where raw-body faults live |
| Report signature faults from code as certain | Wrong in most of the public cases, because the check is often in another file |
| Only write a report | It is out of date after the next change |

## Consequences

**Positive:** the check covers the framework and the handler together, and keeps running after Claude is gone.

**Accepted tradeoffs:** the receiver must run locally, and the test's `work_done()` must be filled in by hand. The scan reads one file at a time.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open the handler and the report |
| Write | Copy the regression test into the project |
| Edit | Adapt the test, and fix the handler when asked |
| Glob | Find the files to check |
| Bash(python3:*) | Run the scan, the probe and the test |
