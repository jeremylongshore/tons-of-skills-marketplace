<h1 align="center">Bob's Big Brain — the plugin</h1>

<p align="center">
  The governed team brain — cited recall, hash-chained receipts. A local-first Claude Code
  plugin: turn <em>your own</em> files into a governed, <code>qmd://</code>-cited brain with a
  tamper-evident, SHA-256 hash-chained audit trail.<br>
  <strong>Compile, then govern.</strong> One plugin, two modes: <strong>local</strong> (default — in-process lexical retrieval after provisioning, with an optional separate local embedding service) or <strong>team</strong> (proxy to a shared governed brain over your network).
</p>

<p align="center">
  <img src="https://img.shields.io/badge/License-Apache--2.0-10b981?style=flat-square" alt="License: Apache-2.0">
  <img src="https://img.shields.io/badge/local--first-in--process-0ea5e9?style=flat-square" alt="local-first">
  <img src="https://img.shields.io/badge/MCP-stdio-8b5cf6?style=flat-square" alt="MCP stdio">
</p>

---

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/U5S225PTME)

## 📍 This product lives in two homes

| | Repo | What it is |
|---|---|---|
| **Landing / thesis** | **[intent-solutions-io/bobs-big-brain-umbrella](https://github.com/intent-solutions-io/bobs-big-brain-umbrella)** | The umbrella — *why* this exists, the competitive teardown, the "Compile, Then Govern" thesis, the receipts argument. Start here for the **story**. |
| **The plugin** (you are here) | **[jeremylongshore/bobs-big-brain-plugin](https://github.com/jeremylongshore/bobs-big-brain-plugin)** | The installable code — the local stdio MCP server + skills. Start here to **run it**. |

It stacks on three engines:

| Engine | Repo | Layer |
|---|---|---|
| **Bob's Big Brain Compiler** | [jeremylongshore/bobs-big-brain-compiler](https://github.com/jeremylongshore/bobs-big-brain-compiler) | **Compile** — derive knowledge from a corpus (optional; compilation sends content to its configured provider) |
| **Bob's Big Brain Registrar** | [jeremylongshore/bobs-big-brain-registrar](https://github.com/jeremylongshore/bobs-big-brain-registrar) | **Govern** — deterministic dedupe → policy → promote + the hash-chained audit |
| **qmd** | [tobi/qmd](https://github.com/tobi/qmd) (`@tobilu/qmd`) | **Retrieve** — on-device search; every hit is a `qmd://` citation |

This plugin **bundles** the compiled Registrar packages, so it runs the govern + retrieve loop fully
in-process — the engines stay independent repos; nothing here forks or privatizes them.

**Powered by [tobi/qmd](https://github.com/tobi/qmd).** We pin `@tobilu/qmd` and ride upstream via Dependabot — we do **not** fork the search engine. For the **team** index (not personal `~/.cache/qmd`), operators on a Registrar checkout use `./scripts/bbb-qmd` and `pnpm search-canary` (see [bobs-big-brain-registrar ops runbook](https://github.com/jeremylongshore/bobs-big-brain-registrar/blob/main/000-docs/042-OD-OPSM-bbb-qmd-operator-runbook.md)).

## What it does

Most "AI memory" gives an agent better *recall*. This does two things the category skips: it
**governs** admission to durable memory with deterministic dedupe, policy and promotion, and records SHA-256 hash-chained governance receipts. Retrieval returns `qmd://` source citations; a citation is not a new governance receipt, and a proposal waiting in the spool is not yet an admitted memory.

Local lexical retrieval runs on your machine. Optional full compilation sends file text to the selected provider with installer consent; team mode sends queries/proposals to its configured API. Initial provisioning can fetch packages, optional dense retrieval uses a loopback service, and the separately enabled autocapture hook calls a distiller. Choose the mode and capture workflow for the data you intend to share.

### Tool surface

| Tool | Kind | What it does |
|---|---|---|
| `brain_search` | read | Cited search over your governed memory (`qmd://` source citations), in-process — native FTS5 + qmd lexical fusion, plus configured local dense candidates when the separate embedder/index is available; freshness/category ranking |
| `brain_status` | read | Counts by lifecycle state + category |
| `brain_audit_verify` | read | Verify the audit trail — the SHA-256 hash chain **and** the external anchor log; reports detected chain/anchor breaks within the disclosed local trust boundary |
| `brain_capture` | write | Capture a fact as a governance **proposal** (to the local spool) |
| `brain_govern` | write | Drain the spool → dedupe → policy → **promote**, with a hash-chained audit receipt — daemon-free |
| `brain_transition` | write | Retire / re-lifecycle a memory (audited) |

Two skills front these: **`/brain`** (cited answers) and **`/brain-save`** (governed capture).

Fresh local tenants receive the Registrar's recommended policy on their first govern pass;
existing policies are preserved. The current template enables ten registered rule types,
with decisions depending on the candidate and evaluation context. A capture may be promoted,
rejected, left in the inbox for review, or placed on a human hold.

### Review your local inbox

After local setup has provisioned the native dependencies, use the separate
person-operated command against an existing brain:

```bash
governed-second-brain-review list --base /path/to/brain --tenant local --limit 25
governed-second-brain-review reject --base /path/to/brain --tenant local \
  --candidate UUID --actor your-name --reason "Reviewed and declined"
governed-second-brain-review resolve-hold --base /path/to/brain --tenant local \
  --candidate UUID --actor your-name --reason "Reviewed audience" \
  --resolution release --audience owner
```

Use `--resolution reject` to decline a held candidate. Release requires an explicit
`tenant`, `admins` or `owner` audience; a wider audience than the recommendation
also requires `--acknowledge-wider`. Current policy, origin and disclosure gates
still apply. This command provides no general approval override for policy flags.
The six MCP tools remain unchanged; none resolves holds.

Listing returns bounded metadata for each queue, without titles, bodies or
recommendation prose. The command refuses effective team configuration and missing
stores, and performs no setup or schema migration. Local actor and role declarations
share the machine's trust domain; they do not prove a physical person issued the command.
Reasons enter the audit trail, so keep private content out of them.

A committed disposition retains the candidate and writes its canonical receipt,
then attempts a local git-backed anchor and export/index reconciliation. Check the
JSON `committed` field separately from `ok`: requesting release of an expired hold
can return a refusal while committing its expired disposition. Anchor or derived
refresh failure does not undo a committed decision. Repeating a settled command is
a no-op and does not retry refresh. A normal `brain_govern` can refresh derived
state, but also processes other queued candidates; review that queue first.
Unexpected failures report `committed: null` when the outcome is unknown; inspect
candidate state and the audit trail before retrying. Local anchors do not establish
remote durability. Existing policies are preserved without automatic approval.

### Complete reviewed local recovery

`governed-second-brain-recovery apply|repair` completes maintenance for an
explicitly reviewed Registrar recovery plan. Use `--help` for required paths and
independent digest pins. This separate command requires Linux Node22, existing
native setup, an owned qmd 2.9.0 runtime, and separate existing private export and
index roots for the source and target tenants. Each export root must contain
`curated`, `decisions`, `guides`, `archive`, and `bulk` directories.

The command holds the Brain write lock through local Git anchoring, both exports,
and verification of both selected indexes against canonical document bytes.
It refuses effective team configuration and installs nothing. `committed: true`
can accompany a maintenance failure: the database settlement remains committed.
Use `repair` with the same plan and digest to retry maintenance without repeating
governance or source archival. An apply replay does not reverify maintenance.

Before fresh settlement, the command checks the strict global audit chain,
existing anchors and any independently pinned exceptions under the same write
transaction. A failed audit prerequisite refuses with `committed: false` before
recovery writes; the check creates no audit files. Historical ordering forks need
a separately reviewed disposition and cannot be cleared through exception
amnesty or silent rehashing. Later Git, export or index failures can still retain
a committed database settlement.

Exit 0 means verified local completion; exit 2 means settled but incomplete,
including replay or partial governance; exit 1 means refusal or failure. Inspect
`committed` and `recoveryComplete` separately. Local verification does not publish
an anchor remotely or establish which version a deployed service uses.

## What the receipt does *not* do

Local `brain_govern` reports `intake`, a safe summary of the last spool call:
inserted candidates, disclosure refusals by fixed category, tampered files and
admission-refused files. `intake: null` means intake failed, even if existing
inbox work completed. Unexpected intake exceptions can follow earlier inserts
and fail the call; intake is not one atomic batch. Counts are observations,
not a complete input ledger: malformed lines, unreadable content and existing IDs
can be skipped. An idle result describes observed inactivity, not an empty spool.

Pre-intake disclosure refusals create neither candidate/memory rows nor audit
events. Inbox governance decisions retain their existing receipt behavior.
Best-effort archiving moves raw spool files to `<base>/spool/ingested`, including
refused content; the source can also remain when archiving fails. Sidecar moves
are independent. Re-reading retained source can count the same refusal again,
while existing IDs prevent duplicate candidate inserts. Nothing here purges raw
input or sets a retention deadline. Existing archives remain under operator
control. The new summary contains counts only; other tool diagnostics and
governance fields retain their existing contracts.

Honesty is the point of a receipt. The chain gives you **tamper-*detection*** — integrity + ordering,
so an edited or reordered record is caught by `verify`. It is **not** tamper-proof: on your own machine
a writer with access can edit an event *and* re-hash the chain forward. `brain_govern` checkpoints
the chain head in git-backed anchors, which `brain_audit_verify` cross-checks. Push the anchor
repository to a separate remote for an external witness; a coordinated rewrite of the chain,
anchors, and local git history still exceeds a single machine's trust boundary.
It is **not** a blockchain and **not** immutable storage.

<!-- intent-select-partner:start -->
<p><a href="https://intentsolutions.io/"><img src="https://raw.githubusercontent.com/intent-solutions-io/.github/b82af5d3e7951d85e39ea9e65cc24ee8278722a7/assets/brand/claude-select-partner.svg" alt="Intent Solutions: Claude Partner Network Select Services Partner" width="300" height="95" /></a></p>

Intent Solutions is a Claude Partner Network Select Services Partner.
<!-- intent-select-partner:end -->

## Independently verify the anchor log

`brain_audit_verify` is the *in-box* check — it runs inside the same codebase that wrote the chain
(circular trust). For "don't trust us, run it yourself," there's a **standalone, zero-dependency
verifier** that re-derives every anchor hash itself, importing **nothing** from this plugin or the
engines. It's the `cat log.md` of receipts — one file, node built-ins only (`crypto`, `fs`,
`child_process`), no build step:

```bash
# defaults to $HOME/.teamkb/audit/anchors.jsonl



node scripts/verify-anchors.mjs

# be explicit, and cross-check the live DB head against the latest anchor
node scripts/verify-anchors.mjs \
  --anchors "$HOME/.teamkb/audit/anchors.jsonl" \
  --audit-dir "$HOME/.teamkb/audit" \
  --db "$HOME/.teamkb/teamkb.db"

npm run verify-anchors        # same, via the package script
node scripts/verify-anchors.mjs --json   # machine-readable output
```

It checks four things against the external anchor log (`anchors.jsonl`, a hash chain appended by protocol):

1. **Per-record integrity** — recomputes each `anchorHash` from the canonical body; any edit is an
   `ANCHOR_HASH_MISMATCH`.
2. **Chain linkage** — `record[0].prevAnchorHash` is `null`, each subsequent `prevAnchorHash` equals
   the prior record's `anchorHash`, and `chainedRows` never regresses.
3. **External witness (git)** — confirms the anchor log is committed and clean (an uncommitted or
   un-pushed log is only *locally* witnessed — surfaced as a warning, not a hard fail).
4. **Optional DB cross-check** (`--db`, needs `sqlite3` on PATH) — the latest anchor's `chainHead`
   must equal the live audit chain's current head and its `chainedRows` must not exceed the current
   count, catching a silent rewrite of history the in-box chain-walk alone would miss.

Exit `0` on pass (witness-only warnings still exit `0`); non-zero on any integrity, linkage, or
history-rewrite failure. The standalone verifier ships in the npm package as well as this checkout. Run its tests from a source checkout with `npm run verify-anchors:test` (test files are not shipped).

## Rebuilding an existing local brain

`init <folder> --clean` retains the old brain at a sibling
`.bbb-clean-<random>/original` and creates a fresh brain directory. The preflight
and completion output disclose this retention. **This does not reclaim disk
space.** Existing-brain cleanup requires Linux, `/usr/bin/python3` (3.10+),
readable `/proc/self/fd` path witnesses, and filesystem
support for descriptor-relative `renameat2(RENAME_NOREPLACE)`; unsupported cleanup
refuses rather than falling back to recursive deletion. The interpreter runs in
isolated mode using only its standard library; the installer does not install it.

The sibling holder contains a `recovery.json` record written before the move.
On refusal or interruption, inspect the reported backup and recovery record
before retrying. A changed entry is restored only when its original name is vacant;
otherwise it remains recoverable in the holder. Keep backups until you have
verified the rebuilt brain and decided what to archive or remove. There is no
automatic purge. Full compilation also reserves and retains a fresh
`ico-workspace-<random>` for each attempt, preserving prior compiler workspaces.
Budget disk space for both the old data and the new build.

Cleanup uses directory handles and never recursively deletes the old tree. This
protects against the tested ancestor and leaf replacement interleavings; it does
not freeze the retained tree, confine another process running as your user, or
make later capture/provisioning writes a transaction. Avoid concurrent writers
while rebuilding.

## Install

Local-mode marketplace installs provision three lockfile-pinned native modules (`better-sqlite3`,
`fs-ext`, and `sqlite-vec`) inside the plugin on first start. That one-time step uses npm; after it
completes, local capture, governance, audit, and retrieval run in-process without a service daemon.
Team mode does not load or install those local-store modules.

One command, two modes:

```bash
# A) skip model compilation (npm/native setup may use the network)
npx governed-second-brain init "$HOME/my-notes" --index-only

# B) full compile — the Compiler derives knowledge (6 passes) before governing; opt-in egress to DeepSeek
# Set DEEPSEEK_API_KEY privately in the environment before this command.
npx governed-second-brain init "$HOME/my-notes"
```

It builds a governed, `qmd://`-cited, hash-chained-audited brain under `~/.teamkb`, installs the native
dep per-platform, and **auto-registers the MCP server with Claude Code** (`claude mcp add`; `--no-register`
to skip). Both modes show a pre-flight plan and ask for consent; full mode's plan also says your file
text goes to DeepSeek. `--yes` accepts the plan without the prompt. **In a script, a container or any
shell where stdin is not a terminal, pass `--yes` in either mode**: without it `init` refuses, exits
non-zero and builds nothing. Use Node22 for the maintained local setup/owned-runtime path, plus npm and build tools if native binaries need compilation. Native provisioning includes `better-sqlite3`, `fs-ext` and `sqlite-vec`.

qmd 2.x provides the qmd retrieval arm and is installed separately. The version this release is
checked against (`gsb.lock.json`) is:

```bash
npm install -g @tobilu/qmd@2.9.0
```

Without qmd, capture, governance and audit still work and search falls back to the native FTS5 index
(results are labelled `local-native-fts`); install qmd and run `brain_govern` again for full retrieval.

**Use a durable install for the MCP server.** `npx` runs the package from npm's cache
(`~/.npm/_npx/<hash>/…`), and the `claude mcp add` line it registers or prints points there; npm can
evict that cache and the server then fails to start. For a brain you keep, install the package
globally first and run `init` from it:

```bash
npm install -g governed-second-brain
governed-second-brain init "$HOME/my-notes" --index-only --yes
```

After it finishes, start a new Claude Code session — the `governed-brain` tools are live. For the
`/brain` and `/brain-save` skills too, `claude plugin install governed-second-brain`.

### Forker/local mode — bring your own brain

A fork does not need the team API, a bearer token, or a shared corpus. Leave
`TEAMKB_API_URL` unset (or empty) and point the local runtime at the fork's own
brain root and tenant:

```bash
export TEAMKB_API_URL=""
export TEAMKB_BASE_PATH="$HOME/.teamkb-my-fork"
export TEAMKB_TENANT_ID="my-fork"

# Optional: keep the governed Markdown export somewhere else. This is the qmd
# source tree, not the qmd index itself.
export TEAMKB_EXPORT_DIR="$TEAMKB_BASE_PATH/kb-export"
```

The qmd index is derived and tenant-scoped at
`$TEAMKB_BASE_PATH/qmd-index/$TEAMKB_TENANT_ID`. The plugin sets qmd's XDG
registry/cache paths to that directory, so personal and forked brains do not
share an index. `brain_govern` exports governed Markdown and refreshes the
index; do not point `TEAMKB_EXPORT_DIR` at the index directory.

For a new brain, the installer applies the same contract and registers it with
Claude Code:

```bash
npx governed-second-brain init "$HOME/my-notes" \
  --index-only \
  --base "$HOME/.teamkb-my-fork" \
  --tenant "my-fork"
```

#### The tenant travels with the brain: `local.json`

Some hosts pass the plugin no environment at all. Packages installed from the
Agent Plugins manifest (Codex, Copilot, Cursor, Hermes as a package) expand only
the plugin's own paths, so `TEAMKB_TENANT_ID` never arrives and the brain would
open as tenant `local`: searches come back empty and captures land in a tenant
nobody reads. To stop that, the tenant can be recorded beside the brain:

```json
{ "tenantId": "my-fork" }
```

saved as `local.json` in the brain root (`~/.teamkb/local.json` by default).

- Order: a set `TEAMKB_TENANT_ID` wins, then `local.json`, then `local`. An empty
  value or an unexpanded `${TEAMKB_TENANT_ID}` placeholder counts as unset.
- `init --tenant <id>` writes the file for any tenant other than `local`. Without
  `--tenant`, `init` follows the runtime's order: a set `TEAMKB_TENANT_ID`, then the
  recorded tenant, then `local`, and records the tenant it builds, with one exception:
  a tenant taken from `TEAMKB_TENANT_ID` never replaces a different tenant already in
  `local.json` (`init` says so; use `--tenant` to change the record).
- A `local.json` that is present but unusable (not JSON, a misspelt key, a value
  containing a slash, backslash or control character) makes local mode refuse to start, and makes
  `init` and the review command refuse, instead of quietly opening `local`.
- The file holds no secret and is read only in local mode. It is separate from
  `team.json`, whose tenant never applies to local mode.

For an existing brain, set the two path components so the derived qmd path
matches the index you want to use. `brain_status` reports `mode`, `tenantId`,
`tenantSource` (`env`, `local.json` or `default`),
`basePath`, `exportDir`, and `qmdIndexPath`; then `/brain "a few distinctive
keywords"` should return a `qmd://` citation. A non-empty `TEAMKB_API_URL`
switches to team mode, so do not set it for BYO/local grounding.

### Team mode — point it at a shared brain

The **same** plugin runs in **team mode** when `TEAMKB_API_URL` is set: instead of an in-process local
brain, it proxies to a shared governed-brain HTTP API (the Registrar's `apps/api`) over your network — so a
whole team queries and contributes to **one** governed brain. Set the API URL, personal bearer token, and the exact tenant supplied by the operator:

- **`TEAMKB_API_URL`** — your team brain's API base (e.g. `http://localhost:3847`)
- **`TEAMKB_API_TOKEN`** — your personal bearer token (issued by the brain's operator)
- **`TEAMKB_TENANT_ID`** — optional. Unset, team mode uses the tenant the brain reports for your token (`GET /api/auth/whoami`); a brain too old to report one, or a token allowed several tenants, needs it set. There is no built-in tenant.

You need network reachability to that API — typically a private network / VPN such as **Tailscale**
(the brain is meant to stay off the public internet). The dispatcher auto-detects mode from
`TEAMKB_API_URL`: set → team, unset → local. Same `/brain` + `/brain-save` skills either way.

#### Install it as a team member

This repository's plugin setup targets **Claude Code**. It includes a `bin/` directory;
[Anthropic's current plugin reference](https://code.claude.com/docs/en/plugins-reference#standard-layout)
states that Cowork and claude.ai do not install plugins containing that directory.
This distribution therefore does not offer a supported Cowork installation path.
A different compatible package and host validation would be needed before claiming support.
**Claude Desktop** manual MCP configuration is a separate path requiring client validation
(see [`onboarding/`](onboarding/README.md)); it is not evidence of Cowork plugin compatibility.
The instructions below describe Claude Code setup, not a tested operating-system matrix:

1. **Join the team network** (Tailscale) so your machine can reach the brain's API.
2. **Add the plugin** — in Claude Code. It's a public repo, so no org membership or `gh`
   login is needed:
   ```
   /plugin marketplace add jeremylongshore/bobs-big-brain-plugin
   /plugin install governed-second-brain@governed-second-brain
   ```
3. **Save your connection** to `~/.teamkb/team.json` (Windows: `%USERPROFILE%\.teamkb\team.json`) at
   mode `600`. It supplies keys absent from the real environment; explicit environment values win. A Dock/GUI-launched Claude can therefore reach team mode without shell startup files:
   ```json
   {
    "apiUrl": "http://localhost:3847",
     "apiToken": "<your per-user token>",
     "tenantId": "<your tenant, e.g. intent-solutions>"
   }
   ```
4. **Restart the app**, then ask with distinctive **keywords** (the lexical fallback benefits from exact terms; a configured dense arm can also contribute): `/brain shipped this week`. A cited `qmd://` answer means you're connected.

macOS + Claude Code has a one-click installer that does steps 2–3 for you, and there's a full
per-platform walkthrough (incl. the **Claude Desktop** `mcpServers` config) in
[`onboarding/`](onboarding/README.md).

In team mode the tool surface is **`brain_search`** + **`brain_status`** (read),
**`brain_capture`** (propose), **`brain_inbox`** / **`brain_approve`** / **`brain_reject`** /
**`brain_transition`** (admin review and lifecycle), and **`brain_holds`** /
**`brain_hold_recommend`** (see the human-escalation hold queue and attach a recommendation;
resolving a hold is a person's decision and is not a tool). There is no client `brain_govern`:
governance runs on the server host, as a scheduled `govern` pass the server's operator sets up (see
"Governing a team server's captures" below). Until a pass runs, a capture waits and search does not show
it. **The model proposes, the server disposes**, and each promotion gets a hash-chained receipt. A
member token can read + propose; admin actions return a clear 403 otherwise.

> Team mode has **no native-store dependency** — its built-ins, SDK and schemas are bundled, so it
> runs straight from a marketplace clone with zero build.

<details><summary><strong>Build from source</strong> (to hack on the runtime)</summary>

```bash
pnpm -C ../bobs-big-brain-registrar install --frozen-lockfile
pnpm install --frozen-lockfile
pnpm build                            # clean Registrar build + all four committed helpers
node bin/init.mjs init "$HOME/my-notes" --index-only
```
</details>

**Supply chain (shipped in 0.1.4):** npm **provenance** (via the CI release workflow) and the
`gsb.lock.json` compatibility record, shipped with the npm package. Builds record the registrar's
source revision and the runtime bundle's SHA-256; CI checks those bundle bytes and runs the
capture → govern → audit smoke. The optional compiler can resolve from a local checkout, PATH,
or the installer's `^1.14.0` fallback; qmd is an external prerequisite. These are compatibility
baselines, not proof of the exact compiler or qmd version installed on a user's machine.

**Cowork status:** unsupported by this distribution layout; no compatible package or host installation is established here.

### Other agent hosts

The repository root also carries [Agent Plugins 1.0](https://agent-plugins.org/specification)
manifests (`plugin.json` + `mcp.json`), a Codex overlay (`.codex-plugin/plugin.json`) and a Codex repo
marketplace (`.agents/plugins/marketplace.json`). Every host launches the same server,
`node plugin-runtime/bootstrap.cjs`, in local mode unless `~/.teamkb/team.json` configures team mode
(Agent Plugins hosts do not pass your shell's `TEAMKB_*` variables through the manifest).

| Host | Install | Status (2026-12-06) |
|---|---|---|
| Claude Code | `claude plugin marketplace add jeremylongshore/bobs-big-brain-plugin` then `claude plugin install governed-second-brain` | Supported |
| Codex CLI | `codex plugin marketplace add jeremylongshore/bobs-big-brain-plugin` then `codex plugin add governed-second-brain@governed-second-brain` | Install, `brain_status`, `brain_search` and the capture hook (stub distiller) exercised live from a local checkout; install from GitHub and capture into a real team inbox not yet smoke-tested |
| Grok Build | `grok plugin install jeremylongshore/bobs-big-brain-plugin --trust` | Installs from a local checkout and loads both skills and the server; live tool call not yet run |
| GitHub Copilot CLI | `copilot plugin install jeremylongshore/bobs-big-brain-plugin` (from Copilot's plugin docs; not run here) | MCP-compatible (untested) |
| Cursor, VS Code, Factory Droid | Host plugin install from this repository | MCP-compatible (untested) |
| Hermes Agent | Symlink `adapters/hermes/governed-brain` into `$HERMES_HOME/plugins/`, set `memory.provider: governed-brain` ([guide](adapters/hermes/README.md)) | Memory provider loaded and exercised through Hermes's own loader with local-mode tool calls and a capture smoke (stub distiller); live Hermes chat not yet run |

#### MCP-only hosts (no plugin package)

Any MCP client that can launch a stdio server can run the brain. Get the files once
(`git clone https://github.com/jeremylongshore/bobs-big-brain-plugin`, or build and unpack the `.mcpb`
bundle below), then register one server:

```json
{
  "mcpServers": {
    "governed-brain": {
      "command": "node",
      "args": ["/absolute/path/to/bobs-big-brain-plugin/plugin-runtime/bootstrap.cjs"]
    }
  }
}
```

That runs local mode over `~/.teamkb`. For team mode add an `env` block with `TEAMKB_API_URL`,
`TEAMKB_API_TOKEN` and, when the brain does not report your token's tenant, **`TEAMKB_TENANT_ID`**
(without either, team tools answer with an error naming the setting; the team API refuses a tenant your
token is not allowed with HTTP 403), or put them in `~/.teamkb/team.json`. Where each client keeps this block differs
(Zed, Continue, Cline, Devin Desktop, Junie, Warp, Kilo, Amp and others); use that client's MCP
settings. None of these clients has been tested with this server. Skills and auto-capture are
not available on them; `/brain-save` behaviour is reached by asking the model to call `brain_capture`.

#### MCPB bundle (Claude Desktop and other MCPB hosts)

`node scripts/build-mcpb.mjs` packs `dist/governed-second-brain-<version>.mcpb` plus a matching MCP
Registry `dist/server.json` (`io.github.jeremylongshore/governed-second-brain`) carrying the
bundle's SHA-256. No bundle is published yet: build one locally with the script. The bundle asks for the three team
fields as optional settings; leave all three empty for local mode (the server, run with all three set
to empty strings, starts in local mode), and set all three (tenant included) for team mode. Local mode provisions its native modules with `npm ci` on first start, so it needs
npm on PATH; `--with-native` instead ships this machine's provisioned modules in a
platform-specific bundle. A fresh bundle was unpacked and driven over raw MCP on Linux (all six
local tools listed, `brain_status` answered); it has not been installed in Claude Desktop. The
registry entry is valid to publish only after the bundle is attached to the matching GitHub
release.

#### Governing a team server's captures

```bash
TEAMKB_BASE_PATH=/var/lib/brain TEAMKB_TENANT_ID=your-team node plugin-runtime/bootstrap.cjs govern
```

The team API records each teammate's capture but does not govern it. This command runs one
governance pass against the brain's own data directory, without an agent: the same dedupe, policy,
secret checks, promotion and receipts as `brain_govern`. Admin captures are promoted; member captures
go to the review queue, where a person on the server decides with `brain-admin candidates` (registrar
deploy README). It prints the pass as JSON and exits 0 on success, 1 on failure, and 2 without
`TEAMKB_TENANT_ID` or when team mode is configured: it runs on the server host, never through the API.
It also works on a local brain (point `TEAMKB_BASE_PATH` at it). From npm, the file is
`plugin-runtime/bootstrap.cjs` inside the installed package (for example under
`$(npm root -g)/governed-second-brain` after a global install); releases up to 1.3.0 omitted
`plugin-runtime/govern.cjs` from the npm package, so on those use a git checkout at the release tag.
Schedule it with cron or a systemd timer. Its promotions become searchable at the team API's next
stale-index check (`TEAMKB_INDEX_REFRESH_INTERVAL_SECONDS`; the registrar's container image and
bare-Linux unit set 60 seconds).

#### Remote MCP over HTTP (for clients that only take a URL)

```bash
node plugin-runtime/bootstrap.cjs http            # http://127.0.0.1:8765/mcp
node plugin-runtime/bootstrap.cjs http --port 9000
```

This serves the same server (same mode, same tools) over MCP Streamable HTTP, as a bridge to the stdio
server it starts. It binds loopback only and refuses any other address. Every request needs
`Authorization: Bearer <token>`. The token is read from `TEAMKB_HTTP_TOKEN` (32+ characters) or from
`~/.teamkb/http-token`, which is created owner-only on first start; it is never printed. A request
with a browser `Origin` header is refused unless the origin is loopback or listed in
`TEAMKB_HTTP_ALLOWED_ORIGINS`; allowed origins get CORS headers and a preflight answer. A request the
bridge times out (120 s) is also cancelled in the server. Responses are plain JSON; there is no server-sent event stream.

Reaching it from a web app means running your own HTTPS tunnel to that port. Treat the token as a
password: whoever holds it can call every tool the server exposes, including writes. The bridge
offers bearer-token auth only, so web connectors that support only OAuth cannot use it.

Tested on Linux with `curl` and the official MCP TypeScript SDK client (`StreamableHTTPClientTransport`):
initialize, `tools/list` and `brain_status` in local mode; 401 without the token, 403 for a foreign
origin. Not yet tested with ChatGPT, claude.ai, grok.com or any other hosted connector, or through a
tunnel.

Codex asks before each MCP tool call by default; approve the `governed-brain` tools there. Opt-in
auto-capture is registered per host by consent, never by installing the plugin:
`node hooks/enable-autocapture.mjs --host <claude|codex|grok>` (source checkout; see
[`hooks/README.md`](hooks/README.md)).

## License

Apache-2.0. The umbrella and both engine repos are Apache-2.0; qmd (upstream) is MIT by its author,
[@tobi](https://github.com/tobi).

---

<p align="center">
  Built by <a href="https://github.com/jeremylongshore">Jeremy Longshore</a> ·
  <a href="https://intentsolutions.io/">Intent Solutions</a> ·
  thesis at <a href="https://github.com/intent-solutions-io/bobs-big-brain-umbrella">intent-solutions-io/bobs-big-brain-umbrella</a>
</p>

## Source and distribution boundaries

The manifest version is 1.3.0, matching the v1.3.0 tag; `main` may carry source changes after it. A source fix is not evidence that an npm release, marketplace cache, or running client has updated. Check the actual installed commit/artifact and restart the client when appropriate. This reconciliation publishes no release and activates no brain.

The shipped npm files include `AGENTS.md` (used by `CLAUDE.md`) and the standalone anchor verifier. Build/test commands need a source checkout and its dependencies. CI runs npm-based trimmed-source checks and committed-bundle smoke; it does not rebuild from the sibling Registrar. See [the source reconciliation](https://github.com/jeremylongshore/bobs-big-brain-plugin/blob/main/000-docs/001-AA-AUDR-source-contract-reconciliation-2026-10-26.md) for the evidence boundaries.

Dense retrieval is enabled by source configuration but needs a separate loopback service and built index; without them it falls open to lexical retrieval. The optional cross-encoder is separate from freshness/category ranking. Optional model weights have their own permissions; the repository code license does not license them. Registrar decision044’s model-selection conflict is tracked separately in `compile-then-govern-eqw.11`.

Team proposals can be retained in a local outbox when the API is unavailable. The opt-in session autocapture hook is a separate source-checkout workflow in [the hook guide](https://github.com/jeremylongshore/bobs-big-brain-plugin/blob/main/hooks/README.md); plugin installation does not enable it. It calls a distiller and sends selected proposals to the team API. Its filtering reduces disclosure risk and cannot guarantee that arbitrary sensitive content is removed.
