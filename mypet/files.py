"""Saving the dog's files so that a power cut cannot lose it.

write() puts the new text safely on the disk before it takes the old file's place, and keeps the last
good one beside it as .bak. read() falls back to that when a file is damaged. A file that is missing is
only missing: the .bak is not used then, so removing a file still means starting without it.
"""

import contextlib
import fcntl
import json
import os
import shutil

from . import journal


class Damaged(ValueError):
    """A file, and its .bak if it has one, cannot be read."""


def _parse(path):
    with open(path, "rb") as f:
        data = f.read()
    try:
        d = json.loads(data)
    except ValueError as e:                # not JSON, or not text at all
        raise Damaged(path) from e
    if not isinstance(d, dict):
        raise Damaged(path)
    return data, d


def read(path):
    """The dict saved at path, or the one in its .bak if path is damaged. Raises FileNotFoundError if
    there is no file, and Damaged if neither can be read."""
    try:
        return _parse(path)[1]
    except Damaged:
        try:
            d = _parse(path + ".bak")[1]
        except (OSError, Damaged):
            journal.write("damaged", file=os.path.basename(path))
            raise Damaged(path) from None
        journal.write("restored", file=os.path.basename(path))
        return d


def write(path, d):
    """Save d at path. Nothing is written if it is there already."""
    data = json.dumps(d, indent=1).encode()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    aside = None
    try:
        if _parse(path)[0] == data:
            return
        aside = path + ".bak"
    except FileNotFoundError:
        pass
    except Damaged:
        aside = path + ".damaged"          # never over a good .bak
    tmp = path + ".tmp"
    with open(tmp, "wb", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        f.write(data)
        f.flush()
        _to_disk(f.fileno())
    if aside:
        _keep(path, aside)
    os.replace(tmp, path)


def keep_private(home):
    """Make the saves already in home, and their backups, readable by you only. Files are written that way
    now, but older ones were not. Only the game's own files are touched: home may hold others."""
    for name in os.listdir(home):
        if name.startswith(("pet.json", "memory.json", "learned.json", "settings.json")):
            with contextlib.suppress(OSError):
                os.chmod(os.path.join(home, name), 0o600)


def _to_disk(fd):
    """On a Mac fsync leaves the data in the drive's own cache, which a power cut empties."""
    full = getattr(fcntl, "F_FULLFSYNC", None)
    if full is not None:
        try:
            fcntl.fcntl(fd, full)
            return
        except OSError:                    # some disks cannot
            pass
    os.fsync(fd)


def _keep(path, aside):
    """Give path a second name, so that there is never a moment without a file at path."""
    with contextlib.suppress(FileNotFoundError):
        os.remove(aside)
    try:
        os.link(path, aside)
    except OSError:                        # a disk with no hard links
        shutil.copyfile(path, aside)
        with contextlib.suppress(OSError):
            os.chmod(aside, 0o600)
