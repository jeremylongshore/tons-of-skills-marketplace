# Output contract

## Input

Source files (`.py`, `.ipynb`, `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs`, `.go`, `.rs`, `.php`, `.rb`), shell and
`.env` files, and config files such as `package.json`, `requirements.txt`, `mcp.json` and exported workflows. PHP and
Ruby are checked for URLs and options, not for method names. Lockfiles, links and files over 2 MB are not read. A file
that never says "firecrawl" is skipped.

## Rules

`migration-rules.json` holds `retrieved`, `docs_commit`, `sdk_checked` (the published packages that were read), the rules
and `silent_changes`. Each rule has a pattern, the languages it applies to, a status, a replacement and a source page.
When two rules about the same topic match one line, the first in the table is used.

| Status | Meaning |
| --- | --- |
| `dead` | reaches a route that is shut down |
| `breaks` | v2 rejects or no longer has it |
| `review` | depends on the SDK version, the address or a framework; the text says what to check |

## Report

| Field | Meaning |
| --- | --- |
| `verdict` | `findings`, `clean`, `incomplete` or `nothing-to-audit` |
| `checked_at`, `files_read` | when, and how many files mention Firecrawl |
| `counts` | findings by status |
| `rules` | number, date read, age in days, `stale`, and the docs commit |
| `findings` | file, line, status, rule, matched text, replacement, source |
| `silent_changes` | checks that apply because of what was found |
| `change` | with `--before`: counts before and after, how many findings are gone, and how many are new |
| `unread` | files that could not be read, with the reason |

`--before` compares by file, rule and matched text, because line numbers move. A finding counts as gone only when its file
was read again. Saved `--json` reports are skipped. `--out` never overwrites a file.
