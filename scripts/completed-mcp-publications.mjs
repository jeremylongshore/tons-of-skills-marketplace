#!/usr/bin/env node
/** Read current-attempt GitHub job receipts; never infer publication from selection alone. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { safeReadFile } from './safe-fs.mjs';
export const MCP_SERVERS = [
  'project-health-auditor',
  'conversational-api-debugger',
  'domain-memory-agent',
  'ai-experiment-logger',
  'design-to-code',
  'lumera-agent-memory',
  'workflow-orchestrator',
];
const fail = () => {
  throw new Error('INCOMPLETE_MCP_PUBLICATION_RECEIPTS');
};
export function completedMcpPublications(pages, { runId, attempt, headSha, selection }) {
  if (
    !/^[1-9][0-9]*$/.test(runId ?? '') ||
    !/^[1-9][0-9]*$/.test(attempt ?? '') ||
    !/^[a-f0-9]{40}$/.test(headSha ?? '') ||
    (selection !== 'all' && !MCP_SERVERS.includes(selection)) ||
    !Array.isArray(pages) ||
    !pages.length
  )
    fail();
  const jobs = [],
    ids = new Set();
  const total = pages[0]?.total_count;
  if (!Number.isSafeInteger(total) || total < 1) fail();
  for (const page of pages) {
    if (page?.total_count !== total || !Array.isArray(page.jobs)) fail();
    for (const job of page.jobs) {
      if (
        !job ||
        !Number.isSafeInteger(job.id) ||
        ids.has(job.id) ||
        String(job.run_id) !== runId ||
        String(job.run_attempt) !== attempt ||
        job.head_sha !== headSha
      )
        fail();
      ids.add(job.id);
      jobs.push(job);
    }
  }
  if (jobs.length !== total) fail();
  if (
    jobs.some(
      (job) =>
        typeof job.name === 'string' &&
        job.name.startsWith('Publish MCP: ') &&
        !MCP_SERVERS.includes(job.name.slice(13)),
    )
  )
    fail();
  const completed = [];
  for (const server of MCP_SERVERS) {
    const matches = jobs.filter((j) => j.name === `Publish MCP: ${server}`);
    if (matches.length !== 1) fail();
    const job = matches[0];
    if (job.status !== 'completed' || !Array.isArray(job.steps)) fail();
    const steps = job.steps.filter((s) => s.name === 'Publish to MCP Registry');
    if (steps.length !== 1 || steps[0].status !== 'completed') fail();
    if (steps[0].conclusion === 'success') {
      if (selection !== 'all' && selection !== server) fail();
      completed.push({
        channel: 'mcp-registry',
        name: server,
        package_path: `plugins/mcp/${server}`,
      });
    } else if (!['failure', 'skipped', 'cancelled'].includes(steps[0].conclusion)) fail();
  }
  return completed;
}
function main(args) {
  const options = {};
  for (let i = 0; i < args.length; i += 2) {
    if (
      !['--jobs', '--run-id', '--attempt', '--head-sha', '--selection'].includes(args[i]) ||
      !args[i + 1] ||
      options[args[i]]
    )
      fail();
    options[args[i]] = args[i + 1];
  }
  if (Object.keys(options).length !== 5) fail();
  const file = path.resolve(options['--jobs']);
  const pages = JSON.parse(
    safeReadFile(path.dirname(file), path.basename(file), {
      maxBytes: 8 * 1024 * 1024,
    }).content.toString('utf8'),
  );
  const result = completedMcpPublications(pages, {
    runId: options['--run-id'],
    attempt: options['--attempt'],
    headSha: options['--head-sha'],
    selection: options['--selection'],
  });
  process.stdout.write(`${JSON.stringify(result)}\n`);
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    main(process.argv.slice(2));
  } catch {
    fs.writeSync(2, 'MCP publication receipts failed validation\n');
    process.exitCode = 1;
  }
}
