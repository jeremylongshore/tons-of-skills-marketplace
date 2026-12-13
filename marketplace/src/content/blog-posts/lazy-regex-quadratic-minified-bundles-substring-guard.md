---
title: "Lazy Regex Slow on Minified Files: Add a Substring Guard"
description: "A lazy regex retries from every character of a statement, so minified bundles go quadratic in CI. A substring guard skips files without the literal text."
date: "2026-12-10"
tags: ["ci-cd", "debugging", "javascript", "performance", "testing"]
featured: false
canonical: "https://startaitools.com/posts/lazy-regex-quadratic-minified-bundles-substring-guard/"
---
A CI check that scans a source tree with a regex can get slow in a way no single file explains. Each file looks cheap. Then one minified bundle arrives, a single line hundreds of kilobytes long, and the check takes minutes. This note shows how to find the pattern responsible with a CPU profile, why a plain substring check in front of it is the safest fix, and how to prove the output did not change.

## The symptom

The check builds a project health report (a JSON file of repository metrics). It reads every executable source file in the repository, looks for places where each file writes a generated artifact, and confirms the recorded report still matches. It runs in a required CI job on every pull request, and twice whenever someone regenerates the artifacts locally.

It took 176 to 177 seconds of wall time on a shared machine. It was also the slowest single step on two pull requests merged the same day. A profile showed why.

## What was slow

A CPU profile showed 80.8 of those seconds inside one regular expression:

```js
/([^\n;]+?)\.write_text\s*\(/g
```

The pattern looks for a Python-style `.write_text(` call and captures the text before it on the same statement. The capture is lazy (`+?`) and not anchored. For every starting position inside a statement, the engine extends the capture one character at a time until it either finds `.write_text(` or hits a newline or semicolon. On ordinary source, statements are short, so this costs nothing.

Minified files break that assumption. A bundle is often one statement that runs for hundreds of kilobytes, with no newlines and few semicolons. The pattern retries from every character of that statement, so its cost grows with the square of the statement length. Double the file and the work roughly quadruples. That is what quadratic means in practice.

The damage multiplied. The scan ran on every executable source once per generated artifact. One slow pattern, times every file, times every artifact.

## The fix: a guard, then a memo

Two changes, both in the report script.

The first is a guard. The pattern cannot match unless the literal text `.write_text` is present. A file without that text cannot produce a match, so the scan can be skipped for it:

```js
if (source.includes('.write_text')) {
  for (const match of source.matchAll(/([^\n;]+?)\.write_text\s*\(/g)) targets.push(match[1]);
}
```

The second is a memo. The write targets for a file depend only on that file's text. The old code recomputed them for every artifact. The new code computes them once per source and stores them in a map that lives for one call to the artifact generator. The map does not persist across runs, so a fresh run starts from zero.

I chose a guard and memo over rewriting the pattern. The guard cannot change what the pattern matches. If the file lacks `.write_text`, the pattern would have returned nothing anyway, so the output is the same by construction rather than by argument. A rewritten pattern needs its own proof that it matches the same set of strings, and that is exactly the kind of proof that fails quietly.

## Proving the output did not change

The change was checked three ways.

**The output.** The health report JSON was regenerated and produced no diff.

**The time.** Wall time for the check dropped from 176 to 177 seconds to 89 to 96 seconds. Time inside the pattern went from 80.8 seconds to something the profile could no longer measure. The timings came from a shared machine at a load average of 9 to 13, so treat the absolute numbers loosely. The ratio is the reliable part.

**The stall.** The new test writes a 300 KB single-statement file into the fixture tree and checks two things: the result must equal the result without that file, and the run must finish under 20 seconds. The comment in the test says it plainly: unguarded, this input takes minutes, and the bound is loose enough for a loaded runner. With the fix set aside, the test did not finish in 100 seconds. With the fix in place, it passes in under a second.

One more test covers the other direction. Before this change, nothing confirmed that a Python producer using `write_text` was still discovered. The guard only skips files without the literal text, so that path should be untouched, and a test now pins it.

## Risk and what remains

The PR rates the risk as low, for a simple reason: the change removes work whose result was already determined. One edge case is worth stating. If a producer wrote through a method spelled differently from `.write_text`, it was not detected before this change either, so the guard does not widen that gap.

The expected effect on CI is roughly 80 seconds off the documentation job. That is the PR's estimate. The job is not finished, though. About a minute of the remaining time is three validator passes over the whole corpus, which took 53, 76 and 4 seconds run alone and about 60 seconds together. The next step is to collect that validator evidence once and reuse it, instead of walking the corpus three times.

The change is in [PR #1936 on tons-of-skills-marketplace](https://github.com/jeremylongshore/tons-of-skills-marketplace/pull/1936), merged 2026-12-10 with 55 lines added and 5 removed.

## Use this

- Profile before you touch a regex. If one pattern owns most of the time, find the call site that runs it and count how many times that site runs per file.
- Put a literal-text check in front of any scan pattern that needs a fixed token to match. Call `includes()` on the token first and skip the regex when it is absent.
- Memoize per-file results when the same file is scanned once per output. Before merging, regenerate the outputs and confirm there is no diff, then add a test with a single-line adversarial input and a time bound.

## Related Posts

- [Size CI worker counts from the cgroup CPU quota, capped at 4](https://startaitools.com/posts/size-ci-worker-count-from-cgroup-cpu-max/)
- [A CI check that passes without reading what it claims to check](https://startaitools.com/posts/ci-check-passes-without-reading-anything/)
