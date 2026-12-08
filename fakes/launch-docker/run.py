#!/usr/bin/env python3
"""The launch check once on a hand-made two-service product with real Docker.

Runs without fakes/run's outer wall (named in its OWN_WALL): the real Docker daemon cannot be
reached from inside the wall. Docker Desktop's daemon is shared (no disposable daemon yet, plan
question 4.10), so the checks go through run.py's own sandbox, and the fake touches only Docker
projects it creates (bdd-launch-*, bdd-gate-*, recorded in $FAKE_ROOT) and a canary volume with
a literal name. Afterwards it checks that every Docker object that was there before is still
there, the canary is untouched, and nothing of its own is left. Tailscale: the real one when it
runs here (its whole serve configuration must be the same before and after), else the check runs
without it. Needs the image python:3.9-slim on the daemon; this fake pulls nothing.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys

PACK = os.environ["PACK"]
ROOT = os.environ["FAKE_ROOT"]
G = os.path.join(PACK, ".shared", "gates")
sys.path.insert(0, G)
import projects  # noqa: E402

fails = 0


def ok(msg):
    print(f"ok   {msg}", flush=True)


def fail(msg):
    global fails
    fails += 1
    print(f"FAIL {msg}", flush=True)


def docker_all(d):
    """Every object's id on the daemon, by kind."""
    lists = {"container": ["ps", "-aq", "--no-trunc"], "network": ["network", "ls", "-q", "--no-trunc"],
             "volume": ["volume", "ls", "-q"], "image": ["image", "ls", "-q", "--no-trunc"]}
    return {k: sorted(d(*ls, check=True).stdout.split()) for k, ls in lists.items()}


STALE = set()


def ours(d):
    """This run's objects of the gates' projects (bdd-launch-*, bdd-gate-*) still there, or 'none'.
    Objects of those projects already on the daemon before the run (left by another run) are not
    this run's: they are reported once at the start and left alone."""
    return " ".join(sorted(ours_set(d) - STALE)) or "none"


def ours_set(d):
    left = set()
    for kind, ls in {"container": ["ps", "-aq"], "network": ["network", "ls", "-q"],
                     "volume": ["volume", "ls", "-q"], "image": ["image", "ls", "-q"]}.items():
        for o in d.inspect(kind, d(*ls).stdout.split()):
            p = d.labels(o).get(projects.LABEL, "")
            if p.startswith(("bdd-launch-", "bdd-gate-")):
                left.add(f"{kind}:{p}")
    return left


class Canary:
    """A volume this run makes: its name and label carry this run's own token; it must not exist
    before, and only the volume with exactly that name and label is removed."""

    def __init__(self, d):
        self.d, self.token = d, secrets.token_hex(6)
        self.name = f"bdd-fake-launch-canary-{self.token}"

    def mine(self):
        v = self.d.inspect("volume", [self.name])
        return bool(v) and self.d.labels(v[0]).get("bdd.fake.canary") == self.token

    def make(self):
        if self.d.inspect("volume", [self.name]):
            raise SystemExit(f"{self.name} is there already: not this run's")
        self.d("volume", "create", "--label", f"bdd.fake.canary={self.token}", self.name)

    def remove(self):
        if self.mine():
            self.d("volume", "rm", self.name)


APP_YAML = """version: 2
app:
  cwd: .
  compose: compose.yaml
  services: [web, db]
  web: {service: web, container_port: 8000}
  build: [bash, ops/build.sh]
  start: [bash, ops/start.sh]
  stop: [bash, ops/stop.sh]
  reset: [bash, ops/reset.sh]
  dirty: [bash, ops/dirty.sh]
  fingerprint: [bash, ops/fingerprint.sh]
  ready: {path: /__bdd/ready, timeout_seconds: 120}
  revision: /__bdd/revision
  helpers: [web/Dockerfile, web/server.py]
  probes:
    - {path: /, status: 200, contains: launch-fixture-marker}
    - {path: /__bdd/ready, status: 200, contains: '"database":"ok"', needs: [db]}
"""

COMPOSE = """services:
  web:
    build:
      context: ./web
      args:
        BDD_REVISION: ${BDD_REVISION:-}
    ports: ["127.0.0.1::8000"]
    environment:
      DB_URL: http://db:8080/value
    depends_on: [db]
    restart: unless-stopped
  db:
    image: python:3.9-slim
    pull_policy: never
    command: ["sh", "-c", "mkdir -p /data/www && { [ -f /data/www/value ] || echo seed > /data/www/value; } && exec python -m http.server 8080 --directory /data/www"]
    volumes: [data:/data]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/value', timeout=2)"]
      interval: 1s
      timeout: 3s
      retries: 60
    restart: unless-stopped
volumes:
  data: {}
"""

DOCKERFILE = """FROM python:3.9-slim
ARG BDD_REVISION
ENV BDD_REVISION=$BDD_REVISION
COPY server.py /server.py
CMD ["python", "-u", "/server.py"]
"""

SERVER = """import http.server, os, urllib.request
class H(http.server.BaseHTTPRequestHandler):
    def answer(self, code, body):
        b = body.encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/__bdd/ready":
            try:
                urllib.request.urlopen(os.environ["DB_URL"], timeout=2).read()
                return self.answer(200, '{"database":"ok"}')
            except OSError:
                return self.answer(503, '{"database":"down"}')
        if self.path == "/__bdd/revision":
            return self.answer(200, os.environ.get("BDD_REVISION", ""))
        if self.path == "/":
            return self.answer(200, "<html>launch-fixture-marker</html>")
        return self.answer(404, "not found")
    def log_message(self, *a):
        pass
http.server.ThreadingHTTPServer(("0.0.0.0", 8000), H).serve_forever()
"""

COMPOSE_CALL = 'docker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE"'
OPS = {
    "build.sh": f"{COMPOSE_CALL} build --quiet",
    "start.sh": f"{COMPOSE_CALL} up -d --no-build",
    "stop.sh": f"{COMPOSE_CALL} down -v --timeout 5",
    "reset.sh": f"{COMPOSE_CALL} exec -T db sh -c 'echo seed > /data/www/value'",
    "dirty.sh": f"{COMPOSE_CALL} exec -T db sh -c 'echo dirty >> /data/www/value'",
    "fingerprint.sh": f"{COMPOSE_CALL} exec -T db md5sum /data/www/value",
}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def make_product(d):
    """The product: web (built here, python) reads db (python serving a file from its volume)."""
    write(os.path.join(d, "docs/architecture/app.yaml"), APP_YAML)
    write(os.path.join(d, "compose.yaml"), COMPOSE)
    write(os.path.join(d, "web/Dockerfile"), DOCKERFILE)
    write(os.path.join(d, "web/server.py"), SERVER)
    for name, body in OPS.items():
        write(os.path.join(d, "ops", name), f"#!/usr/bin/env bash\n{body}\n")
    subprocess.run(["git", "init", "-q"], cwd=d, check=True)
    subprocess.run(["git", "add", "-A"], cwd=d, check=True)
    subprocess.run(["git", "commit", "-qm", "product"], cwd=d, check=True)


SERVE_APP = """
import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app"), strict_stop=True) as a:
    assert "launch-fixture-marker" in urllib.request.urlopen(a.url + "/", timeout=10).read().decode()
    a.reset()
    print("served", a.url)
print("stopped")
"""


def python(args, cwd):
    p = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def tailscale_running():
    if not shutil.which("tailscale"):
        return False
    p = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True)
    try:
        return p.returncode == 0 and json.loads(p.stdout).get("BackendState") == "Running"
    except ValueError:
        return False


def serve_status():
    return subprocess.run(["tailscale", "serve", "status", "--json"], capture_output=True, text=True).stdout


def main():
    gitconfig = os.path.join(ROOT, "gitconfig")
    write(gitconfig, "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")
    os.environ["GIT_CONFIG_GLOBAL"] = gitconfig

    d = projects.Docker()
    try:
        try:
            docker_all(d)
        except projects.StackError:
            fail("the Docker daemon does not answer: nothing was run")
            return
        if not d.inspect("image", ["python:3.9-slim"]):
            fail("python:3.9-slim is not on this daemon: this fake pulls nothing on a shared daemon "
                 "(docker pull python:3.9-slim first)")
            return
        STALE.update(ours_set(d))
        if STALE:
            print(f"     note: left on the daemon by another run before this one, not touched: {' '.join(sorted(STALE))}")
        canary = Canary(d)
        canary.make()
        before = docker_all(d)
        use_ts = tailscale_running()
        ts_before = serve_status() if use_ts else None
        ts_flag = [] if use_ts else ["--no-tailscale"]

        product = os.path.join(ROOT, "product")
        make_product(product)

        # 1. The whole launch check, real Docker, through run.py's own sandbox.
        rc, out = python([os.path.join(G, "launch.py"), "local", *ts_flag], product)
        left = ours(d)
        if rc == 0 and "launch local: pass" in out and left == "none":
            ok("launch.py local on a two-service product with real Docker: every step passes, nothing of it "
               f"left ({'with Tailscale' if use_ts else '--no-tailscale'})")
        else:
            fail(f"launch local (real Docker): exit {rc}, ours: {left}: {out}")
        for line in out.splitlines():
            if any(w in line for w in ("Tailscale", "stopped", "services", "needs")):
                print(f"     {line}")

        # 2. serve.App with version 2, as the test gates start it.
        rc, out = python(["-c", SERVE_APP, G], product)
        left = ours(d)
        if rc == 0 and any(l.startswith("stopped") for l in out.splitlines()) and left == "none":
            ok("serve.App (version 2) with real Docker: starts, serves on the port Docker chose, resets, leaves nothing")
        else:
            fail(f"serve.App real: exit {rc}, ours: {left}: {out}")

        # 3. An unclean stop (its volume left): the check fails at the stop, and removes it by label.
        write(os.path.join(product, "ops/stop.sh"), f"#!/usr/bin/env bash\n{COMPOSE_CALL} down --timeout 5\n")
        rc, out = python([os.path.join(G, "launch.py"), "local", "--no-tailscale"], product)
        left = ours(d)
        last = out.rstrip().splitlines()[-1] if out.strip() else ""
        if (rc == 1 and "launch local: FAIL at B: stopped" in last and "the stop left {'volume'" in out
                and left == "none"):
            ok("an unclean stop with real Docker: the check fails at the stop, and the volume left is removed by its label")
        else:
            fail(f"unclean stop (real): exit {rc}, ours: {left}: {out}")

        # Afterwards: every object that was there before is still there; the canary untouched.
        after = docker_all(d)
        missing = [f"{k}:{i[:19]}" for k in before for i in before[k] if i not in after[k]]
        if not missing:
            ok("every Docker object that was there before is still there")
        else:
            fail(f"Docker objects gone: {' '.join(missing)}")
        if canary.mine():
            ok(f"the canary volume ({canary.name}) is untouched")
        else:
            fail("the canary volume is gone")
        canary.remove()
        if use_ts:
            ts_after = serve_status()
            if ts_before == ts_after:
                ok("the machine's tailscale serve configuration is as it was")
            else:
                fail(f"tailscale serve changed: {ts_before} -> {ts_after}")
    finally:
        d.close()


if __name__ == "__main__":
    main()
    print(f"== {fails} failed")
    sys.exit(1 if fails else 0)
