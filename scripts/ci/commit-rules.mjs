/**
 * The commit-subject contract, in one place.
 *
 * .github/.commit-rules.json is the data. This is the logic. The local
 * commit-msg hook (commitlint.config.mjs) and `pnpm run check:changed --title`
 * call it, so a subject that passes here passes the `commit-scope-check` job,
 * which applies the same rules to the pull request title. That job still has
 * its own inline copy; commit-rules.test.mjs fails if the two drift apart.
 */
export const TITLE = /^(?<type>[a-z]+)(?:\((?<scope>[^)]+)\))?(?:!)?: (?<subject>[^\r\n]+)$/;

export function checkTitle(title, rules) {
  const text = String(title ?? '').trim();
  const match = text.match(TITLE);
  if (!match) {
    return {
      ok: false,
      reason:
        `not a Conventional Commit. Expected "type(scope): subject". ` +
        `Allowed types: ${rules.allowedTypes.join(', ')}`,
    };
  }
  const { type, scope, subject } = match.groups;
  if (!rules.allowedTypes.includes(type)) {
    return {
      ok: false,
      reason: `type "${type}" is not allowed. Allowed: ${rules.allowedTypes.join(', ')}`,
    };
  }
  if (scope) {
    const patterns = (rules.allowedScopePatterns ?? []).map((source) => new RegExp(source));
    if (!rules.allowedScopes.includes(scope) && !patterns.some((re) => re.test(scope))) {
      return {
        ok: false,
        reason:
          `scope "${scope}" is not a registered area. Use a registered scope, drop the scope, ` +
          `or add it to .github/.commit-rules.json in the same change.`,
      };
    }
  } else if (rules.scopeOptional === false) {
    return { ok: false, reason: 'a scope is required by .github/.commit-rules.json' };
  }
  const min = rules.subjectMinLength ?? 1;
  if (subject.trim().length < min) {
    return { ok: false, reason: `subject is too short (minimum ${min} characters)` };
  }
  return { ok: true, type, scope: scope ?? null, subject };
}
