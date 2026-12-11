import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { scopeFor, sessionInstallCommand, terminalInstallCommand } from './install.js';
import { MARKETPLACE_SLUG } from '../utils/constants.js';

describe('install command strings', () => {
  it("maps this CLI's --global flag onto Claude Code's scope names", () => {
    expect(scopeFor({})).toBe('project');
    expect(scopeFor({ global: false })).toBe('project');
    expect(scopeFor({ global: true })).toBe('user');
  });

  it('prints the in-session command with no scope flag', () => {
    expect(sessionInstallCommand('git-commit-smart')).toBe(
      `/plugin install git-commit-smart@${MARKETPLACE_SLUG}`,
    );
  });

  it('prints the terminal command with --scope and a scope Claude Code accepts', () => {
    expect(terminalInstallCommand('git-commit-smart', 'user')).toBe(
      `claude plugin install git-commit-smart@${MARKETPLACE_SLUG} --scope user`,
    );
    expect(terminalInstallCommand('git-commit-smart', 'project')).toBe(
      `claude plugin install git-commit-smart@${MARKETPLACE_SLUG} --scope project`,
    );
  });

  // Claude Code has no --global or --project flag. Every command this file prints was built
  // with one or the other until this test existed.
  it('never prints a flag Claude Code does not have', () => {
    const source = readFileSync(fileURLToPath(new URL('./install.ts', import.meta.url)), 'utf8');
    const code = source
      .split('\n')
      .filter((line) => !/^\s*(\*|\/\/|\/\*)/.test(line))
      .join('\n');
    expect(code).not.toMatch(/--global|--project/);
    expect(code).not.toMatch(/\/plugin list/);
  });
});
