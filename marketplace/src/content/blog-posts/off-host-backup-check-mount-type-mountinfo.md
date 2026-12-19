---
title: "Off-Host Backup Check: Mount Type from /proc/self/mountinfo"
description: "Check a backup destination's filesystem type in /proc/self/mountinfo at write time and refuse non-network mounts, so a local directory cannot pass as off-host."
date: "2026-12-17"
tags: ["devops", "python", "testing", "automation", "architecture"]
featured: false
canonical: "https://startaitools.com/posts/off-host-backup-check-mount-type-mountinfo/"
---
A scheduled job that copies a database dump or journal to a mounted directory can pass every check you wrote and still write to the host's own disk. This post shows how to refuse that write at the moment it happens, by reading the destination's filesystem type from the kernel's mount table.

## What the marker check missed

The shipping job already had a guard. When a destination is set up, the job writes a provisioning marker file into it. Every later run refuses to ship if that marker is missing. That check catches one failure well: a mount point that is not mounted, which is just an empty directory on the local disk.

It misses the failure that matters. A destination provisioned while it was still a plain local directory carries its marker on local disk. From then on every run passes the marker check, every ship succeeds, and the never-shipped alert (the page that fires while no copy exists) clears. The only copy sits on the host it was supposed to protect. When that host dies, the copy dies with it.

A marker proves that someone ran the setup step. It cannot prove where the bytes went.

## Where the check runs

The fix runs at write time, inside the process that is about to write. The commit that added it gives the reason: only the process sees the mount it will write to.

The kernel publishes each process's mount table at `/proc/self/mountinfo`. Every line names a mount point and a filesystem type. The guard does four things:

1. Finds the longest mount point that contains the destination. Matching is by path component, so a sibling directory whose name only starts with the same letters does not count as inside the mount.
2. When two mounts sit at the same point, takes the later line, because that is the one in effect.
3. Compares the type against an allow-list of network filesystems.
4. Refuses everything else.

The allow-list is eight network filesystem types.

```python
OFF_HOST_FILESYSTEMS = frozenset(
    {"nfs", "nfs4", "cifs", "smb3", "ceph", "glusterfs", "fuse.glusterfs", "fuse.sshfs"}
)
```

Local types such as ext4, xfs, btrfs, zfs, tmpfs and overlay never appear on it. A bind mount reports the type of the filesystem underneath, so a bind mount of a local directory is refused as well.

The decision fails closed when it cannot tell.

```python
kind = mount_filesystem(target, mountinfo)
if kind is None:
    raise ShipError("destination_unverifiable")
if kind not in OFF_HOST_FILESYSTEMS:
    raise ShipError("destination_not_off_host")
```

An unreadable table and a table with no mount for the path both raise `destination_unverifiable`. A local type raises `destination_not_off_host`. The two codes tell an operator which problem to chase.

The scope is deliberate. The guard runs only in live environments. In tests and drills, a local temporary directory still ships. It checks only the commands that write. Reading a recovered copy works from any directory, because a restore reads the copy after it has been carried to the recovery host.

When the check refuses, the provision, rebaseline and plain ship commands stop in production, and the last-shipped record stays empty. The never-shipped alert keeps firing. The failure is loud on purpose.

## What the tests cover

The tests feed the function text, not real mounts. The fixture table has a root ext4 mount and an nfs4 mount on the journal path. The cases:

- A sibling directory whose name starts with the same letters resolves to the local filesystem.
- A stacked xfs mount on top of the nfs4 mount wins.
- An escaped space in a mount point decodes correctly.
- Malformed lines are skipped.
- ext4, xfs, btrfs, zfs, tmpfs, overlay and an unknown fuse type are refused.
- Every allow-listed type is accepted.
- An empty or missing table is refused.
- The test environment still accepts a local directory.
- A refused command leaves the last-shipped record empty.

Six test modules covering the restore drill, the receiver, acceptance, test selection, the personal-data scan and the staging compose file passed: 109 tests in 122.63 seconds. In the wider lane, 605 tests passed and one failed. That failure was a stale ordering assertion. It was fixed and the test re-run. A production-mode restore drill against synthetic data finished with 40 PASS, 0 FAIL and exit 0.

The limits are plain. Nothing in that run mounted a real network share, and the drill used synthetic data. The guard proves the type of the mount. It does not prove that the far end is the right machine or that the share is healthy.

## What broke on the way

The first hosted CI run failed one meta-test. The new receiver test reads deployment docs, and the CI lane's classifier had not registered it as a document reader. The fix was the registration. The re-run went green.

The work ran as a long session with Claude Opus 5.5 acting as delegated technical lead. That session dispatched implementation subagents per task and reviewed their commits.

## Also shipped

- The egress proxy is now recreated on every release. Before, releases left it on its previous image. Production egress was 12 days old while the web tier was 5.
- The receiver-side units and installer were deleted from this repository. The same evening they were built, another repository was found to own that host's definitions, and two owners of one host drift. The ship command, its guard and the restore drill stayed.

## Use this

- Before any copy job writes to its destination, read the destination's filesystem type from `/proc/self/mountinfo` and refuse anything outside your network filesystem list. Treat an unreadable table as a refusal.
- Test the guard with fixture text, not real mounts. Cover a local root, a network mount, a stacked mount on top of it, a sibling path that shares a prefix, and an empty table.
- Limit the check to commands that write, and leave restore reads open. The reference implementation is [workflow/shipping.py](https://github.com/intent-solutions-io/catalyst-onboarding-v2/blob/main/workflow/shipping.py).

## Related Posts

- [Four checks that confirmed a name instead of a fact](https://startaitools.com/posts/the-check-that-only-confirmed-a-name/)
- [Three copies of the key, none of the passphrase](https://startaitools.com/posts/three-copies-of-the-key-none-of-the-passphrase/)
- [Nothing read it, so nothing failed](https://startaitools.com/posts/nothing-read-it-so-nothing-failed/)
