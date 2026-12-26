# ADR: firecrawl-crawl-auditor: check pages, and leave a list people can load

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

The job's counters can match while pages are missing, and the API stops returning results after 24 hours. A report that names 40 bad pages in prose still leaves someone to remove them by hand.

## Decision

Give every page a state from facts in the response, map each state to one of four actions, and write a CSV. Flag Markdown under 200 characters, and text or a final address shared by at least 3 URLs and more than 10% of the pages.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Compare completed with total | This is the mistake the skill exists to catch |
| Match phrases such as "Just a moment" | Language-bound, easily outdated, and wrong for pages that discuss them |
| Ask the model whether a page looks right | Different answers on each run, and it would read untrusted text |
| Save full pages in the receipt | Copies third-party and possibly private text to disk |
| Hash the URL queries in the files | A failed page could then not be fetched again |

## Consequences

**Positive:** the output can be used at once, and a result can be checked again from a small private receipt.

**Accepted tradeoffs:** the 200-character limit is our choice. It flags some real short pages, and misses a longer login page whose text varies. The CSV holds full URLs, so it is written for the owner only.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open code, results and the report |
| Glob | Find the files to check |
| Bash(python3:*) | Run the capture and the audit, which writes the files |
