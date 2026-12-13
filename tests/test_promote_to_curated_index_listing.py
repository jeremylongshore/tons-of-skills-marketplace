"""One Git index listing per curated-mirror run must answer exactly what per-skill listings did.

`freshie/scripts/promote-to-curated.py` used to start one `git ls-files` process for every
promoted skill. Inside a build or a drift check it now lists the index once and answers each
skill from memory. These tests hold the two paths to the same answer, including for sibling
directories whose names share a prefix, and hold that nothing is kept between runs.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "freshie" / "scripts" / "promote-to-curated.py"
PNG = bytes.fromhex("89504e470d0a1a0a") + b"\x00\x00\x00\rIHDR" + bytes(16)

# Names chosen around "/" in sort order: "-" and "." sort before it, "0" directly after it.
SKILL_DIRS = ["foo", "foo-bar", "foo.bak", "foo0", "fooz", "other"]


@pytest.fixture
def pc():
    spec = importlib.util.spec_from_file_location("promote_to_curated_index_listing", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(root: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=root, check=True, capture_output=True)


@pytest.fixture
def repository(tmp_path: Path, pc) -> Path:
    root = tmp_path / "repository"
    skills = root / "plugins" / "testing" / "fixture" / "skills"
    for name in SKILL_DIRS:
        (skills / name / "references").mkdir(parents=True)
        (skills / name / "SKILL.md").write_text(f"# {name}\n", encoding="utf-8")
        (skills / name / "references" / "notes.md").write_text(f"notes for {name}\n", encoding="utf-8")
    (skills / "foo" / "diagram.png").write_bytes(PNG)
    (skills / "foo" / "scripts").mkdir()
    (skills / "foo" / "scripts" / "run.sh").write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
    git(root, "init", "--quiet")
    git(root, "add", "--all")
    # Written after staging, so it is on disk and not in the index.
    (skills / "foo" / "untracked.md").write_text("not staged\n", encoding="utf-8")
    pc.ROOT = root
    return root


def skill_dirs(root: Path) -> list[Path]:
    return [root / "plugins" / "testing" / "fixture" / "skills" / name for name in SKILL_DIRS]


def in_one_run(pc, function):
    return pc._one_index_listing_per_run(function)()


def test_a_shared_listing_answers_exactly_what_per_directory_listings_do(pc, repository: Path) -> None:
    directories = skill_dirs(repository)
    one_by_one = [pc.tracked_files(directory) for directory in directories]
    shared = in_one_run(pc, lambda: [pc.tracked_files(directory) for directory in directories])

    assert shared == one_by_one
    assert one_by_one[0] == ["SKILL.md", "references/notes.md", "scripts/run.sh"]
    for files in one_by_one[1:]:
        assert files == ["SKILL.md", "references/notes.md"]


def test_a_run_starts_one_git_process_however_many_skills_it_asks_about(pc, repository: Path) -> None:
    directories = skill_dirs(repository)
    real_run = subprocess.run
    with mock.patch.object(pc.subprocess, "run", side_effect=real_run) as spawned:
        in_one_run(pc, lambda: [pc.tracked_files(directory) for directory in directories])
        assert spawned.call_count == 1
        spawned.reset_mock()
        for directory in directories:
            pc.tracked_files(directory)
        assert spawned.call_count == len(directories)


def test_nothing_is_kept_between_runs(pc, repository: Path) -> None:
    foo = skill_dirs(repository)[0]
    before = in_one_run(pc, lambda: pc.tracked_files(foo))
    assert (pc._RUN_LISTING, pc._RUN_LISTING_ACTIVE) == (None, False)

    git(repository, "add", "plugins/testing/fixture/skills/foo/untracked.md")
    after = in_one_run(pc, lambda: pc.tracked_files(foo))

    assert "untracked.md" not in before
    assert after == sorted([*before, "untracked.md"])


def test_a_failing_run_still_clears_the_listing(pc, repository: Path) -> None:
    def fails():
        pc.tracked_files(skill_dirs(repository)[0])
        raise RuntimeError("stop")

    with pytest.raises(RuntimeError, match="stop"):
        in_one_run(pc, fails)
    assert (pc._RUN_LISTING, pc._RUN_LISTING_ACTIVE) == (None, False)


def test_an_unreadable_index_is_an_error_inside_a_run_as_it_is_outside(pc, tmp_path: Path) -> None:
    pc.ROOT = tmp_path / "not-a-repository"
    skill = pc.ROOT / "plugins" / "testing" / "fixture" / "skills" / "foo"
    skill.mkdir(parents=True)
    with mock.patch.dict("os.environ", {"GIT_CEILING_DIRECTORIES": str(tmp_path)}):
        with pytest.raises(pc.ContentInspectionError, match="cannot enumerate tracked files below"):
            pc.tracked_files(skill)
        with pytest.raises(pc.ContentInspectionError, match="cannot enumerate tracked files below"):
            in_one_run(pc, lambda: pc.tracked_files(skill))


def test_build_and_check_each_run_with_one_listing(pc) -> None:
    for function in (pc.build, pc.check):
        assert hasattr(function, "__wrapped__"), function.__name__
    assert (pc.build.__name__, pc.check.__name__) == ("build", "check")


def test_the_two_paths_agree_on_a_sample_of_the_real_curated_cohort(pc) -> None:
    manifest = json.loads((REPO / "skills" / ".curated" / "MANIFEST.json").read_text(encoding="utf-8"))
    entries = manifest["skills"]
    sample = [REPO / entry["source_path"] for entry in entries[:: max(1, len(entries) // 40)]]
    assert len(sample) >= 30

    one_by_one = [pc.tracked_files(directory) for directory in sample]
    shared = in_one_run(pc, lambda: [pc.tracked_files(directory) for directory in sample])

    assert shared == one_by_one
    assert all("SKILL.md" in files for files in shared)
