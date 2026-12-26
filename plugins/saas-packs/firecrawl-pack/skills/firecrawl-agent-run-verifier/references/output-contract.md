# Output contract

## Input

A `GET /v2/agent/{jobId}` response. Fields used: `status`, `data`, `partial`, `partialSchemaValid`, `stopReason`,
`creditsUsed`, `message`, `pendingApproval` and `exchange.skippedProviders`. All are documented by Firecrawl and none
has been seen in a live response.

## What is checked

| Check | Result |
| --- | --- |
| Type, required fields and allowed values from the schema | `reject` |
| Empty, "N/A", "unknown", "none" or "not found" | `review` |
| A row in a list with no source, link or URL field holding an http address | `review` |

Other schema rules, such as `format`, `pattern`, `anyOf` and `minItems`, are named under "Schema rules not checked".

## Report

| Field | Meaning |
| --- | --- |
| `verdict` | `accept`, `review`, `partial`, `reject` or `not-finished` |
| `status`, `credits` | as Firecrawl reported them; `credits` is null when missing |
| `rejected`, `to_review` | counts |
| `fields` | position, state and reason; never the value |
| `notes` | everything else a reader needs |
