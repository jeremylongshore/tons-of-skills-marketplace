<!-- doc-class: record -->

# Hook and Memory Responsibility Register

**Status:** dated record, compiled 2026-12-10. It describes what runs and who owns it on that
date. It is not an authority: the hook configurations and scripts it names are. When one of them
changes, update the matching row in the same pull request.

**Budgets:** session start finishes in under 5 seconds in total. A check that guards a commit or
a push finishes in under 1 second unless its row says otherwise.

## 1. Session hooks in this repository

| Host        | Event            | Command                                                                                | Owner           | What it is for                                      | Measured 2026-12-10   | If it fails                                                      |
| ----------- | ---------------- | -------------------------------------------------------------------------------------- | --------------- | --------------------------------------------------- | --------------------- | ---------------------------------------------------------------- |
| Claude Code | SessionStart     | `bd prime`                                                                             | Beads (`bd`)    | Tracker workflow rules and the stored tracker notes | 2.3 s, 8 KB of output | Prints nothing; the session starts without tracker context       |
| Claude Code | SessionStart     | `node scripts/hooks/session-start.mjs --host claude`                                   | This repository | Pre-flight checks (section 2)                       | 0.2 s                 | Reports the failure in the session; never blocks the session     |
| Claude Code | PreCompact       | `bd prime`                                                                             | Beads (`bd`)    | Restores tracker context after compaction           | Same command as above | Prints nothing                                                   |
| Codex       | SessionStart     | `bd codex-hook SessionStart`                                                           | Beads (`bd`)    | Same tracker context, in Codex's output shape       | Not measured          | Codex reports a hook failure                                     |
| Codex       | SessionStart     | `node "$(git rev-parse --show-toplevel)/scripts/hooks/session-start.mjs" --host codex` | This repository | Pre-flight checks (section 2)                       | 0.2 s                 | Codex reports a hook failure; the entry has a 10-second deadline |
| Codex       | PreCompact       | `bd codex-hook PreCompact`                                                             | Beads (`bd`)    | Tracker context check                               | Not measured          | Codex reports a hook failure                                     |
| Codex       | PostCompact      | `bd codex-hook PostCompact`                                                            | Beads (`bd`)    | Schedules a tracker context refresh                 | Not measured          | Codex reports a hook failure                                     |
| Codex       | UserPromptSubmit | `bd codex-hook UserPromptSubmit`                                                       | Beads (`bd`)    | Tracker context refresh                             | Not measured          | Codex reports a hook failure                                     |

Configuration: `.claude/settings.json` and `.codex/hooks.json`. The `bd` entries are written by
`bd setup`; the pre-flight entries are written by hand and pinned by
`tests/ci/test_session_start_hook.py`. Codex asks the user to review and trust a changed hook
file before it runs it.

Hooks a person configures for their own account (outside this repository) are not governed here.
One of them may run `bd prime` a second time; that is the account owner's choice.

## 2. Session-start pre-flight checks

`scripts/hooks/session-start.mjs` runs each check below and reports it as one of three states:
passed, failed (the check found what it looks for), or could not run (missing script, crash,
timeout, unexpected exit status). A check that could not run is never shown as a pass and never
as a finding. The script always exits 0.

| Check                 | Command                                                  | Deadline | What a failure means                                                                             | Where the same check blocks |
| --------------------- | -------------------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------ | --------------------------- |
| `mcp-plaintext-creds` | `node scripts/check-mcp-plaintext-creds.mjs --all-local` | 4 s      | A live-shaped credential sits in plaintext in a local MCP config, or the config cannot be parsed | `.husky/pre-commit`         |

To add a check: append it to `PREFLIGHTS` in the script and add a row here. Keep it read-only,
offline and well under a second.

## 3. Git hooks

Git runs the hooks in `.husky/` (`core.hooksPath` is `.husky/_`, generated by the install step).

| Hook         | What it runs, in order                                                                                                     | Blocks? | Owner           | Notes                                                                                                                                                                                              |
| ------------ | -------------------------------------------------------------------------------------------------------------------------- | ------- | --------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `pre-commit` | Catalog regeneration when the extended catalog is staged; `lint-staged`; `audit-harness verify`; the credential pre-flight | Yes     | This repository | Pinned by `tests/test_pre_commit_hook.py`. Measured 2026-12-10: 13 s on a six-file change, over the 1-second budget (see below)                                                                    |
| `commit-msg` | `commitlint`                                                                                                               | Yes     | This repository | Rules in `.github/.commit-rules.json`                                                                                                                                                              |
| `pre-push`   | `scripts/ci/prepush-checks.mjs`; then a notice when the branch is behind `main`                                            | Yes     | This repository | Skipped on `main` and in CI. The behind-`main` notice never blocks. Measured 2026-12-10: 0.3 s for a change with one script suite; it runs the suites of what changed, so it grows with the change |

Where the 13 seconds of `pre-commit` go (measured 2026-12-10 on a change of six files, one of them a
539-line JSON file): `lint-staged` about 8 s (2.5 s with nothing staged), `audit-harness verify`
3.9 s, the credential pre-flight 0.1 s, and about 0.9 s of start-up for each of the two
`pnpm exec` calls. It is over the budget above and is recorded as such. One thing has been done:
since 2026-12-11 the lint tasks call `prettier` and `eslint` directly instead of through the package
runner, which took the lint step on those files from 6.5 s to 4.9 s. The harness verification is
an external tool and is the largest fixed part.

Two things a reader should not assume:

- **A fresh git worktree has no `.husky/_` directory until dependencies are installed.** A commit
  made there runs no hooks and prints no warning. Install first.
- **The tracker's own git hooks do not run here.** `bd hooks list` reports them as installed, but
  they live in `.beads/hooks/`, which is untracked, and git's hook path points at Husky. Tracker
  data reaches the remote only through `bd dolt push`.

## 4. Who owns each kind of memory

| Kind of knowledge                                      | Owner                                                                                        | How to read or add                                               |
| ------------------------------------------------------ | -------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Task state, dependencies, closures and their evidence  | Beads (`bd`)                                                                                 | `bd ready`, `bd show`, `bd create`                               |
| Decisions, lessons, conventions, architecture          | The maintainers' governed knowledge base (the `governed-brain` MCP server). Maintainers only | `brain_search` first; `brain_capture` then `brain_govern` to add |
| What anyone needs in order to change this repository   | `CLAUDE.md`, `AGENTS.md`, `000-docs/`                                                        | Edit in the pull request that changes the behaviour              |
| How to work with the owner; pointers to the rows above | The agent host's own session memory, outside this repository                                 | Host-specific                                                    |

Stored tracker notes (`bd remember`) are retired for new knowledge. On 2026-12-10 they were
reviewed one at a time and cut from 69 to 5; session-start output went from 132 KB to 8 KB. Of
the five that remain, four are legacy keys that tracked documents cite by name and one is waiting
on an owner decision. The generated Beads blocks
in `CLAUDE.md` and `AGENTS.md` still mention `bd remember`, because `bd setup` rewrites those
blocks; the section "Where knowledge lives" in each file is the rule.

Tracker data is pushed to a ref on this repository's public remote. Nothing private belongs in a
tracker note, title or closure.

Outside contributors and hosted CI have no path to the knowledge base and do not need one:
everything required to contribute is in the tracked files.
