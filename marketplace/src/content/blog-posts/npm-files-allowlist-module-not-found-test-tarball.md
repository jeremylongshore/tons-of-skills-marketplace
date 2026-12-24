---
title: "npm MODULE_NOT_FOUND After Install? Test the Packed Tarball"
description: "Run npm pack on the real repo, check every relative require against the tarball, then run a command from it. A hand-typed list let a missing file ship."
date: "2026-12-23"
tags: ["testing", "release-engineering", "typescript", "claude-code"]
featured: false
canonical: "https://startaitools.com/posts/npm-files-allowlist-module-not-found-test-tarball/"
---
A Node command can work in its repository, pass every test, and still crash for people who install it from npm. The cause here was one file missing from the `files` list in `package.json`, the allowlist that decides what npm ships. If you publish a Node tool with that list, this post gives you a test for the gap: pack the real repository, check that every file an entry point loads is in the tarball, and run a documented command from the unpacked copy.

## What broke

The package is governed-second-brain, a searchable notes store that AI coding tools can read. Its launcher, `bootstrap.cjs`, has a `govern` subcommand: a batch job that reviews newly saved notes, meant to run on a timer on a server. If the environment variable naming the notes store is not set, the command is documented to refuse with exit 2.

The command merged on 2026-12-12. The change added `plugin-runtime/govern.cjs`, a smoke test and a README section. It edited `package.json` but added nothing to `files`. Version 1.3.0 went to npm on 2026-12-18 at 20:50 without the file.

The [npm docs](https://docs.npmjs.com/cli/v10/configuring-npm/package-json) describe `files` as an array of patterns for what gets included when the package is installed. A few special files ship or stay out regardless. Everything else has to match a pattern. This package listed its runtime files one by one, so each new file needed its own line.

## How it was found

On 2026-12-23 an install check started fresh `node:22` containers with nothing from the project on the PATH, installed the published 1.3.0, and followed the README. It ran from a Claude Code session with Claude Opus 5.5, in four separate lanes, and each lane had a second agent assigned to try to refute its results.

Installing raised no error. Running the subcommand did. I reproduced it from the published tarball while writing this post (node v22.24.0, npm 10.9.9, that variable not set). Trimmed output, then the exit code:

```
Error: Cannot find module './govern.cjs'
code: 'MODULE_NOT_FOUND'
exit 1
```

Version 1.3.1 refuses with exit 2 and the message `TEAMKB_TENANT_ID is not set`, which is the documented behaviour. The fix merged at 17:43 on 2026-12-23 (PR #137), and 1.3.1 published at 19:18. The broken version was the newest release for just under five days. I have no user report of the crash, so I do not know whether anyone hit it.

## Why two green tests missed it

Both tests were real. Neither was enough.

The smoke test (`smoke/govern-command.mjs`) runs `bootstrap.cjs govern` and asserts exit 2 when that variable is missing. It runs the copy in the repository checkout, where `govern.cjs` exists. The check was green, but it only described the checkout.

The package inventory test runs `npm pack`, but on a synthetic fixture. It copies the `files` array from `package.json`, writes placeholder files, packs them, and compares the `plugin-runtime/` paths against a list typed by hand:

```ts
const runtimeFiles = [
  'plugin-runtime/bootstrap.cjs',
  'plugin-runtime/capture.cjs',
  'plugin-runtime/http.cjs',
  // six more entries, none of them govern.cjs
];
```

`govern.cjs` was absent from both the `files` array and the hand-typed list, so the two agreed. That test still earns its place, because it catches private or `node_modules` files leaking into the package. It could not see a file that both lists forgot. A list typed by hand inherits the gaps of whoever typed it.

The one-line fix is adding `"plugin-runtime/govern.cjs"` to `files`. The install looked fine because `bootstrap.cjs` calls `require('./govern.cjs')` only when the subcommand is `govern`. Nobody meets the crash until they run that one command.

## The test that would have caught it

The new file, `test/published-runtime.test.ts`, has two parts.

First, it derives the expected files from the code instead of from a list. It runs `npm pack --ignore-scripts --offline --json` in the real repository, reads the file list from the output, and untars the package. For each packed entry file it strips the comments, then collects every relative path the code loads. This is the core of it, shortened:

```ts
const relative = /(?:require\(|import\(|\bfrom\s+)\s*['"](\.{1,2}\/[^'"]+)['"]/g;
for (const m of text.matchAll(relative)) found.add(posix.normalize(posix.join(dir, m[1]!)));

for (const entry of entries) {
  for (const dependency of loadedBy(entry)) {
    if (!packed.includes(dependency)) missing.push(`${entry} -> ${dependency}`);
  }
}
expect(missing).toEqual([]);
```

The first two lines sit inside `loadedBy`, which also handles paths built with `join(__dirname, ...)`. `packed` is the list npm reported. Two guards stop a silent scanner from passing: the test asserts that four named entry points are among the scanned files, and that scanning `bootstrap.cjs` finds `govern.cjs`.

Second, it runs the documented command from the unpacked tarball. `governFromTarball` spawns node on `<unpacked>/package/plugin-runtime/bootstrap.cjs` with a throwaway HOME. The test asserts that stderr does not match `Cannot find module`, that the refusal message appears, and that the exit code is 2. A second case checks the team-mode refusal, also exit 2. The run happens from a bare unpack with no `npm install`.

Per the commit message, the new test fails on the old `files` with MODULE_NOT_FOUND and passes with the fix.

## What it does not cover

- The scan is regular expressions over source text, not a module resolver. A path built at run time from variables is invisible to it.
- It scans packed entry files (`plugin-runtime/*.cjs`, `bin/*.mjs` and the bin targets), not every file.
- It does not install the package's npm dependencies, so a missing dependency in `package.json` would not show.
- The two command runs cover refusals, not a successful `govern` pass.

A green check on the repository tells you the repository works. It does not tell you what npm will ship. This test checks the second thing.

## Also fixed

The same pull request also covers these:

- The installer exited 0 having built nothing when it had no terminal and no `--yes`. It now exits 1.
- The installer ignored that same environment variable, which the runtime honours.
- The first fix for that would have silently overwritten a corrupt config file. Review caught it before merge.

## Use this

- Run `npm pack --json` on the real repository in your tests, and assert that every file your entry points load is in its file list.
- Run one documented command from the unpacked tarball with a throwaway HOME. A refusal with a known exit code works well if it needs no npm dependencies.
- Start from [published-runtime.test.ts](https://github.com/jeremylongshore/bobs-big-brain-plugin/blob/main/test/published-runtime.test.ts) and change the entry points to match your package.

## Related Posts

- [Copying files is not installing](https://startaitools.com/posts/copying-files-is-not-installing/)
- [The commit the test actually installed](https://startaitools.com/posts/the-commit-the-test-actually-installed/)
