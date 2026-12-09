#!/usr/bin/env python3
"""Temporary folders for the gates, and deleting them. The pack runs in the bdd Archon container,
which is the wall; this module keeps the names its callers use.

Usage: safe.py make <purpose> [--parent <dir>]   make a new temporary folder, print its path
       safe.py remove <target> [--root <root>]  delete <target> (a file or a tree; a relative one
                                                below <root>); a missing one is fine
       safe.py discard <root>                   delete a folder made by `make`
As a module: make, adopt, remove, discard, discard_quietly, release, real_home, Refused.
"""
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True


class Refused(Exception):
    """An argument the module cannot use: nothing was deleted."""


def real_home():
    """The account's home (HOME)."""
    return os.path.realpath(os.path.expanduser("~"))


def make(purpose, parent=None):
    """A new empty folder; returns its real path."""
    if not purpose.replace("-", "").isalnum():
        raise Refused(f"purpose {purpose!r}: letters, digits and '-' only")
    return os.path.realpath(tempfile.mkdtemp(prefix=f"bdd-{purpose}-", dir=parent))


def adopt(path, purpose=None):
    """Kept for callers: any existing folder may hold what `remove` deletes."""
    return os.path.realpath(path)


def remove(target, root=None):
    """Delete `target` (a file, a link or a whole tree; a relative one below `root` when given).
    Returns True when something was deleted."""
    if not target:
        raise Refused("no target given")
    if root and not os.path.isabs(target):
        target = os.path.join(root, target)
    if os.path.isdir(target) and not os.path.islink(target):
        shutil.rmtree(target)
        return True
    if os.path.lexists(target):
        os.unlink(target)
        return True
    return False


def discard(root):
    """Delete a folder made by `make`, and everything in it."""
    remove(root)


def release(root):
    """Kept for callers: a folder renamed into place stays."""


def discard_quietly(root):
    """discard(), for a cleanup that must not mask the error it runs after."""
    try:
        discard(root)
    except OSError as e:
        print(f"safe.py: {root} was not removed: {e}", file=sys.stderr)


def main(argv):
    try:
        if len(argv) >= 2 and argv[0] == "make":
            print(make(argv[1], argv[argv.index("--parent") + 1] if "--parent" in argv else None))
        elif len(argv) == 3 and argv[0] == "adopt":
            print(adopt(argv[1]))
        elif len(argv) == 2 and argv[0] == "remove":
            remove(argv[1])
        elif len(argv) == 4 and argv[0] == "remove" and argv[2] == "--root":
            remove(argv[1], argv[3])
        elif len(argv) == 2 and argv[0] == "discard":
            discard(argv[1])
        else:
            print(__doc__.split("Usage:")[1].split("As a module")[0].rstrip(), file=sys.stderr)
            return 2
    except Refused as e:
        print(f"safe.py: refused: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
