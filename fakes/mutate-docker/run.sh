# Runs without fakes/run's outer wall (named in its OWN_WALL): the real Docker daemon cannot be
# reached from inside the wall. The mutation step (mutate.py) on a product whose web service runs
# in Docker (node:22-alpine), through run.py's own sandbox, with real Docker (Docker Desktop's
# daemon: no disposable daemon yet, plan question 4.10):
#   - a patch mutant: the image is built again from the patched tree (its own key, which the
#     running app answers), the mutant's text reaches the page, its test fails on a check: killed;
#   - a logic mutant planted by a stand-in for the Stryker instrumenter (in this run's own home:
#     no network but the image pull), in Stryker's own protocol: the switch (switch.cjs) is mounted
#     into the container (control read-only, out writable) and preloaded by NODE_OPTIONS, both by
#     container paths; the mutant's code records its hit in the out folder from inside the
#     container, and its test kills it;
#   - an image not built from this tree is never judged (a build that skips: the start fails);
#   - the switch's mounts, as Docker has them: two Node services (web and api, each process 1 in
#     its container) report apart; the control folder cannot be written from a container, the
#     out folder can.
# It touches only Docker projects it creates (bdd-gate-*, recorded in $FAKE_ROOT); it checks
# afterwards that every Docker object that was there before is still there (the image it may
# pull aside) and that nothing of its own is left.
G="$PACK/.shared/gates"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
export GIT_CONFIG_GLOBAL="$FAKE_ROOT/gitconfig"
printf '[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n' > "$GIT_CONFIG_GLOBAL"
IMAGE=node:22-alpine

# The pack's own Docker calls (projects.Docker: a private config, the current context's daemon).
dk() {
  python3 - "$G" "$@" <<'PY'
import json, sys
sys.path.insert(0, sys.argv[1])
import projects
d = projects.Docker()
try:
    what = sys.argv[2]
    if what == "all":  # every object's id, by kind, with the Compose project it belongs to (to tell whose)
        out = {}
        for k, ls in {"container": ["ps", "-aq", "--no-trunc"], "network": ["network", "ls", "-q", "--no-trunc"],
                      "volume": ["volume", "ls", "-q"], "image": ["image", "ls", "-q", "--no-trunc"]}.items():
            ids = sorted(set(d(*ls).stdout.split()))
            out[k] = {(o.get("Id") or o.get("Name")): d.labels(o).get(projects.LABEL, "") for o in d.inspect(k, ids)}
        print(json.dumps(out))
    elif what == "ours":
        left = []
        for kind, ls in {"container": ["ps", "-aq"], "network": ["network", "ls", "-q"], "volume": ["volume", "ls", "-q"],
                         "image": ["image", "ls", "-q"]}.items():
            for o in d.inspect(kind, d(*ls).stdout.split()):
                p = d.labels(o).get(projects.LABEL, "")
                if p.startswith(("bdd-launch-", "bdd-gate-")):
                    left.append(f"{kind}:{p}")
        print(" ".join(sorted(set(left))) or "none")
    elif what == "image-id":
        got = d.inspect("image", [sys.argv[3]])
        print(got[0]["Id"] if got else "")
    elif what == "pull":
        d("pull", "--quiet", sys.argv[3], timeout=600)
finally:
    d.close()
PY
}

if ! dk all >/dev/null 2>&1; then
  fail "the Docker daemon does not answer: nothing was run"
  echo "== $fails failed"; exit 1
fi
if [ -z "$(dk image-id "$IMAGE")" ]; then
  echo "     pulling $IMAGE (a small public image; the only network this fake uses)"
  dk pull "$IMAGE" >/dev/null || { fail "$IMAGE could not be pulled"; echo "== $fails failed"; exit 1; }
fi
before="$(dk all)"

# The product: one service, web, a Node server built from web/ (its revision built in).
d="$FAKE_ROOT/product"
mkdir -p "$d/docs/architecture" "$d/docs/requirements" "$d/ops" "$d/web" "$d/tests"
cat > "$d/docs/architecture/app.yaml" <<'YAML'
version: 2
app:
  cwd: .
  compose: compose.yaml
  services: [web, api]
  web: {service: web, container_port: 8000}
  build: [bash, ops/build.sh]
  start: [bash, ops/start.sh]
  stop: [bash, ops/stop.sh]
  reset: [bash, ops/reset.sh]
  ready: {path: /__bdd/ready, timeout_seconds: 120}
  revision: /__bdd/revision
YAML
cat > "$d/compose.yaml" <<'YAML'
services:
  web:
    build:
      context: ./web
      args:
        BDD_REVISION: ${BDD_REVISION:-}
    ports: ["127.0.0.1::8000"]
    restart: unless-stopped
  api:
    build:
      context: ./web
      args:
        BDD_REVISION: ${BDD_REVISION:-}
    restart: unless-stopped
YAML
cat > "$d/web/Dockerfile" <<'DOCKER'
FROM node:22-alpine
ARG BDD_REVISION
ENV BDD_REVISION=$BDD_REVISION
COPY server.js /app/server.js
USER node
CMD ["node", "/app/server.js"]
DOCKER
cat > "$d/web/server.js" <<'JS'
const http = require('http');
const who = process.env.WHO || 'world';
http.createServer((req, res) => {
  if (req.url === '/__bdd/ready') return res.end('ok');
  if (req.url === '/__bdd/revision') return res.end(process.env.BDD_REVISION || '');
  const known = who === "world";
  res.setHeader('content-type', 'text/plain');
  res.end(known ? 'hello world' : 'hello stranger');
}).listen(8000, '0.0.0.0');
JS
C='docker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE"'
printf '#!/usr/bin/env bash\n%s build --quiet\n' "$C" > "$d/ops/build.sh"
printf '#!/usr/bin/env bash\n%s up -d --no-build\n' "$C" > "$d/ops/start.sh"
printf '#!/usr/bin/env bash\n%s down -v --timeout 5\n' "$C" > "$d/ops/stop.sh"
printf '#!/usr/bin/env bash\necho "nothing to reset"\n' > "$d/ops/reset.sh"
printf 'rules:\n  - id: R1\n    examples:\n      - id: R1.a\n' > "$d/docs/requirements/home.yaml"
printf '#!/usr/bin/env bash\npython3 "$(dirname "${BASH_SOURCE[0]}")/report.py" "$@"\n' > "$d/tests/run.sh"
cat > "$d/tests/report.py" <<'PY'
import json, os, sys, urllib.request
base, out = os.environ["BASE_URL"], os.environ["PLAYWRIGHT_JSON_OUTPUT_FILE"]
title = "the home page greets the world @R1.a"
res = []
status = "expected"
if "--list" not in sys.argv:
    try:
        body = urllib.request.urlopen(base + "/", timeout=10).read().decode()
        err = None if "hello world" in body else (
            "Error: expect(received).toContain(expected)\nExpected substring: \"hello world\"\nReceived string: " + json.dumps(body[:80]))
    except OSError as e:
        err = f"Error: page.goto: net::ERR_CONNECTION_REFUSED ({e})"
    status = "unexpected" if err else "expected"
    res = [{"duration": 20, "errors": [{"message": err}] if err else []}]
json.dump({"suites": [{"title": "home.spec.js", "file": "home.spec.js", "suites": [],
                       "specs": [{"title": title, "file": "home.spec.js", "line": 1, "tags": [],
                                  "tests": [{"status": status, "results": res}]}]}], "errors": []}, open(out, "w"))
sys.exit(1 if status == "unexpected" else 0)
PY
(cd "$d" && git init -q && git add -A && git commit -qm product)
head="$(cd "$d" && git rev-parse HEAD)"

# The mutants: a patch (C1) and a logic range for the stand-in instrumenter.
m="$FAKE_ROOT/mutants"
mkdir -p "$m"
(cd "$d" && sed -i '' "s/'hello world' : /'hello there' : /" web/server.js && git diff > "$m/C1.patch" && git checkout -q -- web/server.js)
printf -- "- {id: C1, breaks: R1.a, sees: \"the greeting says 'hello there'\", patch: C1.patch}\n" > "$m/mutants.yaml"
printf -- '- {file: web/server.js, lines: "3-9", examples: [R1.a]}\n' > "$m/logic.yaml"

# A stand-in for @stryker-mutator/instrumenter, where mutate.py looks for it (this run's home):
# the first `a === "b"` of a range becomes Stryker's own switch, mutant 0 turning it into `!==`.
ver="$(python3 -c 'import sys, yaml; print(yaml.safe_load(open(sys.argv[1]))["mutation"]["instrumenter"])' "$G/settings.yaml")"
inst="$HOME/.cache/bdd-pack/stryker-instrumenter-$ver/node_modules/@stryker-mutator/instrumenter"
mkdir -p "$inst/dist/src"
echo '{"name": "@stryker-mutator/instrumenter", "version": "0.0.0-fake", "type": "module"}' > "$inst/package.json"
cat > "$inst/dist/src/index.js" <<'JS'
const HEADER = `function stryNS_9fa48() {
  var g = typeof globalThis === 'object' && globalThis && globalThis.Math === Math && globalThis || new Function("return this")();
  var ns = g.__stryker__ || (g.__stryker__ = {});
  if (ns.activeMutant === undefined && g.process && g.process.env && g.process.env.__STRYKER_ACTIVE_MUTANT__) { ns.activeMutant = g.process.env.__STRYKER_ACTIVE_MUTANT__; }
  function retrieveNS() { return ns; }
  stryNS_9fa48 = retrieveNS;
  return retrieveNS();
}
stryNS_9fa48();
function stryCov_9fa48() {
  var ns = stryNS_9fa48();
  var cov = ns.mutantCoverage || (ns.mutantCoverage = { static: {}, perTest: {} });
  function cover() {
    var c = cov.static;
    if (ns.currentTestId) { c = cov.perTest[ns.currentTestId] = cov.perTest[ns.currentTestId] || {}; }
    var a = arguments;
    for (var i = 0; i < a.length; i++) { c[a[i]] = (c[a[i]] || 0) + 1; }
  }
  stryCov_9fa48 = cover;
  cover.apply(null, arguments);
}
function stryMutAct_9fa48(id) {
  var ns = stryNS_9fa48();
  function isActive(id) {
    if (ns.activeMutant === id) {
      if (ns.hitCount !== void 0 && ++ns.hitCount > ns.hitLimit) { throw new Error('Stryker: Hit count limit reached (' + ns.hitCount + ')'); }
      return true;
    }
    return false;
  }
  stryMutAct_9fa48 = isActive;
  return isActive(id);
}
`;
export class Instrumenter {
  constructor() {}
  async instrument(files) {
    const out = [], mutants = [];
    for (const f of files) {
      const lines = f.content.split('\n');
      for (const r of f.mutate) {
        for (let i = r.start.line; i <= Math.min(r.end.line, lines.length - 1) && !mutants.length; i++) {
          const m = /([\w.]+) === ("[^"]*")/.exec(lines[i]);
          if (!m) continue;
          const id = String(mutants.length);
          lines[i] = lines[i].replace(m[0], `(stryMutAct_9fa48("${id}") ? ${m[1]} !== ${m[2]} : (stryCov_9fa48("${id}"), ${m[0]}))`);
          mutants.push({ id, fileName: f.name, location: { start: { line: i, column: m.index } },
                         mutatorName: 'EqualityOperator', replacement: `${m[1]} !== ${m[2]}` });
        }
      }
      out.push({ name: f.name, content: HEADER + lines.join('\n') });
    }
    return { files: out, mutants };
  }
}
export async function disableTypeChecks(f) { return f; }
JS

# 1. The patch mutant in Docker: built from the patched tree, killed.
out="$(cd "$d" && python3 "$G/mutate.py" patches "$m" 2>&1)" && rc=0 || rc=$?
c1="$(python3 -c 'import json,sys; r=json.load(open(sys.argv[1])).get("C1",{}); print(r.get("verdict"), r.get("built_from",""))' "$m/results.json" 2>/dev/null || true)"
patched_key="$(cd "$d" && git apply "$m/C1.patch" && python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import serve; print(serve.tree_key("."))' "$G"; git checkout -q -- web/server.js)"
if [ "$rc" = 0 ] && [ "$c1" = "killed $patched_key" ] && [ "$patched_key" != "$head" ] && [ -z "$(cd "$d" && git status --porcelain --untracked-files=no)" ] \
   && [ "$(dk ours)" = none ]; then
  pass "a patch mutant in Docker: the image built again from the patched tree (the app answered its key ${patched_key:0:12}, not the commit), its test failed on a check: killed; the code put back, nothing left"
else
  fail "patch mutant: exit $rc, result '$c1' (key $patched_key), ours $(dk ours): $out"
fi

# 2. The logic mutant in Docker: the switch mounted and preloaded, its hit recorded inside the
#    container, killed.
out="$(cd "$d" && python3 "$G/mutate.py" logic "$m" 2>&1)" && rc=0 || rc=$?
l0="$(python3 -c 'import json,sys; r=json.load(open(sys.argv[1])).get("L0",{}); print(r.get("verdict"), "hit" if r.get("hit") else "no-hit", "|", r.get("detail",""))' "$m/results.json" 2>/dev/null || true)"
if [ "$rc" = 0 ] && echo "$l0" | grep -q "^killed hit |" && echo "$out" | grep -q "logic: 1 mutants, 1 run" \
   && ! echo "$out" | grep -q "did not take the switch" && [ -z "$(cd "$d" && git status --porcelain --untracked-files=no)" ] \
   && [ "$(dk ours)" = none ]; then
  pass "a logic mutant in Docker: the switch reached the container (control read-only, out writable, NODE_OPTIONS by container path), its mutated code ran there and recorded its hit, its test killed it; the code put back, nothing left"
else
  fail "logic mutant: exit $rc, L0 '$l0', ours $(dk ours): $out"
fi

# 3. The same, with a start that does not pass the gates' override: the switch cannot reach the
#    container, and the step says so instead of judging.
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml up -d --no-build\n' > "$d/ops/start.sh"
(cd "$d" && git commit -qam "a start without the override")
out="$(cd "$d" && python3 "$G/mutate.py" logic "$m" 2>&1)" && rc=0 || rc=$?
l0="$(python3 -c 'import json,sys; r=json.load(open(sys.argv[1])).get("L0",{}); print(r.get("verdict"), "|", r.get("detail",""))' "$m/results.json" 2>/dev/null || true)"
if echo "$l0" | grep -q "^does not start |" && echo "$out" | grep -q "not started with the gates' override" && [ "$(dk ours)" = none ]; then
  pass "a start without the gates' override: the switch is not in the container, so no logic mutant is judged (does not start), nothing left"
else
  fail "logic without the override: exit $rc, L0 '$l0', ours $(dk ours): $out"
fi
(cd "$d" && git revert --no-edit HEAD >/dev/null)

# 4. The switch's mounts as Docker has them, the app started as the logic stage starts it.
out="$(cd "$d" && python3 - "$G" <<'PY2' 2>&1
import os, shutil, sys, time
sys.path.insert(0, sys.argv[1])
import projects, safe, serve
work = safe.make("fake-switch")
try:
    control, outdir = os.path.join(work, "control"), os.path.join(work, "out")
    os.makedirs(control); os.makedirs(outdir); os.chmod(outdir, 0o777)
    shutil.copy(os.path.join(sys.argv[1], "switch.cjs"), os.path.join(control, "switch.cjs"))
    open(os.path.join(control, "active"), "w").close()
    with serve.App(serve.spec("app"), strict_stop=True, mutation={"control": control, "out": outdir}) as a:
        print("override problems:", a.stack.override_problems() or "none")
        d = a.stack.docker
        for c in d.containers(a.stack.project):
            svc = d.labels(c).get(projects.SERVICE_LABEL)
            m = {x["Destination"]: x for x in c.get("Mounts") or []}
            ro = m.get("/bdd-gate/control", {}).get("RW")
            rw = m.get("/bdd-gate/out", {}).get("RW")
            wc = d("exec", c["Id"], "sh", "-c", "echo 9 > /bdd-gate/control/active", check=False).returncode
            wo = d("exec", c["Id"], "sh", "-c", "echo x > /bdd-gate/out/probe-" + svc, check=False).returncode
            print(f"{svc}: control RW={ro} out RW={rw} write-control={'refused' if wc else 'ALLOWED'} write-out={'ok' if not wo else 'refused'}")
        time.sleep(1)
        loaded = sorted(n for n in os.listdir(outdir) if n.startswith("active.loaded-"))
        print("loaded:", len(loaded), "control intact:", open(os.path.join(control, "active")).read() == "")
finally:
    safe.discard_quietly(work)
PY2
)" && rc=0 || rc=$?
if [ "$rc" = 0 ] && echo "$out" | grep -q "override problems: none" \
   && echo "$out" | grep -q "web: control RW=False out RW=True write-control=refused write-out=ok" \
   && echo "$out" | grep -q "api: control RW=False out RW=True write-control=refused write-out=ok" \
   && echo "$out" | grep -q "loaded: 2 control intact: True" && [ "$(dk ours)" = none ]; then
  pass "the switch in two Node containers: control mounted read-only (a write refused), out writable, each process reporting apart (two loaded reports, both process 1)"
else
  fail "the switch's mounts: exit $rc, ours $(dk ours): $out"
fi

# 5. An image not built from this tree: an image this run builds itself, apart from the gates
#    (an old revision built in, a label and a name of this run's own), and a build that skips:
#    the start is refused, no test runs on it. The image is removed by its exact name after.
token="$(python3 -c 'import secrets; print(secrets.token_hex(5))')"
tag="bdd-fake-stale-web:$token"
python3 - "$G" "$tag" "$token" "$d/web" <<'PY2'
import sys
sys.path.insert(0, sys.argv[1])
import projects
d = projects.Docker()
try:
    if d.inspect("image", [sys.argv[2]]):
        raise SystemExit(f"{sys.argv[2]} is there already: not this run's")
    d("build", "--quiet", "--build-arg", "BDD_REVISION=" + "1" * 40, "--label", f"bdd.fake.stale={sys.argv[3]}",
      "-t", sys.argv[2], sys.argv[4], timeout=600)
finally:
    d.close()
PY2
python3 - "$d/compose.yaml" "$tag" <<'PY2'
import sys
p = sys.argv[1]
s = open(p).read()
head, _, _ = s.partition("  web:\n")
open(p, "w").write(head + "  web:\n    image: " + sys.argv[2] + "\n    ports: [\"127.0.0.1::8000\"]\n    restart: unless-stopped\n"
                   + "  api:\n    image: " + sys.argv[2] + "\n    restart: unless-stopped\n")
PY2
printf '#!/usr/bin/env bash\necho "the image is there: not built"\n' > "$d/ops/build.sh"
(cd "$d" && git commit -qam "a build that skips; the image of before")
out="$(cd "$d" && python3 - "$G" <<'PY2' 2>&1
import sys
sys.path.insert(0, sys.argv[1])
import serve
try:
    with serve.App(serve.spec("app"), strict_stop=True) as b:
        print("STARTED", b.revision)
except RuntimeError as e:
    print("refused:", e)
PY2
)" && rc=0 || rc=$?
if echo "$out" | grep -q "^refused: .*answers 200 '1111111111" && echo "$out" | grep -q "the running image was not built from this tree" \
   && ! echo "$out" | grep -q STARTED && [ "$(dk ours)" = none ]; then
  pass "an image not built from this tree (a build that skips, an image of before): the start is refused; no test runs on it; nothing left"
else
  fail "stale image (real): exit $rc, ours $(dk ours): $out"
fi
python3 - "$G" "$tag" "$token" <<'PY2'
import sys
sys.path.insert(0, sys.argv[1])
import projects
d = projects.Docker()
try:
    got = d.inspect("image", [sys.argv[2]])
    if got and d.labels(got[0]).get("bdd.fake.stale") == sys.argv[3]:
        d("image", "rm", "--no-prune", got[0]["Id"])  # this run's own image: its id, read back with its label
finally:
    d.close()
PY2

# Afterwards: every object that was there before is still there; nothing of ours left.
after="$(dk all)"
missing="$(python3 -c 'import json,sys; b=json.loads(sys.argv[1]); a=json.loads(sys.argv[2]); print(" ".join(f"{k}:{i[:19]}(project {b[k][i] or None})" for k in b for i in b[k] if i not in a[k]) or "none")' "$before" "$after")"
[ "$missing" = none ] && pass "every Docker object that was there before is still there" || fail "Docker objects gone: $missing"
[ "$(dk ours)" = none ] && [ -z "$(dk image-id "$tag")" ] && pass "nothing of this run is left on the daemon" || fail "left: $(dk ours), $tag $(dk image-id "$tag")"
echo "== $fails failed"
[ "$fails" = 0 ]
