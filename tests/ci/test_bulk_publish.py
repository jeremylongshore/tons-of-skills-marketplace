"""The npm publishers release small batches, stop when npm refuses, and check evidence first."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
BULK = "publish-all-packages.yml"
CHANGED = "publish-changed-packages.yml"
EVIDENCE = "Prove release evidence can be built before any release write"


def workflow(name):
    return yaml.safe_load((ROOT / ".github/workflows" / name).read_text())


def step(file, job, **match):
    key, value = next(iter(match.items()))
    return next(s for s in workflow(file)["jobs"][job]["steps"] if s.get(key) == value)


class Sandbox:
    """A repository of tiny packages with stand-in clients; nothing leaves the machine."""

    def __init__(self, raw, packages, npm, pnpm="print('')"):
        self.root = Path(raw)
        self.log = self.root / "npm.log"
        self.log.write_text("")
        bins = self.root / "bin"
        bins.mkdir()
        (self.root / "tmp").mkdir()
        (self.root / "scripts").mkdir()
        for name in ["build-publication-report", "generate-publication-sbom", "publication-sbom-contract"]:
            shutil.copyfile(ROOT / f"scripts/{name}.mjs", self.root / f"scripts/{name}.mjs")
        self.rows = []
        for name, extra in packages.items():
            directory = self.root / "plugins" / name
            directory.mkdir(parents=True)
            package = {"name": f"@fixture/{name}", "version": "1.0.1", **extra}
            (directory / "package.json").write_text(json.dumps(package))
            self.rows.append({"name": package["name"], "version": "1.0.1", "dir": f"plugins/{name}"})
        clients = {
            "git": "import os,sys\nif sys.argv[1:]==['rev-parse','HEAD']: print(os.environ['PUBLISH_SHA'])",
            "gh": "import os,sys\nif sys.argv[1]=='api': print(os.environ['PUBLISH_SHA'])",
            "curl": "print('404',end='')",
            "sleep": "",
            "pnpm": pnpm,
            "npm": "import os,pathlib,sys\nname=pathlib.Path.cwd().name\n"
            "open(os.environ['NPM_LOG'],'a').write(name+'\\n')\n" + npm,
        }
        for client, body in clients.items():
            path = bins / client
            path.write_text("#!/usr/bin/env python3\n" + body + "\n")
            path.chmod(0o755)

    def run(self, script):
        env = {
            "PATH": str(self.root / "bin") + os.pathsep + os.environ["PATH"],
            "PUBLISH_SHA": "a" * 40,
            "PACKAGES_JSON": json.dumps(self.rows),
            "GITHUB_OUTPUT": str(self.root / "outputs"),
            "NPM_LOG": str(self.log),
        }
        script = script.replace("/tmp/", f"{self.root}/tmp/").replace("${{ github.repository }}", "fixture/repo")
        return subprocess.run(
            ["bash", "-e", "-c", script], cwd=self.root, env=env, capture_output=True, text=True, timeout=30
        )

    def attempted(self):
        return self.log.read_text().split()


class BulkPublishTests(unittest.TestCase):
    def test_both_publishers_stop_at_the_first_refusal_for_volume(self):
        npm = (
            "if name=='b':\n"
            " print('npm error code E429\\nnpm error 429 Too Many Requests - PUT', file=sys.stderr)\n"
            " raise SystemExit(1)"
        )
        for name in [BULK, CHANGED]:
            with self.subTest(workflow=name), tempfile.TemporaryDirectory(prefix="publish-429-") as raw:
                box = Sandbox(raw, {"a": {}, "b": {}, "c": {}}, npm)
                result = box.run(step(name, "publish", id="publish")["run"])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(box.attempted(), ["a", "b"])
                self.assertIn("publishing too much", result.stdout)
                # What did go out still gets its evidence.
                output = (box.root / "outputs").read_text()
                self.assertIn('"name":"@fixture/a"', output)
                self.assertNotIn('"name":"@fixture/b"', output)

    def test_any_other_failure_does_not_stop_the_batch(self):
        npm = "if name=='b':\n print('npm error code E403 (429 files)', file=sys.stderr)\n raise SystemExit(1)"
        for name in [BULK, CHANGED]:
            with self.subTest(workflow=name), tempfile.TemporaryDirectory(prefix="publish-403-") as raw:
                box = Sandbox(raw, {"a": {}, "b": {}, "c": {}}, npm)
                result = box.run(step(name, "publish", id="publish")["run"])
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(box.attempted(), ["a", "b", "c"])

    def test_the_rehearsal_fails_when_one_package_fails(self):
        script = step(BULK, "dry-run", name="Dry-run publish every package")["run"]
        for broken in [True, False]:
            with self.subTest(broken=broken), tempfile.TemporaryDirectory(prefix="publish-dry-") as raw:
                npm = "assert '--dry-run' in sys.argv\nraise SystemExit(1 if name=='b' and %s else 0)" % broken
                box = Sandbox(raw, {"a": {}, "b": {}, "c": {}}, npm)
                result = box.run(script)
                self.assertEqual(result.returncode, 1 if broken else 0, result.stdout + result.stderr)
                self.assertEqual(box.attempted(), ["a", "b", "c"])

    def test_evidence_is_proven_before_the_first_publish(self):
        for name in [BULK, CHANGED]:
            steps = [s.get("name") for s in workflow(name)["jobs"]["publish"]["steps"]]
            publish = next(
                i for i, s in enumerate(workflow(name)["jobs"]["publish"]["steps"]) if s.get("id") == "publish"
            )
            self.assertLess(steps.index(EVIDENCE), publish)
            script = step(name, "publish", name=EVIDENCE)["run"]
            cases = [
                ("outside the workspace, nothing declared", {}, 0),
                ("outside the workspace, dependency declared", {"dependencies": {"zod": "4.0.0"}}, 1),
                ("outside the workspace, peer declared", {"peerDependencies": {"zod": "4.0.0"}}, 1),
            ]
            for label, extra, expected in cases:
                with (
                    self.subTest(workflow=name, case=label),
                    tempfile.TemporaryDirectory(prefix="publish-sbom-") as raw,
                ):
                    box = Sandbox(raw, {"a": {}, "b": extra}, "raise SystemExit(99)")
                    result = box.run(script)
                    self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                    self.assertEqual(box.attempted(), [])
                    self.assertEqual((box.root / "tmp/planned-report.json").exists(), expected == 0)

    def test_a_batch_is_small_named_and_approved(self):
        data = workflow(BULK)
        events = data.get("on", data.get(True))
        self.assertEqual(list(events), ["workflow_dispatch"])
        inputs = events["workflow_dispatch"]["inputs"]
        self.assertIs(inputs["dry_run_only"]["default"], True)
        self.assertEqual(inputs["change_type"]["default"], "patch")
        self.assertLessEqual(inputs["batch_size"]["default"], 25)
        self.assertEqual(data["jobs"]["publish"]["environment"], "npm-production")
        self.assertIn("needs.enumerate.outputs.count != '0'", data["jobs"]["publish"]["if"])
        pick = step(BULK, "enumerate", id="list")
        self.assertNotIn("${{", pick["run"])
        self.assertEqual(inputs["hold"]["default"], "")
        self.assertEqual(pick["env"]["HOLD"], "${{ inputs.hold }}")
        self.assertIn('"$CHANGE_TYPE" "$BATCH_SIZE" "$HOLD"', pick["run"])
        self.assertEqual(pick["run"].count("> /tmp/packages.json"), 1)
        self.assertIn("jq -c '.batch' /tmp/batch.json > /tmp/packages.json", pick["run"])

    def test_batch_selection_suite_passes(self):
        # Every npm answer in the suite is injected; it makes no network request.
        result = subprocess.run(
            ["node", "--test", "scripts/select-publish-batch.test.mjs"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
