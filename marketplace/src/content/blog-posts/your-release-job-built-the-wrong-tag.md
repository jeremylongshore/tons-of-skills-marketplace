---
title: "goreleaser Built a Release Candidate, Not the Stable Tag"
description: "goreleaser picked release candidate v0.1.0-rc.3 instead of v0.1.0 and left v0.1.0 with no release. Pin GORELEASER_CURRENT_TAG to the triggering tag."
date: "2026-12-22"
tags: ["release-engineering", "ci-cd", "github-actions", "goreleaser", "devops"]
featured: false
canonical: "https://startaitools.com/posts/your-release-job-built-the-wrong-tag/"
---
A release workflow that lets the tool pick its own tag can build the wrong one without warning. Here, two tags sat on one commit: a release candidate, v0.1.0-rc.3, and the stable v0.1.0 placed next to it. The build took the candidate's identity, failed on upload, and the stable version never got a release. By the end you will know how to pin a release build to the tag that started it, and how to repair a tag that shipped no release without moving it.

## What broke

The release job is defined in .github/workflows/release.yml. It runs goreleaser (a tool that builds and publishes Go release archives) on each tag push. The step did not say which tag to build, so goreleaser picked one of the tags on the commit. It sorts them by version, descending, and v0.1.0-rc.3 sorts ahead of the v0.1.0 it shares a commit with. That is why the candidate won.

The failed run rebuilt the candidate. Every archive and SBOM (a list of the components inside each build) was named 0.1.0-rc.3. The checksum files carry no version in their names. The upload then failed with a 422 already_exists error, because those assets were already attached to the candidate's release. The log says it failed to publish artifacts. There is no v0.1.0 release and no v0.1.0 draft.

So the stable tag was left with no release at all. The tool did what its default said. That default is wrong for a repo that tags a release candidate on the same commit as the stable release.

## Two repairs I did not use

The obvious repair is to move or delete the v0.1.0 tag and publish it again. I would not do that. A published tag is a public reference point, and rewriting it changes what people already fetched. Skipping a version number costs less than that.

The other repair is to cut the next version on the commit that failed. It would probably have published v0.1.1, because the version sort puts v0.1.1 ahead of the candidate. It would still leave the workflow unpinned, so the next stable tag placed on a candidate would break the same way. The fix has to ship with the next version, not before it.

## The fix

The change is five added lines in .github/workflows/release.yml. The one that matters is an environment variable:

```yaml
          # Build the tag that triggered this run. Without it goreleaser picks
          # one of the tags on the commit, so a stable tag placed on an
          # already-released candidate (v0.1.0 on v0.1.0-rc.3) rebuilt the
          # candidate and failed uploading over its assets.
          GORELEASER_CURRENT_TAG: ${{ github.ref_name }}
```

github.ref_name is the tag that started the run. With it set, the run builds exactly that tag, not whichever tag happens to share the commit.

The first stable release became v0.1.1. It was cut on the next commit, the one that contains the workflow fix, one commit after v0.1.0. v0.1.0 stays a tag with no release. The number is skipped, not reused.

## What the proof shows

The v0.1.1 run ran on the fix commit. That commit differs from the failed one only in the release workflow. The run published v0.1.1, the first stable release.

That is less than it sounds. The fix commit carries only one tag, so the run did not repeat the two-tag case. It shows the workflow publishes when one tag sits on the commit. It does not show that two tags on one commit now resolve correctly. No run here tests that. Do not claim it until one does.

The change and its commit message are in the pull request: https://github.com/jeremylongshore/affectest/pull/6

## Use this

- Pin the build in your release step: set GORELEASER_CURRENT_TAG to github.ref_name, so the run builds the tag that started it.
- Before you push a stable tag, run git tag --points-at HEAD. If a release candidate shows up, confirm the pin is in the workflow first.
- When a published tag ends up with no release or the wrong assets, fix the workflow, then cut the next version number on the commit that contains the fix. Do not move or delete the tag.

## Related Posts

[Create the GitHub release before npm publish, because a published package version cannot be reused.](https://startaitools.com/posts/create-github-release-before-npm-publish/)

[Shipping a Go CLI from scratch, and cutting two releases in one night.](https://startaitools.com/posts/new-years-eve-go-cli-security-fix-two-releases/)
