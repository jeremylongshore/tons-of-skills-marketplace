---
title: "Docker Exit Code 0 With OOMKilled True: Why --rm Hides It"
description: "Docker's exit code covers only the main process. If the kernel kills a worker for memory, the container can exit 0. Read OOMKilled, which --rm deletes."
date: "2027-01-01"
tags: ["docker", "debugging", "testing", "automation"]
featured: false
canonical: "https://startaitools.com/posts/docker-exit-code-0-process-oomkilled/"
---
A Docker container can exit 0 after one of its processes was killed for using too much memory (an out-of-memory, or OOM, kill). If you run batch jobs, tests or CI steps with a memory limit and judge them by the exit code, such a run counts as a success even though part of its work may be missing. Below are two ways to catch it, one of which works with `--rm`, the option that deletes a container when it ends.

This program starts one worker that uses memory until something stops it:

```python
# demo.py
import multiprocessing as mp

def worker():
    data = []
    while True:
        data.append(b"x" * 10_000_000)

if __name__ == "__main__":
    p = mp.Process(target=worker)
    p.start()
    p.join()
    print("done")
```

Run it with a limit of 128 MB, then ask Docker what happened. Do not run it without a limit, because it would use up the memory of the whole machine.

```bash
docker run --name oom-demo --memory 128m --memory-swap 128m \
  -v "$PWD/demo.py:/demo.py:ro" python:3.12-slim python /demo.py
echo $?
docker inspect --format '{{.State.OOMKilled}}' oom-demo
docker rm oom-demo
```

It prints `done`, then `0`, then `true`, and the last command prints the container's name. I ran it 50 times and got exit code 0 with `OOMKilled` true every time.

## Why the exit code is 0

At the memory limit, the Linux kernel picks a process in the container and kills it. Here it picked the worker, which was using nearly all the memory. The main process was still running. It never checked how the worker ended, so it finished normally.

The container's exit code is the exit code of its main process. Docker keeps the memory kill in a separate field, `State.OOMKilled`. The [API definition](https://github.com/moby/moby/blob/docker-v29.1.4/api/swagger.yaml#L5766-L5771) says it shows "whether a process within this container has been killed because it ran out of memory since the container was last started".

That field is stored with the container, so `docker run --rm` deletes it when the run ends. `docker inspect` then answers "no such object". A restart clears it too. I left a main process running after its worker was killed, and the flag was true. After `docker restart` it was false.

Shell scripts hide the kill in the same way. `hog.py` is the same memory loop without a worker. I ran each command 5 times under the same limit, and all 5 runs agreed:

| What runs the loop | Command in the container | Exit code | `OOMKilled` |
|---|---|---|---|
| Main process | `python hog.py` | 137 | true |
| Shell | `sh -c 'python hog.py; echo done'` | 0 | true |
| Shell with `-e` | `sh -ec 'python hog.py; echo done'` | 137 | true |
| Pipe with `-e` | `sh -ec 'python hog.py \| cat'` | 0 | true |
| Pipe with `pipefail` | `bash -eo pipefail -c 'python hog.py \| cat'` | 137 | true |
| Nothing (a clean program) | `python -c 'print(1)'` | 0 | false |

Exit code 137 does not prove a memory kill. A container I stopped with `docker kill` also exited with 137, and its flag was false.

## How this came up

A private project has AI models write optimization solvers, and it runs them under a memory limit in two places. One is a sandbox built on a systemd service. The other is a check that runs each finished program once in its final Docker image.

A contributor built a test solver whose worker goes over the limit while the parent already holds a valid answer. The sandbox reported it as out of memory in 4 of 4 runs, because systemd's default is to stop the whole service when one of its processes is killed this way. In Docker, the parent wrote its answer and exited 0. The Docker check used `--rm` and read only the exit code, so it would have passed that run.

The check now reads the flag, and a memory kill fails the run whatever the exit code is. We confirmed it on a Linux host with the real image and the real limit. I have no record of a real solver that was affected.

## Fix 1: keep the container until you have read the flag

```bash
#!/bin/bash
# job.sh: takes the arguments of docker run, without --rm or -d
id=$(docker create "$@") || exit 1
trap 'docker rm -f -v "$id" >/dev/null' EXIT

docker start -a -i "$id"
code=$?
oom=$(docker inspect --format '{{.State.OOMKilled}}' "$id")
if [ "$oom" != false ]; then
    echo "exit code $code, OOMKilled=${oom:-unknown}" >&2
    exit 1
fi
exit "$code"
```

Start it with `bash job.sh --memory 128m --memory-swap 128m`, then the other options, the image and the command. It makes the container first and keeps its ID, so it can only remove a container it made itself. For the demo it prints `done`, then `exit code 0, OOMKilled=true`, and exits 1. A program that exits 3 still gives 3. If the flag cannot be read, the job fails. A command that cannot start also gives 1, where `docker run` would give 127 for a missing command.

Without `--rm`, removing the container is your job, and a stop signal at the wrong moment gets in the way. I sent the script a TERM signal one second into a run, and 0 of 20 containers were left behind. I then sent it 0.02 and 0.05 seconds after the start, while Docker was still making the container. That left 38 of 40 containers behind. None of them was running, but they still have to be deleted.

My first version of this script used `docker run --name`, and the same early signal left 32 of 40 containers running. `docker rm -f` does nothing if the container does not exist yet, and then the container starts. The first version of the project's fix had that fault too: a TERM in the first 8 ms left a container running in 55 of 80 tries. The project's tool now holds stop signals back while it starts or checks a process. It also waits until the container exists, or the `docker run` command has ended, before it removes anything. It left none behind in 560 tries. A SIGKILL or a host crash can still leave one.

In the project's tool, reading the flag and removing the container took about 30 ms more per run than `--rm` did (median of 20 runs on the contributor's Mac).

## Fix 2: keep `--rm` and ask the kernel from inside

The kernel counts memory kills for each control group (cgroup), which is how Linux applies the container's limit. With cgroup v2 you can read that count inside the container before it exits:

```bash
docker run --rm --memory 128m --memory-swap 128m \
  -v "$PWD/demo.py:/demo.py:ro" python:3.12-slim sh -c '
  python /demo.py; code=$?
  grep -qx "oom_kill 0" /sys/fs/cgroup/memory.events || exit 1
  exit $code'
```

This exits 1 for the demo, 0 for a clean program and 3 for a program that exits 3. `--rm` still does the cleaning up. This fix needs a shell and `grep` in the image, and it cannot report anything if the shell itself is killed, though the exit code is then not 0. If the file is missing, as it would be without cgroup v2, every run fails. The count is described in the [kernel's cgroup v2 documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html).

If the image has an `ENTRYPOINT`, that program gets `sh -c ...` as its arguments, and the check may never run. I built an image with `demo.py` as its entrypoint, and the command above exited 0. Put `--entrypoint sh` before the image name and start the arguments after it with `-c`, and it exits 1 as it should. This skips whatever else the entrypoint did.

There is also a side effect. The shell is now the main process, so `docker stop` signals the shell and not your program. I tried it with a program that shuts down cleanly on TERM. Started directly, it exited 0. Behind the shell, it never got the signal, and Docker killed the container when the wait, which I had set to 3 seconds, ran out.

Both fixes treat any memory kill as a failure. If your program is meant to lose a worker and retry, that is too strict, and the program should check its workers itself. In Python, a killed worker shows as `exitcode` -9 on `multiprocessing.Process`, and `ProcessPoolExecutor` raises `BrokenProcessPool`. `multiprocessing.Pool` gave no error at all: my call waited until its own 8-second timeout.

## What I did not test

My runs were on one machine, with Docker 29.1.4 on Linux 6.8 and cgroup v2. I did not test cgroup v1, Podman, Docker Compose, Kubernetes, or a real service such as a web server with workers. Kubernetes should behave differently: since version 1.28, on cgroup v2, it has the kernel kill every process in the container together. Version 1.32 added a setting, [`singleProcessOOMKill`](https://kubernetes.io/docs/reference/config-api/kubelet-config.v1beta1/), that turns this off.

## Use this

- Find the places where you run `docker run --rm` with a memory limit and read only the exit code. Add one of the two checks above.
- In shell scripts that run inside a container, use `set -e`, and in bash also `pipefail` if there are pipes. Without them, a killed command can end in exit code 0. They do not cover every case, and they do not help when the program itself ignores a killed worker, which is the case for `demo.py`.
- Run `demo.py` through your own pipeline with your own image (it needs Python), after checking that the memory limit is really set. If the job passes, the pipeline cannot see that a worker was killed.

## Related Posts

- [Python subprocess Timeout: Kill the Whole Process Tree](https://startaitools.com/posts/python-subprocess-timeout-kill-process-tree/): killing the process you started leaves the ones it started.
- [grep Exit Code 2 in CI: Only Exit 1 Means No Match](https://startaitools.com/posts/grep-exit-code-2-ci-scan-reports-clean/): an exit code that common shell habits hide.
