---
title: "HiGHS time_limit: Why a Second LP Run Stops at Once"
description: "HiGHS counts time_limit across all runs of an LP object but per run for a MIP. Adding getRunTime() fixes the LP and makes the MIP overrun."
date: "2026-12-30"
tags: ["python", "debugging", "testing", "automation"]
featured: false
canonical: "https://startaitools.com/posts/highs-time-limit-second-run-lp-stops-mip-overruns/"
---
If you solve an optimization model with HiGHS, change it and solve it again on the same Python object, the second solve can stop at once and report "Time limit reached". The usual repair fixes that for one kind of model and makes another kind run far past its time budget. HiGHS is open source software that finds the cheapest answer allowed by a set of constraints, and `highspy` is its Python package.

The two kinds are linear programs (LP, every variable can be a fraction) and mixed-integer programs (MIP, some variables must be whole numbers). If your code runs either kind more than once under a time budget, you will get the right `time_limit` for each, a four-line helper that sets it, and a short check to run on your own models.

## Two clocks

HiGHS checks `time_limit` against two different clocks. When one `Highs` object is run again, the limit for an LP counts all earlier run time on that object. The limit for a MIP starts from zero on each run. The usual repair adds `getRunTime()`, the total time the object has spent running, to the limit. That is right for the LP and wrong for the MIP.

I ran each kind several times on one object with a budget of 2 seconds. The models were random covering problems, too hard to finish in 2 seconds, and the cost of one column changed before the second run. These are the times on `highspy` 1.15.1:

| Run on the same object | LP | MIP |
|---|---|---|
| First run, limit 2 s | 2.01 s | 2.00 s |
| Second run, limit 2 s | 0.00 s | 2.01 s |
| Later run, limit `getRunTime()` + 2 s | 2.02 s | 6.01 s |

Every run in the table ended with "Time limit reached", so the status alone does not separate a full run from an empty one. Calling `clearSolver()` before the LP run did not help: it also stopped at 0.00 s. Version 1.16.1, the latest release when I checked, gave the same results within 0.02 s. Both ran on one shared 8-core Linux machine.

The clock follows how the run is solved, not how the model was built. I solved a MIP for 2.00 s, then set `solve_relaxation` to `True`, which drops the whole-number rule and solves an LP. With the same limit that second run stopped at 0.00 s. With `getRunTime()` plus 2 it finished in 0.02 s with status "Optimal". The answer was 0.02 s away, and the first setting never looked for it.

The option's own description says only "Time limit (seconds)". The explanation for the LP half is in a [comment in the C header](https://github.com/ERGO-Code/HiGHS/blob/v1.15.1/highs/interfaces/highs_c_api.h): the clock "is not reset on entry to `Highs_run`", and the work-around is to call `Highs_zeroAllClocks` before each run. The Python package has no such method in 1.15.1 or 1.16.1. The MIP solver [declares a separate timer of its own](https://github.com/ERGO-Code/HiGHS/blob/v1.15.1/highs/mip/HighsMipSolver.h).

## How the wrong rule got saved

This came up in a private project where AI models write optimization solvers. The solvers have a hard time limit, and a program still running at the limit scores zero.

A Claude Opus 5.6 agent working on one solver found the LP half. After a 4.3 s LP, a rerun with a 3 s limit stopped in 0.01 s. The agent saved the lesson "set the limit to `getRunTime()` plus the time allowed", with no mention of MIPs. One candidate solver already had a shared helper that did this for every run.

Claude Fable 5.2, coordinating the work, measured both kinds of run before passing the advice on. A MIP with a 2 s budget ran 6.05 s. It sent the correction to that agent and to the one auditing the candidate. The Claude Opus 5.6 agent reproduced the result and corrected its saved lesson.

The helper did no damage in that candidate. Its MIP function built a new `Highs` object for every run, and an independent source audit confirmed the overrun could not happen there. No program lost an answer to this. The prompt that asks for solvers now states both halves. Whether that changes the programs has not been measured.

## A helper for both kinds of run

```python
def run_for(h, seconds, is_mip):
    used = 0.0 if is_mip else h.getRunTime()
    h.setOptionValue("time_limit", used + seconds)
    return h.run()
```

`is_mip` means the run is solved as a MIP. With `solve_relaxation` on, pass `False`. Three runs of each kind with a 2 s budget took 2.01, 2.01 and 2.01 s for the LP, and 2.01, 2.00 and 2.01 s for the MIP.

A new `Highs` object for every run avoids the question, because both clocks start at zero. The cost is passing the whole model again and losing the solver's starting point from the last run.

To see which clock your own model uses, run it twice. Pick a model too hard to finish within the limit. An LP that has already reached its optimum tells you nothing.

```python
import time

h.setOptionValue("time_limit", 2.0)
for _ in range(2):
    t = time.monotonic()
    h.run()
    print(round(time.monotonic() - t, 2), h.modelStatusToString(h.getModelStatus()))
```

If the second time is close to zero and the status is "Time limit reached", the limit is counting earlier runs.

## What is known upstream, and what I did not test

After measuring this I found that it was already reported. [HiGHS issue 4011](https://github.com/ERGO-Code/HiGHS/issues/4011), opened on 2026-12-23, describes the same two clocks on 1.16.1. It adds two things I did not test. Quadratic programs use the same clock as an LP. And when you give a MIP a partial starting solution, the LP that completes it uses the lifetime clock too, so no single value of `time_limit` is right for that run.

A [change that adds `zeroAllClocks` to `highspy`](https://github.com/ERGO-Code/HiGHS/pull/4048) was merged on 2026-12-29. It is not in 1.16.1, and I have not tested it. In a [2023 issue about the same timers](https://github.com/ERGO-Code/HiGHS/issues/1331), a maintainer called this "a feature to be changed in v2.0". Measure again after an upgrade.

## Use this

- For an LP run again on one object, set `time_limit` to `getRunTime()` plus your budget. For a MIP, set the budget alone. The exception is a MIP with a partial starting solution, where neither value is right.
- Search your code for `getRunTime()` inside a shared solve helper, and check whether a MIP can reach it on an object that has already run.
- Run the two-run check above on each kind of model you solve, and again after each HiGHS upgrade.

## Related Posts

- [PostgreSQL now() vs statement_timestamp() After a Lock Wait](https://startaitools.com/posts/postgresql-now-stale-after-lock-wait/): another time check that read the wrong clock.
- [Python Imports a Different Pillow Than pip freeze Shows](https://startaitools.com/posts/python-imports-stale-package-pip-freeze-shows-pinned-version/): check what is installed before you trust a version number.
