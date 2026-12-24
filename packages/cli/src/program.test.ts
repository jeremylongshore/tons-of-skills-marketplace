import { afterEach, describe, expect, test, vi } from 'vitest';
import { buildProgram } from './program.js';

describe('ccpi CLI program', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test('search fails with a website link instead of reporting success', async () => {
    const stderr = vi.spyOn(console, 'error').mockImplementation(() => {});
    const stdout = vi.spyOn(console, 'log').mockImplementation(() => {});
    const exit = vi.spyOn(process, 'exit').mockImplementation((() => undefined) as never);

    await buildProgram().parseAsync(['node', 'ccpi', 'search', 'terraform']);

    expect(exit).toHaveBeenCalledWith(1);
    expect(stdout).not.toHaveBeenCalled();
    expect(stderr.mock.calls.flat().join('\n')).toContain('https://tonsofskills.com/explore/');
  });

  test('buildProgram registers expected commands', () => {
    const program = buildProgram();
    const commandNames = program.commands.map((cmd) => cmd.name());
    const skills = program.commands.find((cmd) => cmd.name() === 'skills');

    expect(program.name()).toBe('ccpi');
    expect(commandNames).toEqual([
      'skills',
      'install',
      'upgrade',
      'list',
      'doctor',
      'search',
      'validate',
      'marketplace',
      'marketplace-add',
      'marketplace-remove',
    ]);
    expect(skills?.commands.map((cmd) => cmd.name())).toEqual([
      'list-harnesses',
      'doctor',
      'install',
    ]);
    for (const command of skills?.commands ?? []) {
      expect(command).toHaveProperty('_actionHandler', expect.any(Function));
      expect(command.commands).toEqual([]);
    }
  });
});
