/* global structuredClone */
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { URL } from 'node:url';
import yaml from 'js-yaml';
import {
  completedMcpPublications,
  MCP_SERVERS,
} from '../../scripts/completed-mcp-publications.mjs';
const sha = 'a'.repeat(40),
  options = { runId: '123', attempt: '2', headSha: sha, selection: 'all' };
const fixture = () => [
  {
    total_count: 7,
    jobs: MCP_SERVERS.map((s, i) => ({
      id: i + 1,
      run_id: 123,
      run_attempt: 2,
      head_sha: sha,
      name: `Publish MCP: ${s}`,
      status: 'completed',
      conclusion: 'success',
      steps: [{ name: 'Publish to MCP Registry', status: 'completed', conclusion: 'success' }],
    })),
  },
];
test('receipt selector covers the actual trusted publisher matrix and step names', () => {
  const workflow = yaml.load(
    readFileSync(
      new URL('../../.github/workflows/publish-mcp-registry.yml', import.meta.url),
      'utf8',
    ),
  );
  assert.deepEqual(workflow.jobs.publish.strategy.matrix.server, MCP_SERVERS);
  assert.equal(workflow.jobs.publish.name, 'Publish MCP: ${{ matrix.server }}');
  assert.equal(
    workflow.jobs.publish.steps.filter((s) => s.name === 'Publish to MCP Registry').length,
    1,
  );
});
test('uses actual completed publish steps, including success followed by a failed verification step', () => {
  const pages = fixture();
  pages[0].jobs[0].conclusion = 'failure';
  pages[0].jobs[1].steps[0].conclusion = 'failure';
  pages[0].jobs[2].steps[0].conclusion = 'skipped';
  const result = completedMcpPublications(pages, options);
  assert.equal(result.length, 5);
  assert.equal(result[0].name, MCP_SERVERS[0]);
  assert(!result.some((x) => [MCP_SERVERS[1], MCP_SERVERS[2]].includes(x.name)));
});
test('none published emits an empty list, not selected candidates', () => {
  const pages = fixture();
  for (const job of pages[0].jobs) job.steps[0].conclusion = 'skipped';
  assert.deepEqual(completedMcpPublications(pages, options), []);
});
test('supports full validated pagination', () => {
  const [page] = fixture();
  const pages = [
    { total_count: 7, jobs: page.jobs.slice(0, 3) },
    { total_count: 7, jobs: page.jobs.slice(3) },
  ];
  assert.equal(completedMcpPublications(pages, options).length, 7);
});
for (const variant of [
  'missing-page',
  'wrong-total',
  'duplicate-id',
  'wrong-run',
  'old-attempt',
  'wrong-head',
  'missing-job',
  'ambiguous-job',
  'pending',
  'missing-step',
  'unknown-step-result',
  'outside-selection',
  'unknown-server',
])
  test(`refuses ${variant} receipts`, () => {
    const pages = fixture(),
      opts = structuredClone(options),
      job = pages[0].jobs[0];
    if (variant === 'missing-page') pages[0].jobs.pop();
    if (variant === 'wrong-total') pages[0].total_count = 8;
    if (variant === 'duplicate-id') pages[0].jobs[1].id = job.id;
    if (variant === 'wrong-run') job.run_id = 999;
    if (variant === 'old-attempt') job.run_attempt = 1;
    if (variant === 'wrong-head') job.head_sha = 'b'.repeat(40);
    if (variant === 'missing-job') job.name = 'unrelated';
    if (variant === 'ambiguous-job') pages[0].jobs[1].name = job.name;
    if (variant === 'pending') job.status = 'in_progress';
    if (variant === 'missing-step') job.steps = [];
    if (variant === 'unknown-step-result') job.steps[0].conclusion = null;
    if (variant === 'outside-selection') opts.selection = MCP_SERVERS[0];
    if (variant === 'unknown-server') job.name = 'Publish MCP: unrecognized';
    assert.throws(() => completedMcpPublications(pages, opts));
  });
