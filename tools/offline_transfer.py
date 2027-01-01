#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Verified copy of user assets to a new folder on an OS-mounted volume.

This does not implement a USB device driver, USB protocol, or privileged
console access. The destination must already be accessible to the host OS.
"""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys
import unicodedata

MARKER = ".kaihen-transfer-incomplete"
CHUNK_SIZE = 1024 * 1024
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL",
                    *(f"COM{i}" for i in range(1, 10)),
                    *(f"LPT{i}" for i in range(1, 10))}


def _name_key(name):
    if (name in {"", ".", ".."} or name.endswith((".", " "))
            or any(ord(c) < 32 or ord(c) == 127 or c in '<>:"/\\|?*'
                   for c in name)
            or name.split(".", 1)[0].upper() in WINDOWS_RESERVED):
        raise ValueError(f"non-portable filename: {name!r}")
    return unicodedata.normalize("NFC", name).casefold()


def _entries(source):
    """Preflight the tree before creating a destination."""
    result = []
    pending = [Path(".")]
    while pending:
        parent = pending.pop()
        keys = set()
        for item in sorted((source / parent).iterdir()):
            key = _name_key(item.name)
            if key in keys or (parent == Path(".") and key == _name_key(MARKER)):
                raise ValueError(f"conflicting filename: {item.name!r}")
            keys.add(key)
            mode = item.lstat().st_mode
            relative = parent / item.name
            if stat.S_ISDIR(mode):
                result.append((relative, True))
                pending.append(relative)
            elif stat.S_ISREG(mode):
                result.append((relative, False))
            else:
                raise ValueError(f"not a regular file or directory: {relative}")
    return result


def _fingerprint(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def _digest(path):
    digest = hashlib.sha256()
    total = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
            total += len(chunk)
    return total, digest.digest()


def _copy_file(source, destination):
    before = source.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(f"source is no longer a regular file: {source}")
    digest = hashlib.sha256()
    total = 0
    with source.open("rb") as incoming:
        if _fingerprint(os.fstat(incoming.fileno())) != _fingerprint(before):
            raise OSError(f"source changed: {source}")
        with destination.open("xb") as outgoing:
            for chunk in iter(lambda: incoming.read(CHUNK_SIZE), b""):
                outgoing.write(chunk)
                digest.update(chunk)
                total += len(chunk)
            outgoing.flush()
            os.fsync(outgoing.fileno())
        if (_fingerprint(os.fstat(incoming.fileno())) != _fingerprint(before)
                or _fingerprint(source.lstat()) != _fingerprint(before)
                or total != before.st_size):
            raise OSError(f"source changed while copying: {source}")
    if _digest(destination) != (total, digest.digest()):
        raise OSError(f"read-back verification failed: {destination}")
    return total


def copy_verified(source, destination):
    """Create a fresh destination; never replace an existing folder or file.

    If an operation fails after the destination is created, the incomplete
    marker stays in that folder. Do not use partial copies.
    """
    source = Path(source)
    if not stat.S_ISDIR(source.lstat().st_mode):
        raise ValueError("source must be an ordinary directory")
    source = source.resolve(strict=True)
    destination = Path(destination)
    _name_key(destination.name)
    destination = destination.parent.resolve(strict=True) / destination.name
    if destination == source or source in destination.parents:
        raise ValueError("destination cannot be inside the source")
    if os.path.lexists(destination):
        raise FileExistsError(f"destination already exists: {destination}")
    entries = _entries(source)

    destination.mkdir()  # exclusive; never merge with an existing folder
    marker = destination / MARKER
    with marker.open("x", encoding="utf-8") as stream:
        stream.write("Transfer incomplete. Do not use this folder.\n")
        stream.flush()
        os.fsync(stream.fileno())
    files, total = 0, 0
    for relative, directory in entries:
        if directory:
            (destination / relative).mkdir()
        else:
            total += _copy_file(source / relative, destination / relative)
            files += 1
    marker.unlink()
    return files, total


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory of your own assets")
    parser.add_argument("destination", type=Path,
                        help="new directory on an already mounted volume")
    args = parser.parse_args(argv)
    try:
        files, total = copy_verified(args.source, args.destination)
    except (OSError, ValueError) as error:
        print(f"Transfer failed: {error}", file=sys.stderr)
        print("Do not use a partial destination; retry with a new folder.",
              file=sys.stderr)
        return 1
    print(f"Verified {files} files ({total} bytes). Safely eject the volume "
          "using your operating system before disconnecting.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
