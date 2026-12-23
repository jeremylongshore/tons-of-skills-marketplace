# Repository Guidelines

## Project Structure

This is the Tons of Skills Claude Code plugin marketplace. Author plugins under `plugins/<category>/<plugin-name>/`; a plugin commonly contains `skills/`, `commands/`, `.claude-plugin/plugin.json`, and a README. The editable catalog is `.claude-plugin/marketplace.extended.json`; its `marketplace.json`, generated plugin `package.json` files, and the README table of contents are derived. Shared tooling lives in `scripts/`, workspace packages in `packages/`, Python regression tests in `tests/`, and the Astro site in `marketplace/`.

## Build, Test, and Development

Use Node 22.23.4+ and pnpm 9.15.9+ for repository-level commands; `.node-version` records the tested Node floor. `marketplace/` deliberately uses npm. Independently consumable packages and focused CI jobs may retain their own lower Node floors when they do not enter the full-repository or marketplace build path; see `000-docs/814-DR-STND-node-runtime-contract.md`.

```bash
pnpm install
pnpm run check:changed                  # the local checks that apply to your diff (seconds)
pnpm run check:changed -- --explain     # what would run and why
./scripts/quick-test.sh --full          # install, build packages, lint, plus the slow checks
pnpm test && pnpm typecheck && pnpm lint
pnpm run verify                         # rewrite recorded plugin verification results
pnpm run sync-marketplace               # regenerate catalog-derived files
cd marketplace && npm run dev           # local Astro site, port 4321
cd marketplace && npx playwright test   # website end-to-end tests
```

Do not hand-edit generated catalog artifacts. Run `pnpm run sync-marketplace` before committing catalog or plugin changes. Validate skill metadata with `python3 scripts/validate-skills-schema.py --marketplace --verbose`; use `python3 scripts/validate-unicode-hygiene.py` for changed skill content.

When a change alters skill scores (plugin skill content or the validator), run `pnpm run verify` and commit the updated `.claude-plugin/marketplace.extended.json` with regenerated projections (stage your edits, then `node scripts/regenerate-after-bump.mjs --stage-written`, which stages only the files each generator wrote). CI's `verify` job fails when a plugin's recorded score, grade, or badge no longer matches the validator. Same-repo plugin PRs get this commit automatically from the auto-bump workflow; fork and external-sync PRs need it by hand.

## Style and Naming

Follow the existing file’s style; use Prettier for JavaScript, TypeScript, JSON, YAML, and Markdown (`pnpm run format:check`) and ESLint (`pnpm lint`) for code. Use two-space indentation in JS/TS and JSON. Name plugin folders lowercase kebab-case (for example, `plugins/mcp/example-plugin`) and skills as `skills/<skill-name>/SKILL.md`. Keep frontmatter compliant with the schema validator rather than inventing local variants.

## Tests

Add or update focused tests beside the affected package or in `tests/`; Python tests use `test_*.py` and TypeScript tests commonly use `*.test.ts`. Run the narrowest relevant test first, then the commands above. Changes to validators, schemas, or catalog generation require their targeted regression suite plus the marketplace schema validation.

A workflow edit also moves three pinned records: `.harness-hash`, `scripts/ci-correctness-swallows.json` and the Epic 1 scorecard. Run `node scripts/refresh-ci-correctness-swallows.mjs` (it refuses if a reviewed step changed; read that step's diff before passing `--accept-site`), then the regeneration order in `CLAUDE.md` § Essential Commands. Prefer running a new script's unit test from `tests/ci/test_ci_node_script_suites.py` over adding a workflow step.

In shell tests that run under `set -o pipefail`, never assert with `echo "$OUT" | grep -q PATTERN`. `grep -q` exits on its first match, the writer is killed by SIGPIPE, and the check fails for text that was present (measured: 5 false failures per 1,000 runs on 6 KB of output). Match with a here-string instead: `grep -q PATTERN <<<"$OUT"`.

## Commits and Pull Requests

Use Conventional Commit-style subjects visible in history, such as `fix(ci): harden validation` or `docs(contributing): clarify workflow`. Keep each commit scoped. PRs should explain the user-facing change, link the beads issue, include screenshots for visual site changes, and include regenerated derived files when applicable. Use `bd` for task tracking: run `bd ready`, claim the issue, and close it when complete. Before finishing, commit, pull/rebase, run `bd dolt push` and `git push`, and confirm `git status` is up to date. Read back the affected bead and verify the remote PR state before reporting completion.

## Merge gates (do not weaken)

Required branch-protection contexts on `main`: **`ci-required`**, **`gitleaks`**, **`skill-conform`**.

- `skill-conform` is a **separate** always-report workflow (`audit-harness conform --strict`). Never add it (or any path-scoped / provider-dependent job) to `ci-required`'s `needs:`.
- Behavioral skill eval (`skill-eval-advisory.yml`) is **advisory only** until explicitly graduated.
- Full gate architecture, validator SSoT rules, and non-negotiables: see `CLAUDE.md`.
- Which document owns which fact class: blueprint `000-docs/727` § 11 (the authority map),
  indexed publicly by `STANDARDS.md § Canonical documents`. Point at owners; don't restate.
- The validator's tables are checked against Anthropic's documentation through
  `scripts/spec-baseline.json`. `pnpm run validate:spec-freshness` fails once a surface is 120
  days old; refresh it with `node scripts/refresh-spec-snapshots.mjs --refresh` and read what
  changed. A plugin that passes Anthropic's specification but lacks the marketplace fields is
  below the marketplace tier, not invalid: report the two results apart.

<!-- This block is byte-owned by bd setup codex; preserve its generated spacing. -->
<!-- prettier-ignore-start -->
<!-- markdownlint-disable MD022 -->

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->

## Beads Issue Tracker

Use Beads (`bd`) for durable task tracking in repositories that include it. Use the `beads` skill at `.agents/skills/beads/SKILL.md` (project install) or `~/.agents/skills/beads/SKILL.md` (global install) for Beads workflow guidance, then use the `bd` CLI for issue operations.

### Quick Reference

```bash
bd ready                # Find available work
bd show <id>            # View issue details
bd update <id> --claim  # Claim work
bd close <id>           # Complete work
bd prime                # Refresh Beads context
```

### Rules

- Use `bd` for all task tracking; do not create markdown TODO lists.
- Run `bd prime` when Beads context is missing or stale. Codex 0.129.0+ can load Beads context automatically through native hooks; use `/hooks` to inspect or toggle them.
- Keep persistent project memory in Beads via `bd remember`; do not create ad hoc memory files.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/SYNC_CONCEPTS.md for details and anti-patterns.
<!-- END BEADS CODEX SETUP -->

## Where knowledge lives

The generated block above mentions `bd remember`. In this repository stored tracker notes are
retired for new knowledge; this section is the rule.

- Task state lives in Beads (`bd`). Tracker data is pushed to a ref on the public remote, so
  nothing private goes in a note, title or closure.
- Decisions, lessons, conventions and architecture live in the maintainers' governed knowledge
  base (`governed-brain` MCP server: `brain_search` first, then `brain_capture` and `brain_govern`
  to add). Contributors do not need it; everything required to contribute is in tracked files.
- Both agent hosts run one pre-flight at session start (`scripts/hooks/session-start.mjs`). Hooks
  and memory owners are listed in `000-docs/837-DR-REFF-hook-and-memory-responsibility-register.md`.

<!-- markdownlint-enable MD022 -->
<!-- prettier-ignore-end -->
