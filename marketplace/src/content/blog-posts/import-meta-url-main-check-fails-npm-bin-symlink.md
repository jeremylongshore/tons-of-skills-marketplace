---
title: "Fix the import.meta.url Main Check So npx Starts Your CLI"
description: "npx runs an npm bin command through a symlink. Compare real paths in your import.meta.url main check, or the command can exit 0 and print nothing."
date: "2026-12-28"
tags: ["typescript", "testing", "debugging", "release-engineering"]
featured: false
canonical: "https://startaitools.com/posts/import-meta-url-main-check-fails-npm-bin-symlink/"
---
A Node command can work every time you run `node dist/index.js`, pass its tests, and do nothing at all when someone runs it with `npx`. There is no error and the exit code is 0. If you publish command line tools or local servers to npm as ES modules (files that use `import` and `export`), this explains one cause and gives you a corrected check and a test that catches it.

The cause is a common few lines that ask "was this file started directly, or imported by another file?" They compare `import.meta.url`, the module's own address, with the path Node was asked to run. npm starts an installed command through a symlink (a file that only points to another file), so the two values differ and the program decides it was imported.

## What broke

The package is `a2a-client`, an MCP server. MCP (Model Context Protocol) is the way an AI client starts a local program and talks to it over stdin and stdout. This one lets those clients talk to other AI agents. It declares a `bin` entry (the `package.json` field that names a command), so an npm install should produce an `a2a-client` command.

Installed from the archive that `npm pack` builds, that command did nothing. It exited 0 and printed nothing to stdout or stderr. The package was not on npm yet, so no user hit it.

The repository tests did not catch it. The existing test launched the built `dist/index.js` by its real path and expected seven tools. That path passed the check, so the test passed with the bug present. It never used the path npm uses.

## The check

The start-up check had been in the package since its first commit on 2026-09-01:

```ts
const launchedDirectly = process.argv[1]
  ? import.meta.url === pathToFileURL(process.argv[1]).href
  : false;
```

The logic is simple. If the file was started directly, the two values match and the server starts. If another module imported the file, the check stays quiet so the importer can use the exports. The tests import the module without starting a server, so some check has to stay.

The gap is the symlink. npm does not copy the program into `node_modules/.bin`. On Unix systems it puts a symlink there, pointing at the real file. `process.argv[1]` then holds the link's path, while Node resolves `import.meta.url` to the real file. The two strings differ, the check concludes the file was only imported, and the process exits 0 with no error.

## How it surfaced

The package had been held out of a bulk npm release because it is a server, not a set of skills. The pre-release test packed it with `npm pack`, installed that archive into an empty project, and connected an MCP client to `node_modules/.bin/a2a-client`. The client failed with `McpError: MCP error -32000: Connection closed`.

The next step sent the same initialize request to both paths. The `.bin` path printed nothing. The real path answered. The bundle and the request were identical, so the path was the only thing left to explain it.

## The fix

The check now resolves the link before the comparison ([pull request 2054 of tons-of-skills-marketplace](https://github.com/jeremylongshore/tons-of-skills-marketplace/pull/2054)):

```ts
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

function launchedDirectly(): boolean {
  if (!process.argv[1]) return false;
  try {
    return import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href;
  } catch {
    return false;
  }
}
```

The check used to be a constant and is now a function, so the caller has to change too: `if (launchedDirectly())`. Without the parentheses the condition is always true, and importing the file would start the server.

If the real path cannot be read, the server does not start, the same as before. The change also weighed the simpler option of always starting when the file loads, and rejected it because the tests import the module.

The new test creates a temp directory, symlinks `dist/index.js` into it as `a2a-client`, starts the server through that link with an MCP stdio client, and expects seven tools. It fails on the old bundle with `Connection closed` and passes on the new one. The suite runs 127 tests, all passing.

## What the reproduction showed

A demo package with three commands, one per version of the check, rebuilt the problem on Node 22.24.0 and npm 10.9.9 under Linux. Each command was started five ways. Every run exited 0, including the silent ones.

| Version of the check | Starts with | Stays silent with |
|---|---|---|
| Old comparison | the real path, and `node --preserve-symlinks-main` on the `.bin` path | the `.bin` path, `npx`, `npm exec` |
| With `realpathSync` | the real path, the `.bin` path, `npx`, `npm exec` | `node --preserve-symlinks-main` on the `.bin` path |
| `import.meta.main` | all five | none |

Importing each module from another file started nothing, which is the behaviour the check exists to keep. The old `a2a-client` bundle, run through a symlink, gave exit 0 with empty stdout and stderr. The new bundle answered.

The middle row shows a limit of the fix. `--preserve-symlinks-main` tells Node to keep the link in `import.meta.url`, so resolving only the other side brings the mismatch back. The merged change does not handle that flag.

Node also has `import.meta.main`, which is true when the current module is the entry point. It was added in v24.2.0 and v22.18.0, and the Node docs label it stability 1.0, early development. This package declares `node >=20`, so it cannot rely on it. If your minimum Node version has it and you accept an early API, it is the shortest version of the check.

Two other gaps remain. A search of the same repository found two more commands with a `bin` entry, in `packages/analytics-daemon` and `plugins/devops/sugar/mcp-server`, that still compare `import.meta.url` with `` `file://${process.argv[1]}` ``. That form of the check also stayed silent through a symlink when run on its own. Neither package was run or changed, and neither is on npm under its current name. The same search showed that another server in the repository, `project-health-auditor`, already had the `realpathSync` version. The right answer was in the codebase and had not been copied.

Windows is the other gap. npm's docs say that on Windows it creates a `cmd` file that runs the script instead of a link, so the failure may not occur there. It was not tested.

## A side change that failed

Claude Opus 5.6 did the pack-and-install test and the fix in one session. The first version of the fix also read `package.json` at run time to report the npm version. That crashed the bundle when it was started on its own. A repository test caught the crash in CI, and the change was reverted before merge.

## Use this

- Before you publish an ES module `bin`, run `npm pack`, install the tarball into an empty project, and run the command through `node_modules/.bin`. An exit code of 0 is not enough: check that it printed or answered something.
- Replace the `import.meta.url` comparison with one that calls `realpathSync` on `process.argv[1]` first, and return false if that call throws.
- Add one test that symlinks your entry file into a temp directory, starts it through the link, and checks for a real response. Run it against the old code first to confirm it fails.

## Related Posts

- [npm MODULE_NOT_FOUND After Install? Test the Packed Tarball](https://startaitools.com/posts/npm-files-allowlist-module-not-found-test-tarball/)
- [Liveness Without Health Is Theater](https://startaitools.com/posts/liveness-without-health-is-theater/)
