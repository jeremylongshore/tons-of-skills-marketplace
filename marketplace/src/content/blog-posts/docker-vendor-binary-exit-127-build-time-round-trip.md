---
title: "Verify a Vendor Binary Runs at Docker Build Time (Exit 127)"
description: "A round trip run as the runtime user at Docker build time confirms a vendor binary runs. One converter installed fine, then exited 127 on missing libraries."
date: "2026-12-14"
tags: ["docker", "devops", "testing", "debugging"]
featured: false
canonical: "https://startaitools.com/posts/docker-vendor-binary-exit-127-build-time-round-trip/"
---
A Docker build can pass while the vendor binary inside it cannot run. This post covers one case. A web service's Docker image bundled a DWG file converter, and the service's command-line tool reported the converter as installed, yet a valid drawing upload still came back as HTTP 422. The fix is a build step that pushes a real file through the converter as the service's runtime user, so a broken converter should fail the build instead of a customer's upload.

## The setup

DWG is AutoCAD's binary drawing format. The service converts DWG to DXF, a text exchange format, using the ODA File Converter, a third-party tool from the Open Design Alliance. The image installed it from a Debian package. The install step had a size guard: if the file was over 1,000,000 bytes, install it; otherwise print a warning that DWG uploads will return HTTP 422, and skip.

The image built successfully. A valid DWG drawing still got HTTP 422. The service's own command-line tool reported that the converter was installed. Launching the binary exited 127, the status Linux returns when a program cannot be loaded (command not found, or a required shared library missing). The image lacked the libOpenGL, EGL, GLib (gthread) and D-Bus runtime libraries the converter needs.

From the outside, two states looked identical. A skipped install and a broken install both returned a 422. Nothing in the request path told them apart.

## Why the check passed

The original install step asked whether the file was present and large enough. It never asked whether the program ran, so it passed. The updated Dockerfile adds `command -v ODAFileConverter` twice: once as a presence assertion right after the install, and once as the gate that decides whether the real check runs. Neither call proves the binary starts.

I would not trust a container check that stops at presence. It is the cheapest check, and it answers the wrong question.

## What the fix does

There are three changes.

First, the runtime libraries are named explicitly, installed in the same call as the package:

```
apt-get install -y --no-install-recommends \
    libopengl0 libegl1 libglib2.0-0 libdbus-1-3 /tmp/oda.deb
```

The old `dpkg -i ... || apt-get install -f` repair fallback is gone.

Second, the image copies in a verification script and runs it after switching to the runtime user:

```
USER app
RUN if command -v ODAFileConverter >/dev/null; then python scripts/verify_oda_install.py; fi
```

The `if` keeps builds without the converter working. They skip the check.

Third, the script itself is 43 lines. It writes an R2018 DWG in millimeters holding a single line, with the line on a locked layer called Survey. It checks that the first six bytes are `AC1032`, the R2018 signature. Then it runs the app's own converter to get DXF back, reopens that with ezdxf (a Python DXF library), and asserts the units, the line's original handle, its layer, both endpoints and the layer lock. Any mismatch raises an error, and the build stops.

One detail from the Dockerfile matters here. A comment beside the runtime directory setup notes that ezdxf treats any stderr output from ODA as a failure on Linux, which is why the image creates the runtime directory Qt expects before the check runs.

## What was verified

The PR reports these results:

- Baseline failure: reproduced with both the CLI and Chromium.
- Corrected image: passed the native write and read check at build time.
- Converter test suite: 112 tests passed.
- Malformed supplied archive: failed the image build.
- Build without the converter: accepted DXF and reported DWG as unavailable.

One gap matters. The PR does not report running the new check against the old image. The check is shown to pass on the fix. It is not shown to fail on the original. The trial drawings used for the native acceptance runs also live outside Git, so you cannot rerun those trials from the repo.

## What it cost

The PR does not record build time, image size, or the hours spent tracking down the missing libraries. I can't give you a cost number, and I won't guess one.

## What the check does not prove

A round trip proves that one converter version can write and read one drawing on the image as built. It does not prove the converter handles your drawings. The build step will not catch a library that changes after the image is built, although the README documents rerunning the same check on a built image with `docker run --rm cad-review-api-oda python scripts/verify_oda_install.py`.

The full change, with the Dockerfile diff and verification notes, is at https://github.com/jeremylongshore/cad-ai-agent/pull/404.

## Use this

- In your Dockerfile, run a real input through the vendor binary after `USER`, and fail the build on a nonzero exit code. Keep any "is it installed" check only as the gate for that run.
- Run `ldd` on the binary inside the built image and read the stderr of a failing launch, then install each missing library in an explicit line. `ldd` misses libraries a program loads later through `dlopen`, so the real run stays the final word.
- Keep the no-converter build as a tested path that reports the feature as off. Make a converter that is present but broken fail the build.

**Related posts**

- [The Drills Passed. Reality Did Not.](https://startaitools.com/posts/the-drills-passed-reality-did-not/)
- [The Third State: When Your Checkout, Image, and Docker Volume All Disagree](https://startaitools.com/posts/checkout-image-volume-three-way-drift/)
- [Docker Container Security Hardening: What Unit Tests Miss](https://startaitools.com/posts/docker-hardening-your-test-suite-cannot-see/)
