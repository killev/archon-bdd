# Coding sprints on the real foundation (plan step 8), inside fakes/run's wall, against the
# stand-ins for Docker and Tailscale (fakes/lib/docker-shim.py, tailscale-shim.py): the products
# are folders in $FAKE_ROOT, their "containers" processes the shim starts, its world a JSON file.
#   - a product with services never meets a blank page: a missing start, a failed start, a bad
#     seed (reset) and a failed stop each fail the red check, by name; an older product without
#     its app still meets the blank page;
#   - the red check tells a check from the rest: a test failing on the harness, a server error, a
#     runner that reports an error or exits otherwise, an app not well after the tests;
#   - a broken base with a working branch fails the foundation check (launch.py base, and
#     bdd-sprint-ship's base_check node as Archon runs it); a base without docs/foundation.json
#     fails it; a working base passes it, in a checkout apart that is removed after;
#   - a stale image is never tested: an image not built from this tree fails the start; a changed
#     tree gets a key of its own, which the app it builds answers;
#   - launch.py deploy-delta asks for provisioning when the architecture adds a resource or a
#     secret name.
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

# What the shim still holds of the gates' projects, "empty" when nothing; the records left.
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
        if lab.get("com.docker.compose.project", "").startswith(("bdd-gate", "bdd-launch")):
            out.setdefault(kind, []).append(o.get("Name") or k[:12])
print(json.dumps(out, sort_keys=True) if out else "empty")
PY
}
records() { ls "$REC" 2>/dev/null | grep -c '\.json$' || true; }

# A product with a foundation (app.yaml version 2, docs/foundation.json): web and db through
# Compose; its UI test runner (tests/run.sh) checks that / holds "feature-built", and does what
# tests/case.json says besides (more tests failing with a given message, errors of the run, an
# exit status, breaking the app's dependency before it reports).
mk() {
  local d="$FAKE_ROOT/p/$1"
  mkdir -p "$d/docs/architecture" "$d/docs/requirements" "$d/ops" "$d/tests"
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
  echo '{"version": 1}' > "$d/docs/foundation.json"
  printf 'rules:\n  - id: R1\n    examples:\n      - id: R1.a\n      - id: R1.b\n' > "$d/docs/requirements/home.yaml"
  printf '#!/usr/bin/env bash\npython3 "$(dirname "${BASH_SOURCE[0]}")/report.py" "$@"\n' > "$d/tests/run.sh"
  cat > "$d/tests/report.py" <<'PY'
import json, os, sys, urllib.request
base, out = os.environ["BASE_URL"], os.environ["PLAYWRIGHT_JSON_OUTPUT_FILE"]
here = os.path.dirname(os.path.abspath(__file__))
case = json.load(open(os.path.join(here, "case.json"))) if os.path.isfile(os.path.join(here, "case.json")) else {}
def spec(title, error=None):
    res = [] if "--list" in sys.argv else [{"duration": 10, "errors": [{"message": error}] if error else []}]
    return {"title": title, "file": "home.spec.js", "line": 1 + len(title) % 7, "tags": [],
            "tests": [{"status": "unexpected" if error else "expected", "results": res}]}
specs = []
if "--list" in sys.argv:
    specs.append(spec("the home page shows the feature @R1.a"))
else:
    try:
        body = urllib.request.urlopen(base + "/", timeout=5).read().decode()
        err = None if "feature-built" in body else (
            "Error: expect(locator).toContainText(expected)\nExpected substring: \"feature-built\"\nReceived string: " + json.dumps(body[:80]))
    except OSError as e:
        err = f"Error: page.goto: net::ERR_CONNECTION_REFUSED at {base}/ ({e})"
    specs.append(spec("the home page shows the feature @R1.a", err))
for t in case.get("tests", []):
    specs.append(spec(t["title"], None if "--list" in sys.argv else t.get("error")))
if case.get("break") and "--list" not in sys.argv:
    urllib.request.urlopen(base + "/__fake/break", timeout=5).read()
json.dump({"suites": [{"title": "home.spec.js", "file": "home.spec.js", "specs": specs, "suites": []}],
           "errors": [{"message": m} for m in case.get("errors", [])]}, open(out, "w"))
failed = any(s["tests"][0]["status"] == "unexpected" for s in specs)
sys.exit(case.get("exit", 1 if failed else 0))
PY
  (cd "$d" && git init -q && git add -A && git commit -qm "product $1")
  echo "$d"
}
# The red check of exactly the listed titles, on the tree at <dir>: its problems, or "red: pass".
red() {  # <dir> <title>...
  (cd "$1" && python3 - "$G" "${@:2}" <<'PY' 2>&1
import sys
sys.path.insert(0, sys.argv[1])
import tests
problems = []
tests.red(problems, {("home.spec.js", t) for t in sys.argv[2:]})
print("\n".join(problems) if problems else "red: pass")
PY
)
}
T1="the home page shows the feature @R1.a"

# 1. The working foundation: the new test fails on a check there; red passes; nothing is left.
d="$(mk good)"
resets() { python3 -c 'import json,sys; print(sum(1 for c in json.load(open(sys.argv[1]))["calls"] if c[:1]==["compose"] and c[-3:]==["-T","db","reset"]))' "$DS" 2>/dev/null || echo 0; }
r0="$(resets)"
out="$(red "$d" "$T1")"
if [ "$out" = "red: pass" ] && [ "$(resets)" -gt "$r0" ] && [ "$(left)" = empty ] && [ "$(records)" = 0 ]; then
  pass "a working foundation: the new test fails on a check against the real app (web and db up, reset); nothing is left"
else
  fail "red on the working foundation: $out; left $(left), records $(records)"
fi

# 2. A product with services never meets a blank page: each failure of its app fails red, by name.
d="$(mk nostart)"; (cd "$d" && git rm -q ops/start.sh && git commit -qm "no start")
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the app failed at its start" && echo "$out" | grep -q "ops/start.sh, the file the app's start runs, is not in the tree" \
  && ! echo "$out" | grep -q "red: pass" && [ "$(left)" = empty ] \
  && pass "a foundation whose start script is missing: red fails at the start (no blank page)" || fail "missing start: $out"
d="$(mk badstart)"; printf '#!/usr/bin/env bash\necho broken >&2\nexit 3\n' > "$d/ops/start.sh"
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the app failed at its start, so no test is judged red on it: the app's start failed (exit 3)" && [ "$(left)" = empty ] && [ "$(records)" = 0 ] \
  && pass "a foundation whose start fails: red fails at the start; its project removed by label" || fail "failed start: $out; left $(left)"
d="$(mk badseed)"; printf '#!/usr/bin/env bash\necho "seed: no such table" >&2\nexit 4\n' > "$d/ops/reset.sh"
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the app failed at its reset (the seed)" && echo "$out" | grep -q "exit 4" && [ "$(left)" = empty ] \
  && pass "a foundation whose seed (reset) fails: red fails at the reset" || fail "bad seed: $out; left $(left)"
d="$(mk badstop)"; printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down\n' > "$d/ops/stop.sh"
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the app failed at its stop" && echo "$out" | grep -q "the app's stop left {'volume'" && [ "$(left)" = empty ] && [ "$(records)" = 0 ] \
  && pass "a foundation whose stop leaves a volume: red fails at the stop (the volume still removed by its label)" || fail "failed stop: $out; left $(left)"
d="$(mk nofolder)"; (cd "$d" && git rm -q docs/architecture/app.yaml && git commit -qm "app.yaml gone")
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the app failed at its start, so no test is judged red on it: docs/architecture/app.yaml gives no app of version 2, and the product has a foundation" \
  && pass "a product with docs/foundation.json and no app in app.yaml: red fails (never a blank page)" || fail "foundation without app: $out"
d="$(mk badapp)"; printf 'version: 2\napp: "not a mapping"\n' > "$d/docs/architecture/app.yaml"; (cd "$d" && git rm -q docs/foundation.json && git commit -qam "a broken app.yaml")
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the app failed at its start, so no test is judged red on it: docs/architecture/app.yaml gives no app of version 2" \
  && pass "an app.yaml of version 2 whose app is no mapping (and no docs/foundation.json): red fails, never a blank page" || fail "malformed v2: $out"
# An older product (app.yaml version 1) whose app folder is not there yet still meets the blank page.
d="$(mk legacy)"
printf 'app:\n  cwd: app\n  start: "python3 -m http.server $PORT --bind 127.0.0.1"\n  ready: /\n' > "$d/docs/architecture/app.yaml"
(cd "$d" && git rm -q docs/foundation.json && git add -A && git commit -qm legacy)
out="$(red "$d" "$T1")"
[ "$out" = "red: pass" ] && pass "an older product (version 1, no foundation) without its app folder: the blank page, red passes on a check" \
  || fail "legacy blank: $out"

# 3. A check told from the rest.
d="$(mk mixed)"
cat > "$d/tests/case.json" <<'JSON'
{"tests": [
  {"title": "the list loads @R1.b", "error": "Error: expect(locator).toBeVisible() failed\n  page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1/"},
  {"title": "the server answers @R1.b", "error": "Error: expect(received).toBe(expected)\nExpected: 200\nReceived: 503"},
  {"title": "the helper works @R1.b", "error": "TypeError: Cannot read properties of undefined (reading 'x')"},
  {"title": "the button works @R1.b", "error": "locator.click: Timeout 5000ms exceeded.\nCall log:\n  - waiting for getByRole('button', { name: 'Save' })"}]}
JSON
(cd "$d" && git add -A && git commit -qm mixed)
out="$(red "$d" "$T1" "the list loads @R1.b" "the server answers @R1.b" "the helper works @R1.b" "the button works @R1.b")"
if echo "$out" | grep -q "'the list loads @R1.b' fails on the harness" && echo "$out" | grep -q "'the server answers @R1.b' fails on a server error" \
   && echo "$out" | grep -q "'the helper works @R1.b' fails on its own code" && echo "$out" | grep -q "'the button works @R1.b' fails on an action that found nothing" \
   && ! echo "$out" | grep -q "$T1" && [ "$(echo "$out" | wc -l)" -eq 4 ]; then
  pass "a mixed run: the assertion failure counts as red; an assertion with a refused connection is the harness's, a 503 a server error, a TypeError the test's own code, a click that found nothing no assertion"
else
  fail "mixed failures: $out"
fi
echo '{"errors": ["Error: globalSetup failed: the seed user could not sign in"]}' > "$d/tests/case.json"
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the runner reported an error besides the tests' own: Error: globalSetup failed" \
  && pass "a run whose runner reports an error of its own: no test is judged red, though one failed on a check" || fail "runner error: $out"
echo '{"exit": 2}' > "$d/tests/case.json"
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the runner exited 2" && pass "a runner that exits other than 0 or 1: no test is judged red" || fail "runner exit: $out"
echo '{"break": true}' > "$d/tests/case.json"
out="$(red "$d" "$T1")"
echo "$out" | grep -q "the app was not well after the tests (/__bdd/ready answers 503)" && [ "$(left)" = empty ] \
  && pass "a dependency that broke while the tests ran: the app is not well after them, no failure is judged red" || fail "dependency: $out"
rm -f "$d/tests/case.json"

# 4. The foundation check on the pinned base, in a checkout apart.
d="$(mk based)"
good_base="$(cd "$d" && git rev-parse HEAD)"
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down\n' > "$d/ops/stop.sh"
(cd "$d" && git commit -qam "a broken stop")
broken_base="$(cd "$d" && git rev-parse HEAD)"
(cd "$d" && git checkout -q -b sprint && git checkout -q "$good_base" -- ops/stop.sh && git commit -qm "the branch repairs it")
worktrees() { (cd "$d" && git worktree list --porcelain | grep -c '^worktree ' ); }
out="$(cd "$d" && python3 "$G/launch.py" local --no-tailscale 2>&1)" && rc=0 || rc=$?
out2="$(cd "$d" && python3 "$G/launch.py" base --base "$broken_base" --no-tailscale --record "$FAKE_ROOT/base.rec" 2>&1)" && rc2=0 || rc2=$?
if [ "$rc" = 0 ] && [ "$rc2" = 1 ] && echo "$out2" | grep -q "base: launch local: FAIL at B: stopped by its stop" \
   && echo "$out2" | grep -q "launch base: FAIL: the base is not a working foundation" && [ ! -e "$FAKE_ROOT/base.rec" ] \
   && [ "$(worktrees)" = 1 ] && [ "$(left)" = empty ] && [ "$(records)" = 0 ]; then
  pass "a broken base with a working branch: the branch passes launch local, the foundation check on the base fails; its checkout and projects are gone"
else
  fail "broken base: $rc/$rc2, worktrees $(worktrees), left $(left): $out2"
fi
out="$(cd "$d" && python3 "$G/launch.py" base --base "$good_base" --no-tailscale --record "$FAKE_ROOT/base.rec" 2>&1)" && rc=0 || rc=$?
if [ "$rc" = 0 ] && echo "$out" | grep -q "launch base: pass ($good_base)" && [ "$(cat "$FAKE_ROOT/base.rec")" = "$good_base" ] \
   && echo "$out" | grep -q "base: ok   A: revision: ${good_base:0:12}" && [ "$(worktrees)" = 1 ] && [ "$(left)" = empty ]; then
  pass "a working base: the launch check passes on exactly that commit, the pinned base is recorded, the checkout removed"
else
  fail "good base: $rc, worktrees $(worktrees): $out"
fi
d2="$(mk unfounded)"; (cd "$d2" && git rm -q docs/foundation.json && git commit -qm "no foundation record")
out="$(cd "$d2" && python3 "$G/launch.py" base --base HEAD --no-tailscale 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "has no docs/foundation.json" && [ "$(left)" = empty ] \
  && pass "a base without docs/foundation.json fails the foundation check before anything starts" || fail "unfounded base: $rc $out"

# 4b. bdd-sprint-ship's base_check node, its body as Archon runs it ($PACK_DIR the pack,
#     $ARTIFACTS_DIR the run's, $take.output.base the commit the sprint was cut from), and the
#     provision step's script, in the sprint's checkout: cut from main (the commit the sprint is
#     pinned to), the sprint's files written. Main broken and the working tree repaired: the tree
#     passes launch local, the node fails (it checks the base apart). Main repaired: it passes,
#     records the base, and the provision step reads it (nothing to provision).
node_body() {  # <node id> <out file>: the node's bash, the base the sprint was cut from as Archon substitutes it
  python3 - "$PACK/bdd-sprint-ship/bdd-sprint-ship.yaml" "$1" "$2" <<'PY'
import sys, yaml
wf = yaml.safe_load(open(sys.argv[1]))
body = next(n for n in wf["nodes"] if n.get("id") == sys.argv[2])["bash"]
open(sys.argv[3], "w").write(body.replace("$take.output.base", '"$(git rev-parse --verify main)"'))
PY
}
node_body base_check "$FAKE_ROOT/foundation_check.sh"
printf '%s\n' 'set -euo pipefail' 'python3 "$PACK_DIR/.shared/deploy/ship_provision.py" --kind coding --base "$(git rev-parse --verify main)" --repo github.com/acme/shop' > "$FAKE_ROOT/provision_request.sh"
quality() {  # the quality files a coding sprint's tree holds
  mkdir -p "$1/docs/architecture"
  printf 'area: code\ndecisions: []\nlint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n' > "$1/docs/architecture/code.yaml"
  printf 'area: tests\ndecisions: []\n' > "$1/docs/architecture/tests.yaml"
  echo "version: 1" > "$1/.alint.yml"; echo "rules: none" > "$1/.lintrc"
}
art="$FAKE_ROOT/art-broken"; mkdir -p "$art/base/docs/architecture"; echo "version: 2" > "$art/base/docs/architecture/app.yaml"
(cd "$d" && git checkout -q main && quality . && git add -A && git commit -qm "quality files" && git checkout -q -b sprint2 \
   && git checkout -q "$good_base" -- ops/stop.sh && git reset -q)
out="$(cd "$d" && python3 "$G/launch.py" local --no-tailscale 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ -n "$(cd "$d" && git status --porcelain ops/stop.sh)" ] && pass "the sprint's working tree (its deltas, not committed) passes launch local" \
  || fail "the working tree: $rc $out"
out="$(cd "$d" && PACK_DIR="$PACK" ARTIFACTS_DIR="$art" bash "$FAKE_ROOT/foundation_check.sh" 2>&1)" && rc=0 || rc=$?
if [ "$rc" != 0 ] && echo "$out" | grep -q "the quality files are here" && echo "$out" | grep -q "launch base: FAIL: the base is not a working foundation" \
   && [ ! -e "$art/pinned-base" ] && [ "$(worktrees)" = 1 ] && [ "$(left)" = empty ] && [ "$(records)" = 0 ]; then
  pass "the base_check node in a sprint whose base (main) is broken and whose branch works: fails, records no base, leaves nothing"
else
  fail "base_check node on a broken base: $rc, worktrees $(worktrees), left $(left): $out"
fi
(cd "$d" && git checkout -q -- ops/stop.sh && git checkout -q main && git checkout -q "$good_base" -- ops/stop.sh && git commit -qam "main repaired" \
   && git checkout -q -b sprint3)
art="$FAKE_ROOT/art-good"; mkdir -p "$art/base/docs/architecture"; echo "version: 2" > "$art/base/docs/architecture/app.yaml"
main_now="$(cd "$d" && git rev-parse main)"
out="$(cd "$d" && PACK_DIR="$PACK" ARTIFACTS_DIR="$art" bash "$FAKE_ROOT/foundation_check.sh" 2>&1)" && rc=0 || rc=$?
out2="$(cd "$d" && PACK_DIR="$PACK" ARTIFACTS_DIR="$art" bash "$FAKE_ROOT/provision_request.sh" 2>&1)" && rc2=0 || rc2=$?
if [ "$rc" = 0 ] && [ "$(cat "$art/pinned-base" 2>/dev/null)" = "$main_now" ] && echo "$out" | grep -q "base: ok   A: through this machine's Tailscale address" \
   && [ "$rc2" = 0 ] && echo "$out2" | grep -q '"provisioned": false' \
   && [ "$(worktrees)" = 1 ] && [ "$(left)" = empty ] && [ "$(records)" = 0 ]; then
  pass "the base_check node on a working base: the launch check (with Tailscale) passes there, the base is recorded; the provision step reads it (nothing to provision)"
else
  fail "base_check node on a good base: $rc/$rc2, base $(cat "$art/pinned-base" 2>/dev/null) vs $main_now: $out | $out2"
fi
rm -f "$d/.lintrc"
out="$(cd "$d" && PACK_DIR="$PACK" ARTIFACTS_DIR="$art" bash "$FAKE_ROOT/foundation_check.sh" 2>&1)" && rc=0 || rc=$?
[ "$rc" != 0 ] && echo "$out" | grep -q "the quality files are missing: .lintrc" && ! echo "$out" | grep -q "pinned base" \
  && pass "the base_check node without a quality file: fails before the base is checked" || fail "missing quality file: $rc $out"
(cd "$d" && git checkout -q -- .lintrc)

# 5. A stale image is never tested; a changed tree gets a key of its own.
d="$(mk stale)"
head="$(cd "$d" && git rev-parse HEAD)"
python3 - "$DS" <<'PY'
import json, sys
st = json.load(open(sys.argv[1]))
st["images"]["sha256:" + "ab" * 32] = {"Id": "sha256:" + "ab" * 32, "RepoTags": ["fake/web:stale"], "Labels": {}, "revision": "1" * 40}
json.dump(st, open(sys.argv[1], "w"), indent=1)
PY
python3 - "$d/compose.yaml" <<'PY'
import json, sys
c = json.load(open(sys.argv[1])); c["services"]["web"] = {"image": "fake/web:stale", "ports": ["127.0.0.1::8000"], "restart": "unless-stopped", "x-fake": {"role": "web"}}
json.dump(c, open(sys.argv[1], "w"))
PY
printf '#!/usr/bin/env bash\necho "the image is there already: not built"\n' > "$d/ops/build.sh"
(cd "$d" && git commit -qam "a build that skips")
out="$(red "$d" "$T1")"
if echo "$out" | grep -q "the app failed at its start" && echo "$out" | grep -q "the running image was not built from this tree" && [ "$(left)" = empty ]; then
  pass "an image not built from this tree (a build that skips, an image left from before): the start fails, no test runs on it"
else
  fail "stale image: $out; left $(left)"
fi
python3 - "$DS" <<'PY'
import json, sys
st = json.load(open(sys.argv[1])); st["images"].pop("sha256:" + "ab" * 32, None); json.dump(st, open(sys.argv[1], "w"), indent=1)
PY
d="$(mk keyed)"
head="$(cd "$d" && git rev-parse HEAD)"
echo "// a mutant's change" >> "$d/ops/lib.js"
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
key = serve.tree_key(".")
with serve.App(serve.spec("app"), strict_stop=True) as a:
    got = urllib.request.urlopen(a.url + "/__bdd/revision", timeout=5).read().decode()
    print("key", key, "answered", got, "revision", a.revision)
PY
)" && rc=0 || rc=$?
key="$(echo "$out" | awk '/^key/ {print $2}')"
if [ "$rc" = 0 ] && [ -n "$key" ] && [ "$key" != "$head" ] && echo "$out" | grep -q "answered $key revision $key" && [ "$(left)" = empty ]; then
  pass "a changed tree (a new file not committed): the build gets its own key, not the commit, and the running app answers it"
else
  fail "tree key: $rc: $out (head $head)"
fi
clean="$(cd "$d" && rm ops/lib.js && python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import serve; print(serve.tree_key("."))' "$G")"
[ "$clean" = "$head" ] && pass "the tree exactly at its commit: the key is the commit" || fail "clean key: $clean != $head"

# 6. Provisioning asked for when the sprint's architecture adds a resource or a secret name.
d="$(mk deploy)"
cat >> "$d/docs/architecture/app.yaml" <<'YAML'
deploy:
  provider: vercel
  project: fake-product
  resources: [{id: db, integration: neon, plan: free}]
  secret_names: [DATABASE_URL]
  build: vercel
  seed: {endpoint: /__bdd/seed}
  probes:
    - {path: /, status: 200, contains: remote-marker}
YAML
(cd "$d" && git commit -qam "deploy target")
b="$(cd "$d" && git rev-parse HEAD)"
same="$(cd "$d" && python3 "$G/launch.py" deploy-delta --base "$b")"
python3 - "$d/docs/architecture/app.yaml" <<'PY'
import sys, yaml
p = sys.argv[1]; doc = yaml.safe_load(open(p))
doc["deploy"]["resources"].append({"id": "blob", "integration": "vercel-blob", "plan": "free"})
doc["deploy"]["secret_names"].append("BLOB_READ_WRITE_TOKEN")
yaml.safe_dump(doc, open(p, "w"), sort_keys=False)
PY
more="$(cd "$d" && python3 "$G/launch.py" deploy-delta --base "$b")"
if echo "$same" | grep -q '"provision": false' && echo "$more" | grep -q '"provision": true' \
   && echo "$more" | grep -q '"added_resources": \["blob"\]' && echo "$more" | grep -q '"added_secret_names": \["BLOB_READ_WRITE_TOKEN"\]'; then
  pass "deploy-delta: nothing to provision on the same target; a new resource and a secret name ask for the provision operation"
else
  fail "deploy-delta: $same | $more"
fi
(cd "$d" && git checkout -q -- docs/architecture/app.yaml)
python3 - "$d/docs/architecture/app.yaml" <<'PY'
import sys, yaml
p = sys.argv[1]; doc = yaml.safe_load(open(p)); del doc["deploy"]["seed"]; yaml.safe_dump(doc, open(p, "w"), sort_keys=False)
PY
(cd "$d" && git commit -qam "no seed yet")
b2="$(cd "$d" && git rev-parse HEAD)"
(cd "$d" && git checkout -q HEAD~1 -- docs/architecture/app.yaml)
seeded="$(cd "$d" && python3 "$G/launch.py" deploy-delta --base "$b2")"
echo "$seeded" | grep -q '"provision": true' && echo "$seeded" | grep -q '"added_secret_names": \["BDD_SEED_KEY"\]' \
  && pass "deploy-delta: a seed endpoint added to the target asks for its key (BDD_SEED_KEY)" || fail "deploy-delta seed: $seeded"

[ "$(left)" = empty ] && [ "$(records)" = 0 ] && pass "at the end: nothing of any check is left, no record" || fail "at the end: left $(left), records $(records)"
echo "== $fails failed"
[ "$fails" = 0 ]
