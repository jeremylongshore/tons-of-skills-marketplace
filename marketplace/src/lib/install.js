// One source for every install command the site prints.
//
// Verified 2026-12-11 against the Claude Code plugin documentation
// (code.claude.com/docs/en/plugins/install, .../cli-reference) and the local
// CLI 2.1.345. Scopes are user (default), project and local; there are no
// --global or --project flags.
//
// The install target is the legacy repository slug on purpose: it is the one
// printed in the CLI and in every README, and GitHub redirects it to the
// canonical repository. Renaming it here would fork the instructions.

export const MARKETPLACE_REPO = 'jeremylongshore/claude-code-plugins';
export const MARKETPLACE_ID = 'claude-code-plugins-plus';
export const SOURCE_REPO_URL = 'https://github.com/jeremylongshore/tons-of-skills-marketplace';

/** @typedef {'session' | 'terminal'} InstallSurface */

const PLUGIN_NAME = /^[a-z0-9][a-z0-9._-]{0,99}$/;

/** @param {string} name */
function assertPluginName(name) {
  if (!PLUGIN_NAME.test(name)) throw new Error(`install: not a plugin name: ${JSON.stringify(name)}`);
  return name;
}

/** @param {InstallSurface} surface */
const prefix = (surface) => (surface === 'session' ? '/plugin' : 'claude plugin');

/**
 * Run once per user; every later install reuses it.
 * @param {InstallSurface} [surface]
 */
export function addMarketplaceCommand(surface = 'session') {
  return `${prefix(surface)} marketplace add ${MARKETPLACE_REPO}`;
}

/**
 * @param {string} plugin
 * @param {InstallSurface} [surface]
 */
export function installCommand(plugin, surface = 'session') {
  return `${prefix(surface)} install ${assertPluginName(plugin)}@${MARKETPLACE_ID}`;
}

/**
 * @param {string} plugin
 * @param {InstallSurface} [surface]
 */
export function uninstallCommand(plugin, surface = 'session') {
  return `${prefix(surface)} uninstall ${assertPluginName(plugin)}@${MARKETPLACE_ID}`;
}

/** Terminal only: lists installed plugins with version, scope and status. */
export const LIST_COMMAND = 'claude plugin list';
/** In a session: applies a newly installed plugin without restarting. */
export const RELOAD_COMMAND = '/reload-plugins';

/**
 * How a skill inside an installed plugin is invoked by name.
 * @param {string} plugin
 * @param {string} skill
 */
export function skillInvocation(plugin, skill) {
  return `/${assertPluginName(plugin)}:${skill}`;
}
