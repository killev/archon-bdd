# The launch check (launch.py) and the version 2 app (serve.App), inside fakes/run's wall, against
# stand-ins for Docker and Tailscale (fakes/lib/docker-shim.py, tailscale-shim.py): the products
# are folders in $FAKE_ROOT, their "containers" processes the shim starts, its world a JSON file.
G="$PACK/.shared/gates"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }

DS="$FAKE_ROOT/docker-state.json"
TS="$FAKE_ROOT/tailscale-state.json"
REC="$FAKE_ROOT/projects"
mkdir -p "$FAKE_ROOT/bin"
printf '#!/bin/bash\nexec /usr/bin/python3 %q --state %q "$@"\n' "$FAKES/lib/docker-shim.py" "$DS" > "$FAKE_ROOT/bin/docker"
printf '#!/bin/bash\nexec /usr/bin/python3 %q --state %q "$@"\n' "$FAKES/lib/tailscale-shim.py" "$TS" > "$FAKE_ROOT/bin/tailscale"
chmod +x "$FAKE_ROOT/bin/docker" "$FAKE_ROOT/bin/tailscale"
export PATH="$FAKE_ROOT/bin:$PATH"
export GIT_CONFIG_GLOBAL="$FAKE_ROOT/gitconfig"
printf '[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n' > "$GIT_CONFIG_GLOBAL"

# What the shim still holds of the gates' projects (bdd-*), "empty" when nothing.
left() {
  python3 - "$DS" <<'PY'
import json, sys
try:
    st = json.load(open(sys.argv[1]))
except OSError:
    print("empty"); sys.exit()
out = {}
for kind in ("containers", "networks", "volumes", "images"):
    for k, o in st.get(kind, {}).items():
        lab = o.get("labels") or o.get("Labels") or {}
        if lab.get("com.docker.compose.project", "").startswith("bdd-gate") or lab.get("com.docker.compose.project", "").startswith("bdd-launch"):
            out.setdefault(kind, []).append(o.get("Name") or k[:12])
print(json.dumps(out, sort_keys=True) if out else "empty")
PY
}
records() { ls "$REC" 2>/dev/null | grep -c '\.json$' || true; }
ts_left() { python3 -c 'import json,os,sys
st=json.load(open(sys.argv[1]))
def alive(p):
    try: os.kill(p, 0); return True
    except Exception: return False
fg=[f["port"] for f in (st.get("foreground") or {}).values() if alive(f.get("pid"))]
print(" ".join(sorted(st["mappings"])+sorted(fg)) or "none", "reset" if st.get("reset_called") else "")' "$TS"; }
# A foreign mapping that is no run's: it must survive every check.
tailscale serve --bg --yes --http=39999 http://127.0.0.1:1 >/dev/null

# A product: a web service and a db with a volume, started by ops/ scripts through Compose.
mk() {
  local d="$FAKE_ROOT/p/$1"
  mkdir -p "$d/docs/architecture" "$d/ops"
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
  ready: {path: /__bdd/ready, timeout_seconds: 20}
  revision: /__bdd/revision
  probes:
    - {path: /, status: 200, contains: fake-framework-marker}
    - {path: /admin, status: 200, contains: fake-admin-marker}
    - {path: /__bdd/ready, status: 200, contains: '"database":"ok"', needs: [db]}
YAML
  cat > "$d/compose.yaml" <<'JSON'
{"services": {
   "web": {"build": {"context": ".", "args": ["BDD_REVISION"]}, "ports": ["127.0.0.1::8000"], "restart": "unless-stopped", "x-fake": {"role": "web"}},
   "db": {"image": "fake/db", "volumes": ["data:/data"], "restart": "unless-stopped", "healthcheck": {"test": ["CMD", "true"]}, "x-fake": {"role": "db"}}},
 "volumes": {"data": {}}}
JSON
  printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" build\n' > "$d/ops/build.sh"
  printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" up -d\n' > "$d/ops/start.sh"
  printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down -v\n' > "$d/ops/stop.sh"
  for c in reset dirty fingerprint; do
    printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" exec -T db %s\n' "$c" > "$d/ops/$c.sh"
  done
  (cd "$d" && git init -q && git add -A && git commit -qm "product $1")
  echo "$d"
}
# Change a product's Compose file: jset <dir> '<python statement on c>'
jset() {
  python3 - "$1/compose.yaml" "$2" <<'PY'
import json, sys
c = json.load(open(sys.argv[1])); exec(sys.argv[2]); json.dump(c, open(sys.argv[1], "w"))
PY
}
launch() { (cd "$1" && python3 "$G/launch.py" local "${@:2}" 2>&1); }

# 1. A good product passes every step; afterwards nothing of it is left anywhere.
d="$(mk good)"
out="$(launch "$d")" && rc=0 || rc=$?
for want in "ok   form: app.yaml version 2, complete" "ok   A: start, detached" "ok   A: revision" \
            "ok   A: probe /" "ok   A: probe /admin" "ok   A: probe /__bdd/ready needs db" \
            "ok   A: reset (fingerprint" "ok   B: dirty on B leaves A as it was" "ok   A: through this machine's Tailscale address" \
            "ok   B: stopped by its stop" "ok   A: stopped by its stop" "launch local: pass"; do
  echo "$out" | grep -qF "$want" || missing="$missing [$want]"
done
if [ -z "${missing:-}" ] && [ "$rc" = 0 ] && [ "$(left)" = empty ] && [ "$(records)" = 0 ] && [ "$(ts_left)" = "39999 " ]; then
  pass "a good product: every step passes; no container, network, volume or image left; records released; only the foreign Tailscale mapping left"
else
  fail "the good product: exit $rc, missing${missing:-}, left $(left), records $(records), tailscale $(ts_left): $out"
fi
images_built="$(python3 -c 'import json,sys; print(sum(1 for c in json.load(open(sys.argv[1]))["calls"] if c[:2]==["image","rm"]))' "$DS")"
[ "$images_built" -ge 2 ] && pass "the images built for A and B were removed by their label ($images_built image rm)" || fail "images removed: $images_built"

# 2. serve.App with version 2 (what the test gates use): build, detached start, the port Docker
#    chose, reset; afterwards its project is removed by label, images too.
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app"), strict_stop=True) as a:
    body = urllib.request.urlopen(a.url + "/", timeout=5).read().decode()
    assert "fake-framework-marker" in body, body
    a.reset()
    print("served", a.url, a.name)
print("stopped")
PY
)" && rc=0 || rc=$?
if [ "$rc" = 0 ] && echo "$out" | grep -q "^served http://127.0.0.1:[0-9]* bdd-gate-" && [ "$(left)" = empty ] && [ "$(records)" = 0 ]; then
  pass "serve.App (version 2): builds, starts detached, serves on the port Docker chose, resets, and leaves nothing"
else
  fail "serve.App v2: exit $rc, left $(left), records $(records): $out"
fi

# 3-12. Each misbehaviour fails the check at its step, and the cleanup still leaves nothing.
expect_fail() {  # <name> <step text> <what> ; the product in $d
  local name="$1" stepw="$2" what="$3" out rc
  out="$(launch "$d")" && rc=0 || rc=$?
  if [ "$rc" = 1 ] && echo "$out" | grep -F "FAIL $stepw" | grep -qF "$what" && echo "$out" | tail -1 | grep -qF "launch local: FAIL at $stepw" \
     && [ "$(left)" = empty ] && [ "$(records)" = 0 ] && [ "$(ts_left)" = "39999 " ]; then
    pass "$name: fails at '$stepw' ($what), and nothing is left"
  else
    fail "$name: exit $rc, left $(left), records $(records), tailscale $(ts_left): $out"
  fi
}
d="$(mk bogus)"; jset "$d" 'c["services"]["web"]["x-fake"]["bogus"] = True'
expect_fail "a bogus 200 (the page without its marker)" "A: probe /:" "does not contain 'fake-framework-marker'"
d="$(mk needless)"; jset "$d" 'c["services"]["web"]["x-fake"]["ignore_db"] = True'
expect_fail "a probe that does not need the service it names" "A: probe /__bdd/ready needs db" "still passes while db is stopped"
d="$(mk noreset)"; printf '#!/usr/bin/env bash\necho "reset: nothing to do"\n' > "$d/ops/reset.sh"
expect_fail "an ineffective reset" "A: reset" "does not put the data back"
d="$(mk nodirty)"; printf '#!/usr/bin/env bash\ntrue\n' > "$d/ops/dirty.sh"
expect_fail "a dirty that changes nothing" "A: reset" "dirty changed nothing"
d="$(mk unhealthy)"; jset "$d" 'c["services"]["db"]["x-fake"]["health"] = "unhealthy"'
expect_fail "an unhealthy service" "A: every service runs" "service db: unhealthy, not healthy"
d="$(mk fixedport)"; jset "$d" 'c["services"]["web"]["ports"] = ["127.0.0.1:18080:8000"]'
expect_fail "a fixed host port (two copies would collide)" "A: every service runs" "asks for host port 18080"
d="$(mk everyaddr)"; jset "$d" 'c["services"]["web"]["ports"] = ["::8000"]'
expect_fail "the web port on every address" "A: ready" "not on 127.0.0.1 only"
d="$(mk dbport)"; jset "$d" 'c["services"]["db"]["ports"] = ["127.0.0.1::5432"]'
expect_fail "a second published port" "A: every service runs" "service db publishes 5432/tcp on the host"
d="$(mk unclean)"; printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down\n' > "$d/ops/stop.sh"
expect_fail "an unclean stop (its volume left)" "B: stopped by its stop" "the stop left {'volume'"
d="$(mk wrongrev)"; jset "$d" 'c["services"]["web"]["x-fake"]["wrong_revision"] = True'
expect_fail "a revision that is not the commit" "A: revision" "not the commit"
d="$(mk badstart)"; printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" up -d\nexit 3\n' > "$d/ops/start.sh"
expect_fail "a start that fails after its first container" "A: start, detached" "failed (exit 3)"
d="$(mk badbuild)"; printf '#!/usr/bin/env bash\necho broken >&2\nexit 2\n' > "$d/ops/build.sh"
expect_fail "a failed build" "A: build" "failed (exit 2)"
d="$(mk norestart)"; jset "$d" 'del c["services"]["db"]["restart"]'
expect_fail "a service that does not restart unless stopped (D2)" "A: every service runs" "service db does not restart unless stopped"
d="$(mk othercompose)"; cp "$d/compose.yaml" "$d/other.yaml"; printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f other.yaml -f "$BDD_COMPOSE_OVERRIDE" up -d\n' > "$d/ops/start.sh"
expect_fail "services started from another Compose file than app.compose" "A: every service runs" "was started from"
d="$(mk nooverride)"; printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml up -d\n' > "$d/ops/start.sh"
expect_fail "services started without the gates' override (no mutation switch could reach them)" "A: every service runs" "not started with the gates' override"
d="$(mk twolines)"; printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" exec -T db fingerprint\necho second\n' > "$d/ops/fingerprint.sh"
expect_fail "a fingerprint of two lines" "A: reset" "must print one line"
d="$(mk oldimage)"; printf '#!/usr/bin/env bash\ntrue\n' > "$d/ops/build.sh"
expect_fail "an image not built from this tree (no build: the revision built in is not the commit)" "A: revision" "not the commit"

# 13. A version 1 app.yaml: the launch check and the foundation's form refuse it.
d="$(mk v1)"
printf 'app:\n  start: "python3 -m http.server $PORT"\n  ready: /\n' > "$d/docs/architecture/app.yaml"
out="$(launch "$d")" && rc=0 || rc=$?
out2="$(cd "$d" && python3 "$G/launch.py" form 2>&1)" && rc2=0 || rc2=$?
out3="$(cd "$d" && python3 "$G/launch.py" form --kind coding 2>&1)" && rc3=0 || rc3=$?
if [ "$rc" = 1 ] && echo "$out" | grep -q "needs version 2" && [ "$rc2" = 1 ] && echo "$out2" | grep -q "a foundation writes version 2" \
   && [ "$rc3" = 0 ] && [ "$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["calls"]))' "$DS")" -gt 0 ]; then
  pass "a version 1 app.yaml: refused by launch local and by the foundation's form; accepted as a coding sprint's"
else
  fail "version 1: $rc/$rc2/$rc3: $out | $out2 | $out3"
fi

# 14. A cancel (SIGTERM) after the first container started: the check stops, cleans up, leaves nothing.
d="$(mk cancel)"
printf '#!/usr/bin/env bash\necho $$ > start.pid\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" up -d\nsleep 30\n' > "$d/ops/start.sh"
started_container() { python3 -c 'import json,sys; st=json.load(open(sys.argv[1])); print(sum(1 for c in st["containers"].values() if c["labels"]["com.docker.compose.project"].startswith("bdd-launch") and c["state"]=="running"))' "$DS"; }
(cd "$d" && exec python3 "$G/launch.py" local > "$FAKE_ROOT/cancel.out" 2>&1) &
lp=$!
for _ in $(seq 1 100); do [ "$(started_container)" -gt 0 ] && break; sleep 0.2; done
kill -TERM "$lp"; wait "$lp" && rc=0 || rc=$?
if [ "$rc" = 143 ] && [ "$(left)" = empty ] && [ "$(records)" = 0 ] && grep -q "launch local: FAIL at stopped" "$FAKE_ROOT/cancel.out"; then
  pass "a cancel after the first container started: the check stops its start, runs the stop, removes the project by label"
else
  fail "the cancel: exit $rc, left $(left), records $(records): $(cat "$FAKE_ROOT/cancel.out")"
fi

# 15. A kill (SIGKILL: no cleanup) after the first container started: the record stays; the
#     janitor finds its owner gone and removes exactly that project.
(cd "$d" && exec python3 "$G/launch.py" local > "$FAKE_ROOT/kill.out" 2>&1) &
lp=$!
for _ in $(seq 1 100); do [ "$(started_container)" -gt 0 ] && break; sleep 0.2; done
kill -KILL "$lp"; wait "$lp" 2>/dev/null || true
sp="$(cat "$d/start.pid" 2>/dev/null || true)"
worker_alive() { [ -n "$sp" ] && kill -0 "$sp" 2>/dev/null && echo yes || echo no; }
before="$(left)"; nrec="$(records)"; wbefore="$(worker_alive)"
out="$(python3 "$G/launch.py" janitor 2>&1)" && rc=0 || rc=$?
if [ "$before" != empty ] && [ "$nrec" = 1 ] && [ "$wbefore" = yes ] && [ "$rc" = 0 ] && echo "$out" | grep -q "is gone): removed" \
   && [ "$(worker_alive)" = no ] && [ "$(left)" = empty ] && [ "$(records)" = 0 ]; then
  pass "a killed check leaves its record and its start still running; the janitor ends that recorded command, then removes exactly its project"
else
  fail "the janitor after a kill: before $before ($nrec records), exit $rc, left $(left), records $(records): $out"
fi

# 16. The janitor and process identity: a record whose process number was reused (same number,
#     another start time) is reclaimed; one whose owner lives is left; a copy no record names
#     (bdd-live-*) is never touched.
d="$(mk janitor)"
(cd "$d" && docker compose -p bdd-gate-00000000aa -f compose.yaml up -d >/dev/null && docker compose -p bdd-gate-00000000bb -f compose.yaml up -d >/dev/null \
  && docker compose -p bdd-gate-00000000cc -f compose.yaml up -d >/dev/null \
  && docker compose -p bdd-live-owner-repo-12345678 -f compose.yaml up -d >/dev/null)
mkdir -p "$REC"
python3 - "$REC" "$$" "$G" <<'PY'
import json, os, sys
rec, pid = sys.argv[1], int(sys.argv[2])
sys.path.insert(0, sys.argv[3])
import projects
start = projects.process_start(pid)
assert start, "no start time for a living process"
here = "fake-daemon-id@unix:///fake/docker.sock"
json.dump({"project": "bdd-gate-00000000aa", "kind": "gate", "pid": pid, "pid_start": "1.000000", "daemon": here}, open(os.path.join(rec, "bdd-gate-00000000aa.json"), "w"))
json.dump({"project": "bdd-gate-00000000bb", "kind": "gate", "pid": pid, "pid_start": start, "daemon": here}, open(os.path.join(rec, "bdd-gate-00000000bb.json"), "w"))
json.dump({"project": "bdd-gate-00000000cc", "kind": "gate", "pid": 2147483, "pid_start": "1.0", "daemon": "other@unix:///x"}, open(os.path.join(rec, "bdd-gate-00000000cc.json"), "w"))
PY
out="$(python3 "$G/launch.py" janitor 2>&1)" && rc=0 || rc=$?
live="$(python3 -c 'import json,sys; st=json.load(open(sys.argv[1])); print(sum(1 for c in st["containers"].values() if c["labels"]["com.docker.compose.project"]=="bdd-live-owner-repo-12345678"))' "$DS")"
bb="$(python3 -c 'import json,sys; st=json.load(open(sys.argv[1])); print(sum(1 for c in st["containers"].values() if c["labels"]["com.docker.compose.project"]=="bdd-gate-00000000bb"))' "$DS")"
aa="$(python3 -c 'import json,sys; st=json.load(open(sys.argv[1])); print(sum(1 for c in st["containers"].values() if c["labels"]["com.docker.compose.project"]=="bdd-gate-00000000aa"))' "$DS")"
cc="$(python3 -c 'import json,sys; st=json.load(open(sys.argv[1])); print(sum(1 for c in st["containers"].values() if c["labels"]["com.docker.compose.project"]=="bdd-gate-00000000cc"))' "$DS")"
if [ "$rc" = 1 ] && [ "$aa" = 0 ] && [ ! -f "$REC/bdd-gate-00000000aa.json" ] && [ "$bb" = 2 ] && [ -f "$REC/bdd-gate-00000000bb.json" ] && [ "$live" = 2 ] \
   && [ "$cc" = 2 ] && [ -f "$REC/bdd-gate-00000000cc.json" ] && echo "$out" | grep -q "bdd-gate-00000000cc: recorded on another Docker daemon"; then
  pass "the janitor: a reused process number is a gone owner (reclaimed); a living owner's project, a record of another daemon and an unrecorded bdd-live copy are untouched"
else
  fail "the janitor: exit $rc, aa $aa, bb $bb, live $live: $out"
fi
rm -f "$REC/bdd-gate-00000000bb.json" "$REC/bdd-gate-00000000cc.json"
(cd "$d" && docker compose -p bdd-live-owner-repo-12345678 -f compose.yaml down -v >/dev/null)
python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import projects; d = projects.Docker(); print(d.purge("bdd-gate-00000000bb"), d.purge("bdd-gate-00000000cc")); d.close()' "$G" >/dev/null

# 17. A Tailscale mapping on the port the check would use: never taken over, never reset.
[ "$(ts_left)" = "39999 " ] && pass "the foreign Tailscale mapping is still there; no reset was ever asked" || fail "tailscale: $(ts_left)"

# 18. launch.py remote: the deployment answers the commit and its probes, at the recorded address.
d="$(mk remote)"
sha="$(cd "$d" && git rev-parse HEAD)"
cat >> "$d/docs/architecture/app.yaml" <<'YAML'
deploy:
  provider: vercel
  project: fake-product
  resources: [{id: db, integration: neon, plan: free}]
  secret_names: [DATABASE_URL]
  build: vercel
  seed: {endpoint: /__bdd/seed}
  files: [vercel.json]
  probes:
    - {path: /, status: 200, contains: remote-marker}
YAML
mkdir -p "$d/site/__bdd"
echo "<html>remote-marker</html>" > "$d/site/index.html"
echo "$sha" > "$d/site/__bdd/revision"
port="$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$d/site" >/dev/null 2>&1 &
hp=$!
for _ in $(seq 1 50); do python3 -c 'import socket,sys; socket.create_connection(("127.0.0.1",int(sys.argv[1])),1)' "$port" 2>/dev/null && break; sleep 0.1; done
echo "{\"url\": \"http://127.0.0.1:$port\"}" > "$d/docs/deploy.json"
out="$(cd "$d" && python3 "$G/launch.py" remote "$sha" 2>&1)" && rc=0 || rc=$?
other="$(printf '%040d' 7)"
out2="$(cd "$d" && python3 "$G/launch.py" remote "$other" 2>&1)" && rc2=0 || rc2=$?
echo "<html>gone</html>" > "$d/site/index.html"
out3="$(cd "$d" && python3 "$G/launch.py" remote "$sha" 2>&1)" && rc3=0 || rc3=$?
out4="$(cd "$d" && python3 "$G/launch.py" remote "$sha" --url "http://user:pw@example.com" 2>&1)" && rc4=0 || rc4=$?
kill "$hp" 2>/dev/null || true; wait "$hp" 2>/dev/null || true
if [ "$rc" = 0 ] && echo "$out" | grep -q "launch remote: pass" && [ "$rc2" = 1 ] && echo "$out2" | grep -q "FAIL revision" \
   && [ "$rc3" = 1 ] && echo "$out3" | grep -q "FAIL probe /" && [ "$rc4" = 1 ] && echo "$out4" | grep -q "not an https address"; then
  pass "launch remote: the right commit and probes pass; another commit, a failed probe and an address with credentials fail"
else
  fail "launch remote: $rc/$rc2/$rc3/$rc4: $out | $out2 | $out3 | $out4"
fi

# 19. validate.sh foundation, end to end: the architecture commit, then the implementation; the
#     frozen set recorded with the ops files allowed, then sealed. And the same tree with a
#     feature file fails the foundation's history.
alint_bin="$FAKE_REAL_HOME/.local/bin/alint"
if [ -x "$alint_bin" ] || command -v alint >/dev/null; then
  [ -x "$alint_bin" ] && export PATH="$(dirname "$alint_bin"):$PATH"
  d="$FAKE_ROOT/p/foundation"
  mkdir -p "$d"
  (cd "$d" && git init -q && echo "# product" > README.md && git add -A && git commit -qm base)
  base="$(cd "$d" && git rev-parse HEAD)"
  src="$(mk foundation-src)"
  mkdir -p "$d/docs/architecture"
  cp "$src/docs/architecture/app.yaml" "$d/docs/architecture/"
  cat > "$d/docs/architecture/code.yaml" <<'YAML'
area: code
decisions: []
lint:
  config: [.lintrc]
  command: [bash, ops/lint.sh]
YAML
  cat > "$d/docs/architecture/tests.yaml" <<'YAML'
area: tests
decisions: []
environment: "The app starts from app.yaml with the seeded data."
budget: {suite_seconds: 110, test_seconds: 30}
costs: {default: 1.5}
YAML
  cat > "$d/.alint.yml" <<'YAML'
version: 1
rules:
  - id: readme-exists
    kind: file_exists
    level: error
    message: "the README is missing"
    paths: README.md
    root_only: true
YAML
  echo "rules: none" > "$d/.lintrc"
  echo '{"version": 1}' > "$d/docs/foundation.json"
  (cd "$d" && python3 "$G/frozen.py" record --allow ops/ --allow compose.yaml >/dev/null && git add -A && git commit -qm architecture)
  cp -R "$src/ops" "$src/compose.yaml" "$d/"
  printf '#!/usr/bin/env bash\necho linted\n' > "$d/ops/lint.sh"
  (cd "$d" && git add -A && git commit -qm implementation)
  out="$(cd "$d" && bash "$G/validate.sh" foundation --base "$base" --allow ops/ --allow compose.yaml 2>&1)" && rc=0 || rc=$?
  (cd "$d" && python3 "$G/frozen.py" record >/dev/null && git add -A && git commit -qm seal)
  out2="$(cd "$d" && bash "$G/validate.sh" foundation --base "$base" 2>&1)" && rc2=0 || rc2=$?
  if [ "$rc" = 0 ] && echo "$out" | grep -q "launch local: pass" && echo "$out" | grep -q "foundation history: the architecture at" \
     && echo "$out" | grep -q "allowed path(s) differ" && [ "$rc2" = 0 ] && echo "$out2" | grep -q "== all gates pass"; then
    pass "validate.sh foundation: architecture, form, alint, lint, history, launch check, frozen set (ops allowed before the seal, sealed after)"
  else
    fail "validate.sh foundation: $rc/$rc2: $out
---
$out2"
  fi
  mkdir -p "$d/docs/requirements" && echo "rules: []" > "$d/docs/requirements/search.yaml"
  (cd "$d" && git add -A && git commit -qm "a feature")
  out="$(cd "$d" && bash "$G/validate.sh" foundation --base "$base" 2>&1)" && rc=0 || rc=$?
  if [ "$rc" = 1 ] && echo "$out" | grep -q "writes a feature requirement (docs/requirements/search.yaml)" && echo "$out" | grep -q "== a gate fails"; then
    pass "validate.sh foundation fails a tree with a feature requirement (the foundation's history)"
  else
    fail "validate.sh foundation with a feature: exit $rc: $out"
  fi
  out="$(cd "$d" && bash "$G/validate.sh" foundation --allow x requirements 2>&1)" && rc=0 || rc=$?
  [ "$rc" = 2 ] && echo "$out" | grep -q "one mode only" && pass "validate.sh takes one mode, bound to the kind the caller names" || fail "validate.sh modes: $rc $out"
else
  fail "alint is not installed: validate.sh foundation was not run"
fi
[ "$(left)" = empty ] && [ "$(records)" = 0 ] && pass "at the end: nothing of any check is left, no record" || fail "at the end: left $(left), records $(records)"

echo "== $fails failed"
[ "$fails" = 0 ]
