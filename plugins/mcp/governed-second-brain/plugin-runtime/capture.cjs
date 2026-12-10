'use strict';

/**
 * Host-neutral auto-capture entry — `node plugin-runtime/bootstrap.cjs capture [--host <name>]`.
 *
 * OFF BY DEFAULT, opt-in, NEVER auto-installed. Every agent host that can run a
 * command on session end (Claude Code, Codex, Grok Build, Cursor, Copilot CLI,
 * VS Code, Cline, …) calls this one entry with its hook JSON on stdin. A small
 * per-host normaliser maps the payload onto one shape, then the distiller runs
 * DETACHED and this process exits immediately (Codex gives SessionEnd hooks 1 s
 * by default, 3 s at most, and runs them synchronously).
 *
 * It writes no brain state itself; it creates owner-only local logs (and, for
 * hosts without a transcript, an excerpt file). The distiller is a headless
 * Claude Code run whose tools are restricted at the client (`--tools Read`,
 * `--allowedTools Read,mcp__governed-brain__brain_capture`, `--permission-mode
 * dontAsk`), so every learning reaches the brain as a governed brain_capture
 * proposal (014-AT-DECR). Server-side role checks still apply to its token.
 *
 * Hard guards, ALL required (any unmet → exit 0, silent no-op):
 *   1. Opt-in marker `$TEAMKB_HOME/autocapture.enabled` exists (or TEAMKB_AUTOCAPTURE=1).
 *   2. Team mode is configured (TEAMKB_API_URL + TEAMKB_API_TOKEN, env or team.json).
 *   3. Not a recursive child (the distiller's own session end must not re-fire).
 *   4. The payload yields a session id AND either a readable transcript or an
 *      assistant-message excerpt.
 *
 * Zero dependencies (Node built-ins only), so it runs from a marketplace copy.
 */
const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const { existsSync, mkdirSync, openSync, readFileSync, writeFileSync } = require('node:fs');
const { homedir } = require('node:os');
const { join } = require('node:path');

/** Hosts we know the hook payload shape of. Anything else is normalised generically. */
const KNOWN_HOSTS = ['claude', 'codex', 'grok', 'cursor', 'copilot', 'vscode', 'cline', 'droid', 'hermes', 'generic'];

/** The only tools the distiller may use without a prompt (dontAsk denies everything else). */
const DISTILLER_ALLOWED_TOOLS = 'Read,mcp__governed-brain__brain_capture';

/** Longest excerpt handed to the distiller. Keeps the 0600 temp file bounded. */
const EXCERPT_LIMIT = 64 * 1024;

function teamkbHome(env) {
  return env.TEAMKB_HOME?.trim() || join(homedir(), '.teamkb');
}

function firstString(payload, keys) {
  for (const key of keys) {
    const value = payload?.[key];
    if (typeof value === 'string' && value.trim() !== '') return value.trim();
  }
  return '';
}

/** The session key the original Claude hook derived from a transcript path (kept for idempotency). */
function legacyTranscriptKey(transcriptPath) {
  let h = 0;
  for (let i = 0; i < transcriptPath.length; i++) h = (Math.imul(31, h) + transcriptPath.charCodeAt(i)) | 0;
  return `transcript:${(h >>> 0).toString(16)}:${transcriptPath.replace(/[^a-zA-Z0-9._-]/g, '_').slice(-48)}`;
}

/**
 * Map one host hook payload onto `{ host, sessionId, transcriptPath, excerpt }`.
 *
 * Accepts both snake_case (Claude Code, Codex, Cursor) and camelCase (Grok Build,
 * Copilot CLI) keys, plus Cline's `taskId`. The host label comes from `--host`
 * when the hook file passes one; otherwise it is inferred from the key style.
 * Pure: no filesystem access, so it is unit-testable with fixtures.
 */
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
    'session_id',
    'sessionId',
    'conversation_id',
    'conversationId',
    'thread_id',
    'threadId',
    'taskId',
    'task_id',
  ]);
  if (!sessionId && transcriptPath) sessionId = legacyTranscriptKey(transcriptPath);
  if (!sessionId) return { host, sessionId, transcriptPath, excerpt };
  // Claude keys stay byte-identical to the pre-1.3 hook so re-distilling a
  // session after an upgrade collapses onto the same capture slots. Other hosts
  // are namespaced so two hosts can never share a slot by accident. The base id
  // is bounded BEFORE the turn suffix is appended, so truncation never drops it.
  if (host !== 'claude') sessionId = `${host}:${sessionId}`.slice(0, 160);
  // An excerpt is one turn, not a whole session. Key it by its own content so
  // learnings from turns with different final messages get distinct capture
  // slots instead of colliding on sessionId + learningIndex.
  if (!transcriptPath && excerpt) {
    sessionId = `${sessionId}:turn:${createHash('sha256').update(excerpt).digest('hex').slice(0, 12)}`;
  }
  return { host, sessionId, transcriptPath, excerpt };
}

/** Same resolution as src/team-config.ts: env wins per key, team.json fills gaps. */
function resolveTeamConfig(env) {
  let file = {};
  try {
    const parsed = JSON.parse(readFileSync(join(teamkbHome(env), 'team.json'), 'utf8'));
    if (parsed !== null && typeof parsed === 'object') file = parsed;
  } catch {
    /* absent / unreadable / malformed → env only */
  }
  const pick = (envKey, fileKey) => {
    const fromEnv = env[envKey]?.trim();
    if (fromEnv && !fromEnv.startsWith('${')) return fromEnv;
    const fromFile = typeof file[fileKey] === 'string' ? file[fileKey].trim() : '';
    return fromFile || undefined;
  };
  return {
    apiUrl: pick('TEAMKB_API_URL', 'apiUrl'),
    apiToken: pick('TEAMKB_API_TOKEN', 'apiToken'),
    tenantId: pick('TEAMKB_TENANT_ID', 'tenantId') || 'intent-solutions',
  };
}

/**
 * Repositories whose sessions handle applicant records, agreements and
 * correspondence under their own custody. Their sessions are never distilled:
 * the distiller would send the transcript to a model provider. Matched as a
 * substring of the session's working directory or transcript path, so agent
 * worktrees and encoded ~/.claude/projects directory names match too.
 * TEAMKB_CAPTURE_EXCLUDE (comma-separated) adds markers; it cannot remove these.
 */
const CUSTODY_EXCLUDED_MARKERS = Object.freeze(['catalyst-onboarding', 'solution-catalyst']);

/** Return the matching custody marker for this session's locations, or ''. */
function custodyExclusion(payload, env, cwd) {
  const p = payload !== null && typeof payload === 'object' ? payload : {};
  const locations = [cwd];
  for (const key of ['cwd', 'transcript_path', 'transcriptPath', 'workspace_roots', 'workspaceRoots']) {
    const value = p[key];
    if (typeof value === 'string') locations.push(value);
    else if (Array.isArray(value)) locations.push(...value.filter((v) => typeof v === 'string'));
  }
  const extra = String(env.TEAMKB_CAPTURE_EXCLUDE ?? '')
    .split(',')
    .map((m) => m.trim())
    .filter(Boolean);
  const markers = [...CUSTODY_EXCLUDED_MARKERS, ...extra];
  for (const location of locations) {
    if (typeof location !== 'string') continue;
    const hit = markers.find((m) => location.includes(m));
    if (hit) return hit;
  }
  return '';
}

/** Return the reason capture must be skipped, or '' when every pre-payload guard passes. */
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

function buildPrompt(session, sourceLine) {
  return [
    `You are the auto-capture distiller for a just-finished ${session.host} agent session.`,
    sourceLine,
    `Session id (REQUIRED on every brain_capture): ${session.sessionId}`,
    'Extract AT MOST 5 DURABLE, transferable learnings — decisions made, patterns that emerged,',
    'gotchas worth not relearning, conventions adopted — each self-contained so a teammate finds it',
    'useful in 30 days with zero memory of today. Weight real conclusions over chatter.',
    'HARD RULES: NEVER capture a secret, token, credential, connection string, or PII. Skip ephemeral',
    'debugging noise, status updates, half-baked ideas, and anything already in a CLAUDE.md/README.',
    'A small honest set beats a padded one — capturing NOTHING is a correct, common outcome.',
    'For each durable learning i (0-based, max 4), call brain_capture with ALL of:',
    `{ title, content, category, sessionId: "${session.sessionId}", learningIndex: i }`,
    'category one of: decision, pattern, convention, architecture, troubleshooting, onboarding, reference.',
    'NEVER omit sessionId or learningIndex. Re-distill of the same i must use the same learningIndex.',
    'These are PROPOSALS to the team inbox — the pipeline + an agent reviewer decide what is kept.',
    'Do not call any other tool. When done, print a one-line summary: "autocapture: proposed N".',
  ].join(' ');
}

function readStdin() {
  if (process.stdin.isTTY) return Promise.resolve('');
  return new Promise((resolve) => {
    let buf = '';
    process.stdin.setEncoding('utf8');
    process.stdin.on('data', (chunk) => (buf += chunk));
    process.stdin.on('end', () => resolve(buf));
    process.stdin.on('error', () => resolve(buf));
  });
}

function parseHostArg(argv) {
  const index = argv.indexOf('--host');
  if (index !== -1 && typeof argv[index + 1] === 'string') return argv[index + 1];
  const inline = argv.find((arg) => arg.startsWith('--host='));
  return inline ? inline.slice('--host='.length) : '';
}

/**
 * Run one capture. Resolves to the skip reason ('' when the distiller was
 * launched). Never throws and never blocks on the distiller.
 */
async function runCapture({ argv = process.argv.slice(2), env = process.env, raw, spawnImpl = spawn, cwd = process.cwd() } = {}) {
  const skip = guardFailure(env);
  if (skip) return skip;
  const text = typeof raw === 'string' ? raw : await readStdin();
  let payload = {};
  try {
    payload = text.trim() ? JSON.parse(text) : {};
  } catch {
    return 'hook payload is not JSON';
  }
  const custody = custodyExclusion(payload, env, cwd);
  if (custody) return `custody-excluded project (${custody})`;
  const session = normalizeHookPayload(payload, parseHostArg(argv));
  if (!session.sessionId) return 'no session id in the hook payload';

  const hasTranscript = Boolean(session.transcriptPath) && existsSync(session.transcriptPath);
  if (!hasTranscript && !session.excerpt) {
    return 'no readable transcript and no assistant-message excerpt in the hook payload';
  }
  const runtime = join(__dirname, 'governed-brain.cjs');
  if (!existsSync(runtime)) return `plugin runtime not found at ${runtime}`;

  // Nothing touches disk until a source and the runtime are confirmed.
  const logDir = join(teamkbHome(env), 'autocapture-logs');
  try {
    mkdirSync(logDir, { recursive: true, mode: 0o700 });
  } catch {
    /* best effort */
  }
  const stamp = session.sessionId.replace(/[^a-zA-Z0-9]/g, '_').slice(-48);

  let sourceLine;
  if (hasTranscript) {
    sourceLine = `Read the session transcript at: ${session.transcriptPath}`;
  } else {
    // No transcript path from this host: hand the distiller the final assistant
    // message only, in an owner-only file next to the logs.
    const excerptPath = join(logDir, `${stamp}.excerpt.txt`);
    try {
      writeFileSync(excerptPath, session.excerpt, { mode: 0o600 });
    } catch {
      return 'could not write the excerpt file';
    }
    sourceLine = `Read the final assistant message of the session at: ${excerptPath} (the host provides no full transcript).`;
  }

  const team = resolveTeamConfig(env);
  // Placeholders, not values: Claude Code expands ${VAR} from the child's
  // environment (set below), so the bearer token never appears in argv / ps.
  const mcpConfig = JSON.stringify({
    mcpServers: {
      'governed-brain': {
        command: 'node',
        args: [runtime],
        env: {
          TEAMKB_API_URL: '${TEAMKB_API_URL}',
          TEAMKB_API_TOKEN: '${TEAMKB_API_TOKEN}',
          TEAMKB_TENANT_ID: '${TEAMKB_TENANT_ID}',
        },
      },
    },
  });
  let logFd = 'ignore';
  try {
    logFd = openSync(join(logDir, `${stamp}.log`), 'a', 0o600);
  } catch {
    /* log best effort */
  }
  // The distiller is a headless Claude Code run with only the team-mode brain MCP.
  // TEAMKB_AUTOCAPTURE_DISTILLER overrides the binary name (it must accept the
  // same -p / --mcp-config / --strict-mcp-config flags).
  const distiller = env.TEAMKB_AUTOCAPTURE_DISTILLER?.trim() || 'claude';
  try {
    const child = spawnImpl(
      distiller,
      [
        '-p',
        buildPrompt(session, sourceLine),
        '--mcp-config',
        mcpConfig,
        '--strict-mcp-config',
        // Enforced, not just requested: Read is the only built-in tool, and the
        // only pre-approved MCP tool is brain_capture; dontAsk denies the rest.
        '--tools',
        'Read',
        '--allowedTools',
        DISTILLER_ALLOWED_TOOLS,
        '--permission-mode',
        'dontAsk',
      ],
      {
        detached: true,
        stdio: ['ignore', logFd, logFd],
        shell: process.platform === 'win32',
        env: {
          ...env,
          TEAMKB_AUTOCAPTURE_CHILD: '1',
          TEAMKB_API_URL: team.apiUrl,
          TEAMKB_API_TOKEN: team.apiToken,
          TEAMKB_TENANT_ID: team.tenantId,
        },
      },
    );
    child.on?.('error', () => {});
    child.unref?.();
  } catch (error) {
    return `could not spawn distiller: ${error instanceof Error ? error.message : String(error)}`;
  }
  return '';
}

/** CLI entry: always exits 0 so a host session is never disturbed. */
async function main(options) {
  // `capture --check`: exit 0 when consent + team mode would let a capture run, 1 otherwise.
  // Lets a host adapter skip writing a transcript at all when capture is off.
  if ((options?.argv ?? process.argv.slice(2)).includes('--check')) {
    const reason = guardFailure(options?.env ?? process.env);
    if (reason && process.env.TEAMKB_AUTOCAPTURE_DEBUG === '1') process.stderr.write(`[autocapture] off: ${reason}\n`);
    process.exit(reason ? 1 : 0);
  }
  let reason = '';
  try {
    reason = await runCapture(options);
  } catch (error) {
    reason = error instanceof Error ? error.message : String(error);
  }
  if (reason && process.env.TEAMKB_AUTOCAPTURE_DEBUG === '1') {
    process.stderr.write(`[autocapture] skipped: ${reason}\n`);
  }
  process.exit(0);
}

module.exports = { CUSTODY_EXCLUDED_MARKERS, DISTILLER_ALLOWED_TOOLS, KNOWN_HOSTS, custodyExclusion, guardFailure, main, normalizeHookPayload, resolveTeamConfig, runCapture };
