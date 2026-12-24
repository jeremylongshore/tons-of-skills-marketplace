---
title: "Make Pre-Push Test Selection Fail Closed: Four Git Gaps"
description: "Make pre-push test selection fail closed: a git error or unmapped file runs the full suite. Covers git push origin HEAD, renames and inherited GIT_DIR."
date: "2026-12-12"
tags: ["testing", "ci-cd", "git", "debugging", "automation"]
featured: false
canonical: "https://startaitools.com/posts/pre-push-test-selection-git-gaps-full-suite/"
---
A pre-push check that runs only the affected tests can fail open without printing anything. It reports "nothing to run" when git itself has failed. It skips entirely when the push is written as `git push origin HEAD`. A test run launched from the hook can also commit into the developer's own clone.

This post covers the four git-specific gaps that produced those outcomes, the fix for each, and the default that backs them: when the check cannot tell what changed, it runs the full suite and prints why.

Two terms first. A git hook is a script git runs at a set moment, such as before a push. A full suite is every test the repository has.

## The check and where it failed

The check is a shell script that a pre-push hook runs before each push. It lists the files changed against a base ref and adds untracked files. Paths that cannot change a test result, such as the documentation and assets folders, are skipped on purpose. In one repository, the rest select the changed packages plus every package that depends on them.

Four repositories carried their own copy of the script. The two listing gaps (1 and 2) were found in review of one copy and fixed in two others. The `HEAD` push gap was fixed in the same changes. The fourth gap was found after a test run wrote into a real clone.

## Gap 1: a swallowed exit code

The original listing looked reasonable:

```sh
mapfile -t files < <({
  git diff --name-only "$base"
  git ls-files --others --exclude-standard
} | sort -u)
```

The listing runs inside a process substitution and through `sort`, and nothing checks git's exit status. `sort` succeeds on empty input, so a failed `git diff` produced an empty list and no error. The script read that as "no change" and ran nothing. The same shape turns up in CI scans, where a guard that treats grep exit 2 like exit 1 passes a scan that read nothing ([grep exit code 2 in CI](https://startaitools.com/posts/grep-exit-code-2-ci-scan-reports-clean/)).

The fix checks each git command on its own. Any failure sets a reason, and a set reason means the full suite runs:

```sh
if ! base="$(git merge-base "$BASE_REF" HEAD 2>/dev/null)"; then
  reason="cannot find a merge base with $BASE_REF"
elif ! tracked="$(git diff --name-only --no-renames "$base" 2>/dev/null)" ||
  ! untracked="$(git ls-files --others --exclude-standard 2>/dev/null)"; then
  reason="git could not list the changed files"
else
  mapfile -t files < <(printf '%s\n%s\n' "$tracked" "$untracked" | sed '/^$/d' | sort -u)
fi
```

The `--no-renames` flag in that block is the fix for gap 2. The rule is simple. A listing that failed is not an empty listing. An empty input read as clean is a fail-open bug in any gate, as an [earlier set of agent bugs](https://startaitools.com/posts/empty-is-not-clean/) showed in five other forms.

## Gap 2: rename detection hides the old path

Git's rename detection pairs a deleted file with an added file when their content is similar, and reports the pair as one rename. The listing then shows only the new path.

In this script, `000-docs/` (the numbered folder of dated records) and `assets/` are skipped on purpose, so a docs-only change runs nothing. A source file moved into one of them showed only its new, skipped path. Nothing ran, even though code had left its old location. The check never saw a weak answer: the move looked exactly like a docs-only change.

The fix is `--no-renames` on the diff. A move then appears as a deletion plus an addition, so the old path stays in the list and maps to the tests that covered it.

## Gap 3: why does a pre-push hook skip on `git push origin HEAD`?

Git gives a pre-push hook one line per ref being pushed, with four fields: local ref, local SHA, remote ref, remote SHA. A branch push names `refs/heads/feature` in field one. A push written as `git push origin HEAD` names `HEAD` there instead. The original filter tested field one, so it matched nothing and the check skipped without a word. The fix tests field three, the remote ref, which names the branch in full for a branch push.

The two filters, side by side (`zero` is the all-zero SHA git sends for a deletion):

```awk
# before: local ref in field 1, so a HEAD push never matches
$1 ~ /^refs\/heads\// && $1 != "refs/heads/main" && $2 != zero { found = 1 }

# after: remote ref in field 3, skipping main and deletions
$3 ~ /^refs\/heads\// && $3 != "refs/heads/main" && $2 != zero { found = 1 }
```

The check now decides on the ref the push writes to, not the name the developer typed locally.

In one repository, the fixes for gaps 1 to 3 shipped with six new test cases. Four run the script in real git state: a docs-only change, a move into `000-docs/`, a missing `diff.orderFile` (which makes `git diff` exit 128), and help run from a subdirectory. Two run the hook file and feed it the lines git sends: a branch push and a `HEAD` push must start the check, while main, a tag, a deletion and a non-branch data ref must not. Four of the six fail against the previous script or hook. All 13 cases in the file pass now.

## Gap 4: inherited git environment variables

Git sets variables such as `GIT_DIR` and `GIT_INDEX_FILE` when it runs hooks and some rebase commands. Every child git command then acts on the repository those variables name, even when it runs in a scratch directory.

This was not theoretical. On 2026-12-12, a test suite started from the hook set `core.bare=true` and a test identity in the clone's git config. It also added fixture commits to a local branch. Nothing reached GitHub, but the clone had been changed. In another repository, a test runs `git init` in a scratch directory. With the binding inherited, that command reinitialises the caller's repository instead.

The fix removes the bindings before any test runs. The shared test setup deletes every variable that `git rev-parse --local-env-vars` lists, in every worker. The shell form below shows the mechanism. The real change is one setup file:

```sh
for var in $(git rev-parse --local-env-vars); do
  unset "$var"
done
```

A shared setup file was chosen over patching each fixture helper. Every worker loads it, so the next test that calls git is covered without its author knowing about the problem.

The isolation test binds a scratch repository the way a hook does, runs the fixture suite, then compares the scratch repository's config, refs and HEAD before and after. Without the fix, the suite reconfigured the bound repository and 8 of its cases failed. With the fix, the test passes. The full pre-push run covered 321 test files and 5,313 tests, and the clone's git config was unchanged afterwards.

## Why not the obvious approaches

Three approaches came up. One was retired, one survives where the full run is cheap, and the third shipped.

**Run everything, always.** This is right when the full run is cheap. One repository's check runs every check on every push, because together they take about ten seconds, so selecting by path would add rules to get wrong and save nothing. It stops being right where the full run is large: the pre-push run in gap 4 covered 321 test files and 5,313 tests. Whether the hook measurably reduces broken pushes is unmeasured.

**Index the code.** This one was retired. The company had a structural code index (a parser-based map of which code calls what), named code-intel. Asked whether it was worth keeping, Claude Opus 5.5 checked session records and found agents mostly were not using it; a market check and benchmarks across four repos had found little gain at these repository sizes. A follow-up plan from Claude Fable 5.2 to give the index its own engine repository was rejected, and the index was removed that day.

**Hand selection to each stack's own tool.** This is what shipped, as a new repository that reuses the code-intel name. It is a thin orchestrator. It does not parse code or keep an index. It hands test selection to what each stack already has. The first version reads reverse dependencies from workspace manifests, calls `go list`, or applies plain path rules, and its README names `vitest related`, `jest --findRelatedTests` and `pytest-testmon` as selectors of the same kind. The part nobody ships is the safety rule and the wiring around it.

## The rule: an uncertain answer runs the full suite

code-intel reads a short profile committed to the repository, works out which files changed, and runs the selection. It prints a verdict line (`narrowed`, `full` or `none`), then the `reason:`, `rule:` and `run:` lines behind it.

It never narrows a run on a weak answer. A file no rule covers, a selector that is missing or fails, a git listing that fails, a missing merge base, or a change to a lockfile, config or CI file all mean the full suite, with the reason printed. Gap 1 is exactly that kind of weak answer, and the rule now catches it directly. Gaps 2 and 3 needed their own fixes, because the check did not know its answer was weak: a moved file looked like a docs-only change, and a `HEAD` push looked like no branch push at all. Gap 4 is closed at the boundary, because the tool removes git's bindings before it starts any command.

The first version was checked against five sample paths in a pnpm workspace with 16 packages: a leaf package, a shared package with 13 dependents, a lockfile, a docs-only change and an unknown path. Its selections matched the shell script it replaces.

The limits are stated in the project itself. code-intel is in development, and nothing is released. It is a selector with a safety rule, and it can still be wrong. Keep the full test run in CI on every pull request. Time saved and defects prevented are unmeasured.

## FAQ

### Why does a moved file skip the pre-push tests?

Git pairs a deleted file with an added file when their content is similar, and reports the pair as one rename. The listing then shows only the new path. If the file moved into a folder the check skips on purpose, such as documentation, nothing runs even though code left its old location. Passing `--no-renames` to the diff keeps the old path in the list, so it maps to the tests that covered it.

### Why do tests run from a git hook change the real repository?

Git sets variables such as `GIT_DIR` and `GIT_INDEX_FILE` when it runs hooks and some rebase commands. Every child git command then acts on the repository those variables name, even when it runs in a scratch directory. The fix unsets every variable that `git rev-parse --local-env-vars` lists before any test runs.

### Why does a pre-push check report nothing to run when git fails?

A listing that failed is not an empty listing. The original script ran git inside a process substitution piped through `sort`, and nothing checked git's exit status. Because `sort` succeeds on empty input, a failed `git diff` produced an empty list, which the script read as no change and ran nothing. The fix checks each git command on its own, and any failure sends the run to the full suite.

### Why does a pre-push hook skip on `git push origin HEAD`?

Git gives a pre-push hook one line per ref, and the first field is the local ref as typed. A push written as `git push origin HEAD` puts `HEAD` there, so a filter that looks for `refs/heads/` in that field matches nothing and the check is skipped. Filtering on the third field, the remote ref, fixes it.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Why does a moved file skip the pre-push tests?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Git pairs a deleted file with an added file when their content is similar, and reports the pair as one rename. The listing then shows only the new path. If the file moved into a folder the check skips on purpose, such as documentation, nothing runs even though code left its old location. Passing --no-renames to the diff keeps the old path in the list, so it maps to the tests that covered it."
      }
    },
    {
      "@type": "Question",
      "name": "Why do tests run from a git hook change the real repository?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Git sets variables such as GIT_DIR and GIT_INDEX_FILE when it runs hooks and some rebase commands. Every child git command then acts on the repository those variables name, even when it runs in a scratch directory. The fix unsets every variable that git rev-parse --local-env-vars lists before any test runs."
      }
    },
    {
      "@type": "Question",
      "name": "Why does a pre-push check report nothing to run when git fails?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "A listing that failed is not an empty listing. The original script ran git inside a process substitution piped through sort, and nothing checked git's exit status. Because sort succeeds on empty input, a failed git diff produced an empty list, which the script read as no change and ran nothing. The fix checks each git command on its own, and any failure sends the run to the full suite."
      }
    },
    {
      "@type": "Question",
      "name": "Why does a pre-push hook skip on git push origin HEAD?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Git gives a pre-push hook one line per ref, and the first field is the local ref as typed. A push written as git push origin HEAD puts HEAD there, so a filter that looks for refs/heads/ in that field matches nothing and the check is skipped. Filtering on the third field, the remote ref, fixes it."
      }
    }
  ]
}
</script>

## Use this

- Audit your pre-push hook against four checks: test each git exit code on its own, pass `--no-renames` to the diff, filter on the remote ref in field three, and unset the variables that `git rev-parse --local-env-vars` lists before tests run.
- Make every uncertain answer a full run, and have the script print the reason. Add tests that feed the hook a `git push origin HEAD` line and a file move, and confirm the check handles both.
- Read the selector before copying it. The project at https://github.com/jeremylongshore/code-intel is in development and unreleased, so keep the full test run in CI on every pull request.

## Related Posts

- [Safety gates fail in opposite directions](https://startaitools.com/posts/every-safety-gate-has-a-failure-direction/): a swallowed error decides which way.
- [Five fail-open bugs where an empty input read as clean](https://startaitools.com/posts/empty-is-not-clean/)
- [A green result only covers what it ran](https://startaitools.com/posts/a-green-result-only-covers-what-it-ran/)
