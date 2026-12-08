#!/usr/bin/env python3
"""The Docker projects the gates start (an app.yaml version 2 with `services`), owned by record.

A gate never finds its Docker objects by a name pattern. Before anything starts it allocates a
project name no one else uses (`bdd-gate-<hex>`, `bdd-launch-<hex>-a`) and writes a record of it
(the project, the kind, the process that owns it with that process's start time, the Tailscale
mapping it adds) in its own folder, outside every product's reach. Its containers, networks,
volumes and the images Compose built for it all carry the label
`com.docker.compose.project=<project>`; it removes exactly the objects whose label has exactly
that value, read back object by object before each removal. No `prune`, no pattern, no other
project. A record is released only once nothing of its project is left.

The janitor reconciles only these records: one whose owner is gone (no such process, or a
process of that number that started at another time: the number was reused) has its objects
removed by that label and its Tailscale mapping removed when it still points where the record
says; one whose owner lives is left alone. A copy kept running between sprints (`bdd-live-*`)
is never recorded here and never touched.

The Tailscale mapping (`tailscale serve`, one configuration per machine for every run) is a
foreground serve session the check starts on a port no mapping uses and ends: Tailscale drops a
foreground session's mapping when its process ends, however it ends, and touches nothing else.
The session's process is recorded, so a janitor can end it. Never a reset of the serve
configuration, never `off`.

As a module: Docker, Tailscale, Stack, allocate, release, records, janitor, process_start, StackError.
Usage: projects.py janitor     reconcile the records of owners that are gone
       projects.py status      list the records
"""
import ctypes
import http.client
import json
import os
import random
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402
import safe  # noqa: E402

LABEL = "com.docker.compose.project"
SERVICE_LABEL = "com.docker.compose.service"
CONFIG_LABEL = "com.docker.compose.project.config_files"
# The gates' own Compose file, given to every lifecycle command as $BDD_COMPOSE_OVERRIDE and passed
# after the declared one (`-f "$COMPOSE_FILE" -f "$BDD_COMPOSE_OVERRIDE"`): it labels each service's
# containers with the project (so the gates can tell the override was used) and, in the mutation
# step, mounts the switch into them (MUTATION_DIR: control read-only, out writable).
OVERRIDE_LABEL = "bdd.gate.override"
MUTATION_DIR = "/bdd-gate"
_PROJECT = re.compile(r"^bdd-(gate|launch)-[0-9a-f]{10}(-[ab])?$")
# A kept copy (.shared/deploy/live.py): bdd-live-<product slug>-<product digest>-<commit>. Recorded in
# that product's live state, never here: the janitor never sees one.
LIVE = re.compile(r"^bdd-live-[a-z0-9]+(-[a-z0-9]+)*-[0-9a-f]{6}-[0-9a-f]{8}$")


def removable(project):
    """A project name whose objects the pack may remove by its exact label: one the gates allocate,
    or a kept copy's."""
    return bool(_PROJECT.match(project or "") or LIVE.match(project or ""))
_ANON = re.compile(r"^[0-9a-f]{64}$")  # an anonymous volume's name
KINDS = ("gate", "launch")


class StackError(Exception):
    """A step of the app's lifecycle failed; the message says which and why."""


class PortError(StackError):
    """The web port is published, but not as the standard says (127.0.0.1 only, one port)."""


# ------------------------------------------------------------------- records

def records_dir():
    d = os.environ.get("BDD_PROJECTS_DIR") or os.path.join(os.path.dirname(safe._records()), "projects")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return os.path.realpath(d)


def _path(project):
    if not _PROJECT.match(project or ""):
        raise safe.Refused(f"{project!r} is not a project name the gates allocate")
    return os.path.join(records_dir(), project + ".json")


def process_start(pid):
    """When process `pid` started, as the kernel says (macOS: sysctl KERN_PROC_PID, no `ps`, which
    a sandbox may not let run; Linux: /proc), or None when there is no such process."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if pid <= 0:
        return None
    if sys.platform == "darwin":
        libc = ctypes.CDLL(None, use_errno=True)
        mib = (ctypes.c_int * 4)(1, 14, 1, pid)  # CTL_KERN, KERN_PROC, KERN_PROC_PID
        buf = ctypes.create_string_buffer(4096)
        size = ctypes.c_size_t(len(buf))
        if libc.sysctl(mib, 4, buf, ctypes.byref(size), None, ctypes.c_size_t(0)) != 0 or size.value == 0:
            return None
        sec, usec = struct.unpack_from("=qi", buf.raw, 0)  # kinfo_proc.kp_proc.p_starttime
        return f"{sec}.{usec:06d}"
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def allocate(kind, suffix="", daemon="", owner=None):
    """A new project name, recorded (with this process as its owner, or the living process
    `owner` names, and the daemon it is made on) before anything starts. Refused when the owner's
    start time cannot be read: without it the janitor could not tell this owner from a later
    process with the same number."""
    if kind not in KINDS:
        raise safe.Refused(f"kind {kind!r}")
    pid = os.getpid() if owner is None else int(owner)
    me = process_start(pid)
    if not me:
        raise safe.Refused(f"the kernel gives no start time for process {pid}: a record could not be told apart")
    name = f"bdd-{kind}-{secrets.token_hex(5)}{suffix}"
    rec = {"project": name, "kind": kind, "pid": pid, "pid_start": me, "daemon": daemon,
           "run": os.environ.get("WORKFLOW_ID") or os.environ.get("ARCHON_RUN_ID") or "",
           "created": time.time(), "tailscale": None, "workers": {}}
    fd = os.open(_path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(rec, f)
    return name


def read(project):
    try:
        fd = os.open(_path(project), os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None
    with os.fdopen(fd) as f:
        return json.load(f)


def update(project, **fields):
    rec = read(project)
    if rec is None:
        raise safe.Refused(f"{project}: no record")
    rec.update(fields)
    tmp = _path(project) + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(rec, f)
    os.replace(tmp, _path(project))


def release(project):
    """Forget a record (once nothing of its project is left): its file, unlinked inside the
    records' folder opened without following a link."""
    path = _path(project)
    dfd = os.open(os.path.dirname(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.unlink(os.path.basename(path), dir_fd=dfd)
    except FileNotFoundError:
        pass
    finally:
        os.close(dfd)


def records():
    out = []
    for n in sorted(os.listdir(records_dir())):
        if n.endswith(".json") and _PROJECT.match(n[:-5]):
            try:
                rec = read(n[:-5])
            except (OSError, ValueError):
                continue
            if rec and rec.get("project") == n[:-5]:
                out.append(rec)
    return out


def alive(pid, start):
    """Process `pid` is there and is the one that started at `start`. A process that is there and
    whose start time cannot be read counts as alive: it may be the owner."""
    if not isinstance(pid, int) or pid <= 1:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    now = process_start(pid)
    return now is None or now == start


def owner_alive(rec):
    """The process that recorded it is still there: the same number, started at the same time."""
    return alive(rec.get("pid"), rec.get("pid_start"))


def stop_worker(pid, start):
    """End a lifecycle command a gone owner left running (its own process group, started by
    run.py), only while it is the very process recorded. True when it is gone."""
    import signal
    for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        if not alive(pid, start) or process_start(pid) is None:
            return not alive(pid, start)
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass
        end = time.monotonic() + wait
        while time.monotonic() < end and alive(pid, start):
            time.sleep(0.2)
    return not alive(pid, start)


# ------------------------------------------------------------------- Docker

class Docker:
    """The pack's own Docker calls: fixed argument lists, never product code, with a private
    Docker config (no credentials) and the daemon of the current context."""

    def __init__(self):
        self.cfg = None
        self._env = None
        self._id = None

    def env(self):
        if self._env is None:
            self.cfg = safe.make("docker-config")
            extra = run._docker_setup(os.path.join(self.cfg, "docker"))
            self._env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": self.cfg,
                         "LANG": os.environ.get("LANG", "en_US.UTF-8"), **extra}
        return self._env

    def __call__(self, *args, timeout=120, check=True):
        try:
            p = subprocess.run(["docker", *args], env=self.env(), capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise StackError(f"docker {' '.join(args[:3])}: {e}")
        if check and p.returncode:
            raise StackError(f"docker {' '.join(args)} failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()[-400:]}")
        return p

    def daemon(self):
        """The daemon's own id (and endpoint): a record names the daemon its objects are on."""
        if self._id is None:
            ident = self("info", "--format", "{{.ID}}").stdout.strip()
            if not ident:
                raise StackError("docker info gives no daemon id")
            self._id = f"{ident}@{self.env().get('DOCKER_HOST', '')}"
        return self._id

    def close(self):
        if self.cfg:
            safe.discard_quietly(self.cfg)
            self.cfg = self._env = None

    # what carries the project's label, read back object by object
    def _ids(self, what, project):
        ls = {"container": ["ps", "-aq"], "network": ["network", "ls", "-q"], "volume": ["volume", "ls", "-q"],
              "image": ["image", "ls", "-q"]}[what]
        out = self(*ls, "--filter", f"label={LABEL}={project}").stdout.split()
        return list(dict.fromkeys(out))

    def inspect(self, what, ids):
        """The objects' descriptions; one that is not there is left out, any other error raises
        (an error never reads as "nothing there")."""
        if not ids:
            return []
        p = self(what, "inspect", *ids, check=False)
        if p.returncode:
            errors = [x for x in (p.stderr or "").strip().splitlines() if x.strip()]
            if not errors or not all("no such" in x.lower() for x in errors):
                raise StackError(f"docker {what} inspect failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()[-300:]}")
        try:
            data = json.loads(p.stdout or "[]")
        except ValueError:
            raise StackError(f"docker {what} inspect: not JSON: {(p.stdout + p.stderr)[-300:]}")
        return data if isinstance(data, list) else []

    @staticmethod
    def labels(obj):
        lab = (obj.get("Config") or {}).get("Labels") if isinstance(obj.get("Config"), dict) else None
        return lab if isinstance(lab, dict) else (obj.get("Labels") or {})

    def owned(self, what, project):
        """The objects of kind `what` whose label is exactly this project's."""
        return [o for o in self.inspect(what, self._ids(what, project))
                if self.labels(o).get(LABEL) == project]

    def containers(self, project):
        return self.owned("container", project)

    def leftovers(self, project, kinds=("container", "network", "volume", "image")):
        out = {}
        for k in kinds:
            objs = self.owned(k, project)
            if objs:
                out[k] = [o.get("Name") or o.get("Id", "")[:12] for o in objs]
        return out

    def _anonymous_volume_free(self, name, project):
        """An anonymous volume one of the project's containers used, now used by no container and
        labelled by no other project: the one volume removal besides the labelled ones."""
        if not _ANON.match(name or ""):
            return False
        v = self.inspect("volume", [name])
        if not v:
            return False
        other = self.labels(v[0]).get(LABEL)
        if other not in (None, "", project):
            return False
        return not self("ps", "-aq", "--filter", f"volume={name}").stdout.split()

    def purge(self, project, kinds=("container", "network", "volume", "image")):
        """Remove every object of the project, by its exact label; each is read back first. A
        container is removed without its volumes (`rm -f`, no -v); an anonymous volume it used is
        removed afterwards only when no container uses it and no other project's label is on it;
        an image without pruning its parents. Returns the problems (what could not be removed)."""
        if not removable(project):
            return [f"{project!r} is not a project the gates allocate; nothing removed"]
        problems = []
        anonymous = []
        for k in kinds:
            try:
                objs = self.owned(k, project)
            except StackError as e:
                problems.append(str(e))
                continue
            for o in objs:
                oid = o.get("Id") or o.get("Name")
                try:
                    again = self.inspect(k, [oid])
                except StackError as e:
                    problems.append(str(e))
                    continue
                if not again or self.labels(again[0]).get(LABEL) != project:
                    continue  # gone, or no longer ours: not touched
                if k == "container":
                    anonymous += [m.get("Name") for m in again[0].get("Mounts") or []
                                  if m.get("Type") == "volume" and _ANON.match(m.get("Name") or "")]
                rm = {"container": ["rm", "-f"], "network": ["network", "rm"], "volume": ["volume", "rm"],
                      "image": ["image", "rm", "--no-prune"]}[k]
                p = self(*rm, oid, check=False, timeout=180)
                if p.returncode:
                    problems.append(f"{k} {o.get('Name') or oid[:12]} of {project} was not removed: "
                                    f"{(p.stderr or p.stdout).strip()[-200:]}")
            if k == "container":
                for name in dict.fromkeys(anonymous):
                    try:
                        if self._anonymous_volume_free(name, project):
                            p = self("volume", "rm", name, check=False)
                            if p.returncode:
                                problems.append(f"anonymous volume {name[:12]} of {project} was not removed")
                    except StackError as e:
                        problems.append(str(e))
        return problems


# ------------------------------------------------------------------- Tailscale

class Tailscale:
    """One `tailscale serve` mapping, held by a foreground serve session the check starts and
    ends: Tailscale removes a foreground session's mapping when its process ends, however it
    ends, and touches no other mapping. No `off`, no reset."""

    def __init__(self):
        self.exe = shutil.which("tailscale")

    def _run(self, *args, check=True):
        if not self.exe:
            raise StackError("tailscale is not installed")
        try:
            p = subprocess.run([self.exe, *args], capture_output=True, text=True, timeout=60,
                               stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise StackError(f"tailscale {' '.join(args[:2])}: {e}")
        if check and p.returncode:
            raise StackError(f"tailscale {' '.join(args)} failed (exit {p.returncode}): {(p.stderr or p.stdout).strip()[-300:]}")
        return p

    def me(self):
        """This machine's Tailscale address and name."""
        p = self._run("status", "--json")
        try:
            st = json.loads(p.stdout)
        except ValueError:
            raise StackError("tailscale status --json: not JSON")
        if st.get("BackendState") != "Running":
            raise StackError(f"tailscale is not running here ({st.get('BackendState')})")
        me = st.get("Self") or {}
        ips = [ip for ip in me.get("TailscaleIPs") or [] if ":" not in ip]
        name = (me.get("DNSName") or "").rstrip(".")
        if not ips or not name:
            raise StackError("tailscale status gives no address or name for this machine")
        return ips[0], name

    def config(self):
        p = self._run("serve", "status", "--json")
        text = p.stdout.strip()
        if not text or not text.startswith("{"):
            return {}
        try:
            return json.loads(text)
        except ValueError:
            raise StackError("tailscale serve status --json: not JSON")

    @staticmethod
    def _configs(cfg):
        """The background configuration and every foreground session's."""
        yield cfg
        for sess in (cfg.get("Foreground") or {}).values():
            if isinstance(sess, dict):
                yield sess

    def mappings(self, port, cfg=None):
        """Every proxy target on `port`, background or foreground; [] when the port is free."""
        cfg = self.config() if cfg is None else cfg
        out = []
        for c in self._configs(cfg):
            if str(port) in (c.get("TCP") or {}):
                found = False
                for host, web in (c.get("Web") or {}).items():
                    if host.rsplit(":", 1)[-1] == str(port):
                        for h in ((web or {}).get("Handlers") or {}).values():
                            out.append((h or {}).get("Proxy") or "?")
                            found = True
                if not found:
                    out.append("?")
        return out

    def free_port(self):
        cfg = self.config()
        used = set()
        for c in self._configs(cfg):
            used |= set((c.get("TCP") or {}).keys())
        for _ in range(200):
            port = random.randint(40000, 49999)
            if str(port) in used:
                continue
            with socket.socket() as s:
                try:
                    s.bind(("127.0.0.1", port))
                except OSError:
                    continue
            return port
        raise StackError("no free port for a tailscale serve mapping")

    def start(self, port, target, seconds=20, log=None):
        """A foreground serve session mapping `port` to `target`; returns its process once the
        mapping shows, alone on its port. The caller ends it with end(). With `log` (a file path)
        the session is detached: its own session, its output to that file, so it outlives the
        caller (a kept copy's mapping, live.py), until its recorded process is ended."""
        if self.mappings(port):
            raise StackError(f"tailscale serve already maps port {port}; it is not this run's")
        if not self.exe:
            raise StackError("tailscale is not installed")
        if log is None:
            proc = subprocess.Popen([self.exe, "serve", f"--http={port}", target], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        else:
            fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
            try:
                proc = subprocess.Popen([self.exe, "serve", f"--http={port}", target], stdin=subprocess.DEVNULL,
                                        stdout=fd, stderr=fd, start_new_session=True)
            finally:
                os.close(fd)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if proc.poll() is not None:
                err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else f"(its output: {log})"
                raise StackError(f"tailscale serve ended at once (exit {proc.returncode}): {err.strip()[-300:]}")
            got = self.mappings(port)
            if got:
                if got != [target]:
                    self.end(proc)
                    raise StackError(f"tailscale serve on port {port} proxies to {got}, not only {target}")
                return proc
            time.sleep(0.3)
        self.end(proc)
        raise StackError(f"the tailscale serve session on port {port} did not show within {seconds} s")

    def end(self, proc, port=None):
        """End the session (its mapping goes with it). Returns a problem or None."""
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
        if port is not None:
            end = time.monotonic() + 10
            while self.mappings(port) and time.monotonic() < end:
                time.sleep(0.3)
            if self.mappings(port):
                return f"the tailscale mapping on port {port} is still there after its session ended"
        return None


# ------------------------------------------------------------------- HTTP

def get(url, timeout=5, host=None):
    """(status, body text) of a GET, or (None, why)."""
    from urllib.parse import urlsplit
    u = urlsplit(url)
    try:
        if u.scheme == "https":
            import ssl
            c = http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=timeout, context=ssl.create_default_context())
        else:
            c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
        c.request("GET", (u.path or "/") + (f"?{u.query}" if u.query else ""),
                  headers={"Host": host} if host else {})
        r = c.getresponse()
        body = r.read(1 << 20).decode("utf-8", "replace")
        c.close()
        return r.status, body
    except (OSError, http.client.HTTPException) as e:
        return None, str(e)


def probe_problem(base, probe, host=None):
    """Why the probe {path, status, contains} fails at `base`, or None."""
    status, body = get(base + probe["path"], host=host)
    if status is None:
        return f"{probe['path']}: no answer ({body})"
    if status != probe.get("status", 200):
        return f"{probe['path']}: status {status}, not {probe.get('status', 200)}"
    if probe.get("contains") and probe["contains"] not in body:
        return f"{probe['path']}: the answer does not contain {probe['contains']!r}"
    return None


def port_open(port):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


# ------------------------------------------------------------------- one project of an app

def ready_spec(entry):
    r = entry.get("ready")
    if isinstance(r, dict):
        return r.get("path", "/"), int(r.get("timeout_seconds") or 180)
    return (r or "/"), None


def script_of(argv):
    """The file a command runs (`bash ops/x.sh` → ops/x.sh, `./run` → ./run), or None."""
    if not isinstance(argv, list) or not argv:
        return None
    if os.path.basename(argv[0]) in ("bash", "sh"):
        i = run._script_index(argv)
        return argv[i] if i is not None else None
    return argv[0] if "/" in argv[0] else None


PRELOAD = f"--require {MUTATION_DIR}/control/switch.cjs"


def mutation_override(control, out, node_options=""):
    """What the mutation step adds to every service: its control folder (which mutant is on, the
    phase, the switch itself) mounted read-only, its out folder (what the app's Node processes
    report) writable, and the container paths and the preload given explicitly. The preload
    comes first in NODE_OPTIONS, before what the Compose file gives the service (`node_options`)."""
    return {
        "volumes": [
            {"type": "bind", "source": os.path.realpath(control), "target": f"{MUTATION_DIR}/control", "read_only": True},
            {"type": "bind", "source": os.path.realpath(out), "target": f"{MUTATION_DIR}/out"},
        ],
        "environment": {
            "BDD_MUTANT_FILE": f"{MUTATION_DIR}/control/active",
            "BDD_MUTANT_OUT": f"{MUTATION_DIR}/out",
            "NODE_OPTIONS": f"{PRELOAD} {node_options}".strip(),
        },
    }


def _env_value(svc, key):
    """The value a Compose service definition gives `key` in its environment (a mapping or a
    list of KEY=value), or ""."""
    env = (svc or {}).get("environment") if isinstance(svc, dict) else None
    if isinstance(env, dict):
        v = env.get(key)
        return "" if v is None else str(v)
    for item in env or []:
        if isinstance(item, str) and item.startswith(key + "="):
            return item.split("=", 1)[1]
    return ""


class Stack:
    """One Compose project of an app.yaml version 2 entry with `services`: its lifecycle commands
    run through run.py (Docker allowed: they are the app's), one home from build to stop; what
    Docker holds of it is read and removed by its label (Docker). Every command is given
    $BDD_COMPOSE_OVERRIDE, the gates' own Compose file (OVERRIDE_LABEL; with `mutation`, a dict
    {control, out} of host folders, the mutation switch mounted into every service)."""

    def __init__(self, entry, root, project, docker, revision, log=None, env=None, writable=(), mutation=None):
        self.entry, self.root, self.project, self.docker = entry, os.path.realpath(root), project, docker
        self.revision = revision
        self.log = log
        self.extra = dict(env or {})
        self.extra_writable = list(writable)
        self.mutation = mutation
        self.home = None
        self.port = None
        self.started = False
        self._pid = None
        self._override_dir = None

    @property
    def override(self):
        """The gates' Compose file for this project, written once, outside the tree (it is no part
        of what is built) and outside anything a command may write."""
        if self._override_dir is None:
            self._override_dir = safe.make("compose-override")
            doc = {"services": {}}
            declared = (self.compose_doc().get("services") or {})
            for s in self.entry.get("services") or []:
                svc = {"labels": {OVERRIDE_LABEL: self.project}}
                if self.mutation:
                    svc.update(mutation_override(self.mutation["control"], self.mutation["out"],
                                                 _env_value(declared.get(s), "NODE_OPTIONS")))
                doc["services"][s] = svc
            with open(os.path.join(self._override_dir, "override.json"), "w") as f:
                json.dump(doc, f, indent=1)  # JSON is YAML: Compose reads it as it is
        return os.path.join(self._override_dir, "override.json")

    def compose_doc(self):
        """The declared Compose file as data ({} when it cannot be read): which services are built."""
        try:
            import yaml
            with open(self.compose_file) as f:
                doc = yaml.safe_load(f)
        except (OSError, ValueError, ImportError):
            return {}
        except Exception:  # a YAML error: the start itself will say what is wrong
            return {}
        return doc if isinstance(doc, dict) else {}

    def override_problems(self):
        """The declared services whose containers were not started with the gates' override; with
        the mutation switch, also each container whose mounts (the control folder read-only, the
        out folder writable, from exactly the step's folders) or environment (the switch's paths,
        the preload first in NODE_OPTIONS) are not what the override says."""
        out = []
        want = mutation_override(self.mutation["control"], self.mutation["out"]) if self.mutation else None
        for c in self.docker.containers(self.project):
            lab = self.docker.labels(c)
            svc = lab.get(SERVICE_LABEL)
            if svc not in (self.entry.get("services") or []):
                continue
            if lab.get(OVERRIDE_LABEL) != self.project:
                out.append(f"service {svc} was not started with the gates' override: every docker compose call "
                           'passes -f "$COMPOSE_FILE" -f "$BDD_COMPOSE_OVERRIDE"')
                continue
            if want is None:
                continue
            mounts = {m.get("Destination"): m for m in c.get("Mounts") or []}
            for v in want["volumes"]:
                m = mounts.get(v["target"])
                if m is None or os.path.realpath(m.get("Source") or "") != v["source"] \
                        or bool(m.get("RW")) == bool(v.get("read_only")):
                    out.append(f"service {svc}: {v['target']} is not mounted from {v['source']} "
                               f"{'read-only' if v.get('read_only') else 'writable'}")
            env = dict(x.split("=", 1) for x in ((c.get("Config") or {}).get("Env") or []) if "=" in x)
            for k, v in want["environment"].items():
                ok = env.get(k, "").startswith(PRELOAD) if k == "NODE_OPTIONS" else env.get(k) == v
                if not ok:
                    out.append(f"service {svc}: ${k} is {env.get(k)!r}, not what the mutation switch needs")
        return sorted(set(out))

    def built_problems(self):
        """Each container of a service the declared Compose file builds runs an image built for
        this project (Compose labels what it builds with the project, a name no other run has): an
        image of another run, or one a build skipped, is refused, whatever the web service answers."""
        built = {n for n, svc in (self.compose_doc().get("services") or {}).items()
                 if isinstance(svc, dict) and "build" in svc}
        out = []
        for c in self.docker.containers(self.project):
            svc = self.docker.labels(c).get(SERVICE_LABEL)
            if svc not in built:
                continue
            img = self.docker.inspect("image", [c.get("Image")]) if c.get("Image") else []
            if not img or self.docker.labels(img[0]).get(LABEL) != self.project:
                out.append(f"service {svc} runs an image not built for this run ({str(c.get('Image'))[:19]}): "
                           "its build was skipped or its image is another run's")
        return out

    def state(self):
        """{container id: [service, image, start time]} of the project now."""
        return {c.get("Id"): [self.docker.labels(c).get(SERVICE_LABEL), c.get("Image"),
                              (c.get("State") or {}).get("StartedAt")]
                for c in self.docker.containers(self.project)}

    def health(self, since=None):
        """Why the app is not well now (a service not running, unhealthy or still starting,
        `ready` not answering; `since` a state(), a container new, gone, restarted or on another
        image since), or None."""
        path, _ = ready_spec(self.entry)
        try:
            cs = self.docker.containers(self.project)
            if since is not None:
                now = self.state()
                if now != since:
                    changed = sorted({(now.get(k) or since.get(k))[0] or "?" for k in set(now) | set(since)
                                      if now.get(k) != since.get(k)})
                    return f"service {', '.join(changed)} was restarted, replaced or changed its image while the tests ran"
        except StackError as e:
            return str(e)
        by = {}
        for c in cs:
            by.setdefault(self.docker.labels(c).get(SERVICE_LABEL), []).append(c)
        for s in self.entry.get("services") or []:
            if s not in by:
                return f"service {s} has no container"
            for c in by[s]:
                st = c.get("State") or {}
                if st.get("Status") != "running":
                    return f"service {s} is {st.get('Status')}"
                if (st.get("Health") or {}).get("Status") in ("unhealthy", "starting"):
                    return f"service {s} is {(st.get('Health') or {}).get('Status')}"
        status, body = get(self.url + path, timeout=5)
        if status is None or not 200 <= status < 300:
            return f"{path} answers {status if status is not None else body}"
        return None

    @property
    def cwd(self):
        return os.path.join(self.root, self.entry.get("cwd", "."))

    @property
    def compose_file(self):
        return os.path.realpath(os.path.join(self.root, self.entry["compose"]))

    def values(self, key):
        """$NAME and $COMPOSE_PROJECT_NAME (the project), $COMPOSE_FILE (the declared Compose
        file); $BDD_REVISION to the build only, so the revision the app answers is the one its
        images were built with."""
        v = {"NAME": self.project, "COMPOSE_PROJECT_NAME": self.project, "COMPOSE_FILE": self.compose_file,
             "BDD_COMPOSE_OVERRIDE": self.override, **self.extra}
        if key == "build":
            v["BDD_REVISION"] = self.revision
        return v

    def _worker(self, key):
        """Record the lifecycle command running now (its process group), so a janitor can end it
        when this process is killed before it could."""
        def note(pid):
            try:
                rec = read(self.project)
                if rec is None:
                    return
                workers = dict(rec.get("workers") or {})
                if pid is None:
                    workers.pop(str(self._pid), None)
                else:
                    self._pid = pid
                    workers[str(pid)] = process_start(pid)
                update(self.project, workers=workers)
            except (OSError, ValueError, safe.Refused):
                pass
        return note

    def run(self, key, timeout=600):
        """Run the entry's `key` command to its end: (exit status, what it printed); a refusal raises."""
        if self.home is None:
            self.home = safe.make("app-home")
        try:
            cmd = run.Command(self.entry[key], self.cwd, self.values(key),
                              writable=[self.root, *self.extra_writable], root=self.root, home=self.home,
                              caches=True, allow_docker=True, label=f"the app's {key} ({self.project})")
            p = cmd.run(timeout=timeout, on_start=self._worker(key))
        except run.Refused as e:
            raise StackError(f"the app's {key} was refused, not run: {e}")
        except subprocess.TimeoutExpired:
            raise StackError(f"the app's {key} did not end within {timeout} s")
        out = p.stdout + p.stderr
        if self.log:
            with open(self.log, "a", encoding="utf-8") as f:
                f.write(f"--- {key} ({self.project}): exit {p.returncode}\n{out}\n")
        return p.returncode, p.stdout, out

    def must(self, key, timeout=600):
        code, stdout, out = self.run(key, timeout)
        if code:
            raise StackError(f"the app's {key} failed (exit {code}): {out.strip()[-600:]}")
        return stdout

    def start(self, timeout=600):
        """The detached start: it brings every service up and exits 0."""
        self.started = True
        self.must("start", timeout)

    def web_port(self):
        web = self.entry["web"]
        cp = f"{int(web['container_port'])}/tcp"
        for c in self.docker.containers(self.project):
            if self.docker.labels(c).get(SERVICE_LABEL) != web["service"]:
                continue
            binds = ((c.get("NetworkSettings") or {}).get("Ports") or {}).get(cp) or []
            hosts = [b for b in binds if b.get("HostPort")]
            if hosts:
                if any(b.get("HostIp") != "127.0.0.1" for b in hosts):
                    raise PortError(f"the web service publishes {cp} on {', '.join(b.get('HostIp') or '*' for b in hosts)}, "
                                     "not on 127.0.0.1 only")
                ports = {int(b["HostPort"]) for b in hosts}
                if len(ports) != 1:
                    raise PortError(f"the web service publishes {cp} on several ports: {sorted(ports)}")
                self.port = ports.pop()
                return self.port
        raise StackError(f"no running container of the web service {web['service']!r} publishes {cp} "
                         f"in project {self.project}")

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def wait_ready(self, deadline):
        path, _ = ready_spec(self.entry)
        while time.monotonic() < deadline:
            if self.port is None:
                try:
                    self.web_port()
                except PortError:
                    raise
                except StackError:
                    time.sleep(0.5)
                    continue
            status, _ = get(self.url + path, timeout=2)
            if status is not None and 200 <= status < 300:
                return
            time.sleep(0.5)
        raise StackError(f"{path} did not answer 2xx within the start limit"
                         + ("" if self.port else " (no web port was published)"))

    def service_problems(self, deadline, standards=False):
        """Every declared service runs (healthy, where it declares a health check) in exactly this
        project, from the declared Compose file, and nothing else does; only the web port is
        published, on 127.0.0.1, at a port Docker chose. With `standards` (the launch check), every
        container also restarts unless stopped (D2)."""
        services = list(self.entry.get("services") or [])
        web = self.entry["web"]
        while True:
            problems = []
            cs = self.docker.containers(self.project)
            seen = {}
            for c in cs:
                svc = self.docker.labels(c).get(SERVICE_LABEL)
                seen.setdefault(svc, []).append(c)
            waiting = False
            for s in services:
                if s not in seen:
                    problems.append(f"service {s}: no container in project {self.project}")
                    continue
                for c in seen[s]:
                    st = c.get("State") or {}
                    if st.get("Status") != "running":
                        problems.append(f"service {s}: {st.get('Status')}, not running")
                    health = (st.get("Health") or {}).get("Status")
                    if health and health != "healthy":
                        if health == "starting":
                            waiting = True
                        problems.append(f"service {s}: {health}, not healthy")
            for s in sorted(k for k in seen if k not in services):
                problems.append(f"service {s} runs in project {self.project} and is not in app.yaml's services")
            for c in cs:
                svc = self.docker.labels(c).get(SERVICE_LABEL)
                files = self.docker.labels(c).get(CONFIG_LABEL)
                given = [os.path.realpath(f) for f in (files or "").split(",") if f]
                if files is not None and (self.compose_file not in given
                                          or any(f not in (self.compose_file, os.path.realpath(self.override)) for f in given)):
                    problems.append(f"service {svc} was started from {files}, not from app.compose ({self.entry['compose']}) "
                                    "and the gates' override")
                if svc in services and self.docker.labels(c).get(OVERRIDE_LABEL) != self.project:
                    problems.append(f"service {svc} was not started with the gates' override "
                                    '(-f "$COMPOSE_FILE" -f "$BDD_COMPOSE_OVERRIDE" in every docker compose call)')
                if standards and ((c.get("HostConfig") or {}).get("RestartPolicy") or {}).get("Name") != "unless-stopped":
                    problems.append(f"service {svc} does not restart unless stopped (restart: unless-stopped)")
                ports = (c.get("NetworkSettings") or {}).get("Ports") or {}
                for cp, binds in ports.items():
                    for b in binds or []:
                        if not b.get("HostPort"):
                            continue
                        if svc != web["service"] or cp != f"{int(web['container_port'])}/tcp":
                            problems.append(f"service {svc} publishes {cp} on the host: only the web port may be")
                        elif b.get("HostIp") != "127.0.0.1":
                            problems.append(f"service {svc} publishes {cp} on {b.get('HostIp') or 'every address'}, "
                                            "not on 127.0.0.1")
                for cp, binds in ((c.get("HostConfig") or {}).get("PortBindings") or {}).items():
                    for b in binds or []:
                        if (b.get("HostPort") or "0") != "0":
                            problems.append(f"service {svc} asks for host port {b['HostPort']} for {cp}: "
                                            "let Docker choose it (127.0.0.1::<port>)")
            if not problems or not waiting or time.monotonic() >= deadline:
                return problems
            time.sleep(1)

    def containers_of(self, service):
        """Every container (each replica) of a service."""
        out = [c.get("Id") for c in self.docker.containers(self.project)
               if self.docker.labels(c).get(SERVICE_LABEL) == service]
        if not out:
            raise StackError(f"service {service}: no container in project {self.project}")
        return out

    def stop(self, timeout=600):
        """The app's own stop; (exit status, output)."""
        code, _, out = self.run("stop", timeout)
        return code, out

    def close(self):
        if self.home:
            safe.discard_quietly(self.home)
            self.home = None
        if self._override_dir:
            safe.discard_quietly(self._override_dir)
            self._override_dir = None


def janitor(docker=None, tailscale=None, out=print):
    """Reconcile the records whose owner is gone. Returns the problems left. A record stays until
    its lifecycle commands have ended, its Tailscale session has ended and nothing of its project
    is left on the daemon it names."""
    own = docker is None
    docker = docker or Docker()
    problems = []
    try:
        here = docker.daemon()
        for rec in records():
            project = rec["project"]
            if project.startswith("bdd-live-") or rec.get("kind") not in KINDS:
                continue  # never ours to touch
            if owner_alive(rec):
                out(f"janitor: {project} belongs to a running process ({rec.get('pid')}): left alone")
                continue
            if rec.get("daemon") != here:
                problems.append(f"{project}: recorded on another Docker daemon ({rec.get('daemon')}); left alone")
                out(f"janitor: {project}: recorded on another Docker daemon; left alone")
                continue
            left = []
            for pid, start in (rec.get("workers") or {}).items():
                if not stop_worker(int(pid), start):
                    left.append(f"its lifecycle command {pid} still runs")
            ts = rec.get("tailscale")
            if isinstance(ts, dict) and ts.get("pid") and not stop_worker(int(ts["pid"]), ts.get("start")):
                left.append(f"its tailscale serve session {ts['pid']} still runs")
            if not left:
                left += docker.purge(project)
                try:
                    rest = docker.leftovers(project)
                except StackError as e:
                    rest = {"?": [str(e)]}
                if rest:
                    left.append(f"still there: {rest}")
            if left:
                problems += [f"{project}: {x}" for x in left]
                out(f"janitor: {project} (owner {rec.get('pid')} is gone): not fully removed: {'; '.join(left)}")
            else:
                release(project)
                out(f"janitor: {project} (owner {rec.get('pid')} is gone): removed")
    finally:
        if own:
            docker.close()
    return problems


def main(argv):
    if argv == ["janitor"]:
        return 1 if janitor() else 0
    if argv == ["status"]:
        for rec in records():
            print(f"{rec['project']} {rec.get('kind')} pid {rec.get('pid')} "
                  f"{'alive' if owner_alive(rec) else 'gone'} tailscale {rec.get('tailscale')}")
        return 0
    print(__doc__.split("Usage:")[1].split("\n\n")[0] if "Usage:" in __doc__ else __doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
