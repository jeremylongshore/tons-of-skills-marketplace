"""The validator's --jobs flag must never change a result.

`scripts/validate-skills-schema.py --jobs N` spreads per-skill validation over
forked worker processes. These tests hold the contract that makes that safe:
identical bytes on stdout and stderr and the same exit code for any job count,
results in input order, a silent fall back to the plain loop where workers
cannot be used, and a loud failure when a worker dies.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import textwrap
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate-skills-schema.py"
MODULE_NAME = "validator_parallel_jobs_under_test"

GOOD = textwrap.dedent(
    """\
    ---
    name: {name}
    description: |
      Summarise a fixture. Use when checking the validator. Trigger with "check {name}".
    allowed-tools: Read, Glob
    version: 1.0.0
    author: Fixture Author <fixture@example.com>
    license: MIT
    compatibility: Designed for Claude Code
    tags: [fixture, testing]
    ---

    # {name}

    ## Overview

    Fixture skill number {index}.

    ## Instructions

    1. Read the input.
    2. Report what was read.

    ## Output

    A short report.
    """
)
MISSING_FIELDS = "---\nname: {name}\ndescription: Too short.\n---\n\n# {name}\n\nNo sections here.\n"
NO_FRONTMATTER = "# {name}\n\nThis file has no frontmatter at all.\n"
BROKEN_YAML = "---\nname: {name}\ndescription: [unterminated\n---\n\n# {name}\n"


def write_corpus(root: Path, templates: list[str]) -> Path:
    for index in range(18):
        name = f"fixture-skill-{index:02d}"
        skill = root / "plugins" / "testing" / f"fixture-plugin-{index % 3}" / "skills" / name / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(templates[index % len(templates)].format(name=name, index=index), encoding="utf-8")
    return root


@pytest.fixture(scope="module")
def corpus(tmp_path_factory) -> Path:
    """Clean, failing and unparseable skills, interleaved so every worker sees each kind."""
    return write_corpus(
        tmp_path_factory.mktemp("parallel-jobs-corpus"),
        [GOOD, MISSING_FIELDS, GOOD, NO_FRONTMATTER, GOOD, BROKEN_YAML],
    )


@pytest.fixture(scope="module")
def parseable_corpus(tmp_path_factory) -> Path:
    """No unparseable skill: --structural-metrics refuses a corpus that has one, by design."""
    return write_corpus(tmp_path_factory.mktemp("parallel-jobs-parseable"), [GOOD, MISSING_FIELDS, GOOD])


def run_validator(corpus: Path, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), *arguments, "--repo-root", str(corpus)],
        cwd=corpus,
        capture_output=True,
        text=True,
        check=False,
        # One hash seed for every run: the comparison is between job counts, nothing else.
        env={**os.environ, "PYTHONHASHSEED": "0", "CI": "", "GITHUB_ACTIONS": ""},
    )


@pytest.mark.parametrize(
    "mode",
    [
        ("--marketplace", "--skills-only", "--json"),
        ("--marketplace", "--skills-only", "--verbose"),
        ("--standard", "--skills-only"),
    ],
    ids=["json", "verbose-text", "standard-text"],
)
def test_output_is_identical_for_any_job_count(corpus: Path, mode: tuple[str, ...]) -> None:
    assert_same_for_any_job_count(corpus, mode)


def test_structural_metrics_are_identical_for_any_job_count(parseable_corpus: Path) -> None:
    serial = assert_same_for_any_job_count(parseable_corpus, ("--structural-metrics",))
    metrics = json.loads(serial.stdout)
    assert metrics["first_party_missing_required_sections"], "the fixture produced no structural finding"


def test_structural_metrics_refuse_an_unparseable_skill_for_any_job_count(corpus: Path) -> None:
    for jobs in ("1", "3"):
        result = run_validator(corpus, "--structural-metrics", "--jobs", jobs)
        assert result.returncode != 0, jobs
        assert result.stdout == "", jobs
        assert "structural metrics incomplete for plugins/testing/fixture-plugin-0/" in result.stderr, jobs


def assert_same_for_any_job_count(corpus: Path, mode: tuple[str, ...]) -> subprocess.CompletedProcess:
    serial = run_validator(corpus, *mode, "--jobs", "1")
    assert serial.stdout, serial.stderr
    for jobs in ("2", "5", "0"):
        parallel = run_validator(corpus, *mode, "--jobs", jobs)
        assert parallel.returncode == serial.returncode, (jobs, parallel.stderr)
        assert parallel.stdout == serial.stdout, jobs
        assert parallel.stderr == serial.stderr, jobs
    default = run_validator(corpus, *mode)
    assert (default.returncode, default.stdout, default.stderr) == (serial.returncode, serial.stdout, serial.stderr)
    return serial


def test_the_fixture_corpus_exercises_differently_graded_and_fatal_skills(corpus: Path) -> None:
    output = json.loads(run_validator(corpus, "--marketplace", "--skills-only", "--json", "--jobs", "3").stdout)
    rows = [row for row in output if "path" in row]  # the last entry is the kernel comparison block
    assert len(rows) == 18
    # Input order is the corpus resolver's: sorted by path, so plugin directory first.
    in_order = [Path(row["path"]).parent.name for row in rows]
    assert in_order == sorted(in_order, key=lambda name: (int(name[-2:]) % 3, name))
    graded = [row for row in rows if "fatal" not in row]
    assert len({row["errors"] for row in graded}) > 1, "every graded fixture skill has the same error count"
    assert len({row["grade"] for row in graded}) > 1, "every graded fixture skill has the same grade"
    assert any("fatal" in row for row in rows), "no fatal skill in the fixture"


def test_a_negative_job_count_is_refused(corpus: Path) -> None:
    result = run_validator(corpus, "--marketplace", "--skills-only", "--json", "--jobs", "-2")
    assert result.returncode == 1
    assert "--jobs must be 0 (automatic) or a positive integer" in result.stderr
    assert result.stdout == ""


def load_validator(register: bool):
    spec = importlib.util.spec_from_file_location(MODULE_NAME, VALIDATOR)
    module = importlib.util.module_from_spec(spec)
    if register:
        sys.modules[MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def validator():
    module = load_validator(register=True)
    try:
        yield module
    finally:
        sys.modules.pop(MODULE_NAME, None)


def skill_paths(corpus: Path) -> list[Path]:
    return sorted(corpus.glob("plugins/*/*/skills/*/SKILL.md"))


def tag_with_process(module) -> None:
    original = module.validate_skill

    def tagged(path, tier=module.TIER_STANDARD):
        return {**original(path, tier), "_pid": os.getpid(), "_path": str(path)}

    module.validate_skill = tagged


@pytest.mark.skipif(not hasattr(os, "fork"), reason="worker processes need fork")
def test_more_than_one_job_really_uses_worker_processes_and_keeps_input_order(validator, corpus: Path) -> None:
    paths = skill_paths(corpus)
    expected = [validator.validate_skill(path, validator.TIER_MARKETPLACE) for path in paths]
    tag_with_process(validator)

    results = list(validator.iter_skill_results(paths, validator.TIER_MARKETPLACE, jobs=3))

    assert [result["_path"] for result in results] == [str(path) for path in paths]
    workers = {result["_pid"] for result in results}
    assert os.getpid() not in workers
    assert len(workers) > 1
    stripped = [{key: value for key, value in result.items() if not key.startswith("_")} for result in results]
    assert json.dumps(stripped, sort_keys=True, default=str) == json.dumps(expected, sort_keys=True, default=str)
    assert validator._PARALLEL_WORK is None


def test_one_job_stays_in_this_process(validator, corpus: Path) -> None:
    tag_with_process(validator)
    results = list(validator.iter_skill_results(skill_paths(corpus), validator.TIER_MARKETPLACE, jobs=1))
    assert {result["_pid"] for result in results} == {os.getpid()}


def test_a_module_that_workers_could_not_find_by_name_uses_the_plain_loop(corpus: Path) -> None:
    # freshie/scripts/promote-to-curated.py loads the validator this way: never registered.
    module = load_validator(register=False)
    tag_with_process(module)
    results = list(module.iter_skill_results(skill_paths(corpus), module.TIER_MARKETPLACE, jobs=4))
    assert len(results) == 18
    assert {result["_pid"] for result in results} == {os.getpid()}


@pytest.mark.skipif(not hasattr(os, "fork"), reason="worker processes need fork")
def test_a_worker_that_dies_fails_the_run_instead_of_dropping_a_skill(validator, corpus: Path) -> None:
    paths = skill_paths(corpus)
    original = validator.validate_skill

    def dies_on_one(path, tier=validator.TIER_STANDARD):
        if path == paths[7]:
            os._exit(3)
        return original(path, tier)

    validator.validate_skill = dies_on_one
    with pytest.raises(BrokenProcessPool):
        list(validator.iter_skill_results(paths, validator.TIER_MARKETPLACE, jobs=3))
    assert validator._PARALLEL_WORK is None


def test_automatic_job_count_is_bounded(validator) -> None:
    assert 1 <= validator.resolve_jobs(0) <= validator.MAX_AUTO_JOBS
    assert validator.resolve_jobs(6) == 6
    with pytest.raises(ValueError):
        validator.resolve_jobs(-1)
