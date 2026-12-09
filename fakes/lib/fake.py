"""What every fake shares: the ok/FAIL lines and the count, running commands, git, and running a pack
script against the fake host (fake-host.py) as Archon runs a `script:` node. For scenarios under
fakes/run only: they read PACK, FAKES and FAKE_ROOT from the environment fakes/run builds.

    from fake import *            # with fakes/lib on sys.path (each run.py puts it there)

A scenario prints `ok   <what>` or `FAIL <what>` per check, `== <n> failed` at the end, and exits 0
only when nothing failed (finish()).
"""
import json
import os
import shlex
import subprocess
import sys

PACK = os.environ["PACK"]
FAKES = os.environ["FAKES"]
FAKE_ROOT = os.environ["FAKE_ROOT"]
LIB = os.path.dirname(os.path.abspath(__file__))
G = os.path.join(PACK, ".shared", "gates")
BUN = os.environ.get("BDD_BUN") or "bun"


def pinned_archon(version="0.18.0"):
    """The pinned Archon binary: the workshop's (bin/archon downloads it), or inside the bdd Archon
    container the image's own /usr/local/bin/archon. The path is returned even when absent, for
    the caller's message."""
    w = os.path.join(os.environ.get("FAKE_WORKSHOP", ""), ".archon-home", "bin", f"archon-{version}")
    if os.access(w, os.X_OK):
        return w
    if os.environ.get("BDD_CONTAINER_WALL") == "1" and os.access("/usr/local/bin/archon", os.X_OK):
        return "/usr/local/bin/archon"
    return w

_fails = 0


def ok(what):
    print(f"ok   {what}", flush=True)


def fail(what):
    global _fails
    _fails += 1
    print(f"FAIL {what}", flush=True)


def check(cond, what, why=""):
    """ok(what) when cond holds, else fail(what, with why appended when given)."""
    if cond:
        ok(what)
    else:
        fail(f"{what}{': ' + why if why else ''}")
    return bool(cond)


def bump():
    """Count a failure that a child already printed (a check run inside another process)."""
    global _fails
    _fails += 1


def judge(program, *args, cwd=None):
    """Run a Python program (on stdin) that prints its own ok/FAIL lines; count its FAILs. A crash
    with no FAIL line is a FAIL of its own."""
    r = run(["python3", "-", *[str(a) for a in args]], cwd=cwd, input=program, merge=True)
    out = r.out.rstrip("\n")
    if out:
        print(out, flush=True)
    global _fails
    n = sum(1 for l in out.split("\n") if l.startswith("FAIL"))
    _fails += n
    if r.rc != 0 and n == 0:
        fail(f"a check crashed (exit {r.rc})")
    return r


def tree_sums(folder):
    """Every file under the folder with its sha256: {relative path: digest}."""
    import hashlib
    out = {}
    for base, _, files in os.walk(folder):
        for f in files:
            p = os.path.join(base, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, folder)] = hashlib.sha256(fh.read()).hexdigest()
    return out


def sums_diff(a, b):
    """The paths that differ between two tree_sums, as short lines."""
    return [f"{'-' if k in a else ''}{'+' if k in b else ''} {k}" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


def note(what):
    print(f"note {what}", flush=True)


def failed():
    return _fails


def finish():
    print(f"== {_fails} failed", flush=True)
    sys.exit(0 if _fails == 0 else 1)


class Result:
    def __init__(self, rc, out, err):
        self.rc, self.out, self.err = rc, out, err

    @property
    def both(self):
        return self.out + self.err

    def __repr__(self):
        return f"Result(rc={self.rc}, out={self.out!r}, err={self.err!r})"


def run(cmd, cwd=None, env=None, input=None, merge=False, extra_env=None, timeout=None):
    """Run a command (a list, or a string for bash -c), capture its output, never raise on its
    exit status. merge=True puts stderr into out, as `2>&1` does."""
    if isinstance(cmd, str):
        cmd = ["bash", "-c", cmd]
    e = dict(os.environ if env is None else env)
    if extra_env:
        e.update(extra_env)
    p = subprocess.run(cmd, cwd=cwd, env=e, input=input, text=True, timeout=timeout,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT if merge else subprocess.PIPE)
    return Result(p.returncode, p.stdout or "", "" if merge else (p.stderr or ""))


def must(cmd, cwd=None, **kw):
    """Run a setup command that has to work: stop the scenario when it does not (as set -e did)."""
    r = run(cmd, cwd=cwd, **kw)
    if r.rc != 0:
        sys.stderr.write(f"setup command failed ({r.rc}): {cmd}\n{r.out}{r.err}\n")
        sys.exit(r.rc or 1)
    return r.out


GIT = ["git", "-c", "user.email=f@f", "-c", "user.name=f", "-c", "core.hooksPath=/dev/null"]


def git(*args, cwd=None, check_=True, **kw):
    """git with a fixed author and no hooks; stops the scenario on a failure unless check_=False."""
    r = run(GIT + list(args), cwd=cwd, **kw)
    if check_ and r.rc != 0:
        sys.stderr.write(f"git {' '.join(args)} failed ({r.rc}) in {cwd}:\n{r.out}{r.err}\n")
        sys.exit(r.rc or 1)
    return r


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    if mode is not None:
        os.chmod(path, mode)
    return path


def read(path, default=None):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        if default is not None:
            return default
        raise


def jload(path):
    with open(path) as f:
        return json.load(f)


def jdump(path, data):
    write(path, json.dumps(data, indent=2) + "\n")


def host(script, *args, state, cwd=None, inputs=None, engine=None, log=None, env_extra=None, pack=None):
    """Run one pack script against the fake host, as Archon would run it in a `script:` node, with
    no Archon and no forge.

    state     the fake forge's state.json; everything else lives in its folder
    cwd       where the script runs (the checkout); default: the current folder
    inputs    {name: value}: workflow inputs, read by input('name') (INPUTS_NAME)
    engine    {NAME: value}: engine variables, such as BASE_BRANCH or NODE_OUTCOMES_FILE
    script    relative to the pack unless absolute
    pack      the pack to run from (default: $PACK), also given as PACK_DIR

    Defaults in the state's folder: FAKE_FORGE_LOG=forge.log, ARTIFACTS_DIR=artifacts, TMPDIR=tmp,
    WORKFLOW_ID=fake-run, PACK_DIR=$PACK. No INPUTS_* of the caller passes through. Returns a
    Result; the exit status is the script's.

    archon-script.preload.ts beside this file is Archon's own archon:script module, written by
    `bin/archon script preload --out archon-bdd/fakes/lib/archon-script.preload.ts`; rewrite it after
    an Archon upgrade (`--check` says whether it is stale)."""
    if not os.path.isfile(state):
        raise SystemExit(f"host: no state file {state}")
    state_dir = os.path.dirname(os.path.abspath(state))
    pack = pack or PACK
    path = script if os.path.isabs(script) else os.path.join(pack, script)
    if not os.path.isfile(path):
        raise SystemExit(f"host: no script {path}")
    env = {k: v for k, v in os.environ.items() if not k.startswith("INPUTS_")}
    env.update({
        "FAKE_FORGE_STATE": state,
        "FAKE_FORGE_LOG": log or os.environ.get("FAKE_FORGE_LOG") or os.path.join(state_dir, "forge.log"),
        "TMPDIR": os.path.join(state_dir, "tmp"),
        "ARTIFACTS_DIR": os.path.join(state_dir, "artifacts"),
        "WORKFLOW_ID": "fake-run",
        "PACK_DIR": pack,
        "PACK": pack,
        "ARCHON_CLI_COMMAND": json.dumps([sys.executable, os.path.join(LIB, "fake-host.py")]),
    })
    os.makedirs(env["TMPDIR"], exist_ok=True)
    os.makedirs(env["ARTIFACTS_DIR"], exist_ok=True)
    for name, value in (inputs or {}).items():
        env["INPUTS_" + name.upper().replace("-", "_")] = str(value)
    for name, value in (engine or {}).items():
        env[name] = str(value)
    if env_extra:
        env.update(env_extra)
    return run([BUN, "--preload", os.path.join(LIB, "archon-script.preload.ts"), path, *args],
               cwd=cwd or os.getcwd(), env=env)


def copy_pack(dst):
    """A copy of the pack without .git, .archon, fakes, caches and node_modules (the wall denies
    every path under a `.archon` folder, so Archon reads such a copy)."""
    import shutil
    for base, dirs, files in os.walk(PACK):
        dirs[:] = [d for d in dirs if d not in (".git", ".archon", "fakes", "__pycache__", "node_modules")]
        rel = os.path.relpath(base, PACK)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in files:
            if f != ".git":
                shutil.copy2(os.path.join(base, f), os.path.join(dst, rel, f))
    return dst


def q(s):
    return shlex.quote(str(s))
