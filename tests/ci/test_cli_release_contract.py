"""Regression checks for the ccpi CLI test and release workflows.

Two defects shaped these checks. The CLI's filtered install also installs the
repository root's devDependencies, so every CLI job natively built
better-sqlite3 for @intentsolutions/jrig-cli, which the CLI never loads; on
Windows that needed a pinned node-gyp while the runner used Node 20. And the
publish job ran a bare ``npm publish``, so a pre-release tag such as
cli-v3.1.0-beta.1 would have become the ``latest`` dist-tag for every user.

A third: the publish job ran ``npm publish`` first and created the GitHub
release afterwards. An npm version can never be reused, so a release step that
failed after it left a published package with no source release. The release is
now created and read back before the registry is touched.
"""

import re
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CLI_TEST = REPO_ROOT / ".github" / "workflows" / "cli-test.yml"
CLI_PUBLISH = REPO_ROOT / ".github" / "workflows" / "cli-publish.yml"
CLI_INSTALL = re.compile(r"pnpm install [^\n]*--filter '@intentsolutionsio/ccpi\.\.\.'")


def _steps(path: Path):
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    for job in workflow["jobs"].values():
        yield from job.get("steps", [])


def test_every_cli_install_skips_dependency_install_scripts() -> None:
    installs = []
    for path in (CLI_TEST, CLI_PUBLISH):
        for step in _steps(path):
            for match in CLI_INSTALL.finditer(step.get("run", "")):
                installs.append((path.name, match.group(0)))
    # Known sites: cli-test matrix + Deno, cli-publish quality gate + publish.
    # A lower bound, not an exact count: a new install step is allowed, and each
    # one is checked below. It still fails if the pattern stops matching.
    assert len(installs) >= 4, installs
    for name, command in installs:
        assert "--ignore-scripts" in command, f"{name}: {command}"
        assert "--frozen-lockfile" in command, f"{name}: {command}"


def test_cli_tests_no_longer_pin_node_gyp() -> None:
    assert "node-gyp@" not in CLI_TEST.read_text(encoding="utf-8")


def _publish_run() -> str:
    step = next(s for s in _steps(CLI_PUBLISH) if s.get("name") == "Publish to npm (with provenance)")
    return step["run"]


def _dist_tag_for(version: str) -> str:
    """Execute the workflow's own dist-tag selection for one version."""
    run = _publish_run()
    selection = run[run.index("case") : run.index("esac") + len("esac")]
    script = f'VERSION="{version}"\n{selection}\nprintf "%s" "$DIST_TAG"'
    return subprocess.run(
        ["bash", "-euo", "pipefail", "-c", script], check=True, capture_output=True, text=True
    ).stdout


def test_publish_passes_an_explicit_dist_tag() -> None:
    assert 'npm publish --provenance --access public --tag "$DIST_TAG"' in _publish_run()


def test_prereleases_publish_to_next_and_stable_versions_to_latest() -> None:
    assert _dist_tag_for("3.0.0") == "latest"
    assert _dist_tag_for("3.0.1") == "latest"
    assert _dist_tag_for("3.1.0-beta.1") == "next"
    assert _dist_tag_for("4.0.0-rc.2") == "next"


def test_prerelease_github_releases_are_marked_prerelease() -> None:
    step = next(s for s in _steps(CLI_PUBLISH) if s.get("name") == "Create GitHub Release")
    assert "PRERELEASE_ARGS=(--prerelease)" in step["run"]
    assert '"${PRERELEASE_ARGS[@]}"' in step["run"]


RELEASE_STEP = "Create GitHub Release"
PUBLISH_STEP = "Publish to npm (with provenance)"
RELEASE_READ_BACK = 'gh release view "$GITHUB_REF_NAME" >/dev/null'


def _publish_job_steps() -> list[dict]:
    workflow = yaml.safe_load(CLI_PUBLISH.read_text(encoding="utf-8"))
    return workflow["jobs"]["publish"]["steps"]


def test_release_is_created_before_the_irreversible_npm_publish() -> None:
    steps = _publish_job_steps()
    names = [step.get("name") for step in steps]
    assert names.index(RELEASE_STEP) < names.index(PUBLISH_STEP), names
    # No other step may reach the registry ahead of the release.
    publishers = [step.get("name") for step in _steps(CLI_PUBLISH) if "npm publish" in step.get("run", "")]
    assert publishers == [PUBLISH_STEP], publishers


def test_release_step_reads_the_release_back_after_creating_it() -> None:
    step = next(s for s in _publish_job_steps() if s.get("name") == RELEASE_STEP)
    run = step["run"]
    assert "set -euo pipefail" in run
    assert run.rstrip().splitlines()[-1].strip() == RELEASE_READ_BACK
    assert run.rindex(RELEASE_READ_BACK) > run.index('gh release create "$GITHUB_REF_NAME"')
    assert "|| true" not in run


def test_a_failed_release_stops_the_job_before_npm_publish() -> None:
    steps = _publish_job_steps()
    names = [step.get("name") for step in steps]
    # Every step from the release through the publish must fail the job on error
    # and run only on success; an `if:` or `continue-on-error:` here would let
    # the publish start after a release that did not land.
    for step in steps[names.index(RELEASE_STEP) : names.index(PUBLISH_STEP) + 1]:
        assert "if" not in step, step.get("name")
        assert "continue-on-error" not in step, step.get("name")
