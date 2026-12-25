# Output contract

Labels: **spec** is documented by Exa; **doc-only** has not been seen in a live response; **ours** is defined
by this skill.

## Input

Python, JavaScript, TypeScript and JSON files. A JSON file is read as a saved call when it holds `endpoint`
and `request`.

## Rules: `contract-rules.json`

Built from Exa's OpenAPI spec and deprecations page. The file records the spec's date and SHA-256, and each
rule names its source. How the live API answers each field is doc-only.

## Report (`--json`)

| Field | Meaning |
| --- | --- |
| `verdict` | the overall result |
| `files_read`, `exa_calls` | what was covered |
| `rules` | rule count, date read, age in days, `stale` and the spec hash |
| `findings[].file`, `line`, `name` | where, and which field |
| `findings[].status` | `removed`, `conflict`, `ignored`, `misplaced`, `deprecated`, `legacy` |
| `findings[].replacement`, `source` | what to use now, and the page that says so |
| `findings[].how` | `parsed` from Python or JSON, `pattern` from JavaScript |
| `unresolved[]` | file, line and reason for a request built at run time |
| `unread[]` | files that could not be read, with the reason |
