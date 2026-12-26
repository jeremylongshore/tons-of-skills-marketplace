# ADR: firecrawl-cost-estimator: estimate only, from dated prices

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Accepted

## Context

An earlier draft also read the account's usage and checked finished jobs. Firecrawl's own tools already show usage, and its check on finished jobs read the wrong field name, which our own test data had copied from the docs.

## Decision

Keep the one question nobody else answers: what can this cost, and what limit fits. Price from a dated table. Leave spent credits to Firecrawl's tools and wasted pages to the crawl auditor.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Keep usage and finished-job checks | Repeats Firecrawl's dashboard and CLI, and needs a key |
| Run a small crawl and multiply | Spends credits, and pages differ |
| Let the model do the arithmetic | Extras add up in ways that are easy to miss, and no test would catch it |
| Treat unknown fields as free | A typing error in `limit` would hide a 10,000-page crawl |

## Consequences

**Positive:** no key, no network, and a figure that can be repeated.

**Accepted tradeoffs:** prices must be read again when they are 90 days old. The number of PDF pages on a site is unknown before the crawl, so without `maxPages` the estimate has an open end, and says so.

## Tool-permission scope

| Tool | Why it is needed |
| --- | --- |
| Read | Open code, results and the report |
| Glob | Find the files to check |
| Bash(python3:*) | Run the estimate |
