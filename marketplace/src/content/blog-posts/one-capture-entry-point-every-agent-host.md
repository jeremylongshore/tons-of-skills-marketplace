---
title: "One Capture Entry Point for Every Agent Host"
description: "A second AI host tempts you into a second copy of the capture logic. Ship one capture entry point in the plugin runtime so consent lives in one place."
date: "2026-12-07"
tags: ["mcp", "architecture", "agent-hosts", "security", "plugins"]
featured: false
canonical: "https://startaitools.com/posts/one-capture-entry-point-every-agent-host/"
---
Adding a second AI coding host to one governed brain (the audited, citation-backed knowledge base our tools write to) looks like a packaging problem right up until it turns into a privacy problem. The privacy boundary is the one described in [A Second Brain You Can Audit Beats One You Must Trust](https://startaitools.com/posts/governed-second-brain-local-first-mcp/): an audit you can run beats trust you have to extend. The shape that holds is one host-neutral entry point that normalizes every host's payload and enforces consent exactly once, so each host contributes only packaging metadata, an install step and a translation shim.

## How do you make one governed service usable from several AI hosts?

Ship one capture entry point that every host calls, put the consent and safety rules inside it, and reduce each host to a host adapter that translates its hook payload and registers itself. The entry point is one command, `node plugin-runtime/bootstrap.cjs capture [--host <name>]`, and everything around it is packaging work: manifests, install steps and transports.

## Why a per-host copy of the capture logic drifts

Six agent hosts were named in the first pass, and their payload shapes are what the normalizer understands. The six are Claude Code, Codex, Grok Build, Cursor, Copilot CLI and Cline. The label list is longer than that, ten names in all, and a host it does not recognise is labelled from the shape of its payload. Each ships its own hook payload shape, its own install story and its own idea of what a finished session looks like. Claude Code sends snake_case keys and a transcript path. Grok Build sends camelCase and the final assistant message instead. Cline calls it a task id. Codex runs session-end hooks synchronously, and the registration asks it for a three second timeout.

That variety is why a per-host copy of the capture logic is so tempting. You have a working script for Claude Code, a new host arrives, and copying the file beats designing an interface. But a copy of the capture logic is a copy of the consent rules, and two copies of a consent policy drift. The failure mode is not an obviously wrong second copy. It is a second copy that quietly writes data for a user who never opted in.

## One entry point, many hosts

The entry is a single command:

```text
node plugin-runtime/bootstrap.cjs capture [--host <name>]
```

It lives in the plugin runtime behind `bootstrap.cjs` rather than in a second hook script, because bootstrap already ships in every install channel, the marketplace copy and the npm package, and needs no build step. The old hook script stays as a shim so existing registrations keep working.

Every hook payload a host sends gets mapped onto one shape first, by one normalizer that takes a host hint:

```js
const { createHash } = require('node:crypto');

/** Hosts we know the hook payload shape of. Anything else is normalised generically. */
const KNOWN_HOSTS = ['claude', 'codex', 'grok', 'cursor', 'copilot', 'vscode', 'cline', 'droid', 'hermes', 'generic'];

function normalizeHookPayload(payload, hostHint) {
  const p = payload !== null && typeof payload === 'object' ? payload : {};
  const hinted = typeof hostHint === 'string' ? hostHint.trim().toLowerCase() : '';
  let host = KNOWN_HOSTS.includes(hinted) ? hinted : '';
  if (!host) {
    if ('hook_event_name' in p || 'transcript_path' in p) host = 'claude';
    else if ('hookEventName' in p || 'sessionId' in p) host = 'grok';
    else if ('taskId' in p || 'clineVersion' in p) host = 'cline';
    else host = 'generic';
  }
  const transcriptPath = firstString(p, ['transcript_path', 'transcriptPath']);
  const excerpt = firstString(p, ['last_assistant_message', 'lastAssistantMessage']).slice(0, EXCERPT_LIMIT);
  let sessionId = firstString(p, [
    'session_id', 'sessionId', 'conversation_id', 'conversationId',
    'thread_id', 'threadId', 'taskId', 'task_id',
  ]);
  if (!sessionId && transcriptPath) sessionId = legacyTranscriptKey(transcriptPath);
  if (!sessionId) return { host, sessionId, transcriptPath, excerpt };
  // Claude keys stay byte-identical to the pre-1.3 hook so re-distilling a
  // session after an upgrade collapses onto the same capture slots. Other hosts
  // are namespaced so two hosts can never share a slot by accident.
  if (host !== 'claude') sessionId = `${host}:${sessionId}`.slice(0, 160);
  // An excerpt is one turn, not a whole session. Key it by its own content so
  // learnings from turns with different final messages get distinct capture
  // slots instead of colliding on sessionId + learningIndex.
  if (!transcriptPath && excerpt) {
    sessionId = `${sessionId}:turn:${createHash('sha256').update(excerpt).digest('hex').slice(0, 12)}`;
  }
  return { host, sessionId, transcriptPath, excerpt };
}
```

Three details carry weight. The host label comes from the registered host when there is one, and is inferred from the key style when there is not, so an unregistered host still lands in a known shape. Two unregistered hosts can land in the same label, which is why the installer registers the host explicitly instead of relying on inference. The Claude session key is derived exactly as the old hook derived it, so re-distilling a session after an upgrade collapses onto the same capture slots instead of duplicating them. Other hosts get their name prefixed, and a payload whose session id is missing returns early, before the namespacing step, so there is no key for two hosts to share. A payload with no transcript path but a final message is keyed by a hash of that message, so two different last messages in one session get different capture slots.

Then the rules, in one place:

```js
function guardFailure(env) {
  if (env.TEAMKB_AUTOCAPTURE_CHILD === '1') return 'recursive child';
  if (!existsSync(join(teamkbHome(env), 'autocapture.enabled')) && env.TEAMKB_AUTOCAPTURE !== '1') {
    return 'not enabled (no autocapture.enabled marker)';
  }
  const team = resolveTeamConfig(env);
  if (!team.apiUrl || !team.apiToken) {
    return 'team mode not configured (need TEAMKB_API_URL + TEAMKB_API_TOKEN, via env or team.json)';
  }
  return '';
}
```

Three guards run in that block, and a fourth runs downstream. The opt-in marker is a file recording the user's decision, and the environment variable TEAMKB_AUTOCAPTURE=1 is the second way to set it. Team mode is the shared, multi-user configuration, and the guard refuses the capture outright when it is missing, so a local-mode install never captures. The child-process check stops the distiller's own session end from re-firing the hook. The fourth guard, a confirmed source, runs downstream in the capture path: a session id plus either a readable transcript or a message excerpt. Any unmet guard is a silent no-op, so the capture does not run and the command still exits zero, and a host session is never disturbed. Missing state has to read as refusal rather than permission, and [Empty Is Not Clean: Five Fail-Open Bugs in an AI Agent](https://startaitools.com/posts/empty-is-not-clean/) is the writeup of what happens when it does not. The distiller (the headless run that turns a finished session into a proposed memory) keeps exactly one write path, `brain_capture`, enforced by its client-side tool allowlist, and nothing touches disk until a source is confirmed.

## How the first copy wrote transcripts before the consent check ran

Hermes is a different class of host: it has a memory-provider interface instead of a session-end hook, so it never sends a payload of the kind above. That made it the closest fit for a governed brain and the first to need a real adapter. It is a Python plugin, so it cannot import the Node runtime in process, and it shells out to it instead.

The first version did the obvious thing: it wrote a full copy of every conversation to disk, then handed the path to the capture entry. The MiniMax-M3 review round found it on the first pass. The provider wrote the transcript before the capture entry's guards ran, so a user who never opted in still ended up with a durable transcript on disk. A path-like session id or a planted symlink could redirect the write elsewhere.

The fix was not to patch the provider but to delete its copy of the rules and make it ask the entry that owns them:

```python
check = subprocess.run(
    [*command, "--check"],
    env=self._child_env(),
    timeout=10,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
if check.returncode != 0:
    self._prune(base)  # retention applies even after opting out
    return
```

`capture --check` is the query path, not the work path. It exits zero only when the consent marker and team mode would let a capture run. It reads no stdin and writes nothing. When capture is off, the adapter returns before it creates a copy.

## Three more review rounds on the Hermes adapter

The review kept going. The second round found a server left running after a failed start, a recall path that could return a hit carrying no citation, and a docs claim that the prefetch never blocks when it only waits a bounded eight seconds. The third round found that a symlinked transcript directory could still receive writes. The fourth round found a subtler failure: a gap between checking the directory and opening it, where swapping in a symlink redirects the write.

The fix was to stop using the pathname at all. Open the directory once with a no-follow flag, then do the chmod, the unlink and the create relative to that descriptor:

```python
nofollow = getattr(os, "O_NOFOLLOW", 0)
# Everything below is relative to a no-follow descriptor of the directory, so swapping
# the directory for a symlink after the checks above cannot redirect the write.
dir_fd = os.open(base, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | nofollow)
try:
    os.fchmod(dir_fd, 0o700)
    try:
        os.unlink(name, dir_fd=dir_fd)  # a stale file or symlink itself, never its target
    except FileNotFoundError:
        pass
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow, 0o600, dir_fd=dir_fd)
finally:
    os.close(dir_fd)
```

A symlinked transcript directory is refused outright, and pruning never walks one.

Every defect in that sequence was found by reading code rather than by running it; the install script further down is a different file, and that one was exercised live. The review rounds that day ran on MiniMax-M3; the implementation work ran on claude-opus-5-5, claude-sonnet-5-5, claude-haiku-5-5 and claude-fable-5-2.

## The opt-in is granted in the installer, not declared in the manifest

Capture is off by default, and installing the plugin never turns it on. One script owns the opt-in and takes a host argument. The disclosure and the marker are shared; each host it registers gets its own user-level hook file.

| Host | Hook file | Event |
|---|---|---|
| Claude Code | `~/.claude/settings.json` | Stop |
| Codex | `$CODEX_HOME/hooks.json` | SessionEnd (3 s) |
| Grok Build | `$GROK_HOME/hooks/governed-brain-autocapture.json` | Stop (5 s) |

Those are the three hosts the installer registers today. The other three are supported but not wired: no hook file is registered for them yet, so their paths are covered by fixtures only. `--status` lists every host, `--off --host codex` removes one, and a bare `--off` removes every host plus the marker.

Three reasons the hook is never declared inside a plugin manifest. Installing a plugin must not enable capture. Codex's public directory excludes plugins with lifecycle hooks. A plugin-declared hook would also double-fire next to the settings.json registration Claude Code already has.

One more review round on that script caught the hook path being written with `JSON.stringify`, which is JSON quoting and not shell quoting, so a checkout path containing `$(...)` would have executed on every hook run. The fix was POSIX single-quote escaping, which passes every byte through literally.

```js
/** Quote a path so the host's shell passes it literally ($, backticks and quotes included). */
const shellQuote = (path) =>
  process.platform === 'win32' ? `"${path}"` : `'${path.replace(/'/g, `'\\''`)}'`;
const captureCommand = (host) => `node ${shellQuote(BOOTSTRAP)} capture --host ${host}`;
```

That script was exercised live. In an isolated scratch home a Codex install ran a real `codex exec` session, the host called `brain_status` and `brain_search` in local mode. A second run of the same session had `--host codex` registered and team mode configured, and there a real session end fired the hook and the capture entry launched a stub distiller, producing the session key `codex:01a24a68-...`.

## Hosts that only speak MCP

Two more agent host classes needed no new capture logic at all. A host that only speaks MCP never sends a session end, so the capture entry point is not on its path at all. What it shares with the other hosts is the tool surface and the mode resolution, and the one write path behind it.

Hosts that speak only MCP get an MCPB bundle plus a generated registry entry. The MCP host adapter in that class is packaging only: it ships no hook file, and an MCP-only host sends a payload with nothing to translate. Since the npm package's only binary is the installer, the registry entry points at an MCPB artifact, which the registry requires with a file hash. The entry is generated rather than checked in, because its hash only exists after a build.

Web apps and hosted agents take only a remote MCP URL, so the same core is relayed over loopback Streamable HTTP by a bridge in the plugin runtime. It is zero-dependency: loopback-only bind, a required bearer token compared in constant time, a foreign browser Origin refused, and a 1 MB body cap. Every one of those checks sits at the edge of the server rather than in the client, which is the argument in [MCP Server Auth: The API Is the Real Boundary](https://startaitools.com/posts/the-api-is-the-real-boundary/).

The bridge sits in the runtime package rather than inside the server package, because a change inside the server package needs a bundle rebuild against a sibling registrar that has moved past the commit the lock file pins. The bridge inherits mode resolution and every tool unchanged, so it never rewrites a tool response into the shape that [MCP structuredContent: Claude Code Drops Your Text Blocks](https://startaitools.com/posts/mcp-structuredcontent-claude-code-drops-text-content/) describes.

A further MiniMax-M3 review of the bridge found a timed-out request that let the server finish a write after the caller had already been handed an error, and a browser preflight that hit the 401 path before authentication, making the Origin allow-list unusable.

## Why not fork the capture logic per host?

There were two plausible answers, and both lost. Forking the capture logic per host drifts, for the reason the Hermes adapter demonstrated: a copy written in a second language drifted inside one review round.

The other answer was to make the server package speak every transport natively. That couples the brain's release train to a sibling component's lock file.

## Also shipped

- The bearer token stays out of the process list: the distiller's MCP config carries placeholders the child environment expands, so the token never shows up in `ps`.
- The distiller runs with `--tools Read,mcp__governed-brain__brain_capture`, an allowlist that names the one write path, and `--permission-mode dontAsk`, so the write path is enforced by client flags rather than by a prompt.
- Transcript copies are pruned after 24 hours at the next session end, including after the user opts out.
- The registry entry schema is vendored and hash-pinned, and the emitted entry is validated against it.

## Use this

- Put the consent and safety rules in one entry point that every host calls, and give each host a normalizer instead of a copy. If a second host needs its own version of a rule, the rule sits in the wrong place.
- Make the entry answer a no-write question as well as doing the work. An adapter that can ask "is this allowed right now" without reading anything can refuse before it creates a single file.
- Give the install step the same scrutiny as the runtime. Registration code runs a command in the user's shell, so quote paths for the shell rather than for JSON. The reference implementation of that entry point is in [bobs-big-brain-plugin](https://github.com/jeremylongshore/bobs-big-brain-plugin).

## Related Posts

- [A Second Brain You Can Audit Beats One You Must Trust](https://startaitools.com/posts/governed-second-brain-local-first-mcp/)
- [MCP Server Auth: The API Is the Real Boundary](https://startaitools.com/posts/the-api-is-the-real-boundary/)
- [Empty Is Not Clean: Five Fail-Open Bugs in an AI Agent](https://startaitools.com/posts/empty-is-not-clean/)
- [MCP structuredContent: Claude Code Drops Your Text Blocks](https://startaitools.com/posts/mcp-structuredcontent-claude-code-drops-text-content/)
