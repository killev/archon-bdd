#!/usr/bin/env python3
"""What the tests meet: the app, the reference, a blank stand-in, and a proxy that can
put a script at the top of every page (the standard checks' reporter, the active mutant
of the mutation step) and keeps what that script reports, each on a free port the
operating system gives, each stopped with everything it started when it is done.

docs/architecture/app.yaml says how to start them (format:
<pack>/.shared/docs/architecture-format.md). In a command, $PORT is the port to listen on and
$NAME a name no other run uses (for the projects, containers, networks and databases a
start command makes):

  app:                       # the work being built
    cwd: app                 # its own folder, from the repository root
    start: "<command>"       # serves on $PORT
    ready: /                 # a path that answers with a page (2xx) once it is up
    reset: "<command>"       # optional: puts the data back as the tests expect it
    stop: "<command>"        # optional: what the process group does not cover
                             # (containers, volumes)
  reference:                 # optional: what the result must match, the source,
    cwd: reference           # started the same way, or `url:` for one running
    start: "<command>"
    ready: /

app.yaml version 2 (`version: 2`): `build` runs before `start`; with `services`, the app is a
Compose project whose name is allocated and recorded first (projects.py), `start` brings it up
detached and exits, the gates read back the port Docker chose for the web service and wait for
`ready.path`; at the end `stop` runs and every object with that project's label is removed,
images too. Its commands get $NAME, $COMPOSE_PROJECT_NAME, $COMPOSE_FILE and
$BDD_COMPOSE_OVERRIDE (the gates' own Compose file, passed after the declared one; no $PORT);
its build also $BDD_REVISION: the tree's commit when the tree is exactly that commit, else a key
of the tree as it is on disk (a mutant's patch, the instrumented code: tree_key). The running
app must answer that value at app.yaml's `revision` path (required with services), and every
service the Compose file builds must run an image built for this run: an image not built from
this very tree (one a build skipped, one of another run) is refused, never tested. Without
`services` it runs as version 1 (on $PORT, in the foreground) after its build, with no Docker.

Usage: serve.py app|reference       start it, print its address, run until Ctrl+C
       serve.py test [args...]      start the app, run the UI tests against it
                                    (tests/run.sh with BASE_URL set)
       (run from the repository root)
As a module: App, Blank, Proxy, free_port, spec.
"""
import base64
import gzip
import hashlib
import stat
import http.client
import json
import http.server
import os
import re
import signal
import socket
import ssl
import subprocess
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy
import threading
import time
import urllib.parse
import zlib

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402  the one way product commands start (argument lists, scan, sandbox)
import projects  # noqa: E402  version 2: the Compose project, owned by record and label
APP_YAML = os.path.join("docs", "architecture", "app.yaml")
SETTINGS = yaml.safe_load(open(os.path.join(HERE, "settings.yaml")))
BLANK = b"<!doctype html><html><head><title></title></head><body></body></html>\n"


def free_port():
    """A port nothing listens on, from the operating system's own free range."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def spec(name, root="."):
    """The app.yaml entry `name` (app or reference), or None. The app's entry carries the file's
    version as `_version` (1, or 2: build first; with `services`, a detached start)."""
    path = os.path.join(root, APP_YAML)
    if not os.path.isfile(path):
        return None
    doc = yaml.safe_load(open(path)) or {}
    entry = doc.get(name) if isinstance(doc, dict) else None
    if name == "app" and isinstance(entry, dict):
        entry = dict(entry, _version=doc.get("version", 1))
    return entry


def _git(root, *args):
    p = subprocess.run(["git", "-C", root, "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args],
                       capture_output=True, timeout=120)
    return p.returncode, p.stdout


def _blob(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def tree_key(root):
    """What a build of the tree at `root` is keyed to ($BDD_REVISION): the commit HEAD names when
    the files on disk are exactly that commit's (every path git would keep, tracked or new and not
    ignored, with the commit's bytes, the commit's mode, a link where the commit's points; none
    missing, none added), else 40 hex digits of the tree as it is on disk: HEAD and each such
    file by its path, mode and bytes. Compared with the commit itself, not through git's index or
    status, so a staged change, an assume-unchanged flag or a file restored to the commit's bytes
    cannot change the answer. Ignored files are no part of the key: a build makes them itself.
    A mutant's patch or the instrumented code thus gets a key of its own, so an image built from
    another tree never answers it."""
    root = os.path.realpath(root)
    code, out = _git(root, "rev-parse", "--verify", "-q", "HEAD^{commit}")
    head = out.decode().strip() if code == 0 else ""
    head = head if re.fullmatch(r"[0-9a-f]{40}", head) else ""
    committed = {}
    if head:
        code, tree = _git(root, "ls-tree", "-r", "-z", "--full-tree", head)
        if code:
            raise RuntimeError(f"the commit {head} cannot be read by git")
        for item in tree.split(b"\0"):
            if not item:
                continue
            meta, _, path = item.partition(b"\t")
            mode, kind, sha = meta.split()
            if kind == b"blob":
                committed[path] = (mode.decode(), sha.decode())
    code, listed = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if code:
        raise RuntimeError(f"the tree at {root} cannot be listed by git")
    working = {}
    for rel in sorted(set(x for x in listed.split(b"\0") if x)):
        path = os.path.join(root.encode(), rel)
        try:
            st = os.lstat(path)
        except FileNotFoundError:
            continue  # a tracked file gone: it is missing from `working`, so the tree differs
        if stat.S_ISLNK(st.st_mode):
            working[rel] = ("120000", _blob(os.readlink(path)))
        elif stat.S_ISREG(st.st_mode):
            with open(path, "rb") as fh:
                working[rel] = ("100755" if st.st_mode & 0o111 else "100644", _blob(fh.read()))
    if head and working == committed:
        return head
    h = hashlib.sha1(b"bdd-tree\0" + (head or "none").encode() + b"\0")
    for rel, (mode, sha) in sorted(working.items()):
        h.update(rel + b"\0" + mode.encode() + b" " + sha.encode() + b"\0")
    return h.hexdigest()


def connection(url, timeout):
    u = urllib.parse.urlsplit(url)
    if u.scheme == "https":
        return http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=timeout, context=ssl.create_default_context())
    return http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)


def answers(url, timeout=2):
    """The address answers with a page (2xx): not a redirect to somewhere that may be
    broken, not a 404, not an error page."""
    try:
        c = connection(url, timeout)
        c.request("GET", urllib.parse.urlsplit(url).path or "/")
        return 200 <= c.getresponse().status < 300
    except OSError:
        return False


class App:
    """Start an app.yaml entry on a free port; stop its whole process group, and run
    its `stop`, after, however it ends. Every command it runs goes through run.py: an argument
    list (an old string only when it is a plain command line), a bash script after its scan and
    with `-euo pipefail`, an environment of exactly PORT, NAME, COMPOSE_PROJECT_NAME and what
    the caller adds, a home of its own, and a sandbox that lets it write only in the tree (and
    in `writable`)."""

    def __init__(self, entry, root=".", log=None, env=None, writable=(), strict_stop=False, mutation=None):
        self.entry, self.root, self.log = entry, root, log
        self.strict_stop = strict_stop  # a failed stop raises (launch.py), else it is a warning
        self.stack = None  # version 2 with services: the Compose project (projects.Stack)
        self.docker = None
        # The mutation step's switch in a version 2 app's containers: {control, out}, host folders
        # mounted through the gates' Compose override (projects.mutation_override).
        self.mutation = mutation
        self.revision = None  # what the build was given as $BDD_REVISION (version 2), checked once up
        self.extra = dict(env or {})  # added to the environment of its commands (the mutation step's switch)
        self.extra_writable = list(writable)
        self.proc, self.url, self.port = None, None, None
        self.name = None
        self.cmd = None
        self.home = None  # one home for the app's commands, from start to stop

    def _values(self, key=None):
        v = dict(self.extra)
        if self.v2 and key == "build":
            v["BDD_REVISION"] = self._revision()
        if self.port:
            v["PORT"] = str(self.port)
        if self.name:
            v["NAME"] = self.name
            v["COMPOSE_PROJECT_NAME"] = self.name
        return v

    def _command(self, key):
        if self.home is None:
            self.home = run.safe.make("app-home")
        root = os.path.realpath(self.root)
        # Lifecycle commands may reach Docker (an app's services); nothing else the runner starts may.
        # A version 2 app without services runs no Docker: none of its commands may reach it.
        return run.Command(self.entry[key], self.cwd, self._values(key),
                           writable=[root, *self.extra_writable], root=root, home=self.home,
                           caches=True, allow_docker=not self.v2, label=f"the app's {key}")

    def _run(self, key):
        """Run the entry's `key` command; a failure (or a refusal) raises with what it printed."""
        cmd = self.entry.get(key)
        if not cmd:
            return
        try:
            p = self._command(key).run(timeout=600)
        except run.Refused as e:
            raise RuntimeError(f"the app's {key} was refused, not run: {e}")
        if p.returncode:
            raise RuntimeError(f"the app's {key} failed (exit {p.returncode}): {cmd}: "
                               + (p.stdout + p.stderr).strip()[-600:])

    @property
    def cwd(self):
        return os.path.join(self.root, self.entry.get("cwd", "."))

    def reset(self):
        """Put the data back as the tests expect it, before each run of the tests."""
        if self.stack is not None and self.entry.get("reset"):
            try:
                self.stack.must("reset", SETTINGS.get("launch", {}).get("command_seconds", 600))
            except projects.StackError as e:
                raise RuntimeError(str(e))
        elif self.entry.get("reset"):
            self._run("reset")

    @property
    def v2(self):
        return self.entry.get("_version") == 2

    def _revision(self):
        """What a version 2 app's build is given as $BDD_REVISION: the tree's key (tree_key), the
        commit itself when the tree is exactly that commit."""
        if self.revision is None:
            self.revision = tree_key(self.root)
        return self.revision

    @property
    def docker_services(self):
        """A version 2 entry with services: the app runs as a Compose project."""
        return bool(self.v2 and self.entry.get("services"))

    def snapshot(self):
        """What runs now, to compare with later (health(since=...)): each container of a Compose
        project with its image and start time; else the app's process."""
        if self.stack is not None:
            return self.stack.state()
        return {"pid": self.proc.pid if self.proc else None}

    def health(self, since=None):
        """Why the running app is not well now, or None: for a Compose project, a declared service
        not running (or unhealthy, or still starting) or `ready` not answering 2xx, and, `since` a
        snapshot, a container that is new, gone, restarted or on another image since; else the
        process gone (or another) or `ready` not answering."""
        if self.stack is not None:
            return self.stack.health(since)
        path, _ = projects.ready_spec(self.entry)
        if since is not None and since.get("pid") != (self.proc.pid if self.proc else None):
            return "the app's process is not the one that started"
        if self.proc is not None and self.proc.poll() is not None:
            return f"the app stopped (exit {self.proc.returncode})"
        if self.url and not answers(self.url + path, timeout=5):
            return f"{path} does not answer 2xx"
        return None

    def _check_built(self):
        """The running app answers the revision its build was given (app.yaml `revision`): an image
        not built from this tree is never tested. With the mutation switch, every declared service
        runs with the gates' override (the switch is mounted into it)."""
        path = self.entry.get("revision")
        if not path:
            raise projects.StackError("app.yaml names no `revision` path: the gates cannot tell that the running "
                                      "images were built from this tree")
        if path:
            status, body = projects.get(self.stack.url + path, timeout=10)
            got = (body or "").strip()
            if status != 200 or got != self.revision:
                raise projects.StackError(
                    f"{path} answers {status} {got[:60]!r}, not {self.revision}, the revision its build was given "
                    "for this tree: the running image was not built from this tree (a build skipped, or an "
                    "image of another run)")
        left = self.stack.built_problems()
        if left:
            raise projects.StackError("; ".join(left))
        if self.mutation:
            left = self.stack.override_problems()
            if left:
                raise projects.StackError("; ".join(left) + ": the mutation switch is not mounted into them")

    def _enter_stack(self):
        """Version 2 with services: allocate and record the Compose project, build, start it
        detached (the start exits 0), read back the port Docker chose, wait for `ready`."""
        e = self.entry
        self.docker = projects.Docker()
        try:
            self.name = projects.allocate("gate", daemon=self.docker.daemon())
        except (projects.StackError, run.safe.Refused) as err:
            self.docker.close()
            self.docker = None
            raise RuntimeError(f"the app's Docker project could not be allocated: {err}")
        try:
            revision = self._revision()
        except (RuntimeError, OSError, subprocess.SubprocessError) as err:
            projects.release(self.name)
            self.docker.close()
            self.docker = None
            raise RuntimeError(f"the tree's revision could not be read: {err}")
        self.stack = projects.Stack(e, self.root, self.name, self.docker, revision, log=self.log,
                                    env=self.extra, writable=self.extra_writable, mutation=self.mutation)
        try:
            _, timeout = projects.ready_spec(e)
            limit = SETTINGS.get("launch", {}).get("command_seconds", 600)
            if e.get("build"):
                self.stack.must("build", SETTINGS.get("launch", {}).get("build_seconds", 1800))
            self.stack.start(limit)
            self.stack.wait_ready(time.monotonic() + (timeout or SETTINGS.get("app_start_seconds", 180)))
            self.port = self.stack.port
            self.url = self.stack.url
            self._check_built()
            return self
        except projects.StackError as err:
            first = RuntimeError(str(err))
        except BaseException:
            self.__exit__(None, None, None)
            raise
        try:
            self.__exit__(None, None, None)
        except RuntimeError as later:
            print(f"warning: and then: {later}", file=sys.stderr)
        raise first

    def _exit_stack(self):
        """The app's stop, then every object of its project removed by its label (images too);
        the record released once nothing is left."""
        problems = []
        try:
            if self.stack.started:
                code, out = self.stack.stop(SETTINGS.get("launch", {}).get("command_seconds", 600))
                if code:
                    problems.append(f"the app's stop failed (exit {code}): {out.strip()[-400:]}")
                else:
                    left = self.docker.leftovers(self.name, ("container", "network", "volume"))
                    if left:
                        problems.append(f"the app's stop left {left} of project {self.name}")
        except projects.StackError as err:
            problems.append(str(err))
        finally:
            purge = self.docker.purge(self.name)
            try:
                rest = self.docker.leftovers(self.name)
            except projects.StackError as err:
                rest = {"?": str(err)}
            if not purge and not rest:
                projects.release(self.name)
            else:
                problems += purge + ([f"still there after removal: {rest}"] if rest else [])
            self.stack.close()
            self.docker.close()
            self.stack = self.docker = None
        if problems:
            if self.strict_stop:
                raise RuntimeError("; ".join(problems))
            print(f"warning: {'; '.join(problems)}", file=sys.stderr)

    def __enter__(self):
        e = self.entry
        self.name = f"gate{os.getpid()}p{id(self) % 100000}"
        if e.get("url") and not e.get("start"):
            self.url = e["url"].rstrip("/")
            return self
        if not os.path.isdir(self.cwd):
            raise FileNotFoundError(f"the app's folder {e.get('cwd', '.')} is not in this tree")
        if self.v2 and e.get("services"):
            return self._enter_stack()
        self.port = free_port()
        self.name = f"gate{os.getpid()}p{self.port}"  # one per run: projects, containers, databases
        if self.v2 and e.get("build"):
            try:
                self._run("build")
            except BaseException:
                if self.home:  # a failed __enter__ gets no __exit__: its home goes here
                    run.safe.discard_quietly(self.home)
                    self.home = None
                raise
        out = open(self.log, "ab") if self.log else subprocess.DEVNULL
        try:
            self.cmd = self._command("start")
            self.proc = self.cmd.popen(stdout=out, stderr=out)
        except run.Refused as err:
            if self.cmd:
                self.cmd.close()
            if self.home:  # a failed __enter__ gets no __exit__: its home goes here
                run.safe.discard_quietly(self.home)
                self.home = None
            raise RuntimeError(f"the app's start was refused, not run: {err}")
        self.url = f"http://127.0.0.1:{self.port}"
        try:
            ready, timeout = projects.ready_spec(e)
            deadline = time.time() + (timeout or SETTINGS.get("app_start_seconds", 180))
            while time.time() < deadline:
                if self.proc.poll() is not None:
                    raise RuntimeError(f"the app stopped while starting (exit {self.proc.returncode}): {e['start']}")
                if answers(self.url + ready):
                    return self
                time.sleep(0.5)
            raise RuntimeError(f"the app did not answer {ready} within the start limit: {e['start']}")
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *exc):
        if self.stack is not None:
            return self._exit_stack()
        if not self.proc:
            if self.home:
                run.safe.discard_quietly(self.home)
                self.home = None
            return
        pgid = self.proc.pid
        for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
            try:
                os.killpg(pgid, sig)
            except (ProcessLookupError, PermissionError):  # macOS says EPERM for a group of zombies
                break
            end = time.time() + wait
            while time.time() < end:
                self.proc.poll()  # reap the leader, so a finished group is gone
                try:
                    os.killpg(pgid, 0)  # anyone of the group still there?
                except (ProcessLookupError, PermissionError):
                    break
                time.sleep(0.2)
            else:
                continue
            break
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        if self.cmd:
            self.cmd.close()
        try:
            self._run("stop")
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            if self.strict_stop:
                raise RuntimeError(f"{e}: what it started (containers, volumes) may still be there")
            print(f"warning: {e}: what it started (containers, volumes) may still be there", file=sys.stderr)
        finally:
            if self.home:
                run.safe.discard_quietly(self.home)
                self.home = None


class _Server:
    def __init__(self, handler):
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", free_port()), handler)
        self.httpd.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def __enter__(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


class Blank(_Server):
    """An empty page at every address: what tests meet before there is any app."""

    def __init__(self):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(BLANK)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(BLANK)
            do_POST = do_HEAD = do_GET

            def log_message(self, *a):
                pass
        super().__init__(H)


def _read_body(handler):
    """A request's body, whether it gives a length or comes in chunks."""
    if "chunked" in (handler.headers.get("Transfer-Encoding") or "").lower():
        out = b""
        while True:
            size = int(handler.rfile.readline().split(b";")[0].strip() or b"0", 16)
            if size == 0:
                while handler.rfile.readline().strip():
                    pass
                return out
            out += handler.rfile.read(size)
            handler.rfile.readline()
    n = int(handler.headers.get("Content-Length") or 0)
    return handler.rfile.read(n) if n else None


def _decode(data, encoding):
    """An HTML body as text bytes, or None when its encoding cannot be read here."""
    enc = (encoding or "").lower().strip()
    if enc in ("", "identity"):
        return data
    if enc in ("gzip", "x-gzip"):
        return gzip.decompress(data)
    if enc == "deflate":
        try:
            return zlib.decompress(data)
        except zlib.error:
            return zlib.decompress(data, -zlib.MAX_WBITS)
    return None


def _csp_with(value, digest):
    """A Content-Security-Policy that also lets the inline script with this sha256 run. A list
    of script sources that already allows inline scripts ('unsafe-inline' with no nonce, hash
    or 'strict-dynamic') is left as it is: a hash added there would turn 'unsafe-inline' off and
    stop the page's own inline scripts. Elsewhere the hash joins `script-src` (or a
    `script-src` made from `default-src`); a policy that restricts neither is kept as it is.
    The script reports to the page's own origin (`/__bdd/...`), so `connect-src` (or one made
    from `default-src`) also allows 'self' where it does not."""
    parts = [d.strip() for d in value.split(";") if d.strip()]
    names = [d.split()[0].lower() for d in parts]
    source = f"'sha256-{digest}'"

    def blocks_inline(directive):
        low = [x.lower() for x in directive.split()[1:]]
        strict = any(x.startswith(("'nonce-", "'sha256-", "'sha384-", "'sha512-")) or x == "'strict-dynamic'" for x in low)
        return "'unsafe-inline'" not in low or strict

    for i, n in enumerate(names):
        if n in ("script-src", "script-src-elem") and blocks_inline(parts[i]):
            parts[i] += " " + source
    if "script-src" not in names and "script-src-elem" not in names and "default-src" in names:
        d = parts[names.index("default-src")]
        if blocks_inline(d):
            parts.append("script-src " + " ".join(d.split()[1:]) + " " + source)

    def with_self(directive):
        name, *sources = directive.split()
        low = [x.lower() for x in sources]
        if "'self'" in low or "*" in low:
            return directive
        return " ".join([name] + [x for x in sources if x.lower() != "'none'"] + ["'self'"])

    if "connect-src" in names:
        i = names.index("connect-src")
        parts[i] = with_self(parts[i])
    elif "default-src" in names:
        d = with_self(parts[names.index("default-src")])
        if d != parts[names.index("default-src")]:
            parts.append("connect-src " + " ".join(d.split()[1:]))
    return "; ".join(parts)


class Proxy(_Server):
    """Pass every request to `upstream` as if it came to it directly (Origin and
    Referer pointed at it, cookies kept for the proxy's own host, redirects back
    through the proxy). When `head_file` has any text, it is a script put inline right
    after `<head>` of every HTML page, before the page's own scripts; the file is read on
    each request, so one proxy serves one mutant after another. The page's
    Content-Security-Policy stays, with the script's hash added so that it may run. A
    script so put in reports to the proxy itself by POST to `/__bdd/<kind>` (JSON), never
    passed on: `reports[<kind>]` keeps every body. `documents` records the address (path
    and query) of every page a browser loaded through it as a document with a 2xx answer.
    The script goes only into documents (a page or a frame, not a fragment a page fetches),
    after `<head>`, else after `<html>` or the doctype."""

    def __init__(self, upstream, head_file=None):
        self.reports, self.documents = {}, set()
        reports, documents = self.reports, self.documents
        upstream = upstream.rstrip("/")
        up = urllib.parse.urlsplit(upstream)
        variants = {upstream, f"{up.scheme}://localhost:{up.port}", f"{up.scheme}://127.0.0.1:{up.port}"}

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _tunnel(self):
                """A WebSocket (or any Upgrade) goes through as raw bytes both ways."""
                me = proxy_url()
                sock = socket.create_connection((up.hostname, up.port or 80), timeout=60)
                lines = [f"{self.command} {self.path} {self.request_version}", f"Host: {up.hostname}:{up.port}"]
                for k, v in self.headers.items():
                    if k.lower() == "host":
                        continue
                    lines.append(f"{k}: {v.replace(me, upstream) if k.lower() == 'origin' else v}")
                sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
                client = self.connection
                def pipe(a, b):
                    try:
                        while True:
                            chunk = a.recv(65536)
                            if not chunk:
                                break
                            b.sendall(chunk)
                    except OSError:
                        pass
                    finally:
                        for s in (a, b):
                            try:
                                s.shutdown(socket.SHUT_RDWR)
                            except OSError:
                                pass
                t = threading.Thread(target=pipe, args=(sock, client), daemon=True)
                t.start()
                pipe(client, sock)
                t.join(timeout=5)
                self.close_connection = True

            def _pass(self):
                if (self.headers.get("Upgrade") or "") and "upgrade" in (self.headers.get("Connection") or "").lower():
                    return self._tunnel()
                body = _read_body(self)
                if self.path.startswith("/__bdd/"):
                    try:
                        reports.setdefault(self.path[len("/__bdd/"):].split("?")[0], []).append(json.loads(body or b"null"))
                    except ValueError:
                        pass
                    self.send_response(204)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                me = proxy_url()
                headers = {}
                for k, v in self.headers.items():
                    kl = k.lower()
                    if kl in ("host", "accept-encoding", "transfer-encoding", "content-length", "connection"):
                        continue
                    if kl in ("origin", "referer"):
                        v = v.replace(me, upstream)
                    headers[k] = v
                headers["Accept-Encoding"] = "gzip, deflate, identity"
                if body is not None:
                    headers["Content-Length"] = str(len(body))
                c = connection(upstream, 60)
                try:
                    c.request(self.command, self.path, body=body, headers=headers)
                    r = c.getresponse()
                except OSError as e:
                    self.send_error(502, str(e))
                    return
                js = open(head_file, "rb").read() if head_file and os.path.isfile(head_file) else b""
                digest = base64.b64encode(hashlib.sha256(js).digest()).decode() if js else ""
                encoding = r.getheader("Content-Encoding")
                html = "text/html" in (r.getheader("Content-Type") or "")
                dest = (self.headers.get("Sec-Fetch-Dest") or "").lower()
                document = dest in ("document", "iframe", "frame") or (not dest and html)
                if html and document and self.command == "GET" and 200 <= r.status < 300:
                    documents.add(self.path)
                if not (html and document and js and self.command != "HEAD"):
                    return self._stream(r, me)  # passed on as it comes: an event stream reaches the browser at once
                try:
                    data = r.read()
                except OSError as e:
                    self.send_error(502, str(e))
                    return
                injected = False
                text = _decode(data, encoding)
                if text is not None:
                    text = re.sub(rb"(<meta[^>]+http-equiv=[\"']?content-security-policy[^>]+content=)([\"'])(.*?)\2",
                                  lambda m: m.group(1) + m.group(2)
                                  + _csp_with(m.group(3).decode("latin-1"), digest).encode("latin-1") + m.group(2),
                                  text, flags=re.I | re.S)
                    m = (re.search(rb"<head(\s[^>]*)?>", text, flags=re.I)
                         or re.search(rb"<html(\s[^>]*)?>", text, flags=re.I)
                         or re.search(rb"<!doctype[^>]*>", text, flags=re.I))
                    i = m.end() if m else 0
                    data = text[:i] + b"<script>" + js + b"</script>" + text[i:]
                    injected = True
                self.send_response(r.status, r.reason)
                for k, v in r.getheaders():
                    kl = k.lower()
                    if kl in ("transfer-encoding", "connection", "keep-alive"):
                        continue
                    if kl in ("content-length", "content-encoding") and injected:
                        continue
                    if kl == "content-length" and self.command != "HEAD":
                        continue
                    if kl.startswith("content-security-policy") and injected:
                        v = _csp_with(v, digest)
                    if kl == "location":
                        for u in variants:
                            v = v.replace(u, me)
                    if kl == "set-cookie":
                        v = re.sub(r";\s*domain=[^;]*", "", v, flags=re.I)
                    self.send_header(k, v)
                if self.command != "HEAD":
                    self.send_header("Content-Length", str(len(data)))
                try:
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):  # the browser went on before the answer was read
                    self.close_connection = True

            def _stream(self, r, me):
                """An answer the proxy does not change, passed on as its bytes arrive: with its own
                length when it has one, else in chunks, so an event stream is not held back."""
                self.send_response(r.status, r.reason)
                length = r.getheader("Content-Length")
                for k, v in r.getheaders():
                    kl = k.lower()
                    if kl in ("transfer-encoding", "connection", "keep-alive", "content-length"):
                        continue
                    if kl == "location":
                        for u in variants:
                            v = v.replace(u, me)
                    if kl == "set-cookie":
                        v = re.sub(r";\s*domain=[^;]*", "", v, flags=re.I)
                    self.send_header(k, v)
                bodyless = self.command == "HEAD" or r.status in (204, 304) or 100 <= r.status < 200
                chunked = not bodyless and length is None
                if length is not None:
                    self.send_header("Content-Length", length)
                elif chunked:
                    self.send_header("Transfer-Encoding", "chunked")
                try:
                    self.end_headers()
                    self.wfile.flush()
                    while not bodyless:
                        try:
                            part = r.read1(65536)
                        except OSError:
                            break
                        if not part:
                            break
                        self.wfile.write(b"%x\r\n%s\r\n" % (len(part), part) if chunked else part)
                        self.wfile.flush()
                    if chunked:
                        self.wfile.write(b"0\r\n\r\n")
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):  # the browser went on before the answer was read
                    self.close_connection = True
                finally:
                    r.close()

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _pass

            def log_message(self, *a):
                pass

        super().__init__(H)
        proxy_url = lambda: self.url  # noqa: E731


def _stop_on_term():
    """A SIGTERM ends the run the way Ctrl+C does, so every `with` cleans up."""
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))


def main():
    _stop_on_term()
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what in ("app", "reference"):
        entry = spec(what)
        if not entry:
            sys.exit(f"{APP_YAML} has no {what}")
        with App(entry) as a:
            print(a.url, flush=True)
            try:
                signal.pause()
            except KeyboardInterrupt:
                pass
    elif what == "test":
        entry = spec("app")
        if not entry:
            sys.exit(f"{APP_YAML} has no app")
        with App(entry) as a:
            a.reset()
            try:
                p = run.Command(["bash", "tests/run.sh"], ".", {"BASE_URL": a.url}, args=sys.argv[2:],
                                caches=True, label="tests/run.sh").run(timeout=3600)
            except run.Refused as e:
                sys.exit(f"tests/run.sh was refused, not run: {e}")
            sys.stdout.write(p.stdout)
            sys.stderr.write(p.stderr)
            sys.exit(p.returncode)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
