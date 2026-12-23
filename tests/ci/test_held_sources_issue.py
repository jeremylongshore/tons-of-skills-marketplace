"""Behaviour of scripts/ci/held-sources-issue.sh against a stub `gh`."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ci" / "held-sources-issue.sh"


def run(tmp_path: Path, count: str, names: str, existing: str = "") -> tuple[int, str]:
    log = tmp_path / "log"
    log.write_text("", encoding="utf-8")
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$2" = list ]; then printf "%s" "$EXISTING"; exit 0; fi\n'
        'printf "%s\\n" "$@" >> "$LOG"\n',
        encoding="utf-8",
    )
    gh.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "LOG": str(log),
        "EXISTING": existing,
        "GITHUB_REPOSITORY": "o/r",
        "RUN_URL": "https://example.test/run/1",
        "QUARANTINED": count,
        "QUARANTINED_SOURCES": names,
    }
    result = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)
    return result.returncode, log.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("count", "existing", "verb"),
    [("2", "", "create"), ("2", "7", "edit"), ("0", "7", "close")],
)
def test_picks_the_right_action(tmp_path: Path, count: str, existing: str, verb: str) -> None:
    code, log = run(tmp_path, count, "alpha,beta-2" if count != "0" else "", existing)
    assert code == 0
    assert log.splitlines()[:2] == ["issue", verb]
    if count != "0":
        assert "- `alpha`" in log and "- `beta-2`" in log


def test_nothing_held_and_no_issue_does_nothing(tmp_path: Path) -> None:
    assert run(tmp_path, "0", "") == (0, "")


def test_hostile_source_names_are_inert(tmp_path: Path) -> None:
    code, log = run(tmp_path, "1", "x`$(touch pwned)`@someone")
    assert code == 0
    assert "@someone" not in log and "$(" not in log
    assert not (tmp_path / "pwned").exists()


def test_rejects_a_non_numeric_count(tmp_path: Path) -> None:
    code, log = run(tmp_path, "1; x", "a")
    assert code != 0 and log == ""
