---
title: "grep -q Under pipefail: Reports Not Found, Exit 141"
description: "grep -q exits early, the writer dies of SIGPIPE with exit 141, and pipefail makes a shell assertion fail on text that is present. Match with a here-string."
date: "2026-12-09"
tags: ["testing", "ci-cd", "debugging", "devops"]
featured: false
canonical: "https://startaitools.com/posts/grep-q-pipefail-sigpipe-breaks-shell-assertions/"
---
A shell test can fail for a reason that has nothing to do with what it checks. The output held the pattern, the assertion reported the pattern missing, and the status came from a process that was supposed to succeed. The cause is a race condition between grep quitting early and the writer on the left of the pipe still writing the output. The q flag on grep means quiet: it stops at its first match instead of reading everything. The writer is killed by the SIGPIPE signal, and the shell reports that death as exit code 141. This post covers how to prove that race before you touch a suite, what replaces the pipeline, and what the pull request validation runs looked like once they were measured across 30 days.

## Why does grep -q report a missing pattern under pipefail?

`grep -q` exits on its first match, so the writer on the left of the pipe is killed by SIGPIPE and the shell reports that death as exit 141. Under `set -o pipefail` the pipeline returns that 141 instead of grep's 0, so the assertion reports a missing pattern for text that is present. Replace the pipe with a here-string, `grep -q PATTERN <<<"$VAR"`.

The line that causes it is common in shell suites. It pipes the text a tool printed into grep and asks a yes or no question about it. In the example below, $stderr_output is the text the tool wrote to stderr, $gate_id names the gate, $expected_sev is the severity the suite expects, and a gate is a check the suite runs on that text. The suites run with set -uo pipefail: the u flag turns an unset variable into an error, and pipefail makes a pipeline fail when any stage in it fails.

```bash
set -uo pipefail

# The assertion as it shipped in test-known-traps.sh. The suite expects the
# gate to have fired with the expected severity, so a nonzero status means
# the gate did not fire.
stderr_output="$(transition.sh "$action" "$candidate" --dry-run 2>&1 >/dev/null)"
/usr/bin/echo "$stderr_output" | /usr/bin/grep -qE "\[$gate_id\].*$expected_sev"
```

That shell assertion asks the wrong question. It reads the status of a pipeline, and the status of a pipeline is not the answer to what the test asked.

One of the shell suites in a public plugin repository ran on a CI job that blocks the merge. That job was flaky: it failed at random. Nobody could say why, so nobody could fix it, so people reran it.

## How grep -q and pipefail combine to lie

Two things have to line up. The reader has to be fast enough to leave early, and the status rule has to be strict enough to notice that the writer died.

`grep -q` does not read the rest of the input once it matches, so it walks away while the writer on the left still has bytes to send. The writer takes the SIGPIPE signal, the one behind the broken pipe error, and the shell hands that death up as a nonzero status.

Add `set -o pipefail` and the pipeline returns the rightmost nonzero status of any of its stages. The pipeline now returns 141 even though grep matched and returned 0.

The test reads 141 as a failed match. The output held the pattern. The assertion says the pattern is missing.

The direction the lie points depends on what the check was for. The example above expects the gate to have fired, so a nonzero status means it did not: when the race lands, grep's 0 becomes 141, the assertion reads a failure, and the suite reports a gate that did not fire on a build where it did. An absence check, whose success branch is taken on a nonzero status, lies the other way: the race turns a present pattern into a green. That is the direction nobody looks at. The same two directions were already named in an earlier post about shell-script safety gates, one crashing closed and one passing open. [Every Safety Gate Has a Failure Direction.](https://startaitools.com/posts/every-safety-gate-has-a-failure-direction/)

These suites ran with `set -uo pipefail`. There was no `set -e` to absorb the 141, and nothing in the log explained it away. The run simply ended with a status nobody could read.

## Proving the SIGPIPE race before patching it

The CI map came first. The work ran on Claude Fable 5.2. A read-only exploration agent mapped the CI and the developer workflow without touching anything, and its report led with the flaky required test: 'The bundled shell suites check output with `/usr/bin/echo "$OUT" | /usr/bin/grep -q` under `pipefail`; when grep matches early and exits, echo dies with SIGPIPE and the assertion reports "not found".'

A lead is not a cause. The next move was a loop, not a patch.

```bash
set -uo pipefail

# Build 6 KB of synthetic gate output: one matching line, then filler.
GATE_OUTPUT="$( { printf '[A01] PASS  gate ok\n'; head -c 6000 /dev/zero | tr '\0' 'x'; } )"

pipe_fail=0
pipe_141=0
here_fail=0

for _ in $(seq 1 1000); do
  ( echo "$GATE_OUTPUT" | grep -q "gate ok" )
  status=$?
  if [ "$status" -ne 0 ]; then
    pipe_fail=$((pipe_fail + 1))
  fi
  if [ "$status" -eq 141 ]; then
    pipe_141=$((pipe_141 + 1))
  fi

  grep -q "gate ok" <<<"$GATE_OUTPUT"
  status=$?
  if [ "$status" -ne 0 ]; then
    here_fail=$((here_fail + 1))
  fi
done

printf 'pipe form: %d nonzero, %d of them exit 141\n' "$pipe_fail" "$pipe_141"
printf 'here-string form: %d nonzero\n' "$here_fail"
```

The loop prints three counts. On the machine that made the change, at 6 KB of synthetic gate output, the pipe form produced five false failures per thousand runs, and every one of those five exited 141. The here-string form produced none. At 20 KB the pipe form produced eight per thousand runs, and pinning the loop to a single CPU turned the 6 KB case into 19 and the 20 KB case into 65.

Fewer cores make the writer slower, so the writer is more often still writing when grep leaves. The race is not a fixed probability. It moves with the size of the output and with how much CPU the writer has. At 6 KB the rate is low enough that a reader on a quiet machine may see none at all.

## What replaced the pipeline: a here-string

```bash
# Before, in test-known-traps.sh:
/usr/bin/echo "$stderr_output" | /usr/bin/grep -qE "\[$gate_id\].*$expected_sev"

# After: a here-string. Only grep's status reaches the shell.
/usr/bin/grep -qE "\[$gate_id\].*$expected_sev" <<<"$stderr_output"

# Where the input needed trimming first, in test-override-audit.sh:
/usr/bin/grep -q "\"event\":\"gate_override\".*\"gate\":\"A05\"" <(/usr/bin/tail -20 "$SYS/log.jsonl")
```

A here-string hands grep its input directly. Bash may fork a writer to feed it, but that writer is not a stage of a pipeline, so its death never reaches the status the shell reports. There is no 141 for pipefail to find, and the status that comes back belongs to grep.

Process substitution is a different trade. The writer can still die of SIGPIPE, but its death no longer reaches the status of the command, because a substituted reader is not a pipeline stage. The status is still grep's.

Six sites in three bundled suites now match one of these two ways.

### The forms and what the shell sees

| Form | Writer can die of SIGPIPE | Status the shell sees |
|---|---|---|
| Pipe into `grep -q` | yes | 141 when the race lands, so pipefail reports a failed match |
| Here-string `grep -q PATTERN <<<"$V"` | the writer bash forks for it can die, but it is not a pipeline stage | grep's status, 0 or 1 |
| Process substitution `grep -q PATTERN <(tail -20 "$LOG")` | the writer can still die | grep's status, because a substituted reader is not a pipeline stage |
| Count with `grep -c` as the matcher | no, grep reads all of its input | a count instead of a match, and two processes still race |
| Turning off `set +o pipefail` around the check | unchanged | the 141 stops failing the pipeline, and pipefail has to be restored on every path, including the early return |

## Why not the obvious approaches

`set +o pipefail` around each check is the one everybody reaches for first. It stops the 141 from becoming a failed pipeline. It also switches off behavior the rest of the suite depends on, and every toggle would have to be restored on every path, including the early return. An earlier post on this site hit the same pipefail rule in a deploy script, where a redirect hid the error message and the exit code still aborted the script. The fix there kept pipefail on and changed the code around it. [Bash 2>/dev/null Hides stderr, Not the Exit Code.](https://startaitools.com/posts/bash-2-devnull-pipefail-first-deploy/)

`grep -c` is the other candidate. It reads all of its input, so the writer never dies, and it hands back a number. But it changes what the assertion computes, and it still leaves two processes in a race.

The here-string wins on both counts, and the reason is short: there is no second process whose death can reach the status.

Rerunning the job is not a fix. It is what the team was already doing, which is why an unexplained failure on a job that blocks the merge costs so much. It teaches people to rerun instead of read.

## The guard test that rejects a pipe into grep -q

The guard is one method in that test file, with the imports and the paths it reads left out here:

```python
def test_bundled_suites_never_pipe_into_grep_q(self) -> None:
    pipe_into_grep_q = re.compile(r"\|\s*(?:/usr/bin/)?grep\s+-[A-Za-z]*q")
    offenders = []
    scripts = SKILLS / "contribute-prepare/scripts"
    suites = sorted(scripts.glob("test-*.sh"))
    self.assertGreaterEqual(len(suites), 5)
    for suite in suites:
        for number, line in enumerate(suite.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if pipe_into_grep_q.search(line):
                offenders.append(f"{suite.name}:{number}: {line.strip()}")
    self.assertEqual(offenders, [])
```

The test walks every bundled suite under `contribute-prepare/scripts`, skips comments, and fails on any line that pipes into a grep carrying a q flag. The six converted sites live in three suites in that directory, so the guard covers every one of them. The pattern is the point: `\|\s*(?:/usr/bin/)?grep\s+-[A-Za-z]*q`. It catches `| grep -q`, `| /usr/bin/grep -qE` and the clustered flag combinations, because the q can sit anywhere in the cluster. A separated `-E -q` or the long `--quiet` form would still slip past it.

The new test fails on the old suites and passes on the fixed ones. The drill is the one from an earlier post: make the guard go red on purpose before you trust it green. [Make the Guard Prove It Can Fail.](https://startaitools.com/posts/the-gate-that-could-not-fail/) It lives in `tests/test_contributing_clanker_portability.py`, and the change landed in [pull request 1927](https://github.com/jeremylongshore/tons-of-skills-marketplace/pull/1927).

That file passes 23 tests, the tests/ci directory passes 198, and the collector's five unit tests pass. The repo's other gates pass too: audit-harness (the in-repo package of deterministic test-quality checks) verify, actionlint and shellcheck.

## What the pull request validation runs actually looked like

Before deciding the fix mattered, the CI history got measured. A read-only collector, `scripts/ci/measure-ci-runs.mjs`, walks the run history and counts runs per workflow, reruns, first attempt wall clock, scheduled failures and per-job seconds. The counts this post uses are its pull request validation ones. It changes nothing. Its own unit test file runs the collector's unit tests from the existing Python test job, and its output is committed as a dated baseline record in 000-docs (each repo's numbered folder of dated records).

The parts of that record this post uses, abridged:

```json
{
 "window": { "from": "2026-11-10T00:00:00Z", "to": "2026-12-09T23:59:59Z", "days": 30 },
 "total_runs": 1999,
 "pull_request_validation": {
  "runs": 126, "decided": 112, "failed": 68, "rerun": 14,
  "awaiting_fork_approval": 6, "cancelled": 8,
  "first_attempt_seconds": { "n": 98, "p50": 300, "p90": 354, "max": 35917 }
 },
 "job_sample": {
  "sampled_runs": 30,
  "jobs": [ { "name": "test (python-tests)", "samples": 30, "median_seconds": 267 } ]
 }
}
```

Over the 30 days from 2026-11-10 to 2026-12-09 there were 1,999 runs in total. 126 of them were pull request validation. 112 were decided, and 68 of those failed. 14 of the 112 decided runs were reruns. Of the 126 runs, 6 were still waiting on fork approval and 8 were cancelled.

First attempt wall clock on the 98 decided runs that have one had a p50 of 300 seconds and a p90 of 354 seconds. The slowest first attempt took 35,917 seconds. The slowest job was test (python-tests), with a median of 267 seconds over 30 samples.

68 of 112 failing is not this bug. The collector counts runs, it does not attribute them, and nothing in the baseline claims otherwise. What the baseline establishes is the scale of the failures and how much of it got rerun. A job that blocks the merge and fails at random is a job people stop reading.

The method notes matter as much. Runs are grouped by UTC day of creation, wall clock runs from start to update on attempt one only, and per-job seconds come from the newest green first attempt validation runs. Bot-written heads that produced no checks are not counted at all, because the bump job does not record whether it pushed. A number that says what it leaves out is worth more than a number that does not. An earlier post made the same rule general for checks: a verdict carries the scope it actually ran. [Every Verdict Carries the Scope It Actually Ran.](https://startaitools.com/posts/a-green-result-only-covers-what-it-ran/)

## What is still open

There was a second suspect, and it did not get fixed. A stub that exceeded a four second fail-open timeout could also have explained a red: the check would have carried on with nothing to read, and the assertion would have failed on what was missing. Nothing supported it, so it was left alone, and the commit says so. An unproven second cause is worth writing down, because the next person to see a red will reach for it.

## Also shipped

- The six assertion sites in three bundled suites, converted to a here-string or a process substitution.
- The guard test that rejects a pipe into a grep carrying a q flag.
- CHANGELOG entries for this change and for two others, with the dated entries that sat above the header moved under the 4.34.0 release they predate.

## Use this

Three things this investigation would repeat:

- Reproduce before you patch. Loop the suspect assertion a thousand times over the same size of output, count the nonzero exits, and confirm the exit code is 141 before you change a line.
- Measure the failures before you decide how much of them is yours. Count decided runs, failures and reruns over a fixed window, and read the method notes so you know what the numbers leave out.
- Replace the pipe with a here-string, `grep -q PATTERN <<<"$VAR"`, and add a guard test over the bundled suites that rejects any line matching `| grep -q`. The test that does it is public: https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_contributing_clanker_portability.py

## Frequently asked questions

### Why does grep report a pattern missing when the output contains it?

Under `set -o pipefail`, `grep -q` exits on its first match while the writer on the left of the pipe still has bytes to send. The writer is killed by SIGPIPE and the shell reports that death as exit code 141. The pipeline returns 141 even though grep matched and returned 0, so the assertion reads the pattern as missing.

### How do I fix a shell assertion that pipes output into grep -q?

Replace the pipe with a here-string, `grep -q PATTERN <<<"$VAR"`. Bash may fork a writer to feed it, but that writer is not a stage of a pipeline, so its death never reaches the status the shell reports. Where the input needed trimming first, process substitution keeps the status with grep too. The two alternatives that were rejected were turning pipefail off around the check, which the rest of the suites depend on, and grep -c, which changes what the assertion computes.

### How do I prove a flaky shell test is the SIGPIPE race?

The proof is a loop over a thousand iterations at a fixed payload size, counting the nonzero exits and checking that the failures carry exit code 141. At 6 KB of synthetic gate output the pipe form failed five times per thousand runs, every one of them exit 141, and the here-string form failed none. The same loop at 20 KB, and pinned to a single CPU, produced more failures, not fewer.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Why does grep report a pattern missing when the output contains it?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Under set -o pipefail, grep -q exits on its first match while the writer on the left of the pipe still has bytes to send. The writer is killed by SIGPIPE and the shell reports that death as exit code 141. The pipeline returns 141 even though grep matched and returned 0, so the assertion reads the pattern as missing."
      }
    },
    {
      "@type": "Question",
      "name": "How do I fix a shell assertion that pipes output into grep -q?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Replace the pipe with a here-string, grep -q PATTERN <<<\"$VAR\". Bash may fork a writer to feed it, but that writer is not a stage of a pipeline, so its death never reaches the status the shell reports. Where the input needed trimming first, process substitution keeps the status with grep too. The two alternatives that were rejected were turning pipefail off around the check, which the rest of the suites depend on, and grep -c, which changes what the assertion computes."
      }
    },
    {
      "@type": "Question",
      "name": "How do I prove a flaky shell test is the SIGPIPE race?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "The proof is a loop over a thousand iterations at a fixed payload size, counting the nonzero exits and checking that the failures carry exit code 141. At 6 KB of synthetic gate output the pipe form failed five times per thousand runs, every one of them exit 141, and the here-string form failed none. The same loop at 20 KB, and pinned to a single CPU, produced more failures, not fewer."
      }
    }
  ]
}
</script>

## Related Posts

- [grep Exit Code 2 in CI: Only Exit 1 Means No Match](https://startaitools.com/posts/grep-exit-code-2-ci-scan-reports-clean/)
- [CI Check Passes Without Reading What It Claims to Check](https://startaitools.com/posts/ci-check-passes-without-reading-anything/)
- [Size CI Workers From cgroup cpu.max, Capped at 4](https://startaitools.com/posts/size-ci-worker-count-from-cgroup-cpu-max/)
