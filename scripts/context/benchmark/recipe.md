# Run recipe

Models and client: answering sessions `claude-sonnet-5-5` (`--model sonnet`) on Claude Code 2.1.345
(each run's init record shows both). Scoring: a general-purpose subagent that reported its model as
`claude-fable-5-2`, applying `scorer.md`.

Checkout: a detached clone of the repository at `de7c6a21e3b2e4dfbd1baa399d04f9b532c77188`
(`git clone --shared --no-checkout`, then `git checkout --detach`). No dependencies installed.

Command, run three times, each a fresh session, from inside the clone:

```bash
claude -p "$(cat prompt.txt)" --model sonnet --output-format stream-json --verbose \
  --allowedTools Read Grep Glob Bash > runs/baseline-<n>.jsonl
```

`CODE_INTEL_HOME` was unset. The `<ARM INSTRUCTION, if any>` line in `prompt.txt` was replaced by
nothing for this arm. Runs were sequential. Metrics come from each session's `result` record
(`num_turns`, `duration_ms`, `total_cost_usd`, `usage`) and from counting `tool_use` blocks.
`--allowedTools` does not stop a user-level permission allowlist from also allowing tools.
