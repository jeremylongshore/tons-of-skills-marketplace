---
title: "npm debug Package Lists Every Environment Variable at Load"
description: "The npm debug package runs Object.keys(process.env) when it loads, even with DEBUG unset. An esbuild alias to a no-op stub takes it out of your bundle."
date: "2026-12-26"
tags: ["typescript", "testing", "release-engineering", "claude-code"]
featured: false
canonical: "https://startaitools.com/posts/node-debug-package-lists-environment-variables-esbuild-alias/"
---
If you ship a Node program as one bundled file, a logging package you never chose may be listing every environment variable name each time the program starts. It is harmless in itself, but a security scanner can block your release over it. This post shows how to find that listing in your own bundle, replace the package with a small stub at build time, and add a test that fails if it returns.

## What broke

The program is a plugin that connects Slack to Claude Code (an AI coding tool), shipped as one built JavaScript file. A plugin marketplace keeps a copy. Before taking an update, it runs a scanner that refuses any script that both lists the whole environment and can reach the network. A refusal cannot be waived.

It refused this one. That mattered because the marketplace still served version 0.12.0, which could write a Slack token to its error log when a request failed. The fix for that was in 0.14.0, the version being refused.

The line came from the npm `debug` package, which arrives through three HTTP libraries: `agent-base`, `https-proxy-agent` and `follow-redirects`. In [debug 4.4.3](https://github.com/debug-js/debug/blob/4.4.3/src/node.js) this runs as soon as the module loads:

```js
exports.inspectOpts = Object.keys(process.env).filter(key => {
  return /^debug_/i.test(key);
}).reduce(/* ... */)
```

It lists every variable name, then reads values only for names starting with `DEBUG_`, such as `DEBUG_COLORS`. It sends nothing anywhere. The package is not malicious. The scanner matches the shape of the code, not the intent.

## See it happen

This file reports any listing of the environment. Save it as `trap.cjs`:

```js
const real = process.env
process.env = new Proxy(real, {
  ownKeys(target) {
    console.error('LISTED process.env', new Error().stack.split('\n')[2].trim())
    return Reflect.ownKeys(target)
  },
})
```

I bundled a two-line program that imports `https-proxy-agent` 9.1.1 and prints that it loaded, using esbuild 0.28.2 on Node v22.24.0. Then I ran it with `node --require ./trap.cjs plain.cjs` and `DEBUG` unset:

```
LISTED process.env at Function.keys (<anonymous>)
loaded function
```

The same program built with the stub below prints only `loaded function`. The bundle went from 1,218 lines to 583.

## The fix

The stub, `debug-noop.cjs`, is a logger that does nothing:

```js
function createDebug() {
  const log = () => {}
  log.enabled = false
  return log
}

module.exports = createDebug
```

One esbuild option swaps it in for the real package:

```js
alias: { debug: './scripts/debug-noop.cjs' },
```

Esbuild resolves that path [from the working directory](https://esbuild.github.io/api/#alias), not from the file containing the import.

I ran the plugin's real bundles under the same trap. The one before the change prints the `LISTED` line, then stops because no Slack tokens are configured. The one after it, version 0.14.1, stops at the same point without that line. The `ms`, `supports-color` and `has-flag` packages dropped out along with `debug`.

The new test searches the built file for whole-environment reads and expects none. First it runs its own pattern against two samples that must match and one that must not. It fails on the old bundle and passes on the new one. The scanner, with no rule changed, went from one refusal to none.

## A check that returned nothing

Claude Opus 5.6 did this work and traced the refusal to the `debug` line. Its first direct call to the scanner check returned nothing. It had passed the arguments in the wrong order, so the empty result meant nothing. Called correctly, the check refused the old bundle at that line. Only then was a clean result on the new bundle worth anything.

## Why not ask for an exception

An exception would have left the listing in place. The plugin never used the logger's output, so there was nothing to keep. The price is that setting `DEBUG` no longer prints anything from the HTTP libraries in the installed plugin.

This was not a token leak. The plugin reads its Slack tokens from its own file, not from the environment. `follow-redirects` can log request options, so that was tested as well: with a fake token and `DEBUG=*`, a Slack API call printed nothing.

## Limits

- The test is a regular expression. It misses forms it does not name, such as `{ ...process.env }`, or a copy in another variable (`const e = process.env; Object.keys(e)`).
- The trap sees only code that ran.
- The stub covers what these HTTP libraries use: calling the logger and reading `enabled`. Code that uses `debug.enable`, `debug.formatters` or `log.extend` needs more.
- An install that is not bundled still loads the real package.
- The new version was not connected to a live Slack workspace.

The change is in [pull request 362](https://github.com/jeremylongshore/claude-code-slack-channel/pull/362), and the marketplace copy moved to 0.14.1 in [pull request 2043](https://github.com/jeremylongshore/tons-of-skills-marketplace/pull/2043).

## Use this

- Search the built file, not your source: `grep -nE 'Object\.(keys|entries|values)\(process\.env|in process\.env' your-bundle.mjs`. Then run it once under `trap.cjs`.
- If the match is `debug` and you do not use its output, alias it to the stub in your esbuild options and rebuild.
- Add a test that reads the built file and fails on that pattern. Run it against the old bundle first, so you know it can fail.

## Related Posts

- [npm MODULE_NOT_FOUND After Install? Test the Packed Tarball](https://startaitools.com/posts/npm-files-allowlist-module-not-found-test-tarball/): another fault visible only in the shipped file
- [When --cap-drop ALL Broke the Gate Socket](https://startaitools.com/posts/cap-drop-all-broke-the-gate-socket/): earlier hardening of the same Slack plugin
- [Slack Channel v0.2.0: Security Hardening and Two External Contributors](https://startaitools.com/posts/slack-channel-security-hardening-v020-external-contributors/): security work on an early version of the same plugin
