# Two verdicts: Anthropic's spec and the marketplace tier

Every plugin audit ends with two separate verdicts. This file says which finding belongs to
which, and how to word the result.

## Why there are two

Anthropic's specification decides whether Claude Code loads a plugin. It asks for very little:
a skill needs a `description`, an agent needs `name` and `description`, a manifest needs
`name`. The Tons of Skills marketplace adds house rules on top, because a listing should be
attributable, versioned and documented. A plugin written only to Anthropic's specification is
a valid plugin. Telling its author it is "invalid" or "malformed" because it lacks a house
field is a false defect.

## Which verdict a finding belongs to

| Finding                                                                 | Verdict          | Level    |
| ----------------------------------------------------------------------- | ---------------- | -------- |
| `claude plugin validate` reports an error                               | Anthropic's spec | fails    |
| JSON or YAML frontmatter does not parse                                 | Anthropic's spec | fails    |
| Manifest is not at `.claude-plugin/plugin.json`                         | Anthropic's spec | fails    |
| Manifest has no `name`, or a field has the wrong type                   | Anthropic's spec | fails    |
| Hooks file has no top-level `hooks` object                              | Anthropic's spec | fails    |
| A declared component path does not exist                                | Anthropic's spec | fails    |
| An MCP entry has a `url` and no `type`                                  | Anthropic's spec | fails    |
| Skill lacks `allowed-tools`, `version`, `author`, `license`, `compatibility` or `tags` | Marketplace tier | below    |
| Skill lacks a required body section                                     | Marketplace tier | below    |
| Skill grades below B on the 100-point rubric                            | Marketplace tier | below    |
| Agent lacks `tools`, `model`, `color`, `version`, `author` or `tags`    | Marketplace tier | below    |
| Agent carries a field the house rules ban                               | Marketplace tier | below    |
| First-party agent writes `tools` or `disallowedTools` as a comma string | Marketplace tier | house rule; the spec allows both forms |
| Manifest key Claude Code does not recognise                             | Advisory         | Claude Code drops the key |
| Top-level `monitors` or `themes` in the manifest                        | Advisory         | still loads; belongs under `experimental` |
| Manifest `agents`, `commands`, `outputStyles` or `workflows` set while the default folder exists | Advisory | the folder is ignored |
| Hook event or handler key that is not documented                        | Advisory         | an undocumented event never fires |
| Plugin agent sets `hooks`, `mcpServers`, `permissionMode` or `initialPrompt` | Advisory    | Claude Code ignores all four on plugin agents |
| Version set in both the marketplace entry and `plugin.json`             | Advisory         | `plugin.json` wins at install time |
| `bin/` directory present                                                | Advisory         | claude.ai refuses the plugin |

When a finding is not in the table, ask one question: does Claude Code refuse or change the
plugin because of it? If yes it is a spec finding. If it only fails a rule this repository
wrote, it is a marketplace finding.

## Wording

State both verdicts in the first sentence, then the reasons.

| Spec   | Tier  | Opening sentence                                                             |
| ------ | ----- | ---------------------------------------------------------------------------- |
| passes | meets | "Passes Anthropic's spec and meets our marketplace tier."                    |
| passes | below | "Passes Anthropic's spec; below our marketplace tier (N findings)."          |
| fails  | any   | "Does not pass Anthropic's spec: <reason>. Marketplace tier not assessed until it loads." |

Rules for the text that follows:

- Say "house rule" or "marketplace tier" for anything Anthropic does not require. Never write
  "invalid", "malformed" or "non-compliant" for those.
- Quote validator output verbatim, with the file it came from.
- For an outside plugin, list what its author would need to add for a listing as an offer,
  not as a list of defects. The plugin already works.
- A mirrored plugin (one with a `.source.json` beside it) is fixed in its own repository. Do
  not edit the mirror; describe the change its author could make.
