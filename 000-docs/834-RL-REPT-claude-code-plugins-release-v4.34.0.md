<!-- doc-class: record -->

# Release Report: tons-of-skills-marketplace v4.34.0

## Summary

- **Version:** 4.34.0 (minor bump from 4.33.0)
- **Release date:** 2026-12-08
- **Range:** `v4.33.0..v4.34.0`: 1,873 commits ahead of the release commit itself (262 `feat` subjects, 520 `fix` subjects)
- **Release pull request:** [#1920](https://github.com/jeremylongshore/tons-of-skills-marketplace/pull/1920), squash-merged as `ffbb19216`
- **Tag:** `v4.34.0` (annotated) on `ffbb19216`
- **GitHub release:** <https://github.com/jeremylongshore/tons-of-skills-marketplace/releases/tag/v4.34.0>
- **Previous release:** v4.33.0, 2026-05-25

This was the first release in a little over six months. Nothing was published to npm by it: a `v*`
tag triggers no workflow in this repository.

## What the release pull request changed

| File                                      | Change                                                        |
| ----------------------------------------- | ------------------------------------------------------------- |
| `VERSION`, root `package.json`            | 4.33.0 to 4.34.0                                              |
| `CHANGELOG.md`                            | `[Unreleased]` working notes replaced by one `[4.34.0]` entry |
| `marketplace/src/content/blog/v4-34-0.md` | Site release note, required by the changelog-coverage gate    |
| `README.md`                               | Release badge                                                 |
| `.harness-hash`                           | Re-pinned, because it pins `package.json`                     |

## Decisions

**Minor, not major.** Three packages made breaking changes in the range: the CLI's 3.0.0 needs
Node 22, the Databricks pack's 2.0.0 replaced its v1 skills, and the GA4 and Langfuse packs were
rebuilt. Each carries its own major version and a migration line in the changelog. The
marketplace's own contracts, the install slug and the catalog id, did not change.

**Condensed changelog.** The `[Unreleased]` section held about 590 lines under dated,
non-standard headings that the changelog gate rejects. It was replaced by about 60 lines in Keep a
Changelog form. The earlier text is still readable at `aa0fb5a2a:CHANGELOG.md`, lines 167 to 759.

**Site note in the same pull request.** `validate:changelog-coverage` requires one release note
per tag at or above v4.14.0. Tagging first would have turned every later pull request red.

## Gates

| Gate                                                       | Result                                                    |
| ---------------------------------------------------------- | --------------------------------------------------------- |
| Secrets scan over the release range                        | Clean                                                     |
| Open high or critical dependency alerts                    | None                                                      |
| Version check, target 4.34.0                               | Valid SemVer, forward of v4.33.0, tag free                |
| Changelog gate                                             | Dated header, standard subsections, no empty section      |
| Changelog coverage                                         | 20 in scope, 20 documented, 0 missing                     |
| Prettier, markdownlint, document gates, scorecard, harness | Pass                                                      |
| Required checks on the merged head `3e4e4a89f`             | 38 of 38 passed; merged through the merge guard           |
| Post-merge runs on `ffbb19216`                             | Validation, secret scan, skill conformance, deploy: green |
| Live site                                                  | `/changelog` returns 200 and shows v4.34.0                |

## What went wrong

1. **Pull request title too short.** The first title, `chore(release): v4.34.0`, failed the title
   check: the subject must be at least eight characters. Renaming the pull request does not re-run
   the check, and a re-run reads the old title from the saved event. The merge guard also refuses
   any head that still carries a failed required check. An empty commit gave the guard a head with
   one clean run. A release title should be written as `chore(release): cut marketplace vX.Y.Z`
   from the start.
2. **One unrelated test failed once.** The contributing-clanker known-traps suite failed in CI on
   the first run, passed locally on the same commit, and passed on both later CI runs. It is
   intermittent and was not caused by this change.
3. **A release-blocking item was still open when the release was cut.** The board listed the
   clean-up of install scripts on mirrored plugin manifests under the release's security backlog.
   The go decision was keyed only on the old-credential confirmation, and the remaining item was
   missed. The tag publishes no package, so nothing shipped that the item would have stopped. The
   clean-up landed in the pull request that also files this report.
4. **Contributor credit was incomplete.** The published notes thanked two outside contributors.
   Eighteen had pull requests merged in the range, and the board specifically required credit for
   the author of the Windows sync fix. A contributors section was added to the GitHub release the
   same day, and to the changelog and site note in the follow-up pull request.

## Rollback

Delete the GitHub release, delete the `v4.34.0` tag, then revert `ffbb19216`. No package publish
is tied to the tag, so there is nothing to unpublish.

## Deferred

- `CHANGELOG.md` still opens with a block of dated entries above the Keep a Changelog header.
- `.github/RELEASE_CHECKLIST.md` and `.github/workflows/release.yml` describe a release path that
  pushes a version commit straight to `main` and reads the version from the catalog metadata. This
  release did not use them. They should be rewritten to match the pull-request flow or retired.
- `@intentsolutionsio/intent-labs-pack` 0.1.1 is not on npm. That is a separate publish decision.
