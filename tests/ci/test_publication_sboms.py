"""Actual publisher shell and artifact dataflow; all external clients are fixtures."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github/workflows"


def workflow(name):
    return yaml.safe_load((WORKFLOWS / name).read_text())


class PublicationSboms(unittest.TestCase):
    def test_generator_rejects_missing_or_wrong_installed_graph_without_echoing_input(self):
        for mode in ["missing-dependency", "wrong-package", "process-error", "malformed-json"]:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix="sbom-graph-") as raw:
                root = Path(raw)
                package = {"name": "fixture", "version": "1.0.0", "dependencies": {"required": "1.0.0"}}
                (root / "package.json").write_text(json.dumps(package))
                binary = root / "bin"
                binary.mkdir()
                body = "import json,sys\n"
                if mode == "missing-dependency":
                    body += "print(json.dumps([{'name':'fixture','version':'1.0.0'}]))\n"
                elif mode == "wrong-package":
                    body += "print(json.dumps([{'name':'wrong','version':'1.0.0','dependencies':{}}]))\n"
                elif mode == "malformed-json":
                    body += "print('PRIVATE_GRAPH_CANARY')\n"
                else:
                    body += "print('PRIVATE_GRAPH_CANARY',file=sys.stderr)\nraise SystemExit(1)\n"
                mock = binary / "pnpm"
                mock.write_text("#!/usr/bin/env python3\n" + body)
                mock.chmod(0o755)
                env = {"PATH": str(binary) + os.pathsep + os.environ["PATH"]}
                out = root / "bill.cdx.json"
                result = subprocess.run(
                    [
                        "node",
                        str(ROOT / "scripts/generate-publication-sbom.mjs"),
                        "--package",
                        str(root / "package.json"),
                        "--out",
                        str(out),
                    ],
                    cwd=root,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(out.exists())
                self.assertNotIn("PRIVATE_GRAPH_CANARY", result.stdout + result.stderr)

    def test_frozen_install_uses_only_validated_workspace_filters(self):
        valid = [{"dir": "packages/cli"}, {"dir": "plugins/mcp/example"}]
        cases = [
            (json.dumps(valid), True),
            ("[]", False),
            (json.dumps([{"dir": "packages/../outside"}]), False),
            (json.dumps([{"dir": "/tmp/outside"}]), False),
            (json.dumps([{"dir": "packages/example; curl invalid"}]), False),
            ('[{"dir":"packages/cli"}] {', False),
        ]
        for name in ["publish-all-packages.yml", "publish-changed-packages.yml"]:
            step = next(
                s
                for s in workflow(name)["jobs"]["publish"]["steps"]
                if s.get("name") == "Install only selected publication workspaces without lifecycle scripts"
            )
            for value, succeeds in cases:
                with (
                    self.subTest(workflow=name, input=value),
                    tempfile.TemporaryDirectory(prefix="sbom-frozen-install-") as raw,
                ):
                    root = Path(raw)
                    binary = root / "bin"
                    binary.mkdir()
                    pnpm = binary / "pnpm"
                    pnpm.write_text(
                        "#!/usr/bin/env python3\nimport json,os,sys,pathlib\npathlib.Path(os.environ['FIXTURE_ARGS']).write_text(json.dumps(sys.argv[1:]))\n"
                    )
                    pnpm.chmod(0o755)
                    output = root / "args.json"
                    env = {
                        "PATH": str(binary) + os.pathsep + os.environ["PATH"],
                        "PACKAGES_JSON": value,
                        "FIXTURE_ARGS": str(output),
                    }
                    script = step["run"].replace("/tmp/publication-directories.txt", str(root / "directories.txt"))
                    result = subprocess.run(
                        ["bash", "-c", script], cwd=root, env=env, text=True, capture_output=True, timeout=15
                    )
                    if succeeds:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(
                            json.loads(output.read_text()),
                            [
                                "install",
                                "--frozen-lockfile",
                                "--ignore-scripts",
                                "--filter",
                                "./packages/cli...",
                                "--filter",
                                "./plugins/mcp/example...",
                            ],
                        )
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertFalse(output.exists())

    def test_every_current_publication_caller_transports_the_exact_artifact_id(self):
        callers = []
        for path in sorted(WORKFLOWS.glob("*.yml")):
            for job in workflow(path.name).get("jobs", {}).values():
                if job.get("uses") == "./.github/workflows/emit-publication-evidence.yml":
                    callers.append((path.name, job))
        self.assertEqual(len(callers), 5)
        for name, job in callers:
            with self.subTest(workflow=name):
                expression = job["with"]["sbom_artifact_id"]
                producer = re.fullmatch(r"\$\{\{ needs\.([\w-]+)\.outputs\.sbom_artifact_id \}\}", expression)[1]
                source = workflow(name)["jobs"][producer]
                self.assertEqual(source["outputs"]["sbom_artifact_id"], "${{ steps.sbom-files.outputs.artifact-id }}")
                step = next(s for s in source["steps"] if s.get("id") == "sbom-files")
                self.assertRegex(step["uses"], r"^actions/upload-artifact@[a-f0-9]{40}$")
                self.assertEqual(step["with"]["path"], "/tmp/publication-sboms/*.cdx.json")
                self.assertEqual(step["with"]["if-no-files-found"], "error")
                self.assertIs(step["with"]["overwrite"], False)
                self.assertIn("always()", step["if"])
                self.assertIn("always()", job["if"])
                self.assertIn("outputs.publication_report != ''", job["if"])
                self.assertIn("outputs.sbom_artifact_id != ''", job["if"])

    def test_byte_checks_precede_signing_and_embedding_precedes_publication(self):
        data = workflow("emit-publication-evidence.yml")
        events = data.get("on", data.get(True))
        self.assertTrue(events["workflow_call"]["inputs"]["sbom_artifact_id"]["required"])
        steps = data["jobs"]["emit"]["steps"]
        names = [s.get("name") for s in steps]
        self.assertLess(
            names.index("Bind the SBOM artifact to this workflow run before download"),
            names.index("Download exactly the publisher SBOM artifact"),
        )
        self.assertLess(
            names.index("Verify SBOM bytes and publication identity before signing"), names.index("Install cosign")
        )
        self.assertLess(
            names.index("Assemble signed manifest"),
            names.index("Embed SBOM text after checking its signed digest bindings"),
        )
        self.assertLess(
            names.index("Embed SBOM text after checking its signed digest bindings"),
            names.index("Retain immutable publication manifest"),
        )
        download = next(s for s in steps if s.get("name") == "Download exactly the publisher SBOM artifact")
        self.assertRegex(download["uses"], r"^actions/download-artifact@[a-f0-9]{40}$")
        self.assertEqual(download["with"]["artifact-ids"], "${{ inputs.sbom_artifact_id }}")
        self.assertEqual(download["with"]["digest-mismatch"], "error")
        controls = next(
            s for s in steps if s.get("name") == "Check out workflow controls independently of publication source"
        )
        self.assertEqual(controls["with"]["ref"], "${{ github.sha }}")
        self.assertIn("scripts/retain-publication-sboms.mjs", controls["with"]["sparse-checkout"])
        self.assertIn("scripts/safe-fs.mjs", controls["with"]["sparse-checkout"])
        install = next(s for s in steps if s.get("name") == "Install cosign")
        self.assertEqual(install["with"]["cosign-release"], "v2.5.2")

    def test_signatures_are_checked_against_the_workflow_that_signs(self):
        steps = {s.get("name"): s for s in workflow("emit-publication-evidence.yml")["jobs"]["emit"]["steps"]}
        repo, ref = "fixture/repository", "refs/heads/main"
        signer = f"{repo}/.github/workflows/emit-publication-evidence.yml@{ref}"
        with tempfile.TemporaryDirectory(prefix="evidence-signer-") as raw:
            root = Path(raw)
            (root / "bin").mkdir()
            evidence = root / "build/evidence"
            evidence.mkdir(parents=True)
            for index in range(4):
                (evidence / f"bundle-{index}.json").write_text("{}")
            clients = {
                # Sigstore certificates carry the called workflow, never the caller.
                "cosign": "import os,sys\na=sys.argv\nif a[1]=='sign-blob': open(a[a.index('--bundle')+1],'w').write('{}')\n"
                "elif a[a.index('--certificate-identity')+1]!='https://github.com/'+os.environ['SIGNER']: raise SystemExit(1)\n",
                "node": "import os,sys\na=sys.argv\nraise SystemExit(a[a.index('--workflow-ref')+1]!=os.environ['SIGNER'])\n",
            }
            for client, body in clients.items():
                path = root / "bin" / client
                path.write_text("#!/usr/bin/env python3\n" + body)
                path.chmod(0o755)
            env = {
                "PATH": str(root / "bin") + os.pathsep + os.environ["PATH"],
                "GITHUB_REPOSITORY": repo,
                "GITHUB_REF": ref,
                "GITHUB_WORKFLOW_REF": f"{repo}/.github/workflows/publish-all-packages.yml@{ref}",
                "SIGNER": signer,
            }
            for name in ["Build fail-closed evidence rows", "Sign and verify every evidence bundle"]:
                with self.subTest(step=name):
                    shell = steps[name]["run"].replace("${{ inputs.source_sha }}", "a" * 40)
                    result = subprocess.run(
                        ["bash", "-c", shell], cwd=root, env=env, capture_output=True, text=True, check=False
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_partial_npm_publication_retains_only_actual_successes(self):
        for name in ["publish-all-packages.yml", "publish-changed-packages.yml"]:
            for existing in [False, True]:
                with (
                    self.subTest(workflow=name, already_published=existing),
                    tempfile.TemporaryDirectory(prefix="sbom-publisher-") as raw,
                ):
                    root = Path(raw)
                    bins, scripts, scratch = root / "bin", root / "scripts", root / "tmp"
                    for path in [bins, scripts, scratch]:
                        path.mkdir()
                    for script in [
                        "build-publication-report.mjs",
                        "generate-publication-sbom.mjs",
                        "publication-sbom-contract.mjs",
                    ]:
                        shutil.copyfile(ROOT / "scripts" / script, scripts / script)
                    packages = []
                    for unit in ["good", "bad"]:
                        directory = root / "packages" / unit
                        directory.mkdir(parents=True)
                        package = {"name": "@fixture/" + unit, "version": "1.2.3"}
                        (directory / "package.json").write_text(json.dumps(package))
                        packages.append({**package, "dir": "packages/" + unit})
                    clients = {
                        "git": "import os,sys\nif sys.argv[1:]==['rev-parse','HEAD']: print(os.environ['PUBLISH_SHA'])\nelif sys.argv[1]!='rev-parse': raise SystemExit(91)\n",
                        "gh": "import os,sys\nif sys.argv[1]=='api': print(os.environ['PUBLISH_SHA'])\nelif sys.argv[1:3]!=['release','view']: raise SystemExit(92)\n",
                        "npm": "import pathlib,sys\nassert sys.argv[1:]==['publish','--access','public','--provenance']\nraise SystemExit(1 if pathlib.Path.cwd().name=='bad' else 0)\n",
                        "curl": "import os\nprint('200' if os.environ['FIXTURE_EXISTING']=='1' else '404',end='')\n",
                        "pnpm": "import pathlib,sys,json\nassert sys.argv[1]=='--filter' and sys.argv[3:]==['list','--prod','--depth','Infinity','--json']\np=pathlib.Path(sys.argv[2])/'package.json'\nprint(json.dumps([json.loads(p.read_text())]))\n",
                        "sleep": "raise SystemExit(0)\n",
                    }
                    for client, body in clients.items():
                        path = bins / client
                        path.write_text("#!/usr/bin/env python3\n" + body)
                        path.chmod(0o755)
                    step = next(s for s in workflow(name)["jobs"]["publish"]["steps"] if s.get("id") == "publish")
                    shell = (
                        step["run"]
                        .replace("/tmp/", str(scratch) + "/")
                        .replace("${{ github.repository }}", "fixture/repository")
                    )
                    output = root / "outputs"
                    output.write_text("")
                    env = {
                        "PATH": str(bins) + os.pathsep + os.environ["PATH"],
                        "PUBLISH_SHA": "a" * 40,
                        "PACKAGES_JSON": json.dumps(packages),
                        "GITHUB_OUTPUT": str(output),
                        "FIXTURE_EXISTING": "1" if existing else "0",
                    }
                    result = subprocess.run(
                        ["bash", "-euo", "pipefail", "-c", shell],
                        cwd=root,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    if existing:
                        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                        self.assertEqual(output.read_text(), "")
                        self.assertFalse((scratch / "publication-report.json").exists())
                        continue
                    self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
                    prefix = "publication_report="
                    report = json.loads(
                        next(line[len(prefix) :] for line in output.read_text().splitlines() if line.startswith(prefix))
                    )
                    self.assertEqual([p["name"] for p in report["publications"]], ["@fixture/good"])
                    files = list((scratch / "publication-sboms").glob("*.cdx.json"))
                    self.assertEqual(len(files), 1)
                    self.assertEqual(
                        report["publications"][0]["sbom_digest"],
                        "sha256:" + hashlib.sha256(files[0].read_bytes()).hexdigest(),
                    )
                    # The controls helper is copied separately: an older payload
                    # checkout need not contain the new retention implementation.
                    controls = root / "controls/scripts"
                    controls.mkdir(parents=True)
                    for script in [
                        "retain-publication-sboms.mjs",
                        "publication-sbom-contract.mjs",
                        "cowork-archive-sbom.mjs",
                        "safe-fs.mjs",
                    ]:
                        shutil.copyfile(ROOT / "scripts" / script, controls / script)
                    check = subprocess.run(
                        [
                            "node",
                            str(controls / "retain-publication-sboms.mjs"),
                            "--report",
                            str(scratch / "publication-report.json"),
                            "--sboms",
                            str(scratch / "publication-sboms"),
                        ],
                        cwd=root,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=15,
                    )
                    self.assertEqual(check.returncode, 0, check.stderr)


if __name__ == "__main__":
    unittest.main()
