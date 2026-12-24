"""Pack-wide security contract for the mistral-pack 2.0.0 operators.

Replaces the 1.14.0 prose checks (which pinned sentences in two tutorial skills and forbade code
blocks). The surviving intent is kept and made structural: credentials never travel through
arguments or output, nothing but the bundled read-only client talks to the network, nothing
mutates the provider, the scripts stay on the standard library, and fixtures stay synthetic.
The client's own GET-only behaviour is exercised in tests/test_mistral_api_client.py.
"""

from __future__ import annotations

import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins" / "saas-packs" / "mistral-pack"
SKILLS = PACK / "skills"
OPERATORS = (
    "mistral-batch-file-reconciler",
    "mistral-data-boundary-auditor",
    "mistral-failure-triage",
    "mistral-model-sdk-drift-auditor",
    "mistral-spend-forensics",
)
KEY_VARIABLES = {"MISTRAL_API_KEY", "MISTRAL_ADMIN_API_KEY"}
MUTATING_METHODS = ("POST", "PUT", "PATCH", "DELETE")


def operator_scripts() -> list[Path]:
    """Every executable script the pack ships (fixtures are inert sample input, not scripts)."""
    paths = [PACK / "shared" / "mistral_api.py", PACK / "shared" / "sync_bundled.py"]
    for name in OPERATORS:
        paths += sorted((SKILLS / name / "scripts").glob("*.py"))
    return paths


def local_modules() -> set[str]:
    return {path.stem for path in operator_scripts()}


class StandardLibraryOnlyTests(unittest.TestCase):
    def test_scripts_import_only_the_standard_library_and_sibling_scripts(self):
        allowed = set(sys.stdlib_module_names) | local_modules() | {"__future__"}
        for path in operator_scripts():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    roots = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    roots = [node.module.split(".")[0]]
                else:
                    continue
                for root in roots:
                    with self.subTest(script=str(path.relative_to(PACK)), module=root):
                        self.assertIn(root, allowed)
                        self.assertNotIn(root, {"mistralai", "requests", "httpx", "openai"})


class NetworkBoundaryTests(unittest.TestCase):
    def test_only_the_bundled_client_touches_the_network(self):
        network = re.compile(r"\burllib\.request\b|\burlopen\b|\bhttp\.client\b|\bimport socket\b|\bsubprocess\b")
        for path in operator_scripts():
            if path.name == "mistral_api.py" or path.name == "sync_bundled.py":
                continue
            with self.subTest(script=str(path.relative_to(PACK))):
                self.assertIsNone(network.search(path.read_text(encoding="utf-8")))

    def test_no_script_asks_the_client_for_a_mutating_method(self):
        for path in operator_scripts():
            if path.name == "mistral_api.py":
                continue
            text = path.read_text(encoding="utf-8")
            for method in MUTATING_METHODS:
                with self.subTest(script=str(path.relative_to(PACK)), method=method):
                    self.assertNotRegex(text, rf"\.request\(\s*['\"]{method}['\"]", "mutating call")
                    self.assertNotRegex(text, rf"method\s*=\s*['\"]{method}['\"]", "mutating call")

    def test_client_refuses_non_get_in_code(self):
        client = (PACK / "shared" / "mistral_api.py").read_text(encoding="utf-8")
        self.assertIn('raise MistralApiError("method_not_allowed"', client)
        self.assertGreaterEqual(client.count('!= "GET"'), 2)


class CredentialHandlingTests(unittest.TestCase):
    def test_keys_are_read_from_the_environment_never_from_arguments(self):
        for path in operator_scripts():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "add_argument":
                    flags = [arg.value for arg in node.args if isinstance(arg, ast.Constant)]
                    for flag in flags:
                        with self.subTest(script=str(path.relative_to(PACK)), flag=flag):
                            self.assertNotRegex(str(flag), r"(?i)(api[-_]?key|token|secret|password|bearer)")

    def test_scripts_never_print_a_key_variable(self):
        printing = re.compile(r"print\([^)]*(MISTRAL_(ADMIN_)?API_KEY|api_key|admin_key)\b")
        for path in operator_scripts():
            with self.subTest(script=str(path.relative_to(PACK))):
                self.assertIsNone(printing.search(path.read_text(encoding="utf-8")))

    def test_shipped_text_carries_no_credential_shaped_value(self):
        credential = re.compile(
            r"(?i)(MISTRAL_(ADMIN_)?API_KEY\s*=\s*['\"]?[A-Za-z0-9]{20,})|(Bearer\s+[A-Za-z0-9]{24,})|(sk-[A-Za-z0-9]{20,})"
        )
        for path in sorted(PACK.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if path.suffix not in {".md", ".py", ".json", ".jsonl", ".yaml", ".csv", ".txt"}:
                continue
            with self.subTest(file=str(path.relative_to(PACK))):
                self.assertIsNone(credential.search(path.read_text(encoding="utf-8", errors="replace")))


class SkillInstructionSafetyTests(unittest.TestCase):
    def test_skills_probe_first_and_never_instruct_raw_http_or_mutation(self):
        for name in OPERATORS:
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            with self.subTest(skill=name):
                self.assertIn("--probe-only", text)
                self.assertLess(text.index("--probe-only"), text.index("--out"))
                self.assertNotRegex(text, r"(?m)^\s*(curl|wget|http)\s")
                self.assertNotIn("self-revoke\n", text)
                for method in MUTATING_METHODS:
                    self.assertNotRegex(text, rf"(?m)^\s*(curl\s+-X\s*)?{method}\s+https?://")

    def test_fixtures_are_labelled_synthetic(self):
        for name in OPERATORS:
            fixtures = SKILLS / name / "fixtures"
            with self.subTest(skill=name):
                self.assertTrue(fixtures.is_dir(), f"{name} has no fixtures")
                labelled = [
                    path
                    for path in fixtures.rglob("*")
                    if path.is_file()
                    and re.search(r"(?i)synthetic", path.read_text(encoding="utf-8", errors="replace"))
                ]
                self.assertTrue(labelled, f"{name} fixtures carry no synthetic label")


if __name__ == "__main__":
    unittest.main(verbosity=2)
