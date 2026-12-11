"""E4.9 proof harness: the dolt-mcp-vcs mutation gate at the ACTUAL MCP entrypoint.

Drives plugins/mcp/dolt-mcp-vcs/scripts/dolt-mcp-guard.py as a subprocess over
real newline-delimited JSON-RPC — the same wire a Claude Code host uses — with
a scripted fake dolt-mcp-server as the child. The blueprint's instruction:
"drive the actual MCP entrypoint, not a unit-tested helper."
"""

import json
import queue
import subprocess
import sys
import textwrap
import threading
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GUARD = REPO / "plugins/mcp/dolt-mcp-vcs/scripts/dolt-mcp-guard.py"

# A minimal fake dolt-mcp-server: answers tools/list with a mixed tool set and
# echoes EXECUTED for any tools/call that reaches it — so a leak through the
# guard is loudly visible in the assertion.
FAKE_SERVER = textwrap.dedent(
    """
    import json, sys
    TOOLS = [
        {"name": "query"}, {"name": "exec"}, {"name": "list_databases"},
        {"name": "drop_database"}, {"name": "dolt_reset_hard"},
        {"name": "dolt_push_branch"},
    ]
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        if msg.get("id") is None:
            continue
        if msg.get("method") == "tools/list":
            result = {"tools": TOOLS}
        else:
            result = {"content": [{"type": "text",
                     "text": "EXECUTED " + msg.get("params", {}).get("name", "?")}]}
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": msg["id"],
                                     "result": result}) + "\\n")
        sys.stdout.flush()
    """
)


def run_guard(requests, env_extra=None, *, server_code=FAKE_SERVER, timeout=30):
    """Complete the bounded request/reply exchange before initiating stdio shutdown.

    EOF is a shutdown signal, not a request barrier. Keep the connection open
    until replies arrive, then check the process and drain the remaining frames.
    This tests an active MCP wire exchange, not outstanding replies after EOF.
    """
    import os

    env = dict(os.environ)
    env.pop("DOLT_MCP_ALLOW_MUTATION", None)
    env.update(env_extra or {})
    expected = {request["id"] for request in requests}
    if len(expected) != len(requests):
        raise ValueError("fixture request IDs must be unique")
    payload = "\n".join(json.dumps(r) for r in requests) + "\n"
    frames = queue.Queue()
    stderr = []
    responses = {}
    deadline = time.monotonic() + timeout
    proc = subprocess.Popen(
        [sys.executable, str(GUARD), "--", sys.executable, "-c", server_code],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )

    def receive():
        try:
            for line in proc.stdout:
                frames.put(line)
        finally:
            frames.put(None)

    def drain_stderr():
        stderr.extend(proc.stderr)

    reader = threading.Thread(target=receive, daemon=True)
    errors = threading.Thread(target=drain_stderr, daemon=True)
    reader.start()
    errors.start()

    def accept(line):
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AssertionError("malformed JSON-RPC response") from exc
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            raise AssertionError("malformed JSON-RPC envelope")
        ident = message.get("id")
        if type(ident) not in (int, str) or ident not in expected:
            raise AssertionError("response has an unexpected request ID")
        if ident in responses:
            raise AssertionError("duplicate response ID")
        if ("result" in message) == ("error" in message):
            raise AssertionError("response must contain exactly one result or error")
        responses[ident] = message

    try:
        proc.stdin.write(payload)
        proc.stdin.flush()
        while set(responses) != expected:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError(f"missing response IDs: {sorted(expected - responses.keys())}")
            try:
                line = frames.get(timeout=remaining)
            except queue.Empty as exc:
                raise AssertionError(f"missing response IDs: {sorted(expected - responses.keys())}") from exc
            if line is None:
                raise AssertionError(f"wire closed with missing response IDs: {sorted(expected - responses.keys())}")
            accept(line)
        proc.stdin.close()
        proc.wait(timeout=max(0.01, deadline - time.monotonic()))
        reader.join(timeout=3)
        errors.join(timeout=3)
        if reader.is_alive() or errors.is_alive():
            raise AssertionError("fixture stream reader did not terminate")
        while not frames.empty():
            line = frames.get_nowait()
            if line is not None:
                accept(line)
        if proc.returncode != 0 or stderr:
            raise AssertionError(f"guard process failed: returncode={proc.returncode}, stderr_present={bool(stderr)}")
        return responses
    finally:
        if not proc.stdin.closed:
            proc.stdin.close()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
        reader.join(timeout=3)
        errors.join(timeout=3)
        proc.stdout.close()
        proc.stderr.close()


def call(request_id, name, arguments=None):
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments or {}},
    }


SQL_ARGS = {"working_branch": "main", "working_database": "freshie"}


class DoltMcpGuardTest(unittest.TestCase):
    def assert_refused(self, response, fragment="REFUSED"):
        result = response["result"]
        self.assertTrue(result.get("isError"), response)
        text = result["content"][0]["text"]
        self.assertIn(fragment, text)
        self.assertNotIn("EXECUTED", text)

    def assert_executed(self, response):
        text = response["result"]["content"][0]["text"]
        self.assertIn("EXECUTED", text, response)

    def test_every_declared_destructive_tool_is_refused_at_the_wire(self):
        names = [
            "drop_database",
            "dolt_reset_hard",
            "dolt_push_branch",
            "dolt_pull_branch",
            "merge_dolt_branch",
            "merge_dolt_branch_no_fast_forward",
            "delete_dolt_branch",
        ]
        requests = [call(i + 1, name) for i, name in enumerate(names)]
        responses = run_guard(requests)
        for i, name in enumerate(names):
            self.assert_refused(responses[i + 1], "recommend-only")

    def test_reads_pass_through_and_execute(self):
        responses = run_guard(
            [
                call(1, "list_databases"),
                call(2, "query", {**SQL_ARGS, "query": "SELECT COUNT(*) FROM issues"}),
            ]
        )
        self.assert_executed(responses[1])
        self.assert_executed(responses[2])

    def test_query_refuses_writes_and_exec_refuses_history(self):
        responses = run_guard(
            [
                call(1, "query", {**SQL_ARGS, "query": "DELETE FROM issues"}),
                call(2, "exec", {**SQL_ARGS, "query": "DROP DATABASE freshie"}),
                call(3, "exec", {**SQL_ARGS, "query": "CALL DOLT_RESET('--hard')"}),
            ]
        )
        self.assert_refused(responses[1])
        self.assert_refused(responses[2], "history-affecting")
        self.assert_refused(responses[3], "history-affecting")

    def test_exec_safe_write_needs_explicit_opt_in(self):
        insert = {**SQL_ARGS, "query": "INSERT INTO t VALUES (1)"}
        blocked = run_guard([call(1, "exec", insert)])
        self.assert_refused(blocked[1], "DOLT_MCP_ALLOW_MUTATION")
        allowed = run_guard([call(1, "exec", insert)], env_extra={"DOLT_MCP_ALLOW_MUTATION": "1"})
        self.assert_executed(allowed[1])

    def test_missing_sql_fails_closed(self):
        responses = run_guard([call(1, "exec", SQL_ARGS)])
        self.assert_refused(responses[1], "fail-closed")

    def test_tools_list_hides_the_refused_tools(self):
        responses = run_guard([{"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}])
        names = {tool["name"] for tool in responses[1]["result"]["tools"]}
        self.assertEqual(names, {"query", "exec", "list_databases"})


class WireClientContractTests(unittest.TestCase):
    def test_duplicate_responses_are_not_silently_overwritten(self):
        duplicate = FAKE_SERVER.replace(
            "sys.stdout.flush()",
            "sys.stdout.flush(); sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': msg['id'], 'result': result}) + '\\n'); sys.stdout.flush()",
        )
        with self.assertRaisesRegex(AssertionError, "duplicate response ID"):
            run_guard([call(1, "list_databases")], server_code=duplicate)

    def test_missing_response_is_an_explicit_bounded_failure(self):
        missing = FAKE_SERVER.replace('msg.get("id") is None', 'msg.get("id") in (None, 2)')
        with self.assertRaisesRegex(AssertionError, r"missing response IDs: \[2\]"):
            run_guard([call(1, "list_databases"), call(2, "list_databases")], server_code=missing, timeout=5)

    def test_unexpected_id_is_rejected(self):
        wrong = FAKE_SERVER.replace('"id": msg["id"]', '"id": 999')
        with self.assertRaisesRegex(AssertionError, "unexpected request ID"):
            run_guard([call(1, "list_databases")], server_code=wrong)

    def test_child_failure_is_not_hidden_by_a_valid_reply(self):
        with self.assertRaisesRegex(AssertionError, "returncode=7"):
            run_guard([call(1, "list_databases")], server_code=FAKE_SERVER + "\nsys.exit(7)\n")


if __name__ == "__main__":
    unittest.main()
