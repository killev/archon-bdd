#!/usr/bin/env python3
"""The one way the gates start a command the product wrote: the app's lifecycle commands
(docs/architecture/app.yaml), the UI tests' runner (tests/run.sh), the linter
(docs/architecture/code.yaml), and the pack's own Node scripts that load the product's packages
(the standard checks, a reference script). On 7 December a command run with a filtered
environment met an empty variable and deleted everything under / it could reach, twice. Every
command here therefore:

- is an argument list, never a shell string. An old command string is split into one only when
  it is a plain command line: words, quotes, $PORT / $NAME, and `&&` between commands (which
  become separate commands, each run only when the one before succeeded). Anything else (another
  variable, `;`, `|`, a redirect, `$(…)`, a backquote, a leading `NAME=value`) is refused;
- runs no shell string and no other shell: `bash -c`, `sh -c`, `env …`, zsh and the like are
  refused. A bash script (`bash <file>`, or a file whose first line names bash or sh) must lie in
  the checkout; it runs as `bash -euo pipefail <file>` after a scan of it and every file it
  sources, made right before it starts: a variable it reads that is not given to it, not assigned
  in it at the start of a command, and not one of the shell's own is refused; so is
  `${NAME:-}` (an empty default) for a name not given, and a sourced path built from a variable
  or outside the checkout. The scan is a fence; the sandbox below is the wall;
- gets an environment built from nothing: PATH, LANG, a HOME and TMPDIR of its own (never the
  real home), and exactly the values the caller names: none empty, none that sounds like a
  credential (…TOKEN, …SECRET, …PASSWORD, …API_KEY, VERCEL_…, GITHUB_…, ARCHON_…);
- runs under the operating system's sandbox (macOS sandbox-exec), with a profile kept where the
  command cannot write: it may write only in the folders the caller names and its own temporary
  folder; it may not read the deploy credentials, ssh keys, the keychain, the tools' logins,
  Archon's home (but for the checkouts and the installed packs) or any .env outside the
  checkout; it reaches the Docker daemon only when the caller allows it, through a private
  Docker config with no credentials.
- on Linux there is no sandbox-exec: the command runs only inside the bdd Archon container, which
  is the wall (docker/archon in the workshop: it holds nothing of the host's disk and is thrown
  away at will). The image sets BDD_CONTAINER_WALL=1; with it and a container's own marker
  (/.dockerenv, or a container cgroup) the command runs with the same environment rules and no
  second wall; without either, on bare Linux, it is refused. Kept risk: in a container with a
  deploy target, a product command can read the deploy file (~/.bdd-pack), as an agent can.

macOS applies no sandbox inside a sandbox, so inside the fakes' wall (fakes/run) the runner does
not add its own: it proves the outer one instead, by the system's own answer (sandbox_check) and a
write to $BDD_OUTER_SANDBOX_PROBE that the sandbox must refuse (EPERM, in a folder the account may
write). Either missing, the command is refused.

As a module: Command, Refused, scan, sourced, read_child, legacy_argvs, as_argvs.
"""
import ctypes
import errno
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import safe  # noqa: E402

SANDBOX = "/usr/bin/sandbox-exec"

# Variables the shell sets itself; a script may read them without being given them.
SHELL_OWN = {
    "BASH", "BASH_SOURCE", "BASH_VERSION", "BASH_VERSINFO", "BASH_LINENO", "BASH_REMATCH",
    "BASHPID", "LINENO", "FUNCNAME", "PWD", "OLDPWD", "RANDOM", "SECONDS", "PIPESTATUS",
    "HOSTNAME", "HOSTTYPE", "OSTYPE", "MACHTYPE", "UID", "EUID", "PPID", "IFS", "OPTARG",
    "OPTIND", "REPLY", "SHLVL", "SHELLOPTS", "BASHOPTS", "GROUPS", "DIRSTACK", "EPOCHSECONDS",
    "EPOCHREALTIME", "COLUMNS", "LINES",
}
# What every command gets besides what the caller names.
BASE_NAMES = ("PATH", "LANG", "HOME", "TMPDIR")
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "mksh", "fish", "csh", "tcsh", "pwsh"}
_SECRET = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|PRIVATE_?KEY|CREDENTIAL)", re.I)
_SECRET_PREFIX = ("VERCEL_", "GITHUB_", "GH_", "ARCHON_", "ANTHROPIC_", "OPENAI_", "AWS_", "CLAUDE_",
                  "NPM_TOKEN", "NODE_AUTH")
_PLACEHOLDER = re.compile(r"\$\{(PORT|NAME)\}|\$(PORT|NAME)(?![A-Za-z0-9_])")


class Refused(Exception):
    """The command was not run: the reason says why."""


# ---------------------------------------------------------------- command strings and lists

def _mark(text):
    return _PLACEHOLDER.sub(lambda m: f"@@{m.group(1) or m.group(2)}@@", text)


def legacy_argvs(cmd):
    """An old command string as one or more argument lists, or Refused. Only words, quotes,
    $PORT / $NAME and an unquoted `&&` between commands are allowed. No shell reads the string."""
    if not isinstance(cmd, str) or not cmd.strip():
        raise Refused("an empty command")
    s = _mark(cmd)
    if "$" in s or "`" in s or "\\" in s:
        raise Refused(f"{cmd!r}: a variable other than $PORT / $NAME, a backquote or a backslash")
    out, cur, word, i, quoted = [], [], None, 0, False

    def end_word():
        nonlocal word
        if word is not None:
            cur.append(word)
        word = None

    while i < len(s):
        c = s[i]
        if c in "'\"":
            j = s.find(c, i + 1)
            if j < 0:
                raise Refused(f"{cmd!r}: an unclosed quote")
            word = (word or "") + s[i + 1:j]
            i = j + 1
            continue
        if c.isspace():
            end_word()
        elif c == "&" and s[i:i + 2] == "&&":
            if word is not None:
                raise Refused(f"{cmd!r}: `&&` must stand between commands, apart from words")
            end_word()
            if not cur:
                raise Refused(f"{cmd!r}: `&&` with no command before it")
            out.append(cur)
            cur = []
            i += 2
            continue
        elif c in ";|<>()*?~!&{}[]#":
            raise Refused(f"{cmd!r}: only a plain command line is allowed (no ; | < > ( ) * ? ~ ! & # {{ }} [ ])")
        else:
            word = (word or "") + c
        i += 1
    end_word()
    if not cur:
        raise Refused(f"{cmd!r}: `&&` with no command after it")
    out.append(cur)
    for argv in out:
        if "=" in argv[0] and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", argv[0]):
            raise Refused(f"{cmd!r}: `{argv[0]}` sets a variable for the command; the runner gives "
                          "the command its environment")
    return out


def legacy_argv(cmd):
    """One old command string as one argument list (no `&&`), or Refused."""
    argvs = legacy_argvs(cmd)
    if len(argvs) != 1:
        raise Refused(f"{cmd!r}: one command here, not a chain")
    return argvs[0]


def as_argvs(cmd):
    """A command from app.yaml or code.yaml (a list, or an old string) as argument lists with
    placeholders for $PORT / $NAME."""
    if isinstance(cmd, list):
        if not cmd or not all(isinstance(a, str) and a for a in cmd):
            raise Refused(f"{cmd!r}: a command list holds non-empty strings only")
        out = []
        for a in cmd:
            marked = _mark(a)
            if "$" in marked or "`" in marked:
                raise Refused(f"{a!r}: a variable other than $PORT / $NAME")
            out.append(marked)
        return [out]
    return legacy_argvs(cmd)


# ------------------------------------------------------------------- the script scan

def _views(text):
    """Three views of a script: comments blanked (`nocomment`); also single-quoted text and
    escapes blanked (`code`: where `$` means an expansion); also double-quoted text blanked
    (`bare`: where a word at the start of a command can be an assignment). Approximate by
    design: what it cannot tell, it keeps, and a kept `$NAME` can only make the scan refuse."""
    nocomment, code, bare = [], [], []
    i, n = 0, len(text)
    single = double = False
    while i < n:
        c = text[i]
        if single:
            if c == "'":
                single = False
            keep = c if c == "\n" else " "
            nocomment.append(c)
            code.append(keep)
            bare.append(keep)
        elif c == "\\" and i + 1 < n:
            nocomment.append(text[i:i + 2])
            code.append("  ")
            bare.append("  ")
            i += 2
            continue
        elif c == "'" and not double:
            single = True
            nocomment.append(c)
            code.append(" ")
            bare.append(" ")
        elif c == '"':
            double = not double
            nocomment.append(c)
            code.append(c)
            bare.append(" ")
        elif c == "#" and not double and (i == 0 or text[i - 1] in " \t\n;&|("):
            while i < n and text[i] != "\n":
                nocomment.append(" ")
                code.append(" ")
                bare.append(" ")
                i += 1
            continue
        else:
            nocomment.append(c)
            code.append(c)
            bare.append(c if not double or c == "\n" else " ")
        i += 1
    return "".join(nocomment), "".join(code), "".join(bare)


_START = r"(?:^|[;&|(){}\n]|\b(?:then|do|else|elif|if|while|until|time)\b)\s*"
_NAME = r"[A-Za-z_][A-Za-z0-9_]*"
_ASSIGN = [
    # NAME=… at the start of a command (after other assignments, or export/local/declare…)
    re.compile(_START + r"(?:(?:export|local|declare|typeset|readonly)(?:\s+-[A-Za-z]+)*\s+)?"
               r"(?:" + _NAME + r"(?:\[[^\]]*\])?\+?=\S*\s+)*(" + _NAME + r")(?:\[[^\]]*\])?\+?=", re.M),
    re.compile(_START + r"(?:for|select)\s+(" + _NAME + r")\s+in\b", re.M),
    re.compile(_START + r"for\s+\(\(\s*(" + _NAME + r")\s*=", re.M),
    re.compile(_START + r"getopts\s+\S+\s+(" + _NAME + r")", re.M),
    re.compile(_START + r"(?:mapfile|readarray)(?:\s+-[A-Za-z]+(?:\s+\S+)?)*\s+(" + _NAME + r")", re.M),
    re.compile(_START + r"printf\s+-v\s+(" + _NAME + r")", re.M),
]
_READ = re.compile(_START + r"read((?:\s+-[A-Za-z]+(?:\s+(?!-)\S+)?)*)((?:\s+" + _NAME + r")+)", re.M)
_REF = re.compile(r"\$\{([#!]?)(" + _NAME + r")([^}]*)\}|\$(" + _NAME + r")")
_SOURCE = re.compile(_START + r"(?:source|\.)\s+(\S+)", re.M)


def _resolve_source(arg, cwd, root, lexical=None):
    """Where bash finds `source <arg>`: a path with a slash from the working folder; a bare name
    on PATH first, then in the working folder. It must lie in the checkout. The path as bash
    names it (before links are resolved) is added to `lexical` when given."""
    if "/" in arg:
        cands = [arg if os.path.isabs(arg) else os.path.join(cwd, arg)]
    else:
        cands = [os.path.join(d, arg) for d in os.environ.get("PATH", "").split(os.pathsep) if d]
        cands.append(os.path.join(cwd, arg))
    for c in cands:
        if os.path.isfile(c):
            real = os.path.realpath(c)
            if not (real + os.sep).startswith(root + os.sep):
                raise Refused(f"sources {arg}, which bash finds at {real}, outside the checkout")
            if lexical is not None:
                lexical.append(os.path.abspath(c))
            return real
    raise Refused(f"sources {arg}, which is not there")


def sourced(path, cwd, root=None, lexical=None):
    """The files of a bash script at `path`: itself and every file it sources, as (path relative
    to `root`, code view, bare view); Refused when one lies outside `root` or a sourced path is
    built from a variable. `lexical`, when given, gets each sourced path as bash names it."""
    root = os.path.realpath(root or cwd)
    seen, files = set(), []

    def collect(p, label):
        real = os.path.realpath(p)
        if real in seen:
            return
        seen.add(real)
        if not (real + os.sep).startswith(root + os.sep):
            raise Refused(f"{label} lies outside the checkout ({real})")
        try:
            text = open(real, encoding="utf-8", errors="replace").read()
        except OSError as e:
            raise Refused(f"cannot read {label}: {e}")
        nocomment, code, bare = _views(text)
        files.append((os.path.relpath(real, root), code, bare))
        for m in _SOURCE.finditer(nocomment):
            arg = m.group(1)
            if arg[:1] in "'\"" and arg[-1:] == arg[:1] and len(arg) >= 2:
                arg = arg[1:-1]
            if "$" in arg or "`" in arg or "'" in arg or '"' in arg:
                raise Refused(f"{os.path.relpath(real, root)}: sources a path built from a variable ({m.group(1)})")
            try:
                collect(_resolve_source(arg, cwd, root, lexical), arg)
            except Refused as e:
                raise Refused(f"{os.path.relpath(real, root)}: {e}")

    collect(path, os.path.relpath(path, cwd))
    return files


def scan(path, given, cwd, root=None):
    """Refuse (raise Refused) a bash script at `path` that, or a file it sources, reads a
    variable that is not in `given`, not assigned at the start of a command in the scanned files,
    and not one of the shell's own; or uses an empty default for a name not given; or sources a
    path built from a variable or outside `root` (the checkout). Returns the files scanned."""
    files = sourced(path, cwd, root)
    assigned = set()
    for _, code, bare in files:
        for rx in _ASSIGN:
            assigned.update(m.group(1) for m in rx.finditer(bare))
        for m in _READ.finditer(bare):
            assigned.update(m.group(2).split())
    problems = {}
    for p, code, _ in files:
        for m in _REF.finditer(code):
            name = m.group(2) or m.group(4)
            op = (m.group(3) or "").strip()
            if name in given or name in SHELL_OWN:
                continue
            if re.match(r"^:?[-=]\s*(\"\"|'')?\s*$", op):
                problems.setdefault(name, f"{p}: ${{{name}{op}}} expands to nothing when {name} is not set")
                continue
            if re.match(r"^:?[-=]", op) and op.lstrip(":-=").strip("\"' "):
                continue  # a non-empty default: never empty
            if name in assigned:
                continue
            problems.setdefault(name, f"{p}: reads ${name}, which it is not given and does not set")
    if problems:
        raise Refused("; ".join(problems[k] for k in sorted(problems))
                      + f" (given: {', '.join(sorted(given))})")
    return {p for p, _, _ in files}


def _script_index(argv):
    """The index of the script file in `bash [-opts] <file> [args...]`, or None (also for -c)."""
    for i, a in enumerate(argv[1:], 1):
        if a in ("-c", "-s", "-i", "--rcfile", "--init-file") or (a.startswith("-") and "c" in a[1:] and not a.startswith("--")):
            return None
        if not a.startswith("-"):
            return i
    return None


def _shebang_shell(path):
    try:
        with open(path, "rb") as f:
            first = f.readline(200).decode("utf-8", "replace")
    except OSError:
        return None
    if not first.startswith("#!"):
        return None
    words = first[2:].split()
    if not words:
        return None
    prog = os.path.basename(words[0])
    if prog == "env":
        words = [w for w in words[1:] if not w.startswith("-")]
        prog = os.path.basename(words[0]) if words else ""
    return prog if prog in SHELLS else None


# ------------------------------------------------------------------- the sandbox

def _q(path):
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _archon_home():
    ah = os.environ.get("ARCHON_HOME")
    return os.path.realpath(ah) if ah else os.path.join(safe.real_home(), ".archon")


def git_dirs(root):
    """The git folders of the checkout at `root` (its own and the common one, for a linked
    worktree): the gates commit there outside the sandbox, so a hook or config a product command
    planted there would run with the account's full rights. They are never writable to it."""
    out = [os.path.join(root, ".git")]
    for arg in ("--git-dir", "--git-common-dir"):
        try:
            p = subprocess.run(["git", "-C", root, "rev-parse", "--path-format=absolute", arg],
                               capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if p.returncode == 0 and p.stdout.strip():
            out.append(os.path.realpath(p.stdout.strip()))
    return sorted(set(out))


def profile(writable, readable_env_roots, allow_docker, protected=()):
    """A sandbox-exec profile. Later rules win over earlier ones; `protected` paths are never
    writable, whatever else allows it (the last rule)."""
    home = safe.real_home()
    ah = _archon_home()
    denied = [os.path.join(home, p) for p in (".bdd-pack", ".ssh", "Library/Keychains", ".config/gh",
                                              ".codex", ".claude", ".aws", ".netrc", ".gnupg", ".docker",
                                              ".kube", ".npmrc", ".git-credentials")]
    lines = ["(version 1)", "(allow default)", "(deny file-write*)"]
    lines.append("(allow file-write* " + " ".join(f"(subpath {_q(os.path.realpath(w))})" for w in writable)
                 + ' (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper")'
                 + ' (regex #"^/dev/fd/") (regex #"^/dev/ttys"))')
    # Archon's home (its database, credential key, settings): by $ARCHON_HOME and, wherever it is,
    # by the names it has (~/.archon, a workshop's .archon-home).
    lines.append("(deny file-read* " + " ".join(f"(subpath {_q(d)})" for d in denied)
                 + f" (subpath {_q(ah)})"
                 + ' (regex #"/\\.archon(-home)?(/|$)")'
                 + ' (regex #"/\\.env(\\.[^/]*)?$"))')
    # Archon's checkouts and the installed packs are code, not secrets: readable again.
    lines.append(f"(allow file-read* (subpath {_q(os.path.join(ah, 'workspaces'))})"
                 f" (subpath {_q(os.path.join(ah, 'plugins', 'packs'))})"
                 ' (regex #"/\\.archon(-home)?/(workspaces|plugins/packs)(/|$)"))')
    # Their parent folders may be looked at (lstat), not read or listed: resolving a checkout's
    # path (Node's realpath, git) stats every folder above it (found on the first real run).
    lines.append(f"(allow file-read-metadata (literal {_q(ah)}) (literal {_q(os.path.join(ah, 'plugins'))})"
                 ' (regex #"/\\.archon(-home)?$") (regex #"/\\.archon(-home)?/plugins$"))')
    # The checkout's own .env (a product's local settings) is readable; others are not.
    lines.append("(allow file-read* " + " ".join(f"(subpath {_q(os.path.realpath(r))})" for r in readable_env_roots) + ")")
    lines.append("(deny file-read* " + " ".join(f"(subpath {_q(d)})" for d in denied[:9]) + ")")
    # A kept copy of a product (.shared/deploy/live.py) lies under ~/.bdd-pack/live/<product>/: its
    # own tree is readable to its commands, nothing else under ~/.bdd-pack (the deploy token).
    live = os.path.join(home, ".bdd-pack", "live") + os.sep
    kept = [os.path.realpath(r) for r in readable_env_roots if (os.path.realpath(r) + os.sep).startswith(live)
            and os.path.realpath(r).count(os.sep) > live.count(os.sep)]
    if kept:
        lines.append("(allow file-read* " + " ".join(f"(subpath {_q(r)})" for r in kept) + ")")
        # The folders above a kept copy may be looked at (lstat), not read or listed: Docker's
        # build stats every folder above its context (stage 3b, run 49d81de5: "lstat
        # ~/.bdd-pack: operation not permitted"). The token file itself stays unreadable.
        above = set()
        for r in kept:
            d = os.path.dirname(r)
            while (d + os.sep).startswith(os.path.join(home, ".bdd-pack") + os.sep) or d == os.path.join(home, ".bdd-pack"):
                above.add(d)
                d = os.path.dirname(d)
        lines.append("(allow file-read-metadata " + " ".join(f"(literal {_q(d)})" for d in sorted(above)) + ")")
    if not allow_docker:
        lines.append('(deny network-outbound (remote unix-socket (path-regex #"docker")))')
        lines.append('(deny file-read* (regex #"docker\\.sock$"))')
    if protected:
        lines.append("(deny file-write* " + " ".join(f"(subpath {_q(os.path.realpath(p))})" for p in protected) + ")")
    return "\n".join(lines) + "\n"


def _sandboxed():
    """The system's own answer: is this process in a sandbox? (macOS sandbox_check)"""
    try:
        lib = ctypes.CDLL("/usr/lib/system/libsystem_sandbox.dylib")
        f = lib.sandbox_check
        f.restype = ctypes.c_int
        f.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        return f(os.getpid(), None, 0) == 1
    except OSError:
        return False


def _outer_sandbox(label):
    """True only inside the fakes' wall: the system says this process is sandboxed, and a write to
    $BDD_OUTER_SANDBOX_PROBE, in a folder the account may write, is refused with EPERM."""
    if sys.platform != "darwin":
        return False
    probe = os.environ.get("BDD_OUTER_SANDBOX_PROBE")
    inside = _sandboxed()
    if not probe:
        if inside:
            raise Refused(f"{label}: this process is already in a sandbox the runner did not prove "
                          "(no $BDD_OUTER_SANDBOX_PROBE); a sandbox cannot be added inside it")
        return False
    if not inside:
        raise Refused(f"{label}: $BDD_OUTER_SANDBOX_PROBE is set, but this process is in no sandbox")
    parent = os.path.dirname(probe)
    st = os.stat(parent)
    if st.st_uid != os.getuid() or not (st.st_mode & stat.S_IWUSR):
        raise Refused(f"{label}: the probe's folder {parent} is not the account's own writable folder")
    try:
        fd = os.open(probe, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except OSError as e:
        if e.errno == errno.EPERM:
            return True
        raise Refused(f"{label}: the sandbox probe {probe} failed otherwise than the sandbox refuses: {e}")
    os.close(fd)
    raise Refused(f"{label}: writing the sandbox probe {probe} succeeded: no outer wall")


def _in_container():
    """The container's own markers: Docker's /.dockerenv or Podman's /run/.containerenv, or a
    container cgroup of PID 1."""
    if os.path.exists("/.dockerenv") or os.path.exists("/run/.containerenv"):
        return True
    try:
        with open("/proc/1/cgroup") as f:
            return any(w in f.read() for w in ("docker", "containerd", "kubepods", "libpod"))
    except OSError:
        return False


def container_wall(label):
    """On Linux the bdd Archon container is the wall: True when the image says so
    (BDD_CONTAINER_WALL=1) and this process is in a container. Otherwise refused: a product
    command never runs on bare Linux."""
    if sys.platform.startswith("linux") and os.environ.get("BDD_CONTAINER_WALL") == "1" and _in_container():
        return True
    raise Refused(f"{label}: no sandbox on this machine ({SANDBOX}) and not inside the bdd Archon container "
                  "(BDD_CONTAINER_WALL=1); a product command is never run without one")


def _profiles_parent():
    """Where sandbox profiles are kept: a folder of the pack's own under the account's real
    home, never under a temporary folder a product command may write in."""
    d = os.environ.get("BDD_PROFILE_DIR") or os.path.join(safe.real_home(), ".cache", "bdd-pack", "profiles")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return os.path.realpath(d)


_DOCKER = {}


def _docker_setup(config_dir):
    """A private Docker config for a command: the daemon of the current context, the CLI plugins
    (compose, buildx), no credentials. Returns the environment to add."""
    if "host" not in _DOCKER:
        try:
            # The account's own Docker config names the current context, whatever $HOME is.
            p = subprocess.run(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                               capture_output=True, text=True, timeout=30,
                               env=dict(os.environ, DOCKER_CONFIG=os.path.join(safe.real_home(), ".docker")))
            _DOCKER["host"] = p.stdout.strip() if p.returncode == 0 else ""
        except (OSError, subprocess.TimeoutExpired):
            _DOCKER["host"] = ""
        dirs = []
        real_plugins = os.path.join(safe.real_home(), ".docker", "cli-plugins")
        if os.path.isdir(real_plugins):
            for n in os.listdir(real_plugins):
                t = os.path.realpath(os.path.join(real_plugins, n))
                if os.path.isfile(t) and os.path.dirname(t) not in dirs:
                    dirs.append(os.path.dirname(t))
        for d in ("/Applications/Docker.app/Contents/Resources/cli-plugins", "/usr/local/lib/docker/cli-plugins",
                  "/opt/homebrew/lib/docker/cli-plugins", "/usr/libexec/docker/cli-plugins"):
            if os.path.isdir(d) and d not in dirs:
                dirs.append(d)
        _DOCKER["plugins"] = dirs
    os.makedirs(config_dir, exist_ok=True)
    with open(os.path.join(config_dir, "config.json"), "w") as f:
        json.dump({"cliPluginsExtraDirs": _DOCKER["plugins"]}, f)
    env = {"DOCKER_CONFIG": config_dir}
    if _DOCKER["host"]:
        env["DOCKER_HOST"] = _DOCKER["host"]
    return env


# ------------------------------------------------------------------- reading what a command wrote

def read_child(path, limit=16 * 1024 * 1024):
    """The bytes of a file a sandboxed command wrote, read without following a link and only when
    it is a regular file (not a FIFO that would block, nor a link out of its folder); None when it
    is not there. Bounded by `limit`."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError as e:
        raise ValueError(f"{path}: not a readable regular file ({e})")
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f"{path}: not a regular file")
        chunks, size = [], 0
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            size += len(b)
            if size > limit:
                raise ValueError(f"{path}: larger than {limit} bytes")
            chunks.append(b)
        return b"".join(chunks)
    finally:
        os.close(fd)


# ------------------------------------------------------------------- the command

def product_cache(root):
    """The caches one product's commands keep between runs (npm's, Playwright's browsers): one
    folder per product (by its checkout), apart from the pack's own tools in ~/.cache/bdd-pack,
    which run outside any sandbox and are never writable to product code."""
    key = hashlib.sha256(os.path.realpath(root).encode()).hexdigest()[:16]
    base = os.environ.get("BDD_PRODUCT_CACHE") or os.path.join(safe.real_home(), ".cache", "bdd-product")
    d = os.path.join(base, key)
    for sub in ("npm", "ms-playwright"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    return d


def _check_name(label, k):
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k):
        raise Refused(f"{label}: {k!r} is not a variable name")
    if k in BASE_NAMES:
        raise Refused(f"{label}: ${k} is set by the runner, not by the caller")
    if _SECRET.search(k) or k.upper().startswith(_SECRET_PREFIX):
        raise Refused(f"{label}: ${k} looks like a credential; product commands are never given one")


class Command:
    """A product command (or an `&&` chain of them), ready to run.

    `cmd`: a list, or an old string; `cwd`: where it runs; `values`: the variables it is given,
    besides PATH, LANG, HOME and TMPDIR; `writable`: folders it may write in (default: `cwd`);
    `root`: the checkout its scripts must lie in (default: the first writable folder); `args`:
    arguments from the gates themselves, added after the checks to the last command; `caches`:
    give it this product's caches (npm, Playwright); `home`: a home kept by the caller across
    commands (the app's, from start to stop), else one of its own; `allow_docker`: whether it may
    reach the Docker daemon."""

    def __init__(self, cmd, cwd, values=None, writable=(), root=None, args=(), caches=False,
                 home=None, allow_docker=False, label="command", cache_of=None):
        self.label = label
        self.cwd = os.path.realpath(cwd)
        if not os.path.isdir(self.cwd):
            raise Refused(f"{label}: its folder {cwd} is not there")
        self.values = {}
        for k, v in (values or {}).items():
            _check_name(label, k)
            if v is None or str(v) == "":
                raise Refused(f"{label}: ${k} is empty; an empty value is never passed on")
            self.values[k] = str(v)
        self.writable = [os.path.realpath(w) for w in (writable or [self.cwd])]
        self.root = os.path.realpath(root) if root else self.writable[0]
        if caches:
            c = product_cache(cache_of or self.root)  # a temporary checkout keys on its product
            self.values.setdefault("npm_config_cache", os.path.join(c, "npm"))
            self.values.setdefault("PLAYWRIGHT_BROWSERS_PATH", os.path.join(c, "ms-playwright"))
            self.writable.append(os.path.realpath(c))
        self.home = os.path.realpath(home) if home else None
        if self.home:
            self.writable.append(self.home)
        for w in self.writable:
            if safe._never(w) or w.count(os.sep) < 3:
                raise Refused(f"{label}: {w} may not be writable to a product command")
        self.argvs = [[self._fill(a) for a in argv] for argv in as_argvs(cmd)]
        self.argvs[-1] += [str(a) for a in args]
        self.allow_docker = allow_docker
        self.tmp = self.prof = None
        self.outer = False
        self.env = None

    def _fill(self, arg):
        def sub(m):
            k = m.group(1)
            if k not in self.values:
                raise Refused(f"{self.label}: uses ${k}, which it is not given")
            return self.values[k]
        return re.sub(r"@@(PORT|NAME)@@", sub, arg)

    def _wrap(self, argv):
        """The command as it runs, checked now (right before it starts): no other shell, no
        `env`, no shell string; a bash script in the checkout, scanned, as `bash -euo pipefail`."""
        head = os.path.basename(argv[0])
        if head == "env":
            raise Refused(f"{self.label}: `env …` starts another program with another environment")
        if head in SHELLS:
            if head not in ("bash", "sh"):
                raise Refused(f"{self.label}: {head} is not a shell the runner checks; use bash")
            i = _script_index(argv)
            if i is None:
                raise Refused(f"{self.label}: `{head}` with no script file (or a shell string)")
            script, rest = argv[i], argv[i + 1:]
        else:
            path = argv[0] if os.path.isabs(argv[0]) else os.path.join(self.cwd, argv[0])
            if "/" not in argv[0] or not os.path.isfile(path):
                return [self._exe(argv[0]), *argv[1:]]
            shell = _shebang_shell(path)
            if shell is None:
                return list(argv)
            if shell not in ("bash", "sh"):
                raise Refused(f"{self.label}: {argv[0]} runs {shell}; use bash")
            script, rest = argv[0], argv[1:]
        full = script if os.path.isabs(script) else os.path.join(self.cwd, script)
        if not os.path.isfile(full):
            raise Refused(f"{self.label}: {script} is not there")
        real = os.path.realpath(full)
        if not (real + os.sep).startswith(self.root + os.sep):
            raise Refused(f"{self.label}: {script} lies outside the checkout")
        scan(real, set(self.values) | set(BASE_NAMES), self.cwd, self.root)
        return ["bash", "-euo", "pipefail", real, *rest]

    def _exe(self, name):
        """A bare program name, refused when it names a shell or env reached by PATH."""
        if os.path.basename(name) in SHELLS or os.path.basename(name) == "env":
            raise Refused(f"{self.label}: {name} is a shell")
        return name

    def prepare(self):
        """Allocate the command's own HOME and TMPDIR (where it may write) and, apart, the folder of
        its sandbox profile (where it may not); build the environment and the profile."""
        if sys.platform == "darwin" and os.path.exists(SANDBOX):
            self.outer = _outer_sandbox(self.label)
        else:
            self.outer = container_wall(self.label)  # Linux: the container is the wall, or refused
        for a in self.argvs:
            self._wrap(a)  # every command checked before the first starts (and again at its start)
        self.tmp = safe.make("run")
        home = self.home or os.path.join(self.tmp, "home")
        tmpdir = os.path.join(self.tmp, "tmp")
        os.makedirs(home, exist_ok=True)
        os.makedirs(tmpdir)
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "LANG": os.environ.get("LANG", "en_US.UTF-8"),
               "HOME": home, "TMPDIR": tmpdir, **self.values}
        if self.allow_docker:
            env.update(_docker_setup(os.path.join(self.tmp, "docker")))
        self.env = env
        if not self.outer:
            self.prof = safe.make("run-profile", parent=_profiles_parent())
            for w in self.writable + [self.tmp]:
                if (self.prof + os.sep).startswith(os.path.realpath(w) + os.sep):
                    raise Refused(f"{self.label}: the sandbox profile would lie in a writable folder ({w})")
            with open(os.path.join(self.prof, "sandbox.sb"), "w") as f:
                f.write(profile(self.writable + [self.tmp], [self.root], self.allow_docker,
                                protected=git_dirs(self.root) + [self.prof]))

    def _launch(self, argv, stdout, stderr):
        wrapped = self._wrap(argv)  # scanned again right before it starts
        if not self.outer:
            wrapped = [SANDBOX, "-f", os.path.join(self.prof, "sandbox.sb"), *wrapped]
        return subprocess.Popen(wrapped, cwd=self.cwd, env=self.env, stdout=stdout, stderr=stderr,
                                stdin=subprocess.DEVNULL, start_new_session=True)

    def run(self, timeout=600, on_start=None):
        """Run to the end, an `&&` chain one command after the other, stopping at the first that
        fails; a command past the deadline is stopped with its whole process group. Returns a
        CompletedProcess with what they printed. `on_start(pid)` is called as each command starts
        (its process group has that number), and `on_start(None)` when it has ended."""
        out, err, code = [], [], 0
        deadline = time.monotonic() + timeout
        try:
            self.prepare()
            for a in self.argvs:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise subprocess.TimeoutExpired(a, timeout)
                p = self._launch(a, subprocess.PIPE, subprocess.PIPE)
                try:
                    if on_start:
                        on_start(p.pid)
                    o, e = p.communicate(timeout=left)
                except BaseException:  # a timeout, a cancel (SIGTERM), anything: its group goes too
                    stop_group(p)
                    raise
                if on_start:
                    on_start(None)
                out.append(o.decode("utf-8", "replace"))
                err.append(e.decode("utf-8", "replace"))
                code = p.returncode
                if code:
                    break
        finally:
            self.close()
        return subprocess.CompletedProcess(self.argvs, code, "".join(out), "".join(err))

    def popen(self, stdout=None, stderr=None):
        """Start one command in a new session (its own process group); close() when it is over."""
        if len(self.argvs) != 1:
            raise Refused(f"{self.label}: a long-running command is one command, not an `&&` chain")
        try:
            self.prepare()
            return self._launch(self.argvs[0], stdout, stderr)
        except BaseException:
            self.close()
            raise

    def close(self):
        for attr in ("tmp", "prof"):
            d = getattr(self, attr)
            if d:
                safe.discard_quietly(d)
                setattr(self, attr, None)


def stop_group(p, term_seconds=10):
    """Stop a process started by Command and everything in its group: TERM, then KILL."""
    for sig, wait in ((signal.SIGTERM, term_seconds), (signal.SIGKILL, 5)):
        try:
            os.killpg(p.pid, sig)
        except (ProcessLookupError, PermissionError):
            break
        end = time.monotonic() + wait
        while time.monotonic() < end:
            p.poll()
            try:
                os.killpg(p.pid, 0)
            except (ProcessLookupError, PermissionError):
                return
            time.sleep(0.2)
    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def main(argv):
    """run.py [--cwd DIR] [--set NAME=VALUE ...] [--write DIR ...] [--caches] [--docker]
              (-- <command...> | --string "<old command string>" | --argv-json '<["a","b"]>'
               | --cmd-json '<a JSON string or list, as code.yaml holds it>')
    Runs one product command the way the gates do (validate.sh, the fakes, by hand).
    Exit 3 when it is refused (nothing ran), else the command's own status."""
    cwd, values, writable, caches, docker, cmd = os.getcwd(), {}, [], False, False, None
    try:
        while argv:
            a = argv.pop(0)
            if a == "--cwd":
                cwd = argv.pop(0)
            elif a == "--set":
                k, _, v = argv.pop(0).partition("=")
                values[k] = v
            elif a == "--write":
                writable.append(argv.pop(0))
            elif a == "--caches":
                caches = True
            elif a == "--docker":
                docker = True
            elif a == "--string":
                cmd = argv.pop(0)
                if argv:
                    raise IndexError
            elif a in ("--argv-json", "--cmd-json"):
                cmd = json.loads(argv.pop(0))
                if argv or not isinstance(cmd, (list, str)) or (a == "--argv-json" and not isinstance(cmd, list)):
                    raise IndexError
            elif a == "--":
                cmd = list(argv)
                argv = []
            else:
                raise IndexError
    except (IndexError, ValueError):
        cmd = None
    if not cmd:
        print(main.__doc__, file=sys.stderr)
        return 2
    try:
        p = Command(cmd, cwd, values, writable=writable or (cwd,), caches=caches,
                    allow_docker=docker, label="run.py").run(timeout=3600)
    except Refused as e:
        print(f"run.py: refused, not run: {e}", file=sys.stderr)
        return 3
    sys.stdout.write(p.stdout)
    sys.stderr.write(p.stderr)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
