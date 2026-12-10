'use strict';
/**
 * `node plugin-runtime/bootstrap.cjs http [--port <n>] [--host <loopback>]`
 *
 * Serves the governed-brain MCP server over MCP Streamable HTTP on a loopback
 * address, for clients that only speak remote MCP (web apps reached through a
 * tunnel the user runs). It is a bridge, not a second server: it starts the same
 * stdio server (`bootstrap.cjs`, same mode resolution, same tools) as a child
 * process and relays JSON-RPC between the two. Zero dependencies.
 *
 * Security model:
 *   - Binds loopback only (127.0.0.1, ::1 or localhost). Anything wider is refused;
 *     exposing it is a deliberate act through the user's own tunnel.
 *   - Every request needs `Authorization: Bearer <token>`. The token comes from
 *     TEAMKB_HTTP_TOKEN (32+ characters) or `$TEAMKB_HOME/http-token`, created
 *     owner-only (0600) on first start. The token is never printed or logged.
 *   - A request carrying a browser Origin header is refused unless that origin is
 *     loopback or listed in TEAMKB_HTTP_ALLOWED_ORIGINS (comma-separated).
 *   - Responses are plain JSON (no SSE stream); server-initiated requests are not
 *     supported, which this server never makes.
 */
const { spawn } = require('node:child_process');
const { createHash, randomBytes, timingSafeEqual } = require('node:crypto');
const { chmodSync, existsSync, mkdirSync, openSync, readFileSync, writeSync, closeSync, constants } = require('node:fs');
const http = require('node:http');
const { homedir } = require('node:os');
const { join } = require('node:path');

const LOOPBACK_HOSTS = new Set(['127.0.0.1', '::1', 'localhost']);
const DEFAULT_PORT = 8765;
const MAX_BODY = 1024 * 1024;
const REQUEST_TIMEOUT_MS = 120_000;

function teamkbHome(env = process.env) {
  return env.TEAMKB_HOME?.trim() || join(homedir(), '.teamkb');
}

function parseArgs(argv) {
  const value = (name) => {
    const i = argv.indexOf(name);
    return i === -1 ? undefined : argv[i + 1];
  };
  const port = Number(value('--port') ?? process.env.TEAMKB_HTTP_PORT ?? DEFAULT_PORT);
  const host = String(value('--host') ?? process.env.TEAMKB_HTTP_HOST ?? '127.0.0.1').trim();
  if (!Number.isInteger(port) || port < 0 || port > 65535) throw new Error(`invalid --port: ${port}`);
  if (!LOOPBACK_HOSTS.has(host)) {
    throw new Error(`refusing to bind ${host}: only loopback (127.0.0.1, ::1, localhost) is allowed; use your own tunnel to expose it`);
  }
  return { port, host };
}

/** The bearer token: TEAMKB_HTTP_TOKEN, else an owner-only token file created on first use. */
function resolveToken(env = process.env) {
  const fromEnv = env.TEAMKB_HTTP_TOKEN?.trim();
  if (fromEnv) {
    if (fromEnv.length < 32) throw new Error('TEAMKB_HTTP_TOKEN must be at least 32 characters');
    return { token: fromEnv, source: 'TEAMKB_HTTP_TOKEN' };
  }
  const home = teamkbHome(env);
  const file = join(home, 'http-token');
  if (!existsSync(file)) {
    mkdirSync(home, { recursive: true, mode: 0o700 });
    const fd = openSync(file, constants.O_WRONLY | constants.O_CREAT | constants.O_EXCL | (constants.O_NOFOLLOW ?? 0), 0o600);
    try {
      writeSync(fd, `${randomBytes(32).toString('hex')}\n`);
    } finally {
      closeSync(fd);
    }
  }
  chmodSync(file, 0o600);
  const token = readFileSync(file, 'utf8').trim();
  if (token.length < 32) throw new Error(`${file} holds a token shorter than 32 characters`);
  return { token, source: file };
}

const digest = (value) => createHash('sha256').update(String(value)).digest();

function authorized(header, token) {
  const match = /^Bearer\s+(.+)$/i.exec(String(header ?? ''));
  return Boolean(match) && timingSafeEqual(digest(match[1].trim()), digest(token));
}

function originAllowed(origin, env = process.env) {
  if (!origin) return true; // non-browser clients (and tunnels relaying them) send none
  let url;
  try {
    url = new URL(origin);
  } catch {
    return false;
  }
  if (LOOPBACK_HOSTS.has(url.hostname.replace(/^\[|\]$/g, ''))) return true;
  const allowed = (env.TEAMKB_HTTP_ALLOWED_ORIGINS ?? '')
    .split(',')
    .map((o) => o.trim())
    .filter(Boolean);
  return allowed.includes(url.origin);
}

/**
 * Relay between HTTP requests and one stdio MCP child. Client JSON-RPC ids are
 * remapped to internal ids so concurrent clients cannot collide, and a repeated
 * `initialize` is answered from the first result (the child is initialised once).
 */
function createBridge(child, { timeoutMs = REQUEST_TIMEOUT_MS } = {}) {
  let nextId = 0;
  const pending = new Map();
  let initialized = null; // Promise of the first initialize result
  let initializedNotified = false;
  let buffer = '';
  let closed = false;

  child.stdout.setEncoding('utf8');
  child.stdout.on('data', (chunk) => {
    buffer += chunk;
    let index;
    while ((index = buffer.indexOf('\n')) !== -1) {
      const line = buffer.slice(0, index).trim();
      buffer = buffer.slice(index + 1);
      if (!line) continue;
      let message;
      try {
        message = JSON.parse(line);
      } catch {
        continue;
      }
      const waiter = message && message.id !== undefined ? pending.get(message.id) : undefined;
      if (waiter) {
        pending.delete(message.id);
        clearTimeout(waiter.timer);
        waiter.resolve(message);
      }
      // Server-to-client notifications/requests are not relayed (no SSE stream).
    }
  });
  const failAll = (reason) => {
    closed = true;
    for (const [id, waiter] of pending) {
      clearTimeout(waiter.timer);
      waiter.resolve({ jsonrpc: '2.0', id, error: { code: -32603, message: reason } });
    }
    pending.clear();
  };
  child.on('exit', () => failAll('governed-brain server exited'));

  function send(message) {
    child.stdin.write(`${JSON.stringify(message)}\n`);
  }

  function cancelInternal(id, reason) {
    if (!closed) send({ jsonrpc: '2.0', method: 'notifications/cancelled', params: { requestId: id, reason } });
  }

  function call(method, params, clientId) {
    if (closed) return Promise.resolve({ error: { code: -32603, message: 'governed-brain server exited' } });
    const id = ++nextId;
    return new Promise((resolve) => {
      const timer = setTimeout(() => {
        pending.delete(id);
        cancelInternal(id, 'timed out at the HTTP bridge'); // stop the child's work, not just the wait
        resolve({ error: { code: -32603, message: `${method} timed out` } });
      }, timeoutMs);
      pending.set(id, { resolve, timer, clientId });
      send({ jsonrpc: '2.0', id, method, ...(params === undefined ? {} : { params }) });
    });
  }

  /** The internal id for a client's request id, only when exactly one pending request has it. */
  function internalIdFor(clientId) {
    const matches = [...pending].filter(([, w]) => w.clientId === clientId).map(([id]) => id);
    return matches.length === 1 ? matches[0] : undefined;
  }

  /** Handle one client JSON-RPC message; resolves to the response, or null for none. */
  async function handle(message) {
    const isRequest = message.method !== undefined && message.id !== undefined && message.id !== null;
    const isNotification = message.method !== undefined && (message.id === undefined || message.id === null);
    if (isNotification) {
      if (message.method === 'notifications/initialized') {
        if (initializedNotified) return null;
        initializedNotified = true;
      }
      if (message.method === 'notifications/cancelled') {
        // Rewrite to the internal id; if the client id is unknown or ambiguous across
        // clients, drop it rather than risk cancelling someone else's request.
        const internal = internalIdFor(message.params?.requestId);
        if (internal !== undefined) cancelInternal(internal, message.params?.reason);
        return null;
      }
      if (!closed) send({ jsonrpc: '2.0', method: message.method, ...(message.params ? { params: message.params } : {}) });
      return null;
    }
    if (!isRequest) return null; // a response to a server request: none are ever made
    let reply;
    if (message.method === 'initialize') {
      initialized ??= call('initialize', message.params, message.id).then((result) => {
        if (result.error) initialized = null; // let a later initialize retry
        return result;
      });
      reply = await initialized;
    } else {
      reply = await call(message.method, message.params, message.id);
    }
    const { id: _internal, ...rest } = reply;
    return { ...rest, jsonrpc: '2.0', id: message.id };
  }

  return { handle, get closed() { return closed; } };
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on('data', (chunk) => {
      size += chunk.length;
      if (size > MAX_BODY) {
        reject(Object.assign(new Error('body too large'), { status: 413 }));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

function createHttpHandler({ bridge, token, env = process.env }) {
  const json = (res, status, body, headers = {}) => {
    res.writeHead(status, { 'Content-Type': 'application/json', ...headers });
    res.end(body === undefined ? '' : JSON.stringify(body));
  };
  const rpcError = (code, message) => ({ jsonrpc: '2.0', id: null, error: { code, message } });

  return async (req, res) => {
    const path = (req.url ?? '').split('?')[0];
    if (path !== '/mcp') return json(res, 404, rpcError(-32601, 'not found; the endpoint is /mcp'));
    const origin = req.headers.origin;
    if (!originAllowed(origin, env)) return json(res, 403, rpcError(-32600, 'origin not allowed'));
    if (origin) {
      // Browser clients on an allowed origin: answer CORS so they can send and read.
      res.setHeader('Access-Control-Allow-Origin', origin);
      res.setHeader('Vary', 'Origin');
    }
    if (req.method === 'OPTIONS') {
      // Preflight carries no credentials; it reveals nothing beyond what the origin check allowed.
      res.writeHead(204, {
        'Access-Control-Allow-Methods': 'POST',
        'Access-Control-Allow-Headers': 'Authorization, Content-Type, Accept, Mcp-Protocol-Version, Mcp-Session-Id',
        'Access-Control-Max-Age': '600',
      });
      return res.end();
    }
    if (!authorized(req.headers.authorization, token)) {
      return json(res, 401, rpcError(-32600, 'missing or invalid bearer token'), { 'WWW-Authenticate': 'Bearer' });
    }
    if (req.method !== 'POST') return json(res, 405, rpcError(-32600, 'only POST is supported'), { Allow: 'POST, OPTIONS' });
    if (bridge.closed) return json(res, 503, rpcError(-32603, 'governed-brain server exited'));
    let message;
    try {
      message = JSON.parse(await readBody(req));
    } catch (error) {
      return json(res, error?.status ?? 400, rpcError(-32700, error?.status ? 'body too large' : 'parse error'));
    }
    if (Array.isArray(message) || typeof message !== 'object' || message === null) {
      return json(res, 400, rpcError(-32600, 'send one JSON-RPC message per request (no batches)'));
    }
    const reply = await bridge.handle(message);
    if (reply === null) {
      res.writeHead(202);
      return res.end();
    }
    return json(res, 200, reply);
  };
}

/** CLI entry: start the stdio child and serve it over loopback HTTP. */
function main({ argv = process.argv.slice(3), env = process.env } = {}) {
  let options;
  let auth;
  try {
    options = parseArgs(argv);
    auth = resolveToken(env);
  } catch (error) {
    process.stderr.write(`[governed-brain:http] REFUSING TO START — ${error.message}\n`);
    process.exit(1);
  }
  const child = spawn(process.execPath, [join(__dirname, 'bootstrap.cjs')], {
    env,
    stdio: ['pipe', 'pipe', 'inherit'],
  });
  const bridge = createBridge(child);
  const server = http.createServer(createHttpHandler({ bridge, token: auth.token, env }));
  let stopping = false;
  child.on('exit', (code) => {
    process.stderr.write(`[governed-brain:http] server exited (${code}); stopping\n`);
    server.close();
    process.exit(stopping ? 0 : code || 1);
  });
  const stop = () => {
    stopping = true;
    server.close();
    child.kill('SIGTERM');
  };
  process.on('SIGINT', stop);
  process.on('SIGTERM', stop);
  server.listen(options.port, options.host, () => {
    const { port } = server.address();
    const shown = options.host.includes(':') ? `[${options.host}]` : options.host;
    process.stderr.write(
      `[governed-brain:http] listening on http://${shown}:${port}/mcp (loopback only); bearer token from ${auth.source}\n`,
    );
  });
  return { server, child };
}

module.exports = { createBridge, createHttpHandler, originAllowed, parseArgs, resolveToken, authorized, main };
