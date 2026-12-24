---
title: "Dolt Push Writes Your Task Database Into Git Refs"
description: "bd dolt push writes a task store into a repo as refs/dolt/data, not files. A .gitignore never sees it. Scan the refs and treat an unread repo as a finding."
date: "2026-12-20"
tags: ["python", "testing", "devops", "architecture"]
featured: false
canonical: "https://startaitools.com/posts/dolt-push-writes-task-database-into-git-refs/"
---
A task tracker that keeps its database in Dolt can put that database inside a public git repository. The command that does it is `bd dolt push`: it writes the store into the target repository as git refs, not as files. A default clone does not bring the data ref down, but anyone can fetch it by name with one command. Ignore rules, "we never commit that file" habits and review checklists all pass while every task you ever filed waits in the repository to be fetched.

This post covers the leak, the guard script that now scans for it across every repository the tracker pushes to, and the control that proves the guard still sees the bad state before anyone trusts a green result. By the end you should be able to run the same check on your own repos.

## What the leak is

The tool is `bd`, a command-line task tracker. Its records are beads (tracked task records in the repo's issue database), and they live in Dolt, a SQL database with git-style history.

The part that matters is what `bd dolt push` does. It does not push the checkout's files. It writes the Dolt database into the target repository as `refs/dolt/data`, plus a branch named `refs/heads/__dolt_remote_info__`. Refs are git's named pointers, and that namespace is separate from the files you commit.

The `__dolt_remote_info__` branch holds a single file, `DOLT_REMOTE.md`, which names the ref the data lives in and the commit it ends on. It sits under `refs/heads`, so a full clone brings it down. The data ref itself does not come with an ordinary clone, because it is not under `refs/heads`. Fetching it takes one command, and the file in the clone names the command.

The checkout already had an ignore file. It says it redirects to a shared workspace, keeps local runtime data private, and ignores everything except itself and a `redirect` file. That rule works on file paths. The leak travels through refs, so the rule never touched the path the data actually takes. Your `.gitignore` is guarding the front door while the data leaves through the ref namespace.

On a public repository, that leaves every task record fetchable by anyone who knows the ref name, and the clone hands them the name. Three of the seven repositories the guard checks carried those refs in the live run on 2026-12-20.

## What the guard does

The guard is `scripts/dolt_ref_guard.py` in the `intent-eval-platform` repository. It uses only the Python standard library and runs to 158 lines. For each repo, it asks the remote for its refs over an anonymous connection. Any repo carrying `refs/dolt/*` or the `__dolt_remote_info__` branch is flagged.

The part worth reading is what happens when the probe fails. This is `scan_repo` from the guard script, not a standalone program. The `LsRemote` annotation on its second parameter and the `dolt_refs` helper it calls are both defined earlier in the same file, and `dolt_refs` is what decides whether a repo is flagged:

```python
def scan_repo(repo: str, ls_remote: LsRemote) -> dict:
    code, out = ls_remote(f"https://github.com/{repo}.git")
    if code != 0:
        # Unreadable is not clean: the check cannot say the refs are gone.
        return {"repo": repo, "status": "unverified", "dolt_refs": []}
    refs = dolt_refs(out)
    return {"repo": repo, "status": "dolt-refs-present" if refs else "clean", "dolt_refs": refs}
```

A repo whose probe exits non-zero comes back `unverified`. The finding list treats every status except `clean` as a finding, so a failed probe cannot pass as a clean repo. The Beads remote gets the same treatment: anything other than `refused` becomes a finding. With `--strict`, a failing report exits 1. Without it, the script reports and exits 0.

## What the live run found

On 2026-12-20 the strict run exited 1 with four findings. Three repositories still carried `refs/dolt/data` and `refs/heads/__dolt_remote_info__`. The fourth finding was the shared Beads remote, the one in use today. A read through DoltHub, the hosted service for Dolt remotes, returned 200 with no credentials, so anyone could read it. The cutover will replace that remote with a private one.

The other four repositories came back clean.

## The negative control

A green result from this guard only means something if the guard can produce red. The cutover runbook, Gate R5, runs the strict check against the private remote the cutover will use and requires exit 0. That gate fails while any of the seven repos still carries the refs, or while the DoltHub API answers an unauthenticated read with 200.

The same gate requires a control. Run the check once with the shared remote's URL, the one in use today, and it must report `publicly-readable`. The 2026-12-20 live run already did that. If a later run against the shared remote does not report it, the anonymous probe proves nothing, and the pass from the private remote tells you nothing either.

## Why a script and not CI

The decision was to make this a script the store cutover runs, not a CI job. The pull request gives two reasons. A CI job would fail on every run until the owner-held ref cleanup happens. It would also need the remote URL. The URL is not a credential, but it should not be published, so it cannot live in a public repository.

The script takes no secrets. The remote URL is passed to it on the command line and is never stored in the repository. It needs network access only when it runs. Its default mode is report-only, with no effect on existing gates. It can become a CI gate once the refs are gone and the new remote is private.

## Also shipped

- Correspondence capture in the onboarding service now retries only a send it can prove was refused, on a five-step ladder from two minutes to two hours.
- The eval roster takes a per-skill output token budget, so three skills that were being truncated run at 32768 instead of 16384.
- The signed-row verification check runs weekly and finds the newest evaluation run on its own.
- Three outside models reviewed the marketplace site design side by side, each with read-only access.

## Use this

- Run `scripts/dolt_ref_guard.py` against every repo your task tracker pushes to, and read the findings, not just the exit code. The script lives at https://github.com/intent-solutions-io/intent-eval-platform/blob/main/scripts/dolt_ref_guard.py.
- Before you trust a green result, run the control. Point the check at a remote you know is publicly readable and confirm it reports `publicly-readable`. If it does not, the pass means nothing.
- Treat `unverified` as a failure. Fix reachability first, then rerun. Do not mark the repo clean.

## Related Posts

- [Why a green exit code can hide a dead job](https://startaitools.com/posts/exit-0-is-not-success/)
- [Fail-closed search, where an empty result is not a negative](https://startaitools.com/posts/fail-closed-search-empty-result-negative-check/)
- [The rollout that put this task tracker into twenty-two repos](https://startaitools.com/posts/beads-rollout-twenty-two-repos-org-governance/)
