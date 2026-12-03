#!/usr/bin/env python3
"""What the tests meet: the app, the reference, a blank stand-in, and a proxy that
adds a mutant to every page, each on a free port the operating system gives, each
stopped with everything it started when it is done.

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

Usage: serve.py app|reference       start it, print its address, run until Ctrl+C
       serve.py test [args...]      start the app, run the UI tests against it
                                    (tests/run.sh with BASE_URL set)
       (run from the repository root)
As a module: App, Blank, Proxy, free_port, spec.
"""
import gzip
import http.client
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
APP_YAML = os.path.join("docs", "architecture", "app.yaml")
SETTINGS = yaml.safe_load(open(os.path.join(HERE, "settings.yaml")))
BLANK = b"<!doctype html><html><head><title></title></head><body></body></html>\n"


def free_port():
    """A port nothing listens on, from the operating system's own free range."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def spec(name, root="."):
    """The app.yaml entry `name` (app or reference), or None."""
    path = os.path.join(root, APP_YAML)
    if not os.path.isfile(path):
        return None
    return (yaml.safe_load(open(path)) or {}).get(name)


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
    its `stop`, after, however it ends."""

    def __init__(self, entry, root=".", log=None):
        self.entry, self.root, self.log = entry, root, log
        self.proc, self.url, self.port = None, None, None
        self.name = None

    def _env(self):
        return dict(os.environ, PORT=str(self.port or ""), NAME=self.name or "")

    def _sub(self, cmd):
        return cmd.replace("$PORT", str(self.port or "")).replace("$NAME", self.name or "")

    def _run(self, key):
        """Run the entry's `key` command; a failure raises with what it printed."""
        cmd = self.entry.get(key)
        if not cmd:
            return
        p = subprocess.run(self._sub(cmd), shell=True, cwd=self.cwd, env=self._env(),
                           capture_output=True, text=True, timeout=600)
        if p.returncode:
            raise RuntimeError(f"the app's {key} failed (exit {p.returncode}): {cmd}: "
                               + (p.stdout + p.stderr).strip()[-600:])

    @property
    def cwd(self):
        return os.path.join(self.root, self.entry.get("cwd", "."))

    def reset(self):
        """Put the data back as the tests expect it, before each run of the tests."""
        if self.entry.get("reset"):
            self._run("reset")

    def __enter__(self):
        e = self.entry
        self.name = f"gate{os.getpid()}p{id(self) % 100000}"
        if e.get("url") and not e.get("start"):
            self.url = e["url"].rstrip("/")
            return self
        if not os.path.isdir(self.cwd):
            raise FileNotFoundError(f"the app's folder {e.get('cwd', '.')} is not in this tree")
        self.port = free_port()
        self.name = f"gate{os.getpid()}p{self.port}"  # one per run: projects, containers, databases
        out = open(self.log, "ab") if self.log else subprocess.DEVNULL
        self.proc = subprocess.Popen(self._sub(e["start"]), shell=True, cwd=self.cwd, env=self._env(),
                                     stdout=out, stderr=out, start_new_session=True)
        self.url = f"http://127.0.0.1:{self.port}"
        try:
            deadline = time.time() + SETTINGS.get("app_start_seconds", 180)
            while time.time() < deadline:
                if self.proc.poll() is not None:
                    raise RuntimeError(f"the app stopped while starting (exit {self.proc.returncode}): {e['start']}")
                if answers(self.url + e.get("ready", "/")):
                    return self
                time.sleep(0.5)
            raise RuntimeError(f"the app did not answer {e.get('ready', '/')} within the start limit: {e['start']}")
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *exc):
        if not self.proc:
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
        try:
            self._run("stop")
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            print(f"warning: {e}: what it started (containers, volumes) may still be there", file=sys.stderr)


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


class Proxy(_Server):
    """Pass every request to `upstream` as if it came to it directly (Origin and
    Referer pointed at it, cookies kept for the proxy's own host, redirects back
    through the proxy), and add the text of `mutant_file`, when it has any, before
    </body> of every HTML page. The file is read on each request, so one proxy
    serves one mutant after another. While a mutant is added, a page's
    Content-Security-Policy is dropped so that the mutant can run."""

    def __init__(self, upstream, mutant_file):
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
                    data = r.read()
                except OSError as e:
                    self.send_error(502, str(e))
                    return
                add = open(mutant_file, "rb").read() if os.path.isfile(mutant_file) else b""
                encoding = r.getheader("Content-Encoding")
                html = "text/html" in (r.getheader("Content-Type") or "")
                injected = False
                if html and add and self.command != "HEAD":
                    text = _decode(data, encoding)
                    if text is not None:
                        text = re.sub(rb"<meta[^>]+http-equiv=[\"']?content-security-policy[^>]*>", b"", text, flags=re.I)
                        i = text.lower().rfind(b"</body>")
                        data = text[:i] + add + text[i:] if i >= 0 else text + add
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
                        continue
                    if kl == "location":
                        for u in variants:
                            v = v.replace(u, me)
                    if kl == "set-cookie":
                        v = re.sub(r";\s*domain=[^;]*", "", v, flags=re.I)
                    self.send_header(k, v)
                if self.command != "HEAD":
                    self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)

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
            sys.exit(subprocess.run(["bash", "tests/run.sh", *sys.argv[2:]], env=dict(os.environ, BASE_URL=a.url)).returncode)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
