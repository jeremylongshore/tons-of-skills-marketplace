# Output contract

## Input

Source files (`.py`, `.ipynb`, `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs`, `.go`, `.rs`), shell files and config files.
Lockfiles, links and files over 2 MB are not read as code. A file that never says "firecrawl" is skipped.

## Rules

`migration-rules.json` holds `retrieved`, `docs_commit`, the rules and `silent_changes`. Each rule has a pattern,
the languages it applies to, a status, a replacement and a source page. When two rules about the same topic match one
line, the first in the table is used.

## Report

| Field | Meaning |
| --- | --- |
| `verdict` | `findings`, `clean`, `incomplete` or `nothing-to-audit` |
| `files_read` | files that mention Firecrawl |
| `counts` | findings by status: `dead`, `breaks`, `review` |
| `rules` | number, date read, age in days, `stale`, and the docs commit |
| `findings` | file, line, status, rule, matched text, replacement, source |
| `silent_changes` | checks that apply because of what was found |
| `unread` | files that could not be read, with the reason |
