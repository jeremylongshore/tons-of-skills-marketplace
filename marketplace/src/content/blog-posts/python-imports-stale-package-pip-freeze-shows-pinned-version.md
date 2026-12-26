---
title: "Python Imports a Different Pillow Than pip freeze Shows"
description: "Python can import an older Pillow while pip freeze shows the pinned version. Compare imported files with RECORD to catch it."
date: "2026-12-25"
tags: ["python", "testing", "debugging", "docker"]
featured: false
canonical: "https://startaitools.com/posts/python-imports-stale-package-pip-freeze-shows-pinned-version/"
---
A dependency check can pass while the program runs a different copy of the package than the one it checked. The version from package metadata matches the pin, pip freeze and pip check (pip's own reports on what is installed) agree, and a smoke test runs clean. Python can still import an older copy from an earlier directory on its search path. If you pin a Python package for a security fix, that older copy can be the vulnerable one.

This post gives you a short check that compares the imported files with the installer's own records, plus a list of what it cannot catch.

## What broke

The project is a tool that measures and revises CAD drawings. It depends on Pillow (the Python imaging library). Every released Pillow through 13.0.0 is affected by CVE-2026-137940, a flaw in its ImageMath module. No patched release existed yet, so the project pinned the [upstream fix](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08) as a source archive, by commit and by SHA-256 (a fingerprint of a file's exact bytes). That snapshot reports version 13.1.0.dev0.

The project already had a verifier script. It checked the version in the package metadata and the recorded archive digest, then ran three small image examples. In a test environment with a stray `PIL` directory (the folder Pillow's code lives in) first on `PYTHONPATH`, the script passed. The metadata said 13.1.0.dev0. Python had imported 13.0.0.

All three smoke examples, PNG, JPEG and ImageMath, ran successfully against the wrong installation. The metadata was correct for the installed package. Nothing compared it with the code Python had loaded.

## Why the metadata looked right

Import and metadata lookup are two separate searches. Directories in the `PYTHONPATH` environment variable come before `site-packages` on `sys.path` (the list of directories Python searches for imports), and the import takes the first match. [`importlib.metadata`](https://docs.python.org/3/library/importlib.metadata.html) (the standard library module that reads installed package metadata) searches `sys.path` separately for `.dist-info` folders, the metadata an installer writes beside each package. A directory holding only `PIL` answers the import but not the metadata lookup. The version still comes from the real install in site-packages.

I reproduced it separately with two released versions on Python 3.12.3: Pillow 12.0.0 installed in a virtual environment, and an 11.3.0 `PIL` directory with no `.dist-info` beside it first on `PYTHONPATH`.

```text
metadata:       12.0.0
pip freeze:     pillow==12.0.0
pip check:      No broken requirements found.
PNG round trip: (32, 16)
imported:       11.3.0 .../bare/PIL/__init__.py
```

Running the same reproduction with [`python -I`](https://docs.python.org/3/using/cmdline.html#cmdoption-I), which ignores `PYTHONPATH`, imported 12.0.0.

## The check

This is a generic version of the project's fix. It pins the expected version, then compares each imported module's path and SHA-256 with [`RECORD`](https://packaging.python.org/en/latest/specifications/recording-installed-packages/), the file in `.dist-info` where the installer lists installed files and their hashes.

```python
import base64, hashlib, sys
from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path


def verify(dist_name, expected, *module_names):
    dist = distribution(dist_name)
    if dist.version != expected:
        sys.exit(f"metadata says {dist_name} {dist.version}, expected {expected}")
    records = {Path(f.locate()).resolve(): f for f in dist.files or ()}
    for name in module_names:
        path = Path(import_module(name).__file__).resolve()
        entry = records.get(path)
        if entry is None:
            sys.exit(f"{name} loaded from {path}, not from {dist_name} {expected}")
        if entry.hash is None or entry.hash.mode != "sha256":
            sys.exit(f"{name} has no recorded SHA-256")
        digest = hashlib.sha256(path.read_bytes()).digest()
        if base64.urlsafe_b64encode(digest).rstrip(b"=").decode() != entry.hash.value:
            sys.exit(f"{name} differs from its installation record")
    print(f"{dist_name} {expected}: {len(module_names)} modules match")


verify("pillow", "12.0.0", "PIL", "PIL.Image", "PIL._imaging", "PIL.ImageMath", "PIL._imagingmath")
```

I ran it against seven cases. Case 3 is why the expected version is an argument.

1. Clean environment: `pillow 12.0.0: 5 modules match`, exit 0.
2. Older `PIL` directory with no metadata first on the path: `PIL loaded from .../bare/PIL/__init__.py, not from pillow 12.0.0`, exit 1.
3. Older copy with its own `.dist-info` first on the path: the metadata lookup finds the stray copy too. My first draft took no expected version and passed it as `pillow 11.3.0: 5 modules match`. The code above fails with `metadata says pillow 11.3.0, expected 12.0.0`, exit 1.
4. Same-version `PIL` directory with no metadata: rejected as loaded from elsewhere, exit 1.
5. Same-version copy with its own `.dist-info`: passes, exit 0. This is the blind spot.
6. `ImageMath.py` edited after install: `PIL.ImageMath differs from its installation record`, exit 1.
7. Native `_imagingmath` file missing: `ImportError`, exit 1.

The project's own verifier was tested against five bad environments, and it rejected all five: a stale 13.0.0 import, a second same-version directory, a missing native module, and changed native and Python ImageMath files. Clean pip and uv-created environments passed. Verification now runs in the builds of both API container images, as the application user, after build dependencies are removed. The archive digest check stays, because it answers a different question: which source the installed package was built from.

## What it cannot catch

- Case 5 passes. A complete, internally consistent copy of the expected version in a different place looks correct. The check proves the imported files match one install at the right version. It does not prove that install is the one you meant to load.
- It checks only the modules you name. Any other module in the package goes unchecked.
- The check relies on trusted local installation records. Anything that rewrites the records along with the files will pass.
- It runs at build or verification time. Nothing here watches a running process.

The stale-import situation was reproduced deliberately on a development setup. There is no record of it reaching production.

The verifier change and its test evidence are in [the pull request](https://github.com/jeremylongshore/cad-ai-agent/pull/443).

## Use this

- Pin the expected version in your install check and fail on any mismatch, because metadata lookup can follow a stray `.dist-info` folder.
- Compare each imported module's resolved path and SHA-256 with `RECORD`, native modules included, and run the check inside the built image as the runtime user.
- To look at one environment by hand, run `python -c "import PIL; print(PIL.__version__, PIL.__file__)"` with your package's import name, and compare the result with `pip freeze`.

## Related Posts

- [Testing the packed npm tarball instead of the repository copy](https://startaitools.com/posts/npm-files-allowlist-module-not-found-test-tarball/)
- [Running a real file through a vendor binary as the runtime user at Docker build time](https://startaitools.com/posts/docker-vendor-binary-exit-127-build-time-round-trip/)
