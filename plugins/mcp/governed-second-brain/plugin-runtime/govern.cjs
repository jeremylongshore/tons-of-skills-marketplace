'use strict';
/**
 * `node plugin-runtime/bootstrap.cjs govern`
 *
 * Runs the brain's governance pass once, without an agent: dedupe, policy,
 * secret checks and promotion over the spool and every candidate waiting in the
 * inbox, with the same receipts brain_govern writes. A team server needs this on
 * a timer: the team API only records teammates' captures, it never governs them.
 * Member captures are never promoted here; they move to the admin review queue
 * (brain_inbox), where a person approves or rejects them.
 *
 * It is a client, not a second implementation: it starts the same local stdio
 * server (`bootstrap.cjs`) as a child process and calls its `brain_govern` tool.
 *
 * Refuses (exit 2):
 *   - without TEAMKB_TENANT_ID: the tenant the brain holds is never guessed;
 *   - in team mode (TEAMKB_API_URL or team.json): governance runs where the data
 *     is, on the server host, never through the team API.
 * Exit 0 when the pass succeeds, 1 when it fails or times out. The tool's JSON
 * result goes to stdout. Timeout: TEAMKB_GOVERN_TIMEOUT_MS (default 30 minutes).
 */
const { spawn } = require('node:child_process');
const { join } = require('node:path');

const DEFAULT_TIMEOUT_MS = 30 * 60 * 1000;
const PROTOCOL_VERSION = '2025-06-18';

function refusal(env, teamModeRequested) {
  if (!env.TEAMKB_TENANT_ID?.trim()) {
    return 'TEAMKB_TENANT_ID is not set: set it to the tenant this brain holds (there is no default)';
  }
  if (teamModeRequested(env)) {
    return 'team mode is configured (TEAMKB_API_URL or team.json): run govern on the server host, '
      + 'with TEAMKB_BASE_PATH pointing at the server\'s data directory, not through the team API';
  }
  return null;
}

/** Minimal JSON-RPC over a stdio MCP child: request(method, params) → result. */
function createClient(child) {
  const pending = new Map();
  let nextId = 1;
  let buf = '';
  child.stdout.setEncoding('utf8');
  child.stdout.on('data', (chunk) => {
    buf += chunk;
    let i;
    while ((i = buf.indexOf('\n')) !== -1) {
      const line = buf.slice(0, i).trim();
      buf = buf.slice(i + 1);
      if (!line) continue;
      let message;
      try {
        message = JSON.parse(line);
      } catch {
        continue; // not protocol output
      }
      const waiter = message.id !== undefined ? pending.get(message.id) : undefined;
      if (!waiter) continue;
      pending.delete(message.id);
      if (message.error) waiter.reject(new Error(message.error.message || 'MCP error'));
      else waiter.resolve(message.result);
    }
  });
  const failAll = (reason) => {
    for (const waiter of pending.values()) waiter.reject(new Error(reason));
    pending.clear();
  };
  child.on('exit', (code) => failAll(`governed-brain server exited (code ${code})`));
  child.on('error', (error) => failAll(`governed-brain server failed to start: ${error.message}`));
  const send = (message) => child.stdin.write(`${JSON.stringify(message)}\n`);
  return {
    request(method, params) {
      const id = nextId++;
      return new Promise((resolve, reject) => {
        pending.set(id, { resolve, reject });
        send({ jsonrpc: '2.0', id, method, params });
      });
    },
    notify(method, params) {
      send({ jsonrpc: '2.0', method, params });
    },
  };
}

/** Calls brain_govern once; resolves { ok, text }. */
async function governOnce(child, { version = '0.0.0' } = {}) {
  const client = createClient(child);
  await client.request('initialize', {
    protocolVersion: PROTOCOL_VERSION,
    capabilities: {},
    clientInfo: { name: 'governed-brain-govern', version },
  });
  client.notify('notifications/initialized', {});
  const result = await client.request('tools/call', { name: 'brain_govern', arguments: {} });
  const text = (result?.content ?? []).filter((c) => c?.type === 'text').map((c) => c.text).join('\n');
  let body = null;
  try {
    body = JSON.parse(text);
  } catch {
    body = null;
  }
  const ok = result?.isError !== true && body !== null && body.ok !== false;
  return { ok, text: text || JSON.stringify(result) };
}

function withTimeout(promise, ms) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(`govern did not finish within ${ms} ms`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

async function main({ teamModeRequested, env = process.env, out = process.stdout, err = process.stderr } = {}) {
  const reason = refusal(env, teamModeRequested);
  if (reason) {
    err.write(`[governed-brain govern] REFUSING — ${reason}\n`);
    process.exitCode = 2;
    return;
  }
  const timeoutMs = Number(env.TEAMKB_GOVERN_TIMEOUT_MS) > 0 ? Number(env.TEAMKB_GOVERN_TIMEOUT_MS) : DEFAULT_TIMEOUT_MS;
  let version = '0.0.0';
  try {
    version = require('../package.json').version;
  } catch {
    // version is informational only
  }
  const child = spawn(process.execPath, [join(__dirname, 'bootstrap.cjs')], {
    env,
    stdio: ['pipe', 'pipe', 'inherit'],
  });
  try {
    const { ok, text } = await withTimeout(governOnce(child, { version }), timeoutMs);
    out.write(`${text}\n`);
    process.exitCode = ok ? 0 : 1;
  } catch (error) {
    err.write(`[governed-brain govern] FAILED — ${error.message}\n`);
    process.exitCode = 1;
  } finally {
    child.stdin.end();
    child.kill();
  }
}

module.exports = { createClient, governOnce, main, refusal };
