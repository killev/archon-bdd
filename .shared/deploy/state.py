#!/usr/bin/env python3
"""A product's own state on this machine, shared by the pack's deploy steps (product.py, snapshot.py):
one folder per product repository, `<root>/<owner>__<name>/`, where <root> is ~/.bdd-pack/live
($BDD_LIVE_DIR for the fakes; the folder keeps its name, or every provisioned product would be
provisioned again).

  state.json     the product reservation, every snapshot attempt (its budget), what the permanent
                 address serves (`remote`), and the evidence each pull request's merge requires
                 (an older state's `current` and `candidates` are kept, unread)
                 (rc.20: also the permanent address `provision` last printed, `address`; what
                 the snapshot's provision did, `provisioned`; each deployment by its key,
                 `deployments`)
  deploy/        $BDD_STATE_DIR: the product's own deploy scripts' record of what they created
                 (ids only), kept between runs (product.py)
  seed.key       the key the seed endpoint requires (mode 600)
  provider.json  an older product's ledger (rc.19 and before), kept and read by nobody

Every read and write holds the product's lock (an flock on `.lock`); files are opened without
following a link and replaced whole (written beside, then renamed). A folder is made 700, a
file written 600.

As a module: product_dir, locked, load, save, read_json, write_json, redact, repo_parts, now.
"""
import contextlib
import fcntl
import json
import os
import re
import stat
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gates"))
import safe  # noqa: E402

_REPO = re.compile(r"^([A-Za-z0-9.-]+)/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$")


class Refused(Exception):
    """Nothing was done: the reason says why."""


def now():
    return time.time()


def repo_parts(repo):
    """(host, owner, name) of `host/owner/name`; refused otherwise."""
    m = _REPO.match(repo or "")
    if not m or any(p in (".", "..") for p in m.groups()):
        raise Refused(f"{repo!r} is not host/owner/name")
    return m.groups()


def _dir(path):
    """The folder, made (700) where missing."""
    try:
        os.makedirs(path, 0o700, exist_ok=True)
    except (FileExistsError, NotADirectoryError):
        raise Refused(f"{path} is not a folder")
    return path


def root():
    base = os.environ.get("BDD_LIVE_DIR")
    if base:
        parent = os.path.dirname(os.path.abspath(base))
        if not os.path.isdir(parent):
            raise Refused(f"$BDD_LIVE_DIR's parent {parent} is not a folder")
        return _dir(os.path.abspath(base))
    home = safe.real_home()
    _dir(os.path.join(home, ".bdd-pack"))
    return _dir(os.path.join(home, ".bdd-pack", "live"))


def product_dir(repo):
    _, owner, name = repo_parts(repo)
    return _dir(os.path.join(root(), f"{owner}__{name}"))


@contextlib.contextmanager
def locked(repo):
    """The product's lock, held for the block (one writer of its state at a time)."""
    d = product_dir(repo)
    fd = os.open(os.path.join(d, ".lock"), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield d
    finally:
        os.close(fd)


def read_json(d, name, default):
    try:
        fd = os.open(os.path.join(d, name), os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return default
    with os.fdopen(fd) as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
            raise Refused(f"{name} in {d} is not the account's own regular file")
        try:
            return json.load(f)
        except ValueError as e:
            raise Refused(f"{name} in {d} is not JSON: {e}")


def write_json(d, name, value, mode=0o600):
    dfd = os.open(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        tmp = f".{name}.{os.getpid()}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, mode, dir_fd=dfd)
        with os.fdopen(fd, "w") as f:
            json.dump(value, f, indent=1, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


def load(d):
    st = read_json(d, "state.json", {})
    for k in ("attempts", "evidence"):
        st.setdefault(k, {})
    for k in ("reservation", "remote"):
        st.setdefault(k, None)
    return st


def save(d, st):
    write_json(d, "state.json", st)


_URL_CRED = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+(:[^/\s@]*)?@")
_BEARER = re.compile(r"(?i)\b(bearer|token)(\s+|=|:\s*)[A-Za-z0-9._~+/=-]{8,}")


def redact(text, secrets=()):
    """`text` with every given secret value, every URL credential (scheme://user:pass@) and every
    bearer-looking value replaced: what may be printed, recorded or posted on an issue."""
    out = str(text)
    for s in sorted({x for x in secrets if isinstance(x, str) and len(x) >= 4}, key=len, reverse=True):
        out = out.replace(s, "[redacted]")
    out = _URL_CRED.sub(lambda m: m.group(1) + "[redacted]@", out)
    out = _BEARER.sub(lambda m: m.group(1) + m.group(2) + "[redacted]", out)
    return out
