// The type and scope rules come from .github/.commit-rules.json through the
// same function the pull-request title check mirrors, so a subject accepted
// here is not rejected later in CI for its type or scope.
import { readFileSync } from 'node:fs';
import { checkTitle } from './scripts/ci/commit-rules.mjs';

const rules = JSON.parse(
  readFileSync(new URL('./.github/.commit-rules.json', import.meta.url), 'utf8'),
);

export default {
  extends: ['@commitlint/config-conventional'],
  plugins: [
    {
      rules: {
        'repository-commit-rules': ({ header }) => {
          const result = checkTitle(header, rules);
          return [result.ok, result.reason];
        },
      },
    },
  ],
  rules: {
    'type-enum': [2, 'always', rules.allowedTypes],
    'repository-commit-rules': [2, 'always'],
  },
};
