#!/usr/bin/env python3
"""Read ZIP members without extraction and compare every byte to the generated bill."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile


def contained_file(root: Path, relative: str) -> Path:
    parts = PurePosixPath(relative).parts
    if not parts or relative.startswith("/") or "\\" in relative or any(p in {".", ".."} for p in parts):
        raise ValueError("unsafe inventory path")
    current = root
    for index, part in enumerate(parts):
        current /= part
        mode = current.lstat().st_mode
        if stat.S_ISLNK(mode) or (index < len(parts) - 1 and not stat.S_ISDIR(mode)):
            raise ValueError("unsafe inventory file")
    if not current.is_file():
        raise ValueError("inventory input is not a regular file")
    return current


def verify_inventories(root: Path) -> dict:
    root = root.resolve(strict=True)
    manifest = json.loads(contained_file(root, "manifest.json").read_bytes())
    units = manifest["plugins"] + manifest["bundles"] + [manifest["megaZip"]]
    if not 1 <= len(units) <= 1000:
        raise ValueError("invalid archive count")
    files = total_bytes = 0
    for unit in units:
        if not unit["path"].startswith("/downloads/"):
            raise ValueError("invalid download path")
        relative = unit["path"][len("/downloads/") :]
        archive = contained_file(root, relative)
        bill = json.loads(contained_file(root, relative + ".cdx.json").read_bytes())
        components = bill["components"]
        if not 1 <= len(components) <= 100000:
            raise ValueError("invalid inventory size")
        expected = {component["name"]: component for component in components}
        if len(expected) != len(components):
            raise ValueError("duplicate inventory members")
        archive_bytes = 0
        with zipfile.ZipFile(archive) as source:
            entries = source.infolist()
            names = [entry.filename for entry in entries]
            if len(names) != len(set(names)) or set(names) != set(expected):
                raise ValueError("archive member set mismatch")
            for entry in entries:
                component = expected[entry.filename]
                size = int(component["properties"][0]["value"])
                if size < 0 or size > 64 * 1024 * 1024 or entry.file_size != size or entry.is_dir():
                    raise ValueError("archive member size mismatch")
                mode = entry.external_attr >> 16
                if entry.create_system == 3 and stat.S_IFMT(mode) not in {0, stat.S_IFREG}:
                    raise ValueError("archive member is not a regular file")
                archive_bytes += size
                if archive_bytes > 1024 * 1024 * 1024:
                    raise ValueError("archive uncompressed limit exceeded")
                hasher = hashlib.sha256()
                observed = 0
                with source.open(entry) as member:
                    for chunk in iter(lambda: member.read(1024 * 1024), b""):
                        observed += len(chunk)
                        if observed > size:
                            raise ValueError("archive member expanded beyond inventory")
                        hasher.update(chunk)
                if observed != size or hasher.hexdigest() != component["hashes"][0]["content"]:
                    raise ValueError("archive member digest mismatch")
                files += 1
                total_bytes += observed
    return {"archives": len(units), "files": files, "uncompressed_bytes": total_bytes}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify_inventories(args.root)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, zipfile.BadZipFile):
        print("Cowork ZIP inventory verification failed")
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
