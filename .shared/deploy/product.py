#!/usr/bin/env python3
"""The product's own deploy commands (docs/architecture/app.yaml `deploy`), run by the pack, and
the pack's own checks of what they did. The only code that reads the deploy credential.

How to deploy is the product's: `deploy.provision`, `deploy.deploy` and, when the environment has
a permanent address apart from each deployment's, `deploy.promote` are its own scripts, written and sealed by its foundation (architecture-format.md, `deploy`). The pack
runs them from a clean copy of the commit being deployed (its tracked files only, `export`),
never from the checkout, and then checks for itself: the revision at the address, the seed, the
probes. This file names no provider and calls none.

The credential is read as data from ~/.bdd-pack/deploy.env (lines NAME=value; $BDD_DEPLOY_ENV
names another file, for the fakes), and only when `deploy.credentials` names a variable: with
`credentials: []` the command reads no file and needs none; what the snapshot records is still
scrubbed with the file's values when one is on the machine (`snapshot.redacted`). Only the variables it names are set, and only in the
environment of the one command's process (run.Command): never in the pack's own environment, an
argument list or a file. Everything a command printed is redacted (every value of the credential
file, when it was read, and the seed key) before it is recorded, given to a writer or posted.

Each command gets, besides those variables, $BDD_STATE_DIR (<the product's folder>/deploy, made
700: kept between runs, outside the repository, where the scripts keep the record of what they
created) and:

  provision  $BDD_SEED_KEY, when deploy.seed is there       last line: the environment's address
                                                            (the permanent one, with promote)
  deploy     $BDD_REVISION                                  last line: the new deployment's address
                                                            (without promote: the one provision printed)
  promote    $BDD_DEPLOYMENT (the address `deploy` printed) last line: the permanent address

Exit 0: done. Exit 2: nothing in the files can mend it (class `provider`: the run stops). Any
other exit, a command past its limit (deploy.timeouts.<command>, at most settings.yaml
deploy.<command>_seconds, which is the limit when none is given) or no address on the last line:
the files' fault (class `script`), with the output's end (12000 characters). A missing
credential file or variable is class `token`, before anything runs.

An address is a URL with the scheme and the host `deploy.address` declares
(<scheme>://<host>[:<port>][/<path>]; a host declared with a leading dot is a suffix; hosts
declared apart are the permanent address's for provision and promote, each deployment's for
deploy), with no credential, query or fragment (appform.address_taken). A product sealed before
rc.24 declares none: its addresses are https, any host, as rc.23 read them.

As a module: Failed, Refused, credentials, secrets_of, seed_key, state_dir, export, command,
address, same, answers, revision, seed, REPAIRABLE, TRANSIENT, COMMANDS.
"""
import contextlib
import fcntl
import io
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
GATES = os.path.join(os.path.dirname(HERE), "gates")
sys.path.insert(0, HERE)
sys.path.insert(0, GATES)

import yaml  # noqa: E402

import appform  # noqa: E402
import projects  # noqa: E402
import run  # noqa: E402
import safe  # noqa: E402
import state  # noqa: E402

SETTINGS = (yaml.safe_load(open(os.path.join(GATES, "settings.yaml"))) or {}).get("deploy") or {}
COMMANDS = ("provision", "deploy", "promote")
REPAIRABLE = {"script", "revision", "seed", "probe", "promote"}
TRANSIENT = {"token", "provider"}
SHA = re.compile(r"^[0-9a-f]{40}$")
SECRET_LENGTH = 20  # a value this long in an address is taken for a credential, never recorded
OUTPUT = 11500  # of a command's output in a reason: with the line that names the command, 12000 at most


class Failed(Exception):
    """A deploy step failed: `cls` is its class (3.3 of the rc.20 plan), the message why."""

    def __init__(self, cls, message, **extra):
        super().__init__(message)
        self.cls = cls
        self.extra = extra


class Refused(Exception):
    """Refused before anything was done."""


# ------------------------------------------------------------------- the credential, as data

def _credential_path():
    p = os.environ.get("BDD_DEPLOY_ENV")
    return os.path.abspath(p) if p else os.path.join(safe.real_home(), ".bdd-pack", "deploy.env")


def _values():
    """Every NAME=value of the credential file (a file, never an environment value)."""
    path = _credential_path()
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read(64 * 1024)
    except FileNotFoundError:
        raise Failed("token", f"no credential file at {path} (the workshop's bin/deploy-token writes it)")
    except OSError as e:
        raise Failed("token", f"the credential file cannot be read: {e.strerror}")
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        k, eq, v = line.partition("=")
        if eq and re.match(r"^[A-Z_][A-Z0-9_]*$", k.strip()):
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            values[k.strip()] = v
    return values


def credentials(names, values=None):
    """{name: value} for exactly the names `deploy.credentials` lists, from `values` (one read of
    the file) or a new read; a missing file or name is class `token`, naming the variable (never a
    value)."""
    values = _values() if values is None else values
    missing = [n for n in names if not values.get(n)]
    if missing:
        raise Failed("token", f"the credential file holds no {', '.join(missing)} (deploy.credentials names "
                              f"{'it' if len(missing) == 1 else 'them'}; the workshop's bin/deploy-token sets a line)")
    return {n: values[n] for n in names}


def seed_key(d, create=False):
    """The key the seed endpoint requires, kept in the product's folder (mode 600)."""
    p = os.path.join(d, "seed.key")
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:
                raise Refused("the seed key file must be a regular file, mode 600")
            return f.read().strip()
    except FileNotFoundError:
        if not create:
            return None
    key = secrets.token_hex(32)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(key + "\n")
    return key


def secrets_of(d, values=None):
    """Every value of the credential file (`values`, one read of it, or a new read) and the seed
    key: what `state.redact` takes out."""
    out = []
    try:
        out += [v for v in (_values() if values is None else values).values() if v]
    except Failed:
        pass
    try:
        k = seed_key(d)
        if k:
            out.append(k)
    except (Refused, OSError):
        pass
    return out


def state_dir(repo):
    """$BDD_STATE_DIR: the product's deploy scripts' own folder, the same in every run, outside the
    repository (700)."""
    d = os.path.join(state.product_dir(repo), "deploy")
    if os.path.islink(d):
        raise Refused(f"{d} is a link")
    os.makedirs(d, 0o700, exist_ok=True)
    os.chmod(d, 0o700)
    return d


# ------------------------------------------------------------------- the copy a command runs in

def export(sha, dest):
    """The tracked files of commit `sha`, unpacked into `dest` (empty): what the commands run in,
    never the checkout. tarfile's `data` filter: nothing outside `dest`, no device."""
    if not SHA.match(sha or ""):
        raise Refused(f"{sha!r} is not a 40-character commit")
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("TMPDIR") or "/tmp",
           "LANG": "C", "GIT_CONFIG_NOSYSTEM": "1"}
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "tar.umask=022",
                        "archive", "--format=tar", sha], capture_output=True, timeout=600, env=env)
    if p.returncode:
        raise Refused(f"git archive {sha[:12]}: {p.stderr.decode('utf-8', 'replace').strip()[-300:]}")
    try:
        with tarfile.open(fileobj=io.BytesIO(p.stdout), mode="r:") as t:
            t.extractall(dest, filter="data")
    except tarfile.FilterError as e:
        raise Failed("script", f"the tree at {sha[:12]} cannot be unpacked apart: {e}")
    return dest


class Exported:
    """`with Exported(sha) as tree:` a copy of the commit's tracked files, thrown away after."""

    def __init__(self, sha):
        self.sha = sha
        self.root = None

    def __enter__(self):
        self.root = safe.make("deploy-tree")
        tree = os.path.join(self.root, "tree")
        os.mkdir(tree)
        return export(self.sha, tree)

    def __exit__(self, *a):
        safe.discard_quietly(self.root)


# ------------------------------------------------------------------- running a command

def address(stdout, declared=None, command=None):
    """The last non-empty line of what a command printed, as an address, when it has the scheme
    and the host `declared` (deploy.address; None: https, any host; hosts declared apart: those of
    `command`'s address) and no credential, query or fragment; None otherwise (a line that does
    not even parse, a bad port included, is none too). It is returned as printed, without a
    trailing slash."""
    lines = [x.strip() for x in (stdout or "").splitlines() if x.strip()]
    if not lines or not appform.address_taken(lines[-1], declared, command=command):
        return None
    return lines[-1].rstrip("/")


def same(a, b):
    """Whether two addresses (each taken by `address`) are the same: scheme and host as urlsplit
    lower-cases them, the port, the path without a trailing slash."""
    try:
        x, y = urllib.parse.urlsplit(a), urllib.parse.urlsplit(b)
        return (x.scheme, x.hostname, x.port, x.path.rstrip("/")) == (y.scheme, y.hostname, y.port, y.path.rstrip("/"))
    except (ValueError, AttributeError, TypeError):
        return False


_LOCK = {"fd": None, "depth": 0}


@contextlib.contextmanager
def deploy_lock(repo):
    """The product's deploy lock, held for the block: one rehearsal or snapshot step's whole
    sequence of commands at a time (they share its record, $BDD_STATE_DIR, and its permanent
    address). Re-entered by the same process, it is held once."""
    if _LOCK["depth"]:
        _LOCK["depth"] += 1
        try:
            yield
        finally:
            _LOCK["depth"] -= 1
        return
    d = state.product_dir(repo)
    fd = os.open(os.path.join(d, ".deploy.lock"), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        _LOCK.update(fd=fd, depth=1)
        yield
    finally:
        _LOCK.update(fd=None, depth=0)
        os.close(fd)


def _tail(p, secret):
    out = state.redact(p.stdout or "", secret).rstrip()
    err = state.redact(p.stderr or "", secret).rstrip()
    # Up to OUTPUT characters in all: stdout's end (a third, when stderr has more), then stderr's.
    out = out[-(OUTPUT // 3 if len(err) > OUTPUT * 2 // 3 else OUTPUT):]
    err = err[max(0, len(err) - (OUTPUT - len(out))):]
    text = (f"--- stdout, last lines ---\n{out}\n" if out else "") + \
           (f"--- stderr, last lines ---\n{err}\n" if err else "")
    return text or "(it printed nothing)\n"


def command(name, tree, repo, deploy, extra=None):
    """Run `deploy.<name>` in `tree` with the credential's variables, $BDD_STATE_DIR and `extra`;
    (the address its last line names, its output redacted). Failed with the class of 3.3."""
    if name not in COMMANDS:
        raise Refused(f"no deploy command {name}")
    names = deploy.get("credentials") or []
    # One read, and only when a credential is named: the child's variables and the redaction list
    # come from it. With none named no file is read; the seed key alone is redacted.
    every = _values() if names else {}
    values = credentials(names, every)
    d = state.product_dir(repo)
    secret = secrets_of(d, every)
    env = {**values, "BDD_STATE_DIR": state_dir(repo), **(extra or {})}
    top = appform.ceiling("deploy", name)
    limit = appform.limit(deploy, name, top)
    whose = "the product's own limit, `deploy.timeouts` in app.yaml" if limit < top else "the pack's limit"
    # One deploy command of a product at a time: they share its record ($BDD_STATE_DIR).
    with deploy_lock(repo):
        try:
            p = run.Command(deploy[name], tree, env, root=tree, label=f"deploy.{name}").run(timeout=limit)
        except run.Refused as e:
            raise Failed("script", state.redact(f"deploy.{name} was not run: {e}", secret), command=name)
        except subprocess.TimeoutExpired:
            raise Failed("script", f"deploy.{name} ran past its {limit} s and was stopped ({whose})", command=name)
    text = _tail(p, secret)
    if p.returncode == 2:
        raise Failed("provider", f"deploy.{name} exited 2: nothing in the files can mend it\n{text}", command=name)
    if p.returncode:
        raise Failed("script", f"deploy.{name} exited {p.returncode}\n{text}", command=name)
    declared = deploy.get("address")
    url = address(p.stdout, declared, name)
    if url is None:
        raise Failed("script", f"deploy.{name} exited 0 but its last line is no address the product declares "
                               f"({appform.address_form(declared, command=name)})\n{text}", command=name)
    if any(v in url for v in secret if len(v) >= SECRET_LENGTH):
        # An address is recorded whole: one that holds the seed key or a token-length value of the
        # credential file is never written or returned. A short value (a team's name, which a
        # provider puts in its addresses; decision 9 of the rc.20 plan) stays allowed, redacted
        # wherever an address is shown.
        raise Failed("script", f"deploy.{name} printed an address that holds a value of the credential file; it is "
                               f"not recorded: an address names no credential\n{text}", command=name)
    return url, text


# ------------------------------------------------------------------- the pack's own checks

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # a redirect is an answer, never followed: it would carry the seed key elsewhere


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def _post(url, body, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST")
    for k, v in headers.items():
        req.add_header(k, v)
    req.add_header("Content-Type", "application/json")
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, r.read(1024 * 1024)
    except urllib.error.HTTPError as e:
        return e.code, e.read(1024 * 1024)
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, str(getattr(e, "reason", e)).encode()


def answers(url, path):
    """What `url` + `path` answers: the body, stripped, of a 200; None otherwise."""
    status, body = projects.get(url + path, timeout=int(SETTINGS.get("http_seconds", 60)))
    return body.strip() if status == 200 else None


def revision(url, sha, path):
    """The deployment at `url` answers app.yaml's `revision` with exactly `sha`. No credential."""
    status, body = projects.get(url + path, timeout=int(SETTINGS.get("http_seconds", 60)))
    if status is None:
        raise Failed("provider", f"{url}{path} gave no answer: {body}")
    if status != 200 or body.strip() != sha:
        raise Failed("revision", f"{url}{path} answers {status} {body.strip()[:60]!r}, not {sha}")


def seed(url, sha, endpoint, key):
    """Only after the revision check: POST the seed endpoint with the seed key; the answer must be
    JSON with `loaded` > 0."""
    if not key:
        raise Failed("seed", "no seed key on this machine: provision runs first")
    status, data = _post(url + endpoint, {"revision": sha}, {"Authorization": f"Bearer {key}"},
                         int(SETTINGS.get("http_seconds", 60)) * 5)
    text = (data or b"")[:300].decode("utf-8", "replace")
    if status is None:
        raise Failed("provider", f"the seed at {endpoint} gave no answer: {text}")
    if status != 200:
        raise Failed("seed", f"the seed at {endpoint} answered {status}: {text}")
    try:
        doc = json.loads(data or b"null")
    except ValueError:
        doc = None
    loaded = doc.get("loaded") if isinstance(doc, dict) else None
    if not isinstance(loaded, int) or isinstance(loaded, bool) or loaded <= 0:
        raise Failed("seed", f"the seed at {endpoint} answered 200 but loaded no content ({text[:200]})")
    return loaded
