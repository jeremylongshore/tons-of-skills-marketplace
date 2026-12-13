// Plain, checkable facts about one plugin, read from the repository at build
// time. Nothing here is a score or a judgement: each value is either declared
// by the plugin, or counted from its files. A missing value is reported as
// missing, never filled with a default.
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { SOURCE_REPO_URL } from './install.js';
import { toolFamilies, toolFamilyLabel } from '../../scripts/search-projection.mjs';

const REPO_ROOT = join(process.cwd(), '..');

export interface PluginFacts {
  version: string | null;
  license: string | null;
  /** True when a LICENSE file ships in the plugin directory. */
  licenseFile: boolean;
  /** Where the files are maintained. */
  origin: { kind: 'first-party' } | { kind: 'mirror'; repo: string; lastSync: string | null };
  /** Link to the files this site installs from. */
  sourceUrl: string | null;
  installs: Array<{ label: string; count: number }>;
  /** Tool families the plugin's skills ask to use, most requested first. */
  tools: string[];
}

function readJson(path: string): any {
  try {
    return JSON.parse(readFileSync(path, 'utf8'));
  } catch {
    return null;
  }
}

function countFiles(dir: string, test: (name: string) => boolean): number {
  try {
    return readdirSync(dir, { withFileTypes: true }).filter((entry) => entry.isFile() && test(entry.name)).length;
  } catch {
    return 0;
  }
}

function plural(count: number, one: string, many: string): string {
  return count === 1 ? one : many;
}

export function pluginFacts(plugin: any, skills: Array<{ allowedTools?: string[] }>): PluginFacts {
  const relative = typeof plugin.source === 'string' ? plugin.source.replace(/^\.\//, '') : null;
  const dir = relative && !relative.includes('..') ? join(REPO_ROOT, relative) : null;
  const manifest = dir ? readJson(join(dir, '.claude-plugin', 'plugin.json')) : null;
  const mirror = dir ? readJson(join(dir, '.source.json')) : null;

  const license = [plugin.license, manifest?.license, mirror?.license].find(
    (value) => typeof value === 'string' && value.trim().length > 0,
  );
  const licenseFile = Boolean(dir) && ['LICENSE', 'LICENSE.md', 'LICENSE.txt'].some((name) => existsSync(join(dir!, name)));

  const installs: PluginFacts['installs'] = [];
  const push = (count: number, one: string, many: string) => {
    if (count > 0) installs.push({ label: plural(count, one, many), count });
  };
  push(skills.length, 'skill', 'skills');
  if (dir) {
    push(countFiles(join(dir, 'commands'), (name) => name.endsWith('.md')), 'command', 'commands');
    push(countFiles(join(dir, 'agents'), (name) => name.endsWith('.md')), 'agent', 'agents');
    const hooks = readJson(join(dir, 'hooks', 'hooks.json'))?.hooks ?? manifest?.hooks;
    if (hooks && typeof hooks === 'object') push(Object.keys(hooks).length, 'hook event', 'hook events');
    const servers = readJson(join(dir, '.mcp.json'))?.mcpServers ?? manifest?.mcpServers;
    if (servers && typeof servers === 'object') push(Object.keys(servers).length, 'MCP server', 'MCP servers');
  }

  const requested = new Map<string, number>();
  for (const skill of skills) {
    for (const family of toolFamilies(skill.allowedTools ?? [])) {
      requested.set(family, (requested.get(family) ?? 0) + 1);
    }
  }
  const tools = [...requested.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([family]) => toolFamilyLabel(family));

  const mirrorRepo = typeof mirror?.synced_from?.repo === 'string' ? mirror.synced_from.repo : null;

  return {
    version: typeof plugin.version === 'string' ? plugin.version : null,
    license: license ? String(license).trim() : null,
    licenseFile,
    origin: mirrorRepo
      ? { kind: 'mirror', repo: mirrorRepo, lastSync: typeof mirror.last_sync === 'string' ? mirror.last_sync.slice(0, 10) : null }
      : { kind: 'first-party' },
    sourceUrl: relative && dir ? `${SOURCE_REPO_URL}/tree/main/${relative}` : null,
    installs,
    tools,
  };
}
