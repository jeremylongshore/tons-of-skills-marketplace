import { test } from 'node:test';
import { deepEqual, equal, match, ok, throws } from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import {
  checkMirrorDisposition,
  compare,
  skillPath,
  validateBaseline,
  validateMetrics,
} from './check-structural-ratchet.mjs';

const digest = (members) => createHash('sha256').update(members.join('\n')).digest('hex');
const baselineOf = (members = [], sections = []) => ({
  schema_version: '4.1.0',
  classes: {
    first_party_missing_required_frontmatter: {
      count: members.length,
      set_sha256: digest(members),
      members,
    },
    first_party_missing_required_sections: {
      count: sections.length,
      set_sha256: digest(sections),
      members: sections,
    },
  },
});
const currentOf = (members = [], sections = []) => ({
  schema_version: '4.1.0',
  first_party_missing_required_frontmatter: members,
  first_party_missing_required_sections: sections,
  mirror_missing_required_frontmatter: [],
  mirror_missing_required_sections: [],
});

test('the achieved zero first-party target passes', () => {
  deepEqual(compare(baselineOf([]), currentOf([])), []);
});

test('growth and an equal-count swap fail', () => {
  const growth = compare(baselineOf([]), currentOf(['a/SKILL.md::tags']));
  equal(growth.length, 2);
  match(growth[0], /count grew 0 → 1/);
  const swap = compare(baselineOf(['a/SKILL.md::tags']), currentOf(['b/SKILL.md::tags']));
  ok(swap.some((failure) => /zero target may not be raised/.test(failure)));
  ok(swap.some((failure) => /swap is new debt/.test(failure)));
});

test('schema drift and a corrupt baseline fail closed', () => {
  const baseline = baselineOf([]);
  baseline.classes.first_party_missing_required_frontmatter.set_sha256 = '0'.repeat(64);
  ok(validateBaseline(baseline).some((failure) => /set_sha256/.test(failure)));
  ok(
    compare(baselineOf([]), { ...currentOf([]), schema_version: '4.2.0' }).some((failure) =>
      /schema version changed/.test(failure),
    ),
  );
});

test('removing the required class or current metric cannot disable the gate', () => {
  const baseline = baselineOf([]);
  delete baseline.classes.first_party_missing_required_frontmatter;
  ok(validateBaseline(baseline).some((failure) => /missing required class/.test(failure)));
  ok(
    compare(baselineOf([]), { schema_version: '4.1.0' }).some((failure) =>
      /current validator metrics must be an array/.test(failure),
    ),
  );
});

test('every mirror record resolves to one quarantined ledger row', () => {
  const members = ['a/SKILL.md::tags', 'a/SKILL.md::version', 'b/SKILL.md::author'];
  const ledger = {
    artifacts: [
      { path: 'a/SKILL.md', disposition: 'QUARANTINE' },
      { path: 'b/SKILL.md', disposition: 'QUARANTINE' },
    ],
  };
  deepEqual(checkMirrorDisposition(members, ledger), {
    failures: [],
    paths: ['a/SKILL.md', 'b/SKILL.md'],
  });
});

test('missing and publishable mirror ledger rows fail', () => {
  const result = checkMirrorDisposition(['a/SKILL.md::tags', 'b/SKILL.md::version'], {
    artifacts: [{ path: 'a/SKILL.md', disposition: 'CERTIFY-PENDING-EVIDENCE' }],
  });
  equal(result.failures.length, 2);
  match(result.failures[0], /must be QUARANTINE/);
  match(result.failures[1], /absent from the disposition ledger/);
});

test('validator members require a non-empty path and field suffix', () => {
  equal(skillPath('a/SKILL.md::tags'), 'a/SKILL.md');
  for (const malformed of ['', '::tags', 'a/SKILL.md', 'a/SKILL.md::']) {
    throws(() => skillPath(malformed), /malformed validator member/);
  }
});

test('the live baseline carries count, set hash, and members with no waiver mechanism', () => {
  const baseline = JSON.parse(
    readFileSync(new URL('./structural-ratchet-baseline.json', import.meta.url), 'utf8'),
  );
  deepEqual(validateBaseline(baseline), []);
  const source = readFileSync(new URL('./check-structural-ratchet.mjs', import.meta.url), 'utf8');
  ok(!/allowlist\.txt|waiver.*\.txt|WAIVERS\s*=/.test(source));
});

test('body-section debt cannot grow, swap, disappear from metrics or raise its zero baseline', () => {
  const member = 'owned/SKILL.md::## Examples';
  const growth = compare(baselineOf(), currentOf([], [member]));
  ok(growth.some((failure) => /first_party_missing_required_sections: count grew/.test(failure)));
  ok(growth.some((failure) => /swap is new debt/.test(failure)));
  const raised = compare(baselineOf([], [member]), currentOf([], ['other/SKILL.md::## Output']));
  ok(raised.some((failure) => /zero target may not be raised/.test(failure)));
  ok(raised.some((failure) => /swap is new debt/.test(failure)));
  const baseline = baselineOf();
  delete baseline.classes.first_party_missing_required_sections;
  ok(
    validateBaseline(baseline).some((failure) =>
      /missing required class first_party_missing_required_sections/.test(failure),
    ),
  );
  const current = currentOf();
  delete current.first_party_missing_required_sections;
  ok(
    compare(baselineOf(), current).some((failure) =>
      /first_party_missing_required_sections: current validator metrics must be an array/.test(
        failure,
      ),
    ),
  );
});

test('mirror section metrics cannot vanish or carry malformed findings', () => {
  const current = currentOf();
  delete current.mirror_missing_required_sections;
  ok(validateMetrics(current).some((failure) => /mirror_missing_required_sections/.test(failure)));
  for (const member of [null, 4, {}, 'missing suffix']) {
    const invalid = { ...currentOf(), mirror_missing_required_sections: [member] };
    ok(validateMetrics(invalid).some((failure) => /malformed validator member/.test(failure)));
  }
});

test('body-only mirror debt still requires quarantine', () => {
  const result = checkMirrorDisposition(['mirror/SKILL.md::## Examples'], {
    artifacts: [{ path: 'mirror/SKILL.md', disposition: 'CERTIFY-UPSTREAM' }],
  });
  equal(result.failures.length, 1);
  match(result.failures[0], /must be QUARANTINE/);
});

test('an absent metrics schema cannot be written as a new zero baseline', () => {
  const current = currentOf();
  delete current.schema_version;
  ok(validateMetrics(current).some((failure) => /declare a string schema_version/.test(failure)));
});
