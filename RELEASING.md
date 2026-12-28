# Releasing

How npm package releases work in this repo. Maps the trigger ↔ version-bump ↔ publish ↔ tag ↔ release flow end to end.

## TL;DR

```
PR with code change           merge to main
        │                           │
        ▼                           ▼
auto-bump-on-pr.yml          publish-changed-packages.yml
  · detects which plugins'     · for each package whose version changed
    source files changed         since the floor, untagged and not on npm
  · bumps each plugin's          (after the npm-production approval):
    package.json patch           · git tag @scope/name@version
    version (X.Y.Z → X.Y.Z+1)    · gh release create (auto-generated notes)
                                 · npm publish --provenance
  · commits the bump back
    to the PR branch
```

End-to-end: a code change reaches `pnpm update` users without any human version-management ritual. Each release produces a tag and a GitHub Release with the npm install command, source path, and auto-generated commit / PR notes.

## What gets released this way

First-party `@intentsolutionsio/*` scoped packages under `plugins/` — about 380 of them (counted 2026-12-10), covering:

- `plugins/<category>/<plugin>/` — AI-instruction plugins (markdown-only)
- `plugins/mcp/<plugin>/` — MCP server plugins (TypeScript)
- `plugins/saas-packs/<pack>/` — SaaS skill packs

Not handled by this pipeline: anything under `packages/` (the candidate step walks `plugins/` only), mirrored plugins (a directory with a source record is skipped), `private` packages, and anything outside `@intentsolutionsio/*`.

The CLI (`@intentsolutionsio/ccpi` in `packages/cli/`) has a separate tag-driven publish workflow (`cli-publish.yml`) for now and is not auto-bumped.

## When to override the auto-bump

The auto-bumper always picks **patch** because it can't read intent. Override it when you actually shipped a feature or a breaking change.

### Minor bump (new feature, backwards-compatible)

In the same PR that adds the feature, edit the affected plugin's `package.json` `version` directly:

```diff
- "version": "1.2.3",
+ "version": "1.3.0",
```

The auto-bumper detects that `package.json` changed _along with_ source files and steps aside (it bumps a plugin only when the plugin's source changed _and_ its package.json didn't change in the same PR). Your manual minor bump rides through and the publish workflow ships it as `@scope/name@1.3.0`.

### Major bump (breaking change)

Same pattern. Edit the version manually:

```diff
- "version": "1.3.5",
+ "version": "2.0.0",
```

Call out the breaking change in the PR description so the auto-generated GitHub Release notes carry it forward.

### Skip the auto-bump entirely on a PR

Two ways:

1. Push to a branch starting with `automation/` (e.g., `automation/npm-stats`, `automation/external-sync`). The workflow skips these to avoid self-bumping its own generated PRs.
2. Add `[skip auto-bump]` to the PR title or body.

## Which packages a publish run picks up

A publish run starts when `Validate Plugins` succeeds on a push to `main`. Its `detect` job compares
each first-party package's version at that commit with its version at one fixed older commit, the
**floor** recorded in `scripts/ci/publish-window.json`. A package is a candidate when:

- its version differs from the floor's (or the package is new since the floor), and
- no release tag `@scope/name@version` exists for that version, and
- the public npm registry does not already have that exact version.

So a version bump stays a candidate on every run until it is tagged or on npm. A run that is
cancelled, replaced by a newer run, or never approved loses nothing: the next run proposes the same
packages again. (Before 2026-12-10 the comparison was with the parent commit, and a package whose
run never published was never looked at again.)

Git decides what can be a candidate. The registry lookup can only remove one, so that a run with
nothing new does not ask anyone to approve a no-op. If the registry gives no clear answer the
candidate stays, and the publish job checks npm again before each publish.

What this does not do:

- **Versions last changed before the floor are never picked up**, whatever npm says. Releasing
  those is a deliberate act: see [Releasing the backlog](#releasing-the-backlog).
- **A version that already has a release tag is never retried.** The run pushes the tag before it
  publishes, so a run that fails or stops between the two leaves a tag with nothing on npm. The
  `detect` job raises a warning naming that version on every later run. Bump the patch version to
  retry.
- **A package renamed since the floor is never published automatically.** The `detect` job raises a
  warning and carries on with the other packages. Release it by hand; the warning stops once its
  release tag exists.
- **Nothing is published without the `npm-production` approval.** The `detect` job writes the list
  of packages to the run's summary page, so the approver sees exactly what one approval ships.

Only one publish run waits for approval at a time, and one more can queue behind it. A newer run
replaces the queued one. That is safe now, because the newer run proposes everything the replaced
one did.

Move the floor only in a reviewed pull request, to a commit on `main`, after confirming that no
package changed version between the old and new floor without being released. The script refuses a
floor that is not on the publication commit's first-parent line.

## Releasing the backlog

Versions last changed before the floor go out only through the manual
`publish-all-packages.yml` workflow, one small batch per run:

1. Start it from the Actions tab: type `publish all`, choose the kind of change (`patch`, `minor`,
   `major` or `new`) and a batch size (25 by default, 50 at most), and leave the dry run on.
2. Read the list on the run page. Minor, major and new packages deserve a look at their content
   first: a published version cannot be replaced. To keep a package back, put its full name in
   `hold`; a name that is not waiting for release stops the run.
3. Start it again with the dry run off and approve `npm-production`.
4. Check that the versions are visible on npm (this can take 15 minutes), then start the next batch.
   Released versions drop off the list by themselves.

npm documents no limit on publishing, but publishers report being refused after a few dozen packages
in a day. The run stops at the first `429` answer and leaves the rest of the batch untouched. Wait a
day, then use a smaller batch.

These runs create no Git tags or GitHub Releases. Versions that would move npm's `latest` backwards
are listed and never published.

## Anatomy of a release

When `publish-changed-packages.yml` ships `@intentsolutionsio/langchain-pack@1.1.0`, here's what lands:

| Artifact               | Where                                                                                        |
| ---------------------- | -------------------------------------------------------------------------------------------- |
| npm tarball            | `https://www.npmjs.com/package/@intentsolutionsio/langchain-pack/v/1.1.0`                    |
| Annotated git tag      | `@intentsolutionsio/langchain-pack@1.1.0` (visible in `git tag --list`)                      |
| GitHub Release         |                                                                                              |
| Provenance attestation | https://www.npmjs.com/package/@intentsolutionsio/langchain-pack/v/1.1.0?activeTab=provenance |

The GitHub Release auto-includes:

- Install command: `pnpm add @intentsolutionsio/langchain-pack@1.1.0`
- Source path within the monorepo
- Auto-generated commit / PR summary since the previous tag for _this_ package

## The freeze fix (one-time)

A bulk version sweep (`scripts/bulk-bump-versions.mjs`) is provided to break the historical 1.0.0 freeze across all packages. Run it once when ready:

```bash
node scripts/bulk-bump-versions.mjs            # dry-run; shows the plan
node scripts/bulk-bump-versions.mjs --apply    # writes new versions
```

For each package: if local version equals the latest on npm, bumps one minor (`1.0.0 → 1.1.0`). If local is already ahead, leaves it alone. If the package isn't on npm at all, leaves the version alone (the publish workflow picks it up as a fresh publish on next merge).

The output is one diff that bumps every applicable plugin's `package.json` from `1.0.0 → 1.1.0`. Commit + push + merge → `publish-changed-packages.yml` republishes ~400 packages and creates ~400 tags + releases. **Stagger this**: it produces a 30-minute wave of npm publishes and a corresponding burst of tags / releases. Don't merge during a freeze window or right before a customer-facing event.

## Why this design (and not Changesets)

Changesets is the gold standard for npm monorepos with hand-curated release engineering — it produces semantic-correct bumps, manually-authored CHANGELOG entries, and a "Version Packages" PR you can review before publishing. It works great when:

- Your monorepo has tens of packages, not hundreds
- Each package has hand-written API surface that benefits from semver discipline
- Engineers can be expected to author a `.changeset/*.md` per PR

This monorepo has 400+ packages, most of which are markdown-only AI instruction sets. Asking 16 contributors to author a changeset on every PR (or run a bot to fail PRs without one) is friction with no upside for that bulk. The auto-bump-on-change + manual override pattern gives:

- Zero PR-author burden for the common case (patch bump on incremental edits)
- Explicit override for intentional minor / major bumps
- Per-package tags + GitHub Releases with auto-generated notes (matching what Changesets would produce, just sourced from commit history rather than hand-written entries)

If the package mix shifts — fewer markdown plugins, more hand-curated APIs — switching to Changesets later is straightforward. The baseline that `bulk-bump-versions.mjs` establishes (1.1.0) is a clean starting point for either system.

## Failure modes + recovery

| Symptom                                            | Cause                                                                                                         | Fix                                                                                                                                                         |
| -------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `auto-bump-on-pr` fails on `git push` to PR branch | Forked PR (no write access)                                                                                   | Author manually bumps `package.json` patch in their PR. The publish workflow then ships it on merge.                                                        |
| `publish-changed-packages` fails on one package    | Stale `npm publish` token, missing `provenance` perms, name collision                                         | Check the workflow log. Fix root cause, then bump the affected package's patch in a follow-up PR to retry.                                                  |
| Tag was created but publish failed                 | The run tags and creates the GitHub Release first, then publishes. A failed `npm publish` leaves both behind. | Bump the patch version to retry. The tagged version is not retried automatically.                                                                           |
| `gh release create` fails                          | Permissions or transient API hiccup                                                                           | The run stops before `npm publish`, with the tag already pushed. Bump the patch version to retry.                                                           |
| 429 rate-limit on `npm publish` (very rare)        | Burst-publishing too many packages at once                                                                    | The run stops at the first refusal. Wait a day. The refused version is already tagged, so bump its patch version; the packages after it are proposed again. |

## Operational guardrails

- **Branch protection on `main`:** the required checks are `ci-required`, `gitleaks` and `skill-conform`. The `auto-bump-on-pr` workflow is informational: it always runs, but doesn't block merges.
- **No skipping hooks (`--no-verify`)** in normal commits. The workflows that do use `--no-verify` are explicitly bot-authored and bypass husky/prettier OOM in CI.
- **No force pushes to `main`.** Tag pushes (`refs/tags/*`) are allowed via `contents: write`.
- **npm provenance is on.** Every publish carries an attestation tying the tarball to this repo + commit, visible in npm's UI.
