"""Pin the scope of .gitleaksignore.

Every suppression must be an exact, commit-bound Gitleaks fingerprint
(<40-hex commit>:<path>:<rule>:<line>), so no path, rule or value blanket
can slip in. The historical administrator-credential finding was a real
incident. The owner confirmed on 2026-12-29 that the credential is dead, so its
one exact fingerprint is allowed; anything else from that commit is not.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IGNORE = ROOT / ".gitleaksignore"
FINGERPRINT = re.compile(r"^[0-9a-f]{40}:[^:*?\s]+:[a-z0-9-]+:[0-9]+$")
# Real credential incident, closed: only this one finding may be suppressed.
INCIDENT_COMMIT = "6efe20ade03978bc6dbde430738f294841b630cf"
INCIDENT_FINGERPRINT = f"{INCIDENT_COMMIT}:CREDENTIAL-MIGRATION-READY.md:generic-api-key:94"


def entries():
    for raw in IGNORE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            yield line


class GitleaksIgnoreScope(unittest.TestCase):
    def test_every_entry_is_an_exact_commit_bound_fingerprint(self):
        bad = [line for line in entries() if not FINGERPRINT.match(line)]
        self.assertEqual(bad, [], f"non-fingerprint suppressions: {bad}")

    def test_entries_are_unique(self):
        lines = list(entries())
        self.assertEqual(len(lines), len(set(lines)), "duplicate suppressions")

    def test_only_the_adjudicated_incident_finding_is_suppressed(self):
        found = [line for line in entries() if line.startswith(INCIDENT_COMMIT[:10])]
        self.assertEqual(found, [INCIDENT_FINGERPRINT])

    def test_every_entry_has_a_reason_comment_above_its_block(self):
        lines = IGNORE.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if not line.strip() or line.startswith("#"):
                continue
            j = i
            while j > 0 and lines[j - 1].strip() and not lines[j - 1].startswith("#"):
                j -= 1  # skip back over the entries of this block
            header = []
            while j > 0 and lines[j - 1].startswith("#"):
                j -= 1
                header.append(lines[j])  # the whole comment block above it
            self.assertTrue(
                any(h.startswith("# reason:") for h in header),
                f"entry on line {i + 1} has no '# reason:' header",
            )


if __name__ == "__main__":
    unittest.main()
