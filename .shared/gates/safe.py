#!/usr/bin/env python3
"""The one way the pack deletes a folder tree.

A tree is deleted only inside a root this module allocated (or adopted) and recorded, and the
record is checked again at the moment of deletion: the root must still be the same folder
(device and inode), the target must lie strictly below it, and every step from the root to the
target is opened relative to its parent without following a link, so a path swapped between the
check and the delete cannot lead outside. No pattern, no shell, no `rm`.

The records live outside the roots, in $BDD_ALLOC_DIR (default ~/.cache/bdd-pack/alloc), one
JSON file per root.

Usage: safe.py make <purpose> [--parent <dir>]   allocate a new root, print its path
       safe.py adopt <dir> <purpose>             record an existing folder (e.g. $ARTIFACTS_DIR)
       safe.py remove <target> --root <root>     delete <target> (a file or a tree) below <root>
       safe.py discard <root>                    delete an allocated root itself, and its record
As a module: make, adopt, remove, discard, discard_quietly, release, Refused.
"""
import hashlib
import json
import os
import pwd
import stat
import sys
import tempfile
import time

sys.dont_write_bytecode = True


class Refused(Exception):
    """A deletion the rules do not allow: nothing was deleted."""


def real_home():
    """The account's own home, from the system's user database, never from $HOME: a command
    run with a home of its own must still be kept out of the real one."""
    return os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)


def _records():
    d = os.environ.get("BDD_ALLOC_DIR") or os.path.join(real_home(), ".cache", "bdd-pack", "alloc")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def _record_path(root):
    return os.path.join(_records(), hashlib.sha256(root.encode()).hexdigest() + ".json")


def _never(path):
    """Folders that may never be a root, nor contain one by being its parent chain's top."""
    home = real_home()
    bad = {os.path.realpath(os.path.expanduser("~")), "/", home, os.path.dirname(home), "/Users", "/home", "/tmp", "/private", "/private/tmp",
           "/var", "/private/var", "/opt", "/usr", "/System", "/Library", "/Applications",
           os.path.realpath(tempfile.gettempdir())}
    return path in bad


def _write_record(root, purpose, adopted=False):
    st = os.lstat(root)
    rec = {"path": root, "dev": st.st_dev, "ino": st.st_ino, "purpose": purpose, "adopted": adopted,
           "pid": os.getpid(), "created": time.time()}
    tmp = _record_path(root) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(rec, f)
    os.replace(tmp, _record_path(root))
    return rec


def make(purpose, parent=None):
    """Allocate a new empty root and record it; returns its real path."""
    if not purpose.replace("-", "").isalnum():
        raise Refused(f"purpose {purpose!r}: letters, digits and '-' only")
    if parent is not None:
        parent = os.path.realpath(parent)
        if not os.path.isdir(parent):
            raise Refused(f"parent {parent} is not a folder")
    root = os.path.realpath(tempfile.mkdtemp(prefix=f"bdd-{purpose}-", dir=parent))
    _write_record(root, purpose)
    return root


def adopt(path, purpose):
    """Record an existing folder as a root (one made by someone else, such as Archon's
    $ARTIFACTS_DIR). It must be a real folder, not a link, and not a system or home folder."""
    if not path:
        raise Refused("no folder given")
    if os.path.islink(path):
        raise Refused(f"{path} is a link")
    root = os.path.realpath(path)
    if not os.path.isdir(root):
        raise Refused(f"{root} is not a folder")
    if _never(root) or root.count(os.sep) < 3:
        raise Refused(f"{root} may not be a root")
    if not _adoptable(root):
        raise Refused(f"{root} is not this run's $ARTIFACTS_DIR; only that folder may be adopted")
    if os.path.exists(_record_path(root)):
        return root
    _write_record(root, purpose, adopted=True)
    return root


def _adoptable(root):
    """The folder the engine made for this run: $ARTIFACTS_DIR exactly (or, for the fakes, a
    folder under $BDD_ADOPT_ROOT). Another run's folder is not this run's to adopt."""
    if os.environ.get("ARTIFACTS_DIR") and root == os.path.realpath(os.environ["ARTIFACTS_DIR"]):
        return True
    fake = os.environ.get("BDD_ADOPT_ROOT")
    return bool(fake) and root.startswith(os.path.realpath(fake) + os.sep)


def _load(root):
    """The checked record of `root`: it exists and still names this very folder."""
    if not root:
        raise Refused("no root given")
    if os.path.islink(root):
        raise Refused(f"root {root} is a link")
    real = os.path.realpath(root)
    try:
        fd = os.open(_record_path(real), os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as f:
            rec = json.load(f)
    except (OSError, ValueError):
        raise Refused(f"{real} is not a root this module allocated or adopted")
    st = os.lstat(real)
    if rec.get("path") != real or rec.get("dev") != st.st_dev or rec.get("ino") != st.st_ino \
            or not stat.S_ISDIR(st.st_mode):
        raise Refused(f"{real} is no longer the folder that was recorded")
    if _never(real):
        raise Refused(f"{real} may not be a root")
    return real, rec


def _same(st, rec):
    return (st.st_dev, st.st_ino) == (rec.get("dev"), rec.get("ino"))


_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _rmtree_at(dir_fd, name):
    """Delete the entry `name` of the folder open as `dir_fd`, never following a link."""
    st = os.stat(name, dir_fd=dir_fd, follow_symlinks=False)
    if not stat.S_ISDIR(st.st_mode):
        os.unlink(name, dir_fd=dir_fd)
        return
    fd = os.open(name, _DIR, dir_fd=dir_fd)
    try:
        if os.fstat(fd).st_ino != st.st_ino:
            raise Refused(f"{name} changed while it was being deleted")
        for entry in list(os.scandir(fd)):
            _rmtree_at(fd, entry.name)
    finally:
        os.close(fd)
    os.rmdir(name, dir_fd=dir_fd)


def _parts(real_root, target, root_spelled=None):
    """The components from the root down to `target`, which must lie strictly below it."""
    if not target:
        raise Refused("no target given")
    if any(p == ".." for p in target.split(os.sep)):
        raise Refused(f"{target}: no '..'")
    if os.path.isabs(target):
        # Spelled under the root as given or as its real path (so /tmp and /private/tmp agree);
        # nothing of the target itself is resolved: its components are opened one by one below
        # without following links, so a link anywhere on the way is refused, not erased.
        full = None
        for base in (real_root, os.path.abspath(root_spelled or real_root)):
            t = os.path.normpath(target)
            if t != base and t.startswith(base + os.sep):
                full = os.path.join(real_root, os.path.relpath(t, base))
                break
        if full is None:
            raise Refused(f"{target} is not strictly below the root {real_root}")
    else:
        full = os.path.normpath(os.path.join(real_root, target))
    if full == real_root or not full.startswith(real_root + os.sep):
        raise Refused(f"{target} is not strictly below the root {real_root}")
    parts = os.path.relpath(full, real_root).split(os.sep)
    if any(p in ("", ".", "..") for p in parts):
        raise Refused(f"{target}: no '.', '..' or empty part")
    return parts


def remove(target, root):
    """Delete `target` (a file or a whole tree) strictly below the recorded `root`. A target that
    does not exist is not an error. Returns True when something was deleted."""
    real_root, rec = _load(root)
    parts = _parts(real_root, target, root)
    fd = os.open(real_root, _DIR)
    try:
        if not _same(os.fstat(fd), rec):
            raise Refused(f"{real_root} changed while it was being opened")
        for p in parts[:-1]:
            try:
                nfd = os.open(p, _DIR, dir_fd=fd)
            except FileNotFoundError:
                return False
            except OSError as e:
                raise Refused(f"{p} in {target} is not a folder (or is a link): {e}")
            os.close(fd)
            fd = nfd
        try:
            _rmtree_at(fd, parts[-1])
        except FileNotFoundError:
            return False
        return True
    finally:
        os.close(fd)


def discard(root):
    """Delete a root this module allocated (never one it adopted), everything in it, and its
    record. The root is first renamed, through its parent folder, to a hidden quarantine name in
    the same folder, and checked there against the record; only then is the tree walked."""
    real_root, rec = _load(root)
    if rec.get("adopted"):
        raise Refused(f"{real_root} was adopted, not allocated: only what is below it may be deleted")
    parent, name = os.path.split(real_root)
    pfd = os.open(parent, _DIR)
    try:
        if not _same(os.stat(name, dir_fd=pfd, follow_symlinks=False), rec):
            raise Refused(f"{real_root} changed while it was being opened")
        quarantine = f".bdd-discard-{os.getpid()}-{rec['ino']}"
        os.rename(name, quarantine, src_dir_fd=pfd, dst_dir_fd=pfd)
        if not _same(os.stat(quarantine, dir_fd=pfd, follow_symlinks=False), rec):
            raise Refused(f"{real_root} was replaced while it was being set aside; left as {quarantine}")
        _rmtree_at(pfd, quarantine)
    finally:
        os.close(pfd)
    try:
        os.unlink(_record_path(real_root))
    except FileNotFoundError:
        pass


def release(root):
    """Forget a root without deleting it (it was renamed into place as a finished install)."""
    real = os.path.realpath(root)
    for p in {_record_path(real), _record_path(root)}:
        try:
            os.unlink(p)
        except FileNotFoundError:
            pass


def discard_quietly(root):
    """discard(), for a cleanup that must not mask the error it runs after: a refusal or an
    OS error is printed, not raised."""
    try:
        discard(root)
    except (Refused, OSError) as e:
        print(f"safe.py: {root} was not removed: {e}", file=sys.stderr)


def main(argv):
    try:
        if len(argv) >= 2 and argv[0] == "make":
            parent = argv[argv.index("--parent") + 1] if "--parent" in argv else None
            print(make(argv[1], parent))
        elif len(argv) == 3 and argv[0] == "adopt":
            print(adopt(argv[1], argv[2]))
        elif len(argv) == 4 and argv[0] == "remove" and argv[2] == "--root":
            remove(argv[1], argv[3])
        elif len(argv) == 2 and argv[0] == "discard":
            discard(argv[1])
        else:
            print(__doc__.split("Usage:")[1].split("As a module")[0].rstrip(), file=sys.stderr)
            return 2
    except Refused as e:
        print(f"safe.py: refused (nothing more was deleted): {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
