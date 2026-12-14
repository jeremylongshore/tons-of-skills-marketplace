#!/usr/bin/env node
/**
 * session-start.mjs: the one session-start pre-flight both agent hosts call.
 *
 * Claude Code (`.claude/settings.json`) and Codex (`.codex/hooks.json`) each run
 * this at session start. It runs every check in PREFLIGHTS and reports each one
 * as exactly one of three states:
 *
 *   ok             the check ran and passed
 *   failed         the check ran and found the problem it exists to find
 *   could-not-run  the check did not finish (missing file, crash, timeout,
 *                  unexpected exit status). This is never reported as a pass
 *                  and never as a finding.
 *
 * It always exits 0. A session-start hook must not stop a session from
 * starting; the commit path is where the same check blocks (`.husky/pre-commit`).
 *
 * Output shape depends on the host:
 *   --host claude   plain text on stdout
 *   --host codex    one JSON object on stdout with the text in
 *                   hookSpecificOutput.additionalContext
 *
 * Tracker context (`bd prime` / `bd codex-hook SessionStart`) stays a separate
 * hook entry on each host: it has its own output shape per host and the hosts
 * may run entries concurrently.
 *
 * Adding a check: append to PREFLIGHTS. Keep each one read-only, offline and
 * well under a second; the register in 000-docs lists them with their budgets.
 */

import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const REPO_ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');

export const HOSTS = ['claude', 'codex'];

export const PREFLIGHTS = [
  {
    id: 'mcp-plaintext-creds',
    script: 'scripts/check-mcp-plaintext-creds.mjs',
    args: ['--all-local'],
    timeoutMs: 4000,
    // Exit statuses the check documents. Anything else means it did not finish.
    passStatus: 0,
    failStatus: 1,
    onFail:
      'a plaintext MCP credential sits on this box, or an MCP config is unreadable. ' +
      'Encrypt the value via .sops.env and scripts/sops-env before doing anything else.',
  },
];

function lines(text) {
  return String(text ?? '')
    .split('\n')
    .map((line) => line.trimEnd())
    .filter(Boolean);
}

/** Run one check. Returns { id, state, detail[], reason? }. */
export function runPreflight(
  preflight,
  { run = spawnSync, root = REPO_ROOT, node = process.execPath } = {},
) {
  const command = `node ${[preflight.script, ...preflight.args].join(' ')}`;
  let result;
  try {
    result = run(node, [preflight.script, ...preflight.args], {
      cwd: root,
      encoding: 'utf8',
      timeout: preflight.timeoutMs,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
  } catch (error) {
    return { id: preflight.id, state: 'could-not-run', command, reason: error.message, detail: [] };
  }
  const detail = [...lines(result.stdout), ...lines(result.stderr)];
  if (result.error) {
    const timedOut = result.error.code === 'ETIMEDOUT';
    const reason = timedOut ? `no result after ${preflight.timeoutMs} ms` : result.error.message;
    return { id: preflight.id, state: 'could-not-run', command, reason, detail };
  }
  if (result.signal) {
    return {
      id: preflight.id,
      state: 'could-not-run',
      command,
      reason: `stopped by ${result.signal}`,
      detail,
    };
  }
  if (result.status === preflight.passStatus)
    return { id: preflight.id, state: 'ok', command, detail };
  if (result.status === preflight.failStatus) {
    return { id: preflight.id, state: 'failed', command, reason: preflight.onFail, detail };
  }
  return {
    id: preflight.id,
    state: 'could-not-run',
    command,
    reason: `unexpected exit status ${result.status}`,
    detail,
  };
}

/** The text a session sees for one result. */
export function describe(result) {
  if (result.state === 'ok') {
    return result.detail.length > 0 ? result.detail : [`${result.id}: OK`];
  }
  if (result.state === 'failed') {
    return [`PRE-FLIGHT FAILED (${result.id}): ${result.reason}`, ...result.detail];
  }
  return [
    `PRE-FLIGHT COULD NOT RUN (${result.id}): ${result.reason}. This is not a pass.`,
    `Run it yourself: ${result.command}`,
    ...result.detail,
  ];
}

export function render(results, host) {
  const text = results.flatMap(describe).join('\n');
  if (host === 'codex') {
    return JSON.stringify({
      continue: true,
      hookSpecificOutput: { hookEventName: 'SessionStart', additionalContext: text },
    });
  }
  return text;
}

export function parseHost(argv) {
  const index = argv.indexOf('--host');
  const host = index === -1 ? undefined : argv[index + 1];
  return HOSTS.includes(host) ? host : null;
}

function main(argv) {
  const host = parseHost(argv);
  if (!host) {
    console.error(`Usage: node scripts/hooks/session-start.mjs --host <${HOSTS.join('|')}>`);
    return 2;
  }
  console.log(
    render(
      PREFLIGHTS.map((preflight) => runPreflight(preflight)),
      host,
    ),
  );
  return 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  process.exitCode = main(process.argv.slice(2));
}
