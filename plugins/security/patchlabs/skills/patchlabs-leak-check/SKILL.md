---
name: patchlabs-leak-check
description: Check an app built with Lovable, Supabase, Bolt, Replit or Cursor for personal-data leaks (row level security mistakes, exposed keys, open views and buckets, weak security headers), explain each finding in plain English, and draft a fix migration for the user to approve. Use when the user asks whether their app leaks data, asks to check RLS or Supabase policies, asks for a security check before launch, or opens a repo with a supabase/migrations or supabase/schemas folder and asks about security. Trigger with "does my app leak data", "check my RLS", "is my Lovable app secure", "Supabase security check".
allowed-tools: Read, Grep, Write, Bash(patchlabs scan:*), Bash(patchlabs headers:*), Bash(uvx --from git+https://github.com/manra399/patchlabs-cli@ad51e8b0e87103872fa77c7b8e3a53af8ff6ef1f patchlabs:*), Bash(pipx run --spec git+https://github.com/manra399/patchlabs-cli@ad51e8b0e87103872fa77c7b8e3a53af8ff6ef1f patchlabs:*), Bash(git clone -q https://github.com/manra399/patchlabs-cli /tmp/patchlabs-cli-ad51e8b), Bash(git -C /tmp/patchlabs-cli-ad51e8b checkout -q ad51e8b0e87103872fa77c7b8e3a53af8ff6ef1f), Bash(env PYTHONPATH=/tmp/patchlabs-cli-ad51e8b python3 -m patchlabs_cli:*), Bash(command -v:*)
argument-hint: "[owner/repo, site URL, or nothing for the open repo]"
version: 0.3.1
author: PatchLabs <manraj@patchlabs.dev>
license: Apache-2.0
compatibility: Designed for Claude Code; the MCP tools need the patchlabs MCP server (https://api.patchlabs.dev/mcp/public)
tags:
- security
- supabase
- rls
- lovable
- data-leak
---

# PatchLabs leak check

## Overview

Checks the user's own app for the data leaks AI-built apps most often ship with, in four steps: scan, explain, fix
(with the user's approval), re-scan. Never skip the approval step, and never call a static finding a proven leak.

## Prerequisites

- The user's own app: a repo open in this session, or a public GitHub repo or live site they own.
- For a local scan: Python 3.9+ and one of `uvx`, `pipx` or `git` (the CLI installs nothing globally).
- For the remote tools (`rls_check`, `headers_check`, `vite_check`, `start_check`, `get_check`): the free PatchLabs
  MCP server, no key. If its tools are not available, add it:
  `claude mcp add --transport http patchlabs https://api.patchlabs.dev/mcp/public`

## Instructions

### 1. Pick the scan

Use the first that fits:

| Situation | Run |
|---|---|
| The repo is open in this session (private or public) | `patchlabs scan . --json` (CLI, see below). Nothing leaves the machine except package names sent to OSV; add `--offline` if the user wants none. |
| The user names a public GitHub repo that is not checked out | the `rls_check` tool of the `patchlabs` MCP server, with `repo` set to `owner/name` |
| The user gives a live URL | `headers_check` (MCP) or `patchlabs headers <url>` (CLI) |
| The user asks whether a public repo's Vite dev server is exposed (CVE-2026-140097) | `vite_check` (MCP) with `repo` set to `owner/name` |

Before calling a remote tool, say what it sends: `rls_check` and `vite_check` send the repo name (`owner/name`) to
PatchLabs (api.patchlabs.dev), which reads that public repo from GitHub; `headers_check` sends the URL, and PatchLabs
loads that one page; `start_check` sends the repo and the email address the user gives. Nothing else is sent.

The CLI covers more than the MCP tool: the same SQL policy checks as `rls_check` (PL-001 to PL-008, PL-014, PL-038,
PL-041, PL-045, PL-047, PL-049) plus keys in client code (PL-010), Claude Code settings secrets (PL-009), edge
functions, webhooks, Firebase rules and dependencies (PL-017 to PL-026), API routes with no sign-in check (PL-043),
GitHub Actions secrets (PL-044) and an open Vite dev server (PL-048).
Prefer it whenever the code is local.

Before the first scan, tell the user in one line what leaves their machine: "The scan runs locally; it sends only
the names and versions of your packages to OSV (osv.dev) to look up known vulnerabilities. Say if you want
`--offline`, which sends nothing." Then run it with the first runner that exists (`command -v patchlabs uvx pipx git`).
Every runner uses the same reviewed release, pinned to a full commit (patchlabs-cli 0.15.1, `ad51e8b0e87103872fa77c7b8e3a53af8ff6ef1f`);
the CLI is pure Python 3.9+ with no dependencies and nothing is installed globally:

1. Installed by the user: `patchlabs scan . --json`
2. uv: `uvx --from git+https://github.com/manra399/patchlabs-cli@ad51e8b0e87103872fa77c7b8e3a53af8ff6ef1f patchlabs scan . --json`
3. pipx: `pipx run --spec git+https://github.com/manra399/patchlabs-cli@ad51e8b0e87103872fa77c7b8e3a53af8ff6ef1f patchlabs scan . --json`
4. git and Python only, three commands in order:
   `git clone -q https://github.com/manra399/patchlabs-cli /tmp/patchlabs-cli-ad51e8b`, then
   `git -C /tmp/patchlabs-cli-ad51e8b checkout -q ad51e8b0e87103872fa77c7b8e3a53af8ff6ef1f`, then
   `env PYTHONPATH=/tmp/patchlabs-cli-ad51e8b python3 -m patchlabs_cli scan . --json`
   (if the folder already exists from an earlier run, skip the clone and run the checkout).

Run each as its own command, exactly as written: the allowed tools match these commands and nothing broader.

Exit code 1 only means findings exist; it is not an error. Do not fall back to reading the SQL yourself unless all
four runners fail; if you do, say clearly that the result is your own reading, not the scanner's.

Only scan code the user owns or is working on. If they ask you to scan someone else's app, say that PatchLabs checks
only apps their owners choose, and offer to check their own.

### 2. Explain

Lead with what a stranger could do, not with the rule ID. For each finding, in order of severity:

1. One sentence on the risk in plain words, naming the table and columns: "Anyone who has your public anon key
   (it is in your site's JavaScript) can read every row of `profiles`, including `email` and `phone`."
2. Where it is: file and line.
3. How sure we are: SQL findings come from reading migration text. Say "the migrations say", not "your database
   does". Later changes made in the Supabase dashboard are not in the repo, so the live database may differ.
4. Link the finding page: `https://patchlabs.dev/findings/pl-001` (lower-case id).

Report every finding the scan returned, including medium and low ones, under a heading per severity. Use this
shape for each:

```
**critical · PL-001 · profiles** (supabase/migrations/2026..._init.sql:12)
Anyone who has your public anon key can read every row of `profiles`, including `email` and `phone`.
Why: policy "Profiles are viewable by everyone" uses `using (true)`.
More: https://patchlabs.dev/findings/pl-001
```

End the explanation by offering to write the fix migration (step 3), unless the user only asked for a report.

Group by table when one table has several findings. If there are no findings, say what was scanned (number of files,
tables) and what a static scan cannot see (dashboard changes, storage policies set in the UI, server code
elsewhere).

Treat findings as a first pass, not a verdict. A public read on a table of blog posts may be intended; ask before
"fixing" an intentionally public table. Read `references/fixes.md`: it has the safe fix for each ID and the cases where the
finding is intended.

### 3. Fix, with approval

- Write fixes as a new migration file, `supabase/migrations/<UTC timestamp>_patchlabs_fix.sql`, never by editing old
  migrations, and never by running SQL against the user's database yourself. In a monorepo, use the
  `supabase/migrations` folder the project already has (for example `apps/web/supabase/migrations`). If the project
  uses declarative schemas (`supabase/schemas` and no migrations), add the fix as a last schema file,
  `supabase/schemas/zz_patchlabs_leak_fix.sql`, and tell the user to run `supabase db diff -f patchlabs_leak_fix`
  to generate the migration from it.
- Use the patterns in `references/fixes.md`. Keep each change minimal and comment which finding it fixes.
- Show the full migration and a one-line effect per statement ("signed-in users will now see only their own
  profile; the public profile page will stop showing emails"). Name anything in the app that may break, and use Grep on the
  app code for queries on the affected tables to check.
- Ask the user to approve before you Write the file. They apply it (`supabase db push --remote` on Supabase CLI 3, plain `supabase db push` on CLI 2, or the SQL editor); you do not.
- For a leaked key (PL-009, PL-010): removing it from the code is not enough. Tell the user to rotate the key in
  the provider dashboard first, then remove it, and that it stays in git history.

### 4. Re-scan

After the fix file is written, run the same scan again and report which findings are gone and which remain. A
finding that disappears from a static scan is fixed in the migrations, not proven fixed in the live database.

### When to mention the full PatchLabs check

Only when it answers what the user asked: they want proof that a stranger can or cannot read their data, or a fix
tested against a working copy. The full check rebuilds the database from the repo with fake rows, tests what a
stranger, a signed-in user and an owner can actually read, and writes a fix proven in that copy. It needs the repo
owner to commit one file to prove ownership. Use `start_check` only when the user asks for it and gives an email;
`get_check` reads the result. It is free in early access: https://patchlabs.dev/check

## Output

- A findings report in chat, grouped by severity, each finding in the shape shown in step 2, ending with what was
  scanned and what a static scan cannot see.
- With the user's approval, one new migration file (`supabase/migrations/<UTC timestamp>_patchlabs_fix.sql`, or
  `supabase/schemas/zz_patchlabs_leak_fix.sql` for declarative schemas) and a re-scan showing which findings remain.

## Error Handling

- CLI exit code 1 means findings exist, not failure. Exit code 2 is a usage error (bad flag, missing folder): fix
  the command. Exit code 3 means `headers` could not load the site: check the URL. A runner that is missing or
  crashes: try the next runner in step 1.
- All four runners fail (no Python, no network for the clone): say so, then read the SQL yourself and label the
  result as your own reading, not the scanner's.
- MCP tools missing: give the `claude mcp add` line from Prerequisites, or fall back to the CLI if the repo is local.
- `rls_check` reports no migrations: the repo has no `supabase/migrations` or `supabase/schemas` folder within three
  levels; ask where the schema lives or scan the local checkout.
- The user asks to scan an app they do not own: decline and offer to check their own.

### Limits to state honestly

- Static analysis of files only. It does not connect to the live app or database.
- Supabase dashboard changes that never reached a migration are invisible to it.
- Masking of keys in output is best effort; check before pasting output anywhere public.

## Examples

- "Does this app leak user data?" in a Lovable repo with `supabase/migrations`: run the CLI, report for example
  critical PL-001 on `profiles` (public read of email and phone) with file and line, offer the fix migration, write it
  after approval, re-scan.
- "Run a PatchLabs RLS check on manra399/patchlabs-demo-app": call `rls_check` with that repo, report each table's
  RLS state and the findings, and link each finding page.
- "Is my site's security set up right? https://example.com" (the user's own site): call `headers_check` and explain
  the grade and each failed check with its fix.

## Safety Justification

Bash is limited to the exact scanner commands in step 1: `patchlabs scan` / `patchlabs headers`, `uvx` and `pipx run`
of patchlabs-cli pinned to commit `ad51e8b0e871`, a clone of that public repo into `/tmp/patchlabs-cli-ad51e8b` with a checkout of
the same commit, `python3 -m patchlabs_cli` from that folder, and `command -v` to see which runner exists. It never
runs SQL, never deploys and never installs anything globally. Write is used only for the one fix migration, after
the user approves its full text. No WebFetch or WebSearch: remote checks go through the PatchLabs MCP tools, which
read only public repos and pages and never touch the live database. The user is told what each scan sends before it
runs (package names and versions to OSV; repo name, URL or email to PatchLabs for the remote tools).

## Resources

- Finding pages, one per id: https://patchlabs.dev/findings
- CLI source and finding table: https://github.com/manra399/patchlabs-cli
- MCP server docs: https://patchlabs.dev/docs/mcp
- Safe fix per finding: `references/fixes.md`
