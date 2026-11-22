"""Execute the documented readiness helper with injected clients, without a server."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "plugins/saas-packs/supabase-pack/skills/supabase-prod-checklist/references/examples.md"


@pytest.fixture
def helper():
    blocks = re.findall(r"```javascript\n(.*?)\n```", EXAMPLES.read_text(), re.S)
    return next(block for block in blocks if "export async function databaseReadiness" in block)


def run_node(tmp_path, source):
    node = shutil.which("node")
    if not node:
        pytest.skip("Requires Node with Response and AbortController (CI installs Node 22)")
    script = tmp_path / "probe.mjs"
    script.write_text(source)
    result = subprocess.run([node, str(script)], text=True, capture_output=True, timeout=5, check=True)
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    ("mode", "result", "status"),
    [
        ("resolve", {"data": [{"id": "readiness-v1"}], "error": None}, 200),
        ("resolve", {"data": [], "error": None}, 503),
        ("resolve", {"data": [{"id": "wrong"}], "error": None}, 503),
        ("resolve", {"data": [{"id": "readiness-v1"}] * 2, "error": None}, 503),
        ("resolve", {"data": {"id": "readiness-v1"}, "error": None}, 503),
        ("resolve", {"data": [{"id": "readiness-v1"}]}, 503),
        ("resolve", None, 503),
        ("resolve", {"data": None, "error": {"message": "private-fixture-detail"}}, 503),
        ("reject", None, 503),
        ("throw", None, 503),
        ("stall", None, 503),
    ],
)
def test_readiness_requires_expected_result(tmp_path, helper, mode, result, status):
    source = (
        helper
        + f"\nconst mode = {json.dumps(mode)}; const fixture = {json.dumps(result)};\n"
        + """
const calls = [];
let aborted = false;
globalThis.fetch = () => { throw new Error('Network is forbidden in this fixture'); };
const client = {
  from(table) {
    calls.push(['from', table]);
    if (mode === 'throw') throw new Error('private-fixture-detail');
    return this;
  },
  select(columns) { calls.push(['select', columns]); return this; },
  eq(column, value) { calls.push(['eq', column, value]); return this; },
  limit(count) { calls.push(['limit', count]); return this; },
  abortSignal(signal) {
    signal.addEventListener('abort', () => { aborted = true; }, { once: true });
    if (mode === 'stall') return new Promise(() => {});
    if (mode === 'reject') return Promise.reject(new Error('private-fixture-detail'));
    return Promise.resolve(fixture);
  },
};
const response = await databaseReadiness(client, 25);
console.log(JSON.stringify({
  status: response.status, body: await response.json(),
  cache: response.headers.get('cache-control'), calls, aborted,
}));
"""
    )
    observed = run_node(tmp_path, source)
    assert observed["status"] == status
    assert observed["body"] == {
        "check": "database-readiness",
        "status": "ready" if status == 200 else "unavailable",
    }
    assert "private-fixture-detail" not in json.dumps(observed["body"])
    assert observed["cache"] == "no-store"
    expected = [["from", "_health_check"], ["select", "id"], ["eq", "id", "readiness-v1"], ["limit", 1]]
    assert observed["calls"] == (expected[:1] if mode == "throw" else expected)
    assert observed["aborted"] is (mode == "stall")


@pytest.mark.parametrize("timeout", ["0", "-1", "1.5", "10001", "Number.NaN", "Infinity"])
def test_invalid_budget_does_not_contact_client(tmp_path, helper, timeout):
    source = (
        helper
        + """
let contacted = false;
const client = { from() { contacted = true; throw new Error('Unexpected client call'); } };
let rejected = false;
try {
"""
        + f"await databaseReadiness(client, {timeout});\n"
        + """
} catch (error) { rejected = error instanceof RangeError; }
console.log(JSON.stringify({ contacted, rejected }));
"""
    )
    assert run_node(tmp_path, source) == {"contacted": False, "rejected": True}
