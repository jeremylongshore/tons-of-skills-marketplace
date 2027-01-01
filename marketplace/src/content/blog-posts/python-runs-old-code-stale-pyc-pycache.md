---
title: "Python Runs Old Code After an Edit? Check __pycache__"
description: "Python reuses a cached .pyc when the source's size and whole-second mtime match, so an edit can run old code. Start with -B and -X pycache_prefix to stop it."
date: "2026-12-31"
tags: ["python", "debugging", "testing", "automation"]
featured: false
canonical: "https://startaitools.com/posts/python-runs-old-code-stale-pyc-pycache/"
---
Python can run the old version of a file you have just changed, and it gives no error. This matters if your program writes Python files and runs them straight away, or if you save a hash of a source folder as proof of which code ran. Below is a short demo of the fault, and the two flags that prevent it.

Paste this into a shell in an empty folder:

```bash
echo 'print("old")' > solver.py
echo 'import solver' > main.py
python3 main.py
echo 'print("new")' > solver.py
python3 main.py
```

The second run should print `new`. I ran this 20 times on each of four Python versions (3.10.19, 3.11.14, 3.12.3 and 3.14.10), and the second run printed `old` in 74 of 80 tries.

## Why it happens

The first time Python imports a module, it compiles the source and saves the result as a `.pyc` file in a folder called `__pycache__`. On the next import it compares two numbers saved in that file with the source: the size, and the modification time. If both match, it runs the saved copy and does not compile the source.

The time is saved in whole seconds. `old` and `new` have the same number of letters, and the script changes the file within a second, so both numbers match. The other 6 tries printed `new`, most likely because the change landed in the next second. In a separate check I waited a second before the change, and the new code ran.

The same thing can happen without a fast edit, if something copies files and keeps or fixes their times. I imitated that by giving the old and new source the same time by hand, and the old code ran on every version.

Only imported code is affected. Python compiles the file you start directly, so `python3 solver.py` runs the new code. `python3 -m solver` finds the file the way an import does, so it uses the cache.

## How this came up

A private project has AI models write optimization solvers, and it scores each one in a sandbox. For each run it saves a hash of the solver's folder, so that anyone can check later which code produced the score.

The hash skipped `__pycache__`, which is reasonable, because those files change without the source changing. But the sandbox still mounted the folder with `__pycache__` inside. A contributor showed that an old `.pyc` file could run in place of the source, while the hash stayed the same as for a clean folder. The record then named code that had not run.

They proved it with cache files planted for the test. I have no record of a real score that was affected.

## What prevents it

I made one folder with new source and an old `.pyc` file, then started Python in different ways. The results were the same on all four versions:

| How Python was started | Code that ran |
|---|---|
| no flags | old |
| `-B` | old |
| `-B --check-hash-based-pycs always` | old |
| `-B`, with `PYTHONPYCACHEPREFIX` set to an empty folder | new |
| `-B` and `-E` (or `-I`), with the same variable set | old |
| `-B -X pycache_prefix=<empty folder>` | new |
| `-B -X pycache_prefix=<empty folder>` and `-E` (or `-I`) | new |

`-I` also removes the script's folder from the import path, so `main.py` cannot find `solver`. For the `-I` runs I added the folder back in code.

`-B` stops Python writing cache files. It still reads the ones that are there. The `--check-hash-based-pycs` flag only affects a different kind of `.pyc` file, one that stores a hash of the source.

A cache prefix tells Python to keep its cache in another folder, so it does not look in `__pycache__`. You can set it with the environment variable or with the `-X` flag. The variable is ignored when Python starts with `-E` or `-I`, because both tell it to ignore `PYTHON*` variables. The flag still works.

You need `-B` as well. Without it, Python fills the new folder with cache files, and those go stale in the same way. I ran the demo with the prefix alone, using one folder for both runs, and the second run printed `old` in 70 of 80 tries. With both flags on both runs it printed `new` in all 80. This is the command:

```bash
empty=$(mktemp -d)
python3 -B -X pycache_prefix="$empty" main.py
```

This makes Python slower to start, because it also ignores the saved bytecode of the standard library and of every installed package. A script with six standard library imports took 145 ms normally and 647 ms with both flags on Python 3.12.3. On each of the other three versions it also took more than four times as long.

If no cache exists for your own files yet, `-B` alone is enough. The standard library keeps its cache, but Python compiles your own files on every start. With 20 modules of 300 lines each on Python 3.12.3, a start took 106 ms instead of 54 ms. I ran the demo from an empty folder with `-B` on both runs, and the second run printed `new` in all 80 tries. Every Python process that imports those files has to use `-B`, because one that does not will leave a cache behind.

The flags do not pass to another Python that your program starts through `subprocess`. I started a program with both flags in a folder that had an old cache, and its child still ran the old code. Setting `PYTHONPYCACHEPREFIX` to the empty folder and `PYTHONDONTWRITEBYTECODE=1` in the environment fixed that. If you use `-B` alone, the child needs only `PYTHONDONTWRITEBYTECODE=1`. The variables do not help a child that is started with `-E` or `-I`.

I ran all of this on Linux. I did not test Windows, macOS or PyPy.

## What the project did instead

The project runs solvers inside a sandbox, so the fix went there. Before each run, it covers the `__pycache__` folders with empty read-only ones. Python finds no cache there and compiles the source. Only the project's own folders are covered, so the standard library keeps its cache. Nothing on disk is deleted, and the saved hashes did not change.

The first version crashed every run of a solver that had one `__pycache__` folder inside another. Once the outer one was covered, there was nowhere to mount a cover for the inner one. A review that ran the change found this, and now only the outermost folder is covered, which hides the rest. The change added three tests, and each one fails on the old code.

The cost is that Python compiles the solver's files again on every run. That time has not been measured for these solvers.

## Use this

- If a program writes Python files and then runs them, start every run with `-B` in a folder that has no `__pycache__`. If a cache may already be there, use `-B -X pycache_prefix=<empty folder>`. Both make Python start more slowly, and the second more so. Set the matching environment variables for child processes.
- If you hash a source folder to show which code ran, either refuse a folder that contains `__pycache__` or make sure Python cannot read it. A hash that skips the cache does not cover it.
- If an edit seems to have no effect, delete `__pycache__` and run again before you debug the code. Python's rules for when it trusts a cache file are in the [import reference](https://docs.python.org/3/reference/import.html#pyc-invalidation), and the flags are in the [command line reference](https://docs.python.org/3/using/cmdline.html).

## Related Posts

- [Python Imports a Different Pillow Than pip freeze Shows](https://startaitools.com/posts/python-imports-stale-package-pip-freeze-shows-pinned-version/): another case where the code that runs is not the code on record.
- [Gitleaks or Semgrep Clean Scan: Hash Every Policy Input](https://startaitools.com/posts/gitleaks-clean-scan-prove-which-config-ran/): what a hash has to cover before it proves anything about a run.
