# Runs without fakes/run's outer wall (named in its OWN_WALL): the real Docker daemon cannot be
# reached from inside the wall. The launch check once on a hand-made two-service product with
# real Docker (Docker Desktop's daemon: no disposable daemon yet, plan question 4.10), through
# run.py's own sandbox. It touches only Docker projects it creates (bdd-launch-*, bdd-gate-*,
# recorded in $FAKE_ROOT), and a canary volume with a literal name; it checks afterwards that
# every Docker object that was there before is still there, the canary untouched, and nothing
# of its own left. Tailscale: the real one when it runs here (its whole serve configuration must
# be the same before and after), else the check runs without it. Needs the images
# python:3.9-slim (Docker pulls it if missing).
G="$PACK/.shared/gates"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
export GIT_CONFIG_GLOBAL="$FAKE_ROOT/gitconfig"
printf '[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n' > "$GIT_CONFIG_GLOBAL"

# The pack's own Docker calls (projects.Docker: a private config, the current context's daemon).
dk() {
  python3 - "$G" "$@" <<'PY'
import json, sys
sys.path.insert(0, sys.argv[1])
import projects
d = projects.Docker()
try:
    what = sys.argv[2]
    if what == "all":  # every object's id, by kind
        out = {k: sorted(d(*ls, check=True).stdout.split()) for k, ls in
               {"container": ["ps", "-aq", "--no-trunc"], "network": ["network", "ls", "-q", "--no-trunc"],
                "volume": ["volume", "ls", "-q"], "image": ["image", "ls", "-q", "--no-trunc"]}.items()}
        print(json.dumps(out))
    elif what == "ours":  # objects of the gates' projects (bdd-launch-*, bdd-gate-*)
        left = []
        for kind, ls in {"container": ["ps", "-aq"], "network": ["network", "ls", "-q"], "volume": ["volume", "ls", "-q"],
                         "image": ["image", "ls", "-q"]}.items():
            ids = d(*ls).stdout.split()
            for o in d.inspect(kind, ids):
                p = d.labels(o).get(projects.LABEL, "")
                if p.startswith(("bdd-launch-", "bdd-gate-")):
                    left.append(f"{kind}:{p}")
        print(" ".join(sorted(set(left))) or "none")
    elif what == "image-present":  # the base image is here already: this fake pulls nothing
        print("yes" if d.inspect("image", [sys.argv[3]]) else "no")
    elif what in ("canary-make", "canary-check", "canary-remove"):
        # A canary volume this run makes: its name and label carry this run's own token, it must
        # not exist before, and only the volume with exactly that name and label is removed.
        name, token = f"bdd-fake-launch-canary-{sys.argv[3]}", sys.argv[3]
        v = d.inspect("volume", [name])
        mine = bool(v) and d.labels(v[0]).get("bdd.fake.canary") == token
        if what == "canary-make":
            if v:
                raise SystemExit(f"{name} is there already: not this run's")
            d("volume", "create", "--label", f"bdd.fake.canary={token}", name)
        elif what == "canary-check":
            print("intact" if mine else "GONE")
        elif mine:
            d("volume", "rm", name)
finally:
    d.close()
PY
}

if ! dk all >/dev/null 2>&1; then
  fail "the Docker daemon does not answer: nothing was run"
  echo "== $fails failed"; exit 1
fi
if [ "$(dk image-present python:3.9-slim)" != yes ]; then
  fail "python:3.9-slim is not on this daemon: this fake pulls nothing on a shared daemon (docker pull python:3.9-slim first)"
  echo "== $fails failed"; exit 1
fi
token="$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
dk canary-make "$token"
before="$(dk all)"
use_ts=--no-tailscale
ts_before=""
if command -v tailscale >/dev/null && tailscale status --json 2>/dev/null | python3 -c 'import json,sys; sys.exit(json.load(sys.stdin).get("BackendState") != "Running")'; then
  use_ts=""
  ts_before="$(tailscale serve status --json 2>/dev/null)"
fi

# The product: web (built here, python) reads db (python serving a file from its volume).
d="$FAKE_ROOT/product"
mkdir -p "$d/docs/architecture" "$d/ops" "$d/web"
cat > "$d/docs/architecture/app.yaml" <<'YAML'
version: 2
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
YAML
cat > "$d/compose.yaml" <<'YAML'
services:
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
YAML
cat > "$d/web/Dockerfile" <<'DOCKER'
FROM python:3.9-slim
ARG BDD_REVISION
ENV BDD_REVISION=$BDD_REVISION
COPY server.py /server.py
CMD ["python", "-u", "/server.py"]
DOCKER
cat > "$d/web/server.py" <<'PY'
import http.server, os, urllib.request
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
PY
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" build --quiet\n' > "$d/ops/build.sh"
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" up -d --no-build\n' > "$d/ops/start.sh"
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down -v --timeout 5\n' > "$d/ops/stop.sh"
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" exec -T db sh -c %q\n' 'echo seed > /data/www/value' > "$d/ops/reset.sh"
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" exec -T db sh -c %q\n' 'echo dirty >> /data/www/value' > "$d/ops/dirty.sh"
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" exec -T db md5sum /data/www/value\n' > "$d/ops/fingerprint.sh"
(cd "$d" && git init -q && git add -A && git commit -qm product)

# 1. The whole launch check, real Docker, through run.py's own sandbox.
out="$(cd "$d" && python3 "$G/launch.py" local $use_ts 2>&1)" && rc=0 || rc=$?
if [ "$rc" = 0 ] && echo "$out" | grep -q "launch local: pass" && [ "$(dk ours)" = none ]; then
  pass "launch.py local on a two-service product with real Docker: every step passes, nothing of it left (${use_ts:-with Tailscale})"
else
  fail "launch local (real Docker): exit $rc, ours: $(dk ours): $out"
fi
echo "$out" | sed 's/^/     /' | grep -E "Tailscale|stopped|services|needs" || true

# 2. serve.App with version 2, as the test gates start it.
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app"), strict_stop=True) as a:
    assert "launch-fixture-marker" in urllib.request.urlopen(a.url + "/", timeout=10).read().decode()
    a.reset()
    print("served", a.url)
print("stopped")
PY
)" && rc=0 || rc=$?
if [ "$rc" = 0 ] && echo "$out" | grep -q "^stopped" && [ "$(dk ours)" = none ]; then
  pass "serve.App (version 2) with real Docker: starts, serves on the port Docker chose, resets, leaves nothing"
else
  fail "serve.App real: exit $rc, ours: $(dk ours): $out"
fi

# 3. An unclean stop (its volume left): the check fails at the stop, and removes it by label.
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down --timeout 5\n' > "$d/ops/stop.sh"
out="$(cd "$d" && python3 "$G/launch.py" local --no-tailscale 2>&1)" && rc=0 || rc=$?
if [ "$rc" = 1 ] && echo "$out" | tail -1 | grep -q "launch local: FAIL at B: stopped" && echo "$out" | grep -q "the stop left {'volume'" && [ "$(dk ours)" = none ]; then
  pass "an unclean stop with real Docker: the check fails at the stop, and the volume left is removed by its label"
else
  fail "unclean stop (real): exit $rc, ours: $(dk ours): $out"
fi

# Afterwards: every object that was there before is still there; the canary untouched.
after="$(dk all)"
missing="$(python3 -c 'import json,sys; b=json.loads(sys.argv[1]); a=json.loads(sys.argv[2]); print(" ".join(f"{k}:{i[:19]}" for k in b for i in b[k] if i not in a[k]) or "none")' "$before" "$after")"
[ "$missing" = none ] && pass "every Docker object that was there before is still there" || fail "Docker objects gone: $missing"
[ "$(dk canary-check "$token")" = intact ] && pass "the canary volume (bdd-fake-launch-canary-$token) is untouched" || fail "the canary volume is gone"
dk canary-remove "$token"
if [ -n "$ts_before" ] || [ -z "$use_ts" ]; then
  ts_after="$(tailscale serve status --json 2>/dev/null)"
  [ "$ts_before" = "$ts_after" ] && pass "the machine's tailscale serve configuration is as it was" || fail "tailscale serve changed: $ts_before -> $ts_after"
fi

echo "== $fails failed"
[ "$fails" = 0 ]
