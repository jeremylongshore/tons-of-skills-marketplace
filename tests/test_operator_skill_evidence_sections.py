"""Every operator SKILL.md states its tests, eval spec, live proof and behavioural-eval status.

The build method (000-docs/844-DR-buildplan/849 and 850) requires one short `## Tests and evidence`
section just before `## Resources`. This test keeps that section honest: every link must resolve,
every stated test count must equal the tests in the linked file, and every stated eval-case count
must equal the cases in the skill's eval-spec.yaml. A pack joins by being listed in OPERATOR_PACKS.
"""

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OPERATOR_PACKS = ("mistral-pack", "langfuse-pack", "granola-pack", "exa-pack", "firecrawl-pack", "twinmind-pack")
BLOB = "https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/"
OTHER_HOSTS = ("https://www.dolthub.com/repositories/jeremylongshore/freshie-inventory",)
HEADING = "## Tests and evidence"
LABELS = ("**Offline tests:**", "**Eval spec:**", "**Live proof:**", "**Behavioural evals:**")
MAX_LINES = 12
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
TEST_COUNT = re.compile(r"\]\(" + re.escape(BLOB) + r"(tests/[\w./-]+\.py)\) \((\d+) tests?\b")
EVAL_COUNT = re.compile(r"(\d+) cases \((\d+) should trigger, (\d+) should not\)")


def skill_files():
    files = []
    for pack in OPERATOR_PACKS:
        files.extend(sorted((ROOT / "plugins/saas-packs" / pack / "skills").glob("*/SKILL.md")))
    return files


def section_of(text):
    """Return the section body, or None when the heading is absent or not unique."""
    if text.count("\n" + HEADING + "\n") != 1:
        return None
    body = text.split("\n" + HEADING + "\n", 1)[1]
    return body.split("\n## ", 1)[0]


def broken_links(section, skill_dir):
    broken = []
    for target in LINK.findall(section):
        target = target.split("#", 1)[0]
        if target.startswith(BLOB):
            if not (ROOT / target[len(BLOB) :]).is_file():
                broken.append(target)
        elif target.startswith(("http://", "https://")):
            if not target.startswith(OTHER_HOSTS):
                broken.append(target)
        elif not (skill_dir / target).resolve().is_file():
            broken.append(target)
    return broken


def count_tests(path):
    return len(re.findall(r"^\s*def test_", path.read_text(), re.M))


class OperatorSkillEvidenceSectionTests(unittest.TestCase):
    def test_every_operator_pack_has_skills(self):
        for pack in OPERATOR_PACKS:
            with self.subTest(pack=pack):
                self.assertTrue(list((ROOT / "plugins/saas-packs" / pack / "skills").glob("*/SKILL.md")))

    def test_section_is_present_placed_and_short(self):
        for path in skill_files():
            with self.subTest(skill=path.parent.name):
                text = path.read_text()
                section = section_of(text)
                self.assertIsNotNone(section, "missing or duplicated section")
                after = text.split("\n" + HEADING + "\n", 1)[1]
                self.assertTrue(after.startswith(section + "\n## Resources\n"), "must sit just before ## Resources")
                lines = [line for line in section.splitlines() if line.strip()]
                self.assertLessEqual(len(lines), MAX_LINES)
                bullets = [line for line in lines if line.startswith("- ")]
                self.assertEqual(len(bullets), len(LABELS))
                for bullet, label in zip(bullets, LABELS):
                    self.assertTrue(bullet.startswith("- " + label + " "), bullet[:40])

    def test_every_link_resolves(self):
        for path in skill_files():
            with self.subTest(skill=path.parent.name):
                section = section_of(path.read_text()) or ""
                self.assertEqual(broken_links(section, path.parent), [])

    def test_stated_test_counts_match_the_linked_files(self):
        for path in skill_files():
            with self.subTest(skill=path.parent.name):
                section = section_of(path.read_text()) or ""
                stated = TEST_COUNT.findall(section)
                self.assertTrue(stated, "the offline-tests row must link at least one test file with its count")
                for rel, number in stated:
                    self.assertEqual(count_tests(ROOT / rel), int(number), rel)

    def test_stated_eval_case_counts_match_the_eval_spec(self):
        for path in skill_files():
            with self.subTest(skill=path.parent.name):
                section = section_of(path.read_text()) or ""
                match = EVAL_COUNT.search(section)
                self.assertIsNotNone(match)
                cases = yaml.safe_load((path.parent / "eval-spec.yaml").read_text())["test_cases"]
                trigger = sum(case.get("trigger_expectation") == "should_trigger" for case in cases)
                self.assertEqual(tuple(int(n) for n in match.groups()), (len(cases), trigger, len(cases) - trigger))

    def test_checker_rejects_a_broken_link(self):
        skill_dir = skill_files()[0].parent
        section = f"[a](missing-file.md) [b]({BLOB}tests/no_such_test.py) [c](https://example.org/x)"
        self.assertEqual(len(broken_links(section, skill_dir)), 3)


if __name__ == "__main__":
    unittest.main()
