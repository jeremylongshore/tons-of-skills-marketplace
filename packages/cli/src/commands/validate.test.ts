import { execFileSync, spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

const packageRoot = fileURLToPath(new URL('../..', import.meta.url));
const cli = path.join(packageRoot, 'dist/index.js');
const require = createRequire(import.meta.url);
const fixture = mkdtempSync(path.join(tmpdir(), 'ccpi-validate-json-'));
const empty = path.join(fixture, 'empty');
const corpus = path.join(fixture, 'corpus');
const count = 600;

beforeAll(() => {
  execFileSync(process.execPath, [require.resolve('typescript/bin/tsc'), '-p', packageRoot], {
    cwd: packageRoot,
    timeout: 30000,
    stdio: 'pipe',
  });
  mkdirSync(empty);
  for (let index = 0; index < count; index++) {
    const skill = path.join(corpus, 'plugins/example/skills', `case-${index}`, 'SKILL.md');
    const command = path.join(corpus, 'plugins/example/commands', `case-${index}.md`);
    for (const file of [skill, command]) {
      mkdirSync(path.dirname(file), { recursive: true });
      writeFileSync(file, 'Intentionally missing frontmatter.\n');
    }
  }
}, 40000);

afterAll(() => rmSync(fixture, { recursive: true, force: true }));

function run(target: string, flags: string[] = [], json = true) {
  return spawnSync(
    process.execPath,
    [cli, 'validate', target, '--strict', ...flags, ...(json ? ['--json'] : [])],
    {
      cwd: fixture,
      encoding: 'utf8',
      timeout: 15000,
      maxBuffer: 16 * 1024 * 1024,
    },
  );
}

describe('validate JSON output through real subprocess pipes', () => {
  it.each([[], ['--skills'], ['--frontmatter'], ['--skills', '--frontmatter']])(
    'emits exactly one JSON document for a clean directory with %j',
    (...flags) => {
      const result = run(empty, flags);
      expect(result.error).toBeUndefined();
      expect(result.status).toBe(0);
      expect(result.stderr).toBe('');
      const report = JSON.parse(result.stdout);
      expect(report.hasErrors ?? report.withErrors ?? report.errors).toBeFalsy();
    },
  );

  it.each([[], ['--skills'], ['--frontmatter']])(
    'preserves every failure and count in reports larger than 64 KiB with %j',
    (...flags) => {
      const result = run(corpus, flags);
      expect(result.error).toBeUndefined();
      expect(result.status).toBe(1);
      expect(result.stderr).toBe('');
      expect(Buffer.byteLength(result.stdout)).toBeGreaterThan(65536);
      const report = JSON.parse(result.stdout);
      const skills = report.skills ?? (flags.includes('--skills') ? report : null);
      const frontmatter = report.frontmatter ?? (flags.includes('--frontmatter') ? report : null);
      if (skills) {
        expect(skills.total).toBe(count);
        expect(skills.withErrors).toBe(count);
        expect(skills.results).toHaveLength(count);
        expect(skills.results.every((row: { fatal?: string }) => !!row.fatal)).toBe(true);
      }
      if (frontmatter) {
        expect(frontmatter.total).toBe(count);
        expect(frontmatter.errors).toBe(count);
        expect(frontmatter.results).toHaveLength(count);
        expect(frontmatter.results.every((row: { error?: string }) => !!row.error)).toBe(true);
      }
      if (!flags.length) expect(report.hasErrors).toBe(true);
    },
    // The child has its own 15-second deadline. Allow it to finish under
    // full-suite contention before Vitest applies its outer deadline.
    20000,
  );

  it('keeps single-file fatal skill and frontmatter errors in complete JSON', () => {
    for (const target of [
      path.join(corpus, 'plugins/example/skills/case-0/SKILL.md'),
      path.join(corpus, 'plugins/example/commands/case-0.md'),
    ]) {
      const result = run(target);
      expect(result.status).toBe(1);
      expect(result.stderr).toBe('');
      const report = JSON.parse(result.stdout);
      expect(report.fatal ?? report.error).toContain('frontmatter');
    }
  });

  it('returns a JSON error and failure status for a missing path', () => {
    const target = path.join(fixture, 'missing');
    const result = run(target);
    expect(result.status).toBe(1);
    expect(result.stderr).toBe('');
    expect(JSON.parse(result.stdout)).toEqual({ error: `Path not found: ${target}` });
  });

  it('retains the authority notice and fatal detail in human-readable mode', () => {
    const result = run(path.join(corpus, 'plugins/example/skills/case-0/SKILL.md'), [], false);
    expect(result.status).toBe(1);
    expect(result.stdout).toContain('For authoritative validation');
    expect(result.stdout).toContain('FATAL: No YAML frontmatter found');
  });
});
