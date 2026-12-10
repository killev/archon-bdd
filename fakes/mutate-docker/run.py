#!/usr/bin/env python3
"""The mutation step (mutate.py) with real Docker, on a product whose web service runs in Docker.

Runs in the bdd Archon container, on its own Docker daemon. The product runs node:22-alpine:
  - a patch mutant: the image is built again from the patched tree (its own key, which the
    running app answers), the mutant's text reaches the page, its test fails on a check: killed;
  - a logic mutant planted by a stand-in for the Stryker instrumenter (in this run's own home:
    no network but the image pull), in Stryker's own protocol: the switch (switch.cjs) is mounted
    into the container (control read-only, out writable) and preloaded by NODE_OPTIONS, both by
    container paths; the mutant's code records its hit in the out folder from inside the
    container, and its test kills it;
  - an image not built from this tree is never judged (a build that skips: the start fails);
  - the switch's mounts, as Docker has them: two Node services (web and api, each process 1 in
    its container) report apart; the control folder cannot be written from a container, the
    out folder can;
  - a test that fails stops the runner (--max-failures=1), which says so in the report's errors:
    still killed; a first failure on the harness is run again without the flag.
It touches only Docker projects it creates (bdd-gate-*, recorded in $FAKE_ROOT) and one image of
its own name; it checks afterwards that nothing of its own is left.
"""
import json
import os
import secrets
import subprocess
import sys

import yaml

PACK = os.environ["PACK"]
ROOT = os.environ["FAKE_ROOT"]
HOME = os.environ["HOME"]
G = os.path.join(PACK, ".shared", "gates")
sys.path.insert(0, G)
import projects  # noqa: E402

IMAGE = "node:22-alpine"
fails = 0


def ok(msg):
    print(f"ok   {msg}", flush=True)


def fail(msg):
    global fails
    fails += 1
    print(f"FAIL {msg}", flush=True)


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    if mode:
        os.chmod(path, mode)


def git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True).stdout


def python(args, cwd):
    p = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def docker_all(d):
    """Every object's id, by kind, with the Compose project it belongs to (to tell whose)."""
    out = {}
    for k, ls in {"container": ["ps", "-aq", "--no-trunc"], "network": ["network", "ls", "-q", "--no-trunc"],
                  "volume": ["volume", "ls", "-q"], "image": ["image", "ls", "-q", "--no-trunc"]}.items():
        ids = sorted(set(d(*ls).stdout.split()))
        out[k] = {(o.get("Id") or o.get("Name")): d.labels(o).get(projects.LABEL, "") for o in d.inspect(k, ids)}
    return out


def ours_set(d):
    left = set()
    for kind, ls in {"container": ["ps", "-aq"], "network": ["network", "ls", "-q"],
                     "volume": ["volume", "ls", "-q"], "image": ["image", "ls", "-q"]}.items():
        for o in d.inspect(kind, d(*ls).stdout.split()):
            p = d.labels(o).get(projects.LABEL, "")
            if p.startswith(("bdd-launch-", "bdd-gate-")):
                left.add(f"{kind}:{p}")
    return left


STALE = set()


def ours(d):
    """This run's objects of the gates' projects (bdd-launch-*, bdd-gate-*) still there, or 'none'.
    Objects of those projects already on the daemon before the run (left by another run) are not
    this run's: they are reported once at the start and left alone."""
    return " ".join(sorted(ours_set(d) - STALE)) or "none"


APP_YAML = """version: 2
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
"""

COMPOSE = """services:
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
"""

DOCKERFILE = """FROM node:22-alpine
ARG BDD_REVISION
ENV BDD_REVISION=$BDD_REVISION
COPY server.js /app/server.js
USER node
CMD ["node", "/app/server.js"]
"""

SERVER_JS = """const http = require('http');
const who = process.env.WHO || 'world';
http.createServer((req, res) => {
  if (req.url === '/__bdd/ready') return res.end('ok');
  if (req.url === '/__bdd/revision') return res.end(process.env.BDD_REVISION || '');
  const known = who === "world";
  res.setHeader('content-type', 'text/plain');
  res.end(known ? 'hello world' : 'hello stranger');
}).listen(8000, '0.0.0.0');
"""

REPORT_PY = r'''import json, os, subprocess, sys, urllib.request
base, out = os.environ["BASE_URL"], os.environ["PLAYWRIGHT_JSON_OUTPUT_FILE"]
here = os.path.dirname(os.path.abspath(__file__))
title = "the home page greets the world @R1.a"
res = []
status = "expected"
def own_reset():
    """The test's own arrange step, on the copy under test (the gates give its NAME,
    COMPOSE_FILE and BDD_COMPOSE_OVERRIDE, through the proxy too), real Docker. In this fake the
    copy is always given: a run without NAME is an error, so a gate that forgot it shows."""
    if "NAME" not in os.environ:
        return "Error: the copy under test was not given (no NAME)"
    p = subprocess.run(["bash", "-euo", "pipefail", "ops/reset.sh"], cwd=os.path.dirname(here),
                       capture_output=True, text=True)
    return None if p.returncode == 0 else f"Error: Command failed: bash ops/reset.sh\n{p.stderr[-200:]}"
if "--list" not in sys.argv:
    err = own_reset()
    try:
        body = urllib.request.urlopen(base + "/", timeout=10).read().decode()
        err = err or (None if "hello world" in body else (
            "Error: expect(received).toContain(expected)\nExpected substring: \"hello world\"\nReceived string: " + json.dumps(body[:80])))
    except OSError as e:
        err = err or f"Error: page.goto: net::ERR_CONNECTION_REFUSED ({e})"
    status = "unexpected" if err else "expected"
    res = [{"duration": 20, "errors": [{"message": err}] if err else []}]
# As Playwright does: a run stopped by --max-failures says so in the report's top-level errors.
stopped = [{"message": "\x1b[31mTesting stopped early after 1 maximum allowed failures.\x1b[39m"}] \
    if status == "unexpected" and "--max-failures=1" in sys.argv else []
json.dump({"suites": [{"title": "home.spec.js", "file": "home.spec.js", "suites": [],
                       "specs": [{"title": title, "file": "home.spec.js", "line": 1, "tags": [],
                                  "tests": [{"status": status, "results": res}]}]}], "errors": stopped}, open(out, "w"))
sys.exit(1 if status == "unexpected" else 0)
'''

# A stand-in for @stryker-mutator/instrumenter, where mutate.py looks for it (this run's home):
# the first `a === "b"` of a range becomes Stryker's own switch, mutant 0 turning it into `!==`.
INSTRUMENTER_JS = r'''const HEADER = `function stryNS_9fa48() {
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
'''

COMPOSE_CALL = 'docker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE"'

# The first run (stopped at its first failure) fails on the harness, with the runner's stop notice;
# the second run, without the flag, fails on a check: killed, decided by the second run.
HARNESS_FIRST = r'''import sys
sys.path.insert(0, sys.argv[1])
import mutate, tests as T
NOTICE = {"message": "\x1b[31mTesting stopped early after 1 maximum allowed failures.\x1b[39m"}
def rep(err, stopped):
    test = {"status": "unexpected", "results": [{"duration": 5, "errors": [{"message": err}]}]}
    return {"_exit": 1, "errors": [NOTICE] if stopped else [],
            "suites": [{"title": "t.spec.js", "file": "t.spec.js", "suites": [],
                        "specs": [{"title": "the home page greets the world @R1.a", "file": "t.spec.js",
                                   "line": 1, "tags": [], "tests": [test]}]}]}
calls = []
def fake(args, cwd=None, base_url=None, app=None):
    first = "--max-failures=1" in args
    calls.append(first)
    if first:
        return rep("Error: page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1:1/", True), 1.0
    return rep('Error: expect(received).toContain(expected)\nExpected substring: "hello world"', False), 1.0
T.playwright = fake
verdict, why, _ = mutate.run_tests("http://127.0.0.1:1", ["R1.a"])
print("VERDICT", verdict, "CALLS", calls, "|", why[:120])
# A worker's crash that quotes the notice is the runner's own error: never a kill.
def crash(args, cwd=None, base_url=None, app=None):
    r = rep('Error: expect(received).toContain(expected)\nExpected substring: "hello world"', False)
    r["errors"] = [{"message": "Error: worker process exited unexpectedly after: Testing stopped early after 1 maximum allowed failures."}]
    return r, 1.0
T.playwright = crash
verdict, why, _ = mutate.run_tests("http://127.0.0.1:1", ["R1.a"])
print("CRASH", verdict)
'''

SWITCH_MOUNTS = r'''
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
'''

STALE_START = r'''
import sys
sys.path.insert(0, sys.argv[1])
import serve
try:
    with serve.App(serve.spec("app"), strict_stop=True) as b:
        print("STARTED", b.revision)
except RuntimeError as e:
    print("refused:", e)
'''


def make_product(d):
    """One Node server built from web/, run as two services (web and api), its revision built in."""
    write(os.path.join(d, "docs/architecture/app.yaml"), APP_YAML)
    write(os.path.join(d, "compose.yaml"), COMPOSE)
    write(os.path.join(d, "web/Dockerfile"), DOCKERFILE)
    write(os.path.join(d, "web/server.js"), SERVER_JS)
    write(os.path.join(d, "ops/build.sh"), f"#!/usr/bin/env bash\n{COMPOSE_CALL} build --quiet\n")
    write(os.path.join(d, "ops/start.sh"), f"#!/usr/bin/env bash\n{COMPOSE_CALL} up -d --no-build\n")
    write(os.path.join(d, "ops/stop.sh"), f"#!/usr/bin/env bash\n{COMPOSE_CALL} down -v --timeout 5\n")
    write(os.path.join(d, "ops/reset.sh"), '#!/usr/bin/env bash\n'
          'docker compose -p "$NAME" -f "$COMPOSE_FILE" -f "$BDD_COMPOSE_OVERRIDE" exec -T web true\n')
    write(os.path.join(d, "docs/requirements/home.yaml"), "rules:\n  - id: R1\n    examples:\n      - id: R1.a\n")
    write(os.path.join(d, "tests/run.sh"), '#!/usr/bin/env bash\npython3 "$(dirname "${BASH_SOURCE[0]}")/report.py" "$@"\n')
    write(os.path.join(d, "tests/report.py"), REPORT_PY)
    git(d, "init", "-q")
    git(d, "add", "-A")
    git(d, "commit", "-qm", "product")


def make_mutants(d, m):
    """A patch (C1) and a logic range for the stand-in instrumenter."""
    os.makedirs(m, exist_ok=True)
    server = os.path.join(d, "web/server.js")
    text = open(server).read()
    write(server, text.replace("'hello world' : ", "'hello there' : ", 1))
    write(os.path.join(m, "C1.patch"), git(d, "diff"))
    git(d, "checkout", "-q", "--", "web/server.js")
    write(os.path.join(m, "mutants.yaml"),
          "- {id: C1, breaks: R1.a, sees: \"the greeting says 'hello there'\", patch: C1.patch}\n")
    write(os.path.join(m, "logic.yaml"), '- {file: web/server.js, lines: "3-9", examples: [R1.a]}\n')


def make_instrumenter():
    ver = yaml.safe_load(open(os.path.join(G, "settings.yaml")))["mutation"]["instrumenter"]
    inst = os.path.join(HOME, f".cache/bdd-pack/stryker-instrumenter-{ver}/node_modules/@stryker-mutator/instrumenter")
    write(os.path.join(inst, "package.json"),
          '{"name": "@stryker-mutator/instrumenter", "version": "0.0.0-fake", "type": "module"}\n')
    write(os.path.join(inst, "dist/src/index.js"), INSTRUMENTER_JS)


def results(m):
    try:
        return json.load(open(os.path.join(m, "results.json")))
    except (OSError, ValueError):
        return {}


def clean(d):
    return not git(d, "status", "--porcelain", "--untracked-files=no").strip()


def main():
    gitconfig = os.path.join(ROOT, "gitconfig")
    write(gitconfig, "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")
    os.environ["GIT_CONFIG_GLOBAL"] = gitconfig

    dk = projects.Docker()
    try:
        try:
            docker_all(dk)
        except projects.StackError:
            fail("the Docker daemon does not answer: nothing was run")
            return
        if not dk.inspect("image", [IMAGE]):
            print(f"     pulling {IMAGE} (a small public image; the only network this fake uses)")
            try:
                dk("pull", "--quiet", IMAGE, timeout=600)
            except projects.StackError:
                fail(f"{IMAGE} could not be pulled")
                return
        STALE.update(ours_set(dk))
        if STALE:
            print(f"     note: left on the daemon by another run before this one, not touched: {' '.join(sorted(STALE))}")

        d = os.path.join(ROOT, "product")
        make_product(d)
        head = git(d, "rev-parse", "HEAD").strip()
        m = os.path.join(ROOT, "mutants")
        make_mutants(d, m)
        make_instrumenter()

        # 1. The patch mutant in Docker: built from the patched tree, killed.
        rc, out = python([os.path.join(G, "mutate.py"), "patches", m], d)
        r = results(m).get("C1", {})
        c1 = f"{r.get('verdict')} {r.get('built_from', '')}"
        git(d, "apply", os.path.join(m, "C1.patch"))
        _, key = python(["-c", "import sys; sys.path.insert(0, sys.argv[1]); import serve; print(serve.tree_key('.'))", G], d)
        patched_key = key.strip()
        git(d, "checkout", "-q", "--", "web/server.js")
        left = ours(dk)
        if rc == 0 and c1 == f"killed {patched_key}" and patched_key != head and clean(d) and left == "none":
            ok(f"a patch mutant in Docker: the image built again from the patched tree (the app answered its key "
               f"{patched_key[:12]}, not the commit), its test failed on a check: killed; the code put back, nothing left")
        else:
            fail(f"patch mutant: exit {rc}, result '{c1}' (key {patched_key}), ours {left}: {out}")

        # 2. The logic mutant in Docker: the switch mounted and preloaded, its hit recorded inside
        #    the container, killed.
        rc, out = python([os.path.join(G, "mutate.py"), "logic", m], d)
        r = results(m).get("L0", {})
        l0 = f"{r.get('verdict')} {'hit' if r.get('hit') else 'no-hit'} | {r.get('detail', '')}"
        left = ours(dk)
        if (rc == 0 and l0.startswith("killed hit |") and "logic: 1 mutants, 1 run" in out
                and "did not take the switch" not in out and clean(d) and left == "none"):
            ok("a logic mutant in Docker: the switch reached the container (control read-only, out writable, "
               "NODE_OPTIONS by container path), its mutated code ran there and recorded its hit, its test killed "
               "it; the code put back, nothing left")
        else:
            fail(f"logic mutant: exit {rc}, L0 '{l0}', ours {left}: {out}")

        # 3. The same, with a start that does not pass the gates' override: the switch cannot
        #    reach the container, and the step says so instead of judging.
        write(os.path.join(d, "ops/start.sh"), '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml up -d --no-build\n')
        git(d, "commit", "-qam", "a start without the override")
        rc, out = python([os.path.join(G, "mutate.py"), "logic", m], d)
        r = results(m).get("L0", {})
        l0 = f"{r.get('verdict')} | {r.get('detail', '')}"
        left = ours(dk)
        if l0.startswith("does not start |") and "not started with the gates' override" in out and left == "none":
            ok("a start without the gates' override: the switch is not in the container, so no logic mutant is "
               "judged (does not start), nothing left")
        else:
            fail(f"logic without the override: exit {rc}, L0 '{l0}', ours {left}: {out}")
        git(d, "revert", "--no-edit", "HEAD")

        # 4. The switch's mounts as Docker has them, the app started as the logic stage starts it.
        rc, out = python(["-c", SWITCH_MOUNTS, G], d)
        left = ours(dk)
        if (rc == 0 and "override problems: none" in out
                and "web: control RW=False out RW=True write-control=refused write-out=ok" in out
                and "api: control RW=False out RW=True write-control=refused write-out=ok" in out
                and "loaded: 2 control intact: True" in out and left == "none"):
            ok("the switch in two Node containers: control mounted read-only (a write refused), out writable, "
               "each process reporting apart (two loaded reports, both process 1)")
        else:
            fail(f"the switch's mounts: exit {rc}, ours {left}: {out}")

        # 5. An image not built from this tree: an image this run builds itself, apart from the
        #    gates (an old revision built in, a label and a name of this run's own), and a build
        #    that skips: the start is refused, no test runs on it. The image is removed by its
        #    exact name after.
        token = secrets.token_hex(5)
        tag = f"bdd-fake-stale-web:{token}"
        if dk.inspect("image", [tag]):
            raise SystemExit(f"{tag} is there already: not this run's")
        dk("build", "--quiet", "--build-arg", "BDD_REVISION=" + "1" * 40, "--label", f"bdd.fake.stale={token}",
           "-t", tag, os.path.join(d, "web"), timeout=600)
        try:
            compose = open(os.path.join(d, "compose.yaml")).read()
            top = compose.partition("  web:\n")[0]
            write(os.path.join(d, "compose.yaml"),
                  top + f"  web:\n    image: {tag}\n    ports: [\"127.0.0.1::8000\"]\n    restart: unless-stopped\n"
                  + f"  api:\n    image: {tag}\n    restart: unless-stopped\n")
            write(os.path.join(d, "ops/build.sh"), '#!/usr/bin/env bash\necho "the image is there: not built"\n')
            git(d, "commit", "-qam", "a build that skips; the image of before")
            rc, out = python(["-c", STALE_START, G], d)
            left = ours(dk)
            if (any(l.startswith("refused: ") and "answers 200 '1111111111" in l for l in out.splitlines())
                    and "the running image was not built from this tree" in out
                    and "STARTED" not in out and left == "none"):
                ok("an image not built from this tree (a build that skips, an image of before): the start is "
                   "refused; no test runs on it; nothing left")
            else:
                fail(f"stale image (real): exit {rc}, ours {left}: {out}")
        finally:
            got = dk.inspect("image", [tag])
            if got and dk.labels(got[0]).get("bdd.fake.stale") == token:
                dk("image", "rm", "--no-prune", got[0]["Id"])  # this run's own image: its id, read back with its label

        # 6. A first failure on the harness, with the runner's stop notice: not a kill and not
        #    "not judged"; the second run, without the flag, decides (here: killed on a check).
        rc, out = python(["-c", HARNESS_FIRST, G], d)
        if rc == 0 and "VERDICT killed CALLS [True, False]" in out and "CRASH not judged" in out:
            ok("a first failure on the harness, the runner's stop notice beside it: run again without the "
               "flag, killed on a check by the second run; a worker's crash quoting the notice is not judged")
        else:
            fail(f"harness first: exit {rc}: {out}")

        # Afterwards: nothing of ours left.
        left = ours(dk)
        if left == "none" and not dk.inspect("image", [tag]):
            ok("nothing of this run is left on the daemon")
        else:
            fail(f"left: {left}, {tag} {'there' if dk.inspect('image', [tag]) else ''}")
    finally:
        dk.close()


if __name__ == "__main__":
    main()
    print(f"== {fails} failed")
    sys.exit(1 if fails else 0)
