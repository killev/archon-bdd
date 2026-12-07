#!/usr/bin/env python3
"""A stand-in for the Tailscale CLI for the fakes: this machine's Tailscale address is 127.0.0.1,
its name fake-mac.tail0000.ts.net, and `serve --http=<port> <target>` starts a real proxy on
127.0.0.1:<port> that answers only requests for <name>:<port>, as tailscale serve does. Its
state is one JSON file; `serve reset` is refused and leaves a mark (`reset_called`).

Usage: tailscale-shim.py --state <file> <tailscale arguments...>
       tailscale-shim.py --proxy <port> <target>     (a mapping's process)
"""
import fcntl
import http.client
import http.server
import json
import os
import signal
import subprocess
import sys
import time
import urllib.parse

NAME = "fake-mac.tail0000.ts.net"


def load(state):
    try:
        return json.load(open(state))
    except (OSError, ValueError):
        return {"mappings": {}, "calls": []}


def save(state, st):
    tmp = state + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, state)


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError, TypeError):
        return False


def _block(maps):
    return {"TCP": {p: {"HTTP": True} for p in maps},
            "Web": {f"{NAME}:{p}": {"Handlers": {"/": {"Proxy": m["target"]}}} for p, m in maps.items()}}


def config(st):
    """As tailscaled reports it: the background mappings, and each foreground session whose
    process is still there (tailscaled drops a session when its process ends, however it ends)."""
    out = _block(st["mappings"]) if st["mappings"] else {}
    fg = {sid: f for sid, f in (st.get("foreground") or {}).items() if _alive(f.get("pid"))}
    if fg:
        out["Foreground"] = {sid: _block({f["port"]: f}) for sid, f in fg.items()}
    return out


def ports_used(st):
    used = set(st["mappings"])
    used |= {f["port"] for f in (st.get("foreground") or {}).values() if _alive(f.get("pid"))}
    return used


def kill(pid):
    try:
        os.killpg(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError, TypeError):
        pass


def main_ts(state, args):
    st = load(state)
    st["calls"].append(args)
    rc = 0
    if args[:2] == ["status", "--json"]:
        print(json.dumps({"BackendState": "Running", "Self": {"TailscaleIPs": ["127.0.0.1"], "DNSName": NAME + "."}}))
    elif args[:3] == ["serve", "status", "--json"]:
        print(json.dumps(config(st)))
    elif args[:2] == ["serve", "reset"]:
        st["reset_called"] = True
        print("the fakes refuse `tailscale serve reset`", file=sys.stderr)
        rc = 1
    elif args[:1] == ["serve"]:
        http_ = next((a.split("=", 1)[1] for a in args if a.startswith("--http=")), None)
        rest = [a for a in args[1:] if not a.startswith("-")]
        if http_ is None or len(rest) != 1:
            print(f"fake tailscale: unknown serve form {args}", file=sys.stderr)
            rc = 1
        elif rest[0] == "off":
            m = st["mappings"].pop(http_, None)
            if m is None:
                print("error: no such mapping", file=sys.stderr)
                rc = 1
            else:
                kill(m.get("pid"))
        elif http_ in ports_used(st):
            print("error: port in use", file=sys.stderr)
            rc = 1
        elif "--bg" not in args:
            # A foreground session: this process serves until it is ended; its mapping with it.
            sid = os.urandom(8).hex()
            st.setdefault("foreground", {})[sid] = {"port": http_, "target": rest[0], "pid": os.getpid()}
            save(state, st)
            return ("foreground", sid, http_, rest[0])
        else:
            target = rest[0]
            pid = None
            if target.startswith("http://127.0.0.1:"):
                pid = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--proxy", http_, target],
                                       start_new_session=True, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid
                time.sleep(0.3)
            st["mappings"][http_] = {"target": target, "pid": pid}
    else:
        print(f"fake tailscale: unknown {args}", file=sys.stderr)
        rc = 1
    save(state, st)
    return rc


def proxy(port, target, on_term=None):
    t = urllib.parse.urlsplit(target)

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Host") != f"{NAME}:{port}":
                body = b"404 page not found"
                self.send_response(404)
            else:
                c = http.client.HTTPConnection(t.hostname, t.port, timeout=10)
                c.request("GET", self.path)
                r = c.getresponse()
                body = r.read()
                self.send_response(r.status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", int(port)), H)
    signal.signal(signal.SIGTERM, on_term or (lambda *a: sys.exit(0)))
    httpd.serve_forever()


def main(argv):
    if argv[:1] == ["--proxy"]:
        return proxy(argv[1], argv[2])
    if argv[:1] != ["--state"] or len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    with open(argv[1] + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        rc = main_ts(argv[1], argv[2:])
    if isinstance(rc, tuple):
        _, sid, port, target = rc

        def end(*a):
            with open(argv[1] + ".lock", "a") as lk2:
                fcntl.flock(lk2, fcntl.LOCK_EX)
                st = load(argv[1])
                (st.get("foreground") or {}).pop(sid, None)
                save(argv[1], st)
            sys.exit(0)
        signal.signal(signal.SIGINT, end)
        proxy(port, target, on_term=end)
        return 0
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
