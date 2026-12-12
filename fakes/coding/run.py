"""Coding sprints on the real foundation (plan step 8), inside fakes/run's wall, against the stand-in
for Docker (fakes/lib/docker-shim.py): the products are folders in $FAKE_ROOT, their "containers"
processes the shim starts, its world a JSON file.

  - a product with services never meets a blank page: a missing start, a failed start, a bad seed
    (reset) and a failed stop each fail the red check, by name; an older product without its app
    still meets the blank page;
  - the red check tells a check from the rest: a test failing on the harness, a server error, a
    runner that reports an error or exits otherwise, an app not well after the tests;
  - a broken base with a working branch fails the foundation check (launch.py base, and
    bdd-sprint-ship's base_check node as Archon runs it); a base without docs/pack/foundation.json
    fails it; a working base passes it, in a checkout apart that is removed after;
  - a stale image is never tested: an image not built from this tree fails the start; a changed
    tree gets a key of its own, which the app it builds answers.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

DS = f"{FAKE_ROOT}/docker-state.json"
REC = f"{FAKE_ROOT}/projects"
for name, shim, state in (("docker", "docker-shim.py", DS),):
    write(f"{FAKE_ROOT}/bin/{name}", f'''#!/usr/bin/python3
import os, sys
os.execv("/usr/bin/python3", ["/usr/bin/python3", {os.path.join(FAKES, "lib", shim)!r}, "--state", {state!r}, *sys.argv[1:]])
''', mode=0o755)
os.environ["PATH"] = f"{FAKE_ROOT}/bin:{os.environ['PATH']}"
os.environ["GIT_CONFIG_GLOBAL"] = f"{FAKE_ROOT}/gitconfig"
write(os.environ["GIT_CONFIG_GLOBAL"], "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")


def left():
    """What the shim still holds of the gates' projects, "empty" when nothing."""
    try:
        st = jload(DS)
    except OSError:
        return "empty"
    out = {}
    for kind in ("containers", "networks", "volumes", "images"):
        for k, o in st.get(kind, {}).items():
            lab = o.get("labels") or o.get("Labels") or {}
            if lab.get("com.docker.compose.project", "").startswith(("bdd-gate", "bdd-launch")):
                out.setdefault(kind, []).append(o.get("Name") or k[:12])
    return json.dumps(out, sort_keys=True) if out else "empty"


def records():
    """The project records left."""
    try:
        return sum(1 for f in os.listdir(REC) if f.endswith(".json"))
    except OSError:
        return 0


APP = '''version: 2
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
'''
COMPOSE = '''{"services": {
   "web": {"build": {"context": ".", "args": ["BDD_REVISION"]}, "ports": ["127.0.0.1::8000"], "restart": "unless-stopped", "x-fake": {"role": "web"}},
   "db": {"image": "fake/db", "volumes": ["data:/data"], "restart": "unless-stopped", "healthcheck": {"test": ["CMD", "true"]}, "x-fake": {"role": "db"}}},
 "volumes": {"data": {}}}
'''
COMPOSE_CMD = 'docker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE"'
REPORT = r'''import json, os, subprocess, sys, urllib.request
base, out = os.environ["BASE_URL"], os.environ["PLAYWRIGHT_JSON_OUTPUT_FILE"]
here = os.path.dirname(os.path.abspath(__file__))
case = json.load(open(os.path.join(here, "case.json"))) if os.path.isfile(os.path.join(here, "case.json")) else {}
def reset():
    """This fake's own arrange step before each test (one way a test may set up its data): the
    app's reset of the copy under test, from app.cwd, with the environment the gates gave;
    nothing when NAME is not set. Its failure is the test's."""
    if "NAME" not in os.environ:
        return None
    if case.get("break_reset"):
        open(os.path.join(here, "..", "ops", ".broken"), "w").close()
    p = subprocess.run(["bash", "-euo", "pipefail", "ops/reset.sh"], cwd=os.path.dirname(here),
                       capture_output=True, text=True)
    return None if p.returncode == 0 else f"Error: Command failed: bash ops/reset.sh\n{p.stderr[-200:]}"
def spec(title, error=None, file="home.spec.js"):
    res = [] if "--list" in sys.argv else [{"duration": 10, "errors": [{"message": error}] if error else []}]
    return {"title": title, "file": file, "line": 1 + len(title) % 7, "tags": [],
            "tests": [{"status": "unexpected" if error else "expected", "results": res}]}
# As Playwright does: a positional argument is a pattern for the test files' paths; --grep's value is not one.
args, positional = sys.argv[1:], []
while args:
    a = args.pop(0)
    if a == "--grep":
        args = args[1:]
    elif not a.startswith("-"):
        positional.append(a)
with open(os.path.join(os.environ.get("TMPDIR", "/tmp"), "runner-args.jsonl"), "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
def chosen(file):
    import re
    return not positional or any(re.search(p, os.path.join(here, file)) for p in positional)
# As Playwright does: a run writes its output folder, by default under tests/ (test-results).
outdir = next((a[len("--output="):] for a in sys.argv if a.startswith("--output=")), os.path.join(here, "test-results"))
if "--list" not in sys.argv:
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, ".last-run.json"), "w").write('{"status": "done"}\n')
specs = []
if case.get("no_default"):
    pass  # only the tests case.json lists (a foundation's placeholder test, say)
elif "--list" in sys.argv:
    specs.append(spec("the home page shows the feature @R1.a"))
else:
    err = reset()
    try:
        body = urllib.request.urlopen(base + "/", timeout=5).read().decode()
        err = err or (None if "feature-built" in body else (
            "Error: expect(locator).toContainText(expected)\nExpected substring: \"feature-built\"\nReceived string: " + json.dumps(body[:80])))
    except OSError as e:
        err = err or f"Error: page.goto: net::ERR_CONNECTION_REFUSED at {base}/ ({e})"
    specs.append(spec("the home page shows the feature @R1.a", err))
for t in case.get("tests", []):
    if chosen(t.get("file", "home.spec.js")):
        specs.append(spec(t["title"], None if "--list" in sys.argv else (reset() or t.get("error")), t.get("file", "home.spec.js")))
if case.get("break") and "--list" not in sys.argv:
    urllib.request.urlopen(base + "/__fake/break", timeout=5).read()
json.dump({"suites": [{"title": "home.spec.js", "file": "home.spec.js", "specs": specs, "suites": []}],
           "errors": [{"message": m} for m in case.get("errors", [])]}, open(out, "w"))
failed = any(s["tests"][0]["status"] == "unexpected" for s in specs)
sys.exit(case.get("exit", 1 if failed else 0))
'''


def g(d, *args):
    """git in the product (the global config of this scenario); stops the scenario on a failure."""
    return must(["git", *args], cwd=d)


def mk(name):
    """A product with a foundation (app.yaml version 2, docs/pack/foundation.json): web and db through
    Compose; its UI test runner (tests/run.sh) checks that / holds "feature-built", and does what
    tests/case.json says besides (more tests failing with a given message, errors of the run, an
    exit status, breaking the app's dependency before it reports; with `no_default`, only those
    tests)."""
    d = f"{FAKE_ROOT}/p/{name}"
    write(f"{d}/docs/architecture/app.yaml", APP)
    write(f"{d}/compose.yaml", COMPOSE)
    write(f"{d}/ops/build.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} build\n")
    write(f"{d}/ops/start.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} up -d\n")
    write(f"{d}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down -v\n")
    for c in ("dirty", "fingerprint"):
        write(f"{d}/ops/{c}.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} exec -T db {c}\n")
    # The tests' own reset breaks it (case.json break_reset) by leaving ops/.broken: the gates'
    # reset before passes, the one the test runs fails.
    write(f"{d}/ops/reset.sh", f"#!/usr/bin/env bash\n[ ! -e ops/.broken ] || {{ echo 'reset: broken' >&2; exit 5; }}\n"
                               f"{COMPOSE_CMD} exec -T db reset\n")
    write(f"{d}/docs/pack/foundation.json", '{"version": 1}\n')
    write(f"{d}/docs/requirements/home.yaml", "rules:\n  - id: R1\n    examples:\n      - id: R1.a\n      - id: R1.b\n")
    write(f"{d}/tests/run.sh", '#!/usr/bin/env bash\npython3 "$(dirname "${BASH_SOURCE[0]}")/report.py" "$@"\n')
    write(f"{d}/tests/report.py", REPORT)
    g(d, "init", "-q")
    g(d, "add", "-A")
    g(d, "commit", "-qm", f"product {name}")
    return d


def red(d, *titles):
    """The red check of exactly the listed titles, on the tree at d: its problems, or "red: pass"."""
    return run(["python3", "-", G, *titles], cwd=d, merge=True, input='''import sys
sys.path.insert(0, sys.argv[1])
import tests
problems = []
tests.red(problems, {("home.spec.js", t) for t in sys.argv[2:]})
print("\\n".join(problems) if problems else "red: pass")
''').out.rstrip("\n")


def reset_calls():
    try:
        return [c for c in jload(DS)["calls"] if c[:1] == ["compose"] and c[-3:] == ["-T", "db", "reset"]]
    except (OSError, ValueError, KeyError):
        return []


def resets():
    return len(reset_calls())


def project_of(call):
    return call[call.index("-p") + 1] if "-p" in call[:-1] else None


T1 = "the home page shows the feature @R1.a"

# 1. The working foundation: the new test fails on a check there; red passes; nothing is left.
d = mk("good")
r0 = resets()
out = red(d, T1)
two = reset_calls()[r0:]
if (out == "red: pass" and len(two) == 2 and len({project_of(c) for c in two}) == 1
        and str(project_of(two[0])).startswith("bdd-gate") and left() == "empty" and records() == 0):
    ok("a working foundation: the new test fails on a check against the real app (web and db up, reset by the "
       "gates and again by the test's own setup, on the gates' copy); nothing is left")
else:
    fail(f"red on the working foundation: {out}; resets {two}; left {left()}, records {records()}")
st = must(["git", "status", "--porcelain", "--untracked-files=all"], cwd=d)
if st == "" and not os.path.exists(f"{d}/tests/test-results"):
    ok("the gates' runs write the runner's output outside the checkout: nothing new under tests/")
else:
    fail(f"the runner's output in the checkout: {st!r}")
d = mk("badtestreset")
write(f"{d}/tests/case.json", '{"break_reset": true}\n')
g(d, "add", "-A")
g(d, "commit", "-qm", "the test's own reset fails")
out = red(d, T1)
if f"'{T1}' fails on its own code" in out and "red: pass" not in out and left() == "empty":
    ok("a test whose own reset fails fails on its own code: never judged red")
else:
    fail(f"the test's own reset fails: {out}; left {left()}")

# 2. A product with services never meets a blank page: each failure of its app fails red, by name.
d = mk("nostart")
g(d, "rm", "-q", "ops/start.sh")
g(d, "commit", "-qm", "no start")
out = red(d, T1)
if ("the app failed at its start" in out and "ops/start.sh, the file the app's start runs, is not in the tree" in out
        and "red: pass" not in out and left() == "empty"):
    ok("a foundation whose start script is missing: red fails at the start (no blank page)")
else:
    fail(f"missing start: {out}")
d = mk("badstart")
write(f"{d}/ops/start.sh", "#!/usr/bin/env bash\necho broken >&2\nexit 3\n")
out = red(d, T1)
if "the app failed at its start, so no test is judged red on it: the app's start failed (exit 3)" in out and left() == "empty" and records() == 0:
    ok("a foundation whose start fails: red fails at the start; its project removed by label")
else:
    fail(f"failed start: {out}; left {left()}")
d = mk("badseed")
write(f"{d}/ops/reset.sh", '#!/usr/bin/env bash\necho "seed: no such table" >&2\nexit 4\n')
out = red(d, T1)
if "the app failed at its reset (the seed)" in out and "exit 4" in out and left() == "empty":
    ok("a foundation whose seed (reset) fails: red fails at the reset")
else:
    fail(f"bad seed: {out}; left {left()}")
d = mk("badstop")
write(f"{d}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down\n")
out = red(d, T1)
if "the app failed at its stop" in out and "the app's stop left {'volume'" in out and left() == "empty" and records() == 0:
    ok("a foundation whose stop leaves a volume: red fails at the stop (the volume still removed by its label)")
else:
    fail(f"failed stop: {out}; left {left()}")
d = mk("nofolder")
g(d, "rm", "-q", "docs/architecture/app.yaml")
g(d, "commit", "-qm", "app.yaml gone")
out = red(d, T1)
if "the app failed at its start, so no test is judged red on it: docs/architecture/app.yaml gives no app of version 2, and the product has a foundation" in out:
    ok("a product with docs/pack/foundation.json and no app in app.yaml: red fails (never a blank page)")
else:
    fail(f"foundation without app: {out}")
d = mk("badapp")
write(f"{d}/docs/architecture/app.yaml", 'version: 2\napp: "not a mapping"\n')
g(d, "rm", "-q", "docs/pack/foundation.json")
g(d, "commit", "-qam", "a broken app.yaml")
out = red(d, T1)
if "the app failed at its start, so no test is judged red on it: docs/architecture/app.yaml gives no app of version 2" in out:
    ok("an app.yaml of version 2 whose app is no mapping (and no docs/pack/foundation.json): red fails, never a blank page")
else:
    fail(f"malformed v2: {out}")
# An older product (app.yaml version 1) whose app folder is not there yet still meets the blank page.
d = mk("legacy")
write(f"{d}/docs/architecture/app.yaml", 'app:\n  cwd: app\n  start: "python3 -m http.server $PORT --bind 127.0.0.1"\n  ready: /\n')
g(d, "rm", "-q", "docs/pack/foundation.json")
g(d, "add", "-A")
g(d, "commit", "-qm", "legacy")
out = red(d, T1)
if out == "red: pass":
    ok("an older product (version 1, no foundation) without its app folder: the blank page, red passes on a check")
else:
    fail(f"legacy blank: {out}")

# 3. A check told from the rest.
d = mk("mixed")
write(f"{d}/tests/case.json", r'''{"tests": [
  {"title": "the list loads @R1.b", "error": "Error: expect(locator).toBeVisible() failed\n  page.goto: net::ERR_CONNECTION_REFUSED at http://127.0.0.1/"},
  {"title": "the server answers @R1.b", "error": "Error: expect(received).toBe(expected)\nExpected: 200\nReceived: 503"},
  {"title": "the helper works @R1.b", "error": "TypeError: Cannot read properties of undefined (reading 'x')"},
  {"title": "the button works @R1.b", "error": "locator.click: Timeout 5000ms exceeded.\nCall log:\n  - waiting for getByRole('button', { name: 'Save' })"}]}
''')
g(d, "add", "-A")
g(d, "commit", "-qm", "mixed")
out = red(d, T1, "the list loads @R1.b", "the server answers @R1.b", "the helper works @R1.b", "the button works @R1.b")
if ("'the list loads @R1.b' fails on the harness" in out and "'the server answers @R1.b' fails on a server error" in out
        and "'the helper works @R1.b' fails on its own code" in out and "'the button works @R1.b' fails on an action that found nothing" in out
        and T1 not in out and len(out.split("\n")) == 4):
    ok("a mixed run: the assertion failure counts as red; an assertion with a refused connection is the harness's, a 503 a server error, a TypeError the test's own code, a click that found nothing no assertion")
else:
    fail(f"mixed failures: {out}")
write(f"{d}/tests/case.json", '{"errors": ["Error: globalSetup failed: the seed user could not sign in"]}\n')
out = red(d, T1)
if "the runner reported an error besides the tests' own: Error: globalSetup failed" in out:
    ok("a run whose runner reports an error of its own: no test is judged red, though one failed on a check")
else:
    fail(f"runner error: {out}")
write(f"{d}/tests/case.json", '{"exit": 2}\n')
out = red(d, T1)
ok("a runner that exits other than 0 or 1: no test is judged red") if "the runner exited 2" in out else fail(f"runner exit: {out}")
write(f"{d}/tests/case.json", '{"break": true}\n')
out = red(d, T1)
if "the app was not well after the tests (/__bdd/ready answers 503)" in out and left() == "empty":
    ok("a dependency that broke while the tests ran: the app is not well after them, no failure is judged red")
else:
    fail(f"dependency: {out}")
os.remove(f"{d}/tests/case.json")

# 4. The foundation check on the pinned base, in a checkout apart.
d = mk("based")
good_base = g(d, "rev-parse", "HEAD").strip()
write(f"{d}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down\n")
g(d, "commit", "-qam", "a broken stop")
broken_base = g(d, "rev-parse", "HEAD").strip()
g(d, "checkout", "-q", "-b", "sprint")
g(d, "checkout", "-q", good_base, "--", "ops/stop.sh")
g(d, "commit", "-qm", "the branch repairs it")


def worktrees(dd):
    return sum(1 for l in run(["git", "worktree", "list", "--porcelain"], cwd=dd).out.split("\n") if l.startswith("worktree "))


def launch(dd, *args):
    r_ = run(["python3", f"{G}/launch.py", *args], cwd=dd, merge=True)
    r_.out = r_.out.rstrip("\n")
    return r_


r = launch(d, "local")
r2 = launch(d, "base", "--base", broken_base, "--record", f"{FAKE_ROOT}/base.rec")
if (r.rc == 0 and r2.rc == 1 and "base: launch local: FAIL at B: stopped by its stop" in r2.out
        and "launch base: FAIL: the base is not a working foundation" in r2.out and not os.path.exists(f"{FAKE_ROOT}/base.rec")
        and worktrees(d) == 1 and left() == "empty" and records() == 0):
    ok("a broken base with a working branch: the branch passes launch local, the foundation check on the base fails; its checkout and projects are gone")
else:
    fail(f"broken base: {r.rc}/{r2.rc}, worktrees {worktrees(d)}, left {left()}: {r2.out}")
r = launch(d, "base", "--base", good_base, "--record", f"{FAKE_ROOT}/base.rec")
if (r.rc == 0 and f"launch base: pass ({good_base})" in r.out and read(f"{FAKE_ROOT}/base.rec", "").rstrip("\n") == good_base
        and f"base: ok   A: revision: {good_base[:12]}" in r.out and worktrees(d) == 1 and left() == "empty"):
    ok("a working base: the launch check passes on exactly that commit, the pinned base is recorded, the checkout removed")
else:
    fail(f"good base: {r.rc}, worktrees {worktrees(d)}: {r.out}")
d2 = mk("unfounded")
g(d2, "rm", "-q", "docs/pack/foundation.json")
g(d2, "commit", "-qm", "no foundation record")
r = launch(d2, "base", "--base", "HEAD")
if r.rc == 1 and "has no docs/pack/foundation.json" in r.out and left() == "empty":
    ok("a base without docs/pack/foundation.json fails the foundation check before anything starts")
else:
    fail(f"unfounded base: {r.rc} {r.out}")

# 4b. bdd-sprint-ship's base_check node, its body as Archon runs it ($PACK_DIR the pack,
#     $ARTIFACTS_DIR the run's, $take.output.base the commit the sprint was cut from), in the
#     sprint's checkout: cut from main (the commit the sprint is pinned to), the sprint's files
#     written. Main broken and the working tree repaired: the tree passes launch local, the node
#     fails (it checks the base apart). Main repaired: it passes and records the base.
must(["python3", "-", f"{PACK}/bdd-sprint-ship/bdd-sprint-ship.yaml", "base_check", f"{FAKE_ROOT}/foundation_check.sh"], input='''import sys, yaml
wf = yaml.safe_load(open(sys.argv[1]))
body = next(n for n in wf["nodes"] if n.get("id") == sys.argv[2])["bash"]
open(sys.argv[3], "w").write(body.replace("$take.output.base", '"$(git rev-parse --verify main)"'))
''')


def base_check(dd, art):
    """The node's bash, as Archon runs it."""
    r_ = run(["bash", f"{FAKE_ROOT}/foundation_check.sh"], cwd=dd, merge=True, extra_env={"PACK_DIR": PACK, "ARTIFACTS_DIR": art})
    r_.out = r_.out.rstrip("\n")
    return r_


def quality(dd):
    """The quality files a coding sprint's tree holds."""
    write(f"{dd}/docs/architecture/code.yaml", "area: code\ndecisions: []\nlint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
    write(f"{dd}/docs/architecture/tests.yaml", "area: tests\ndecisions: []\n")
    write(f"{dd}/.alint.yml", "version: 1\n")
    write(f"{dd}/.lintrc", "rules: none\n")


art = f"{FAKE_ROOT}/art-broken"
write(f"{art}/base/docs/architecture/app.yaml", "version: 2\n")
g(d, "checkout", "-q", "main")
quality(d)
g(d, "add", "-A")
g(d, "commit", "-qm", "quality files")
g(d, "checkout", "-q", "-b", "sprint2")
g(d, "checkout", "-q", good_base, "--", "ops/stop.sh")
g(d, "reset", "-q")
r = launch(d, "local")
if r.rc == 0 and run(["git", "status", "--porcelain", "ops/stop.sh"], cwd=d).out.strip():
    ok("the sprint's working tree (its deltas, not committed) passes launch local")
else:
    fail(f"the working tree: {r.rc} {r.out}")
r = base_check(d, art)
if (r.rc != 0 and "the quality files are here" in r.out and "launch base: FAIL: the base is not a working foundation" in r.out
        and not os.path.exists(f"{art}/pinned-base") and worktrees(d) == 1 and left() == "empty" and records() == 0):
    ok("the base_check node in a sprint whose base (main) is broken and whose branch works: fails, records no base, leaves nothing")
else:
    fail(f"base_check node on a broken base: {r.rc}, worktrees {worktrees(d)}, left {left()}: {r.out}")
g(d, "checkout", "-q", "--", "ops/stop.sh")
g(d, "checkout", "-q", "main")
g(d, "checkout", "-q", good_base, "--", "ops/stop.sh")
g(d, "commit", "-qam", "main repaired")
g(d, "checkout", "-q", "-b", "sprint3")
art = f"{FAKE_ROOT}/art-good"
write(f"{art}/base/docs/architecture/app.yaml", "version: 2\n")
main_now = g(d, "rev-parse", "main").strip()
r = base_check(d, art)
pinned = read(f"{art}/pinned-base", "").rstrip("\n")
if (r.rc == 0 and pinned == main_now and "base: launch local: pass" in r.out and "Tailscale" not in r.out
        and worktrees(d) == 1 and left() == "empty" and records() == 0):
    ok("the base_check node on a working base: the launch check passes there, nothing through Tailscale, the base is recorded")
else:
    fail(f"base_check node on a good base: {r.rc}, base {pinned} vs {main_now}: {r.out}")
os.remove(f"{d}/.lintrc")
r = base_check(d, art)
if r.rc != 0 and "the quality files are missing: .lintrc" in r.out and "pinned base" not in r.out:
    ok("the base_check node without a quality file: fails before the base is checked")
else:
    fail(f"missing quality file: {r.rc} {r.out}")
g(d, "checkout", "-q", "--", ".lintrc")

# 5. A stale image is never tested; a changed tree gets a key of its own.
d = mk("stale")
head = g(d, "rev-parse", "HEAD").strip()
st = jload(DS)
st["images"]["sha256:" + "ab" * 32] = {"Id": "sha256:" + "ab" * 32, "RepoTags": ["fake/web:stale"], "Labels": {}, "revision": "1" * 40}
write(DS, json.dumps(st, indent=1))
c = jload(f"{d}/compose.yaml")
c["services"]["web"] = {"image": "fake/web:stale", "ports": ["127.0.0.1::8000"], "restart": "unless-stopped", "x-fake": {"role": "web"}}
write(f"{d}/compose.yaml", json.dumps(c))
write(f"{d}/ops/build.sh", '#!/usr/bin/env bash\necho "the image is there already: not built"\n')
g(d, "commit", "-qam", "a build that skips")
out = red(d, T1)
if "the app failed at its start" in out and "the running image was not built from this tree" in out and left() == "empty":
    ok("an image not built from this tree (a build that skips, an image left from before): the start fails, no test runs on it")
else:
    fail(f"stale image: {out}; left {left()}")
st = jload(DS)
st["images"].pop("sha256:" + "ab" * 32, None)
write(DS, json.dumps(st, indent=1))
d = mk("keyed")
head = g(d, "rev-parse", "HEAD").strip()
with open(f"{d}/ops/lib.js", "a") as fh:
    fh.write("// a mutant's change\n")
r = run(["python3", "-", G], cwd=d, merge=True, input='''import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
key = serve.tree_key(".")
with serve.App(serve.spec("app"), strict_stop=True) as a:
    got = urllib.request.urlopen(a.url + "/__bdd/revision", timeout=5).read().decode()
    print("key", key, "answered", got, "revision", a.revision)
''')
out = r.out.rstrip("\n")
key = next((l.split()[1] for l in out.split("\n") if l.startswith("key") and len(l.split()) > 1), "")
if r.rc == 0 and key and key != head and f"answered {key} revision {key}" in out and left() == "empty":
    ok("a changed tree (a new file not committed): the build gets its own key, not the commit, and the running app answers it")
else:
    fail(f"tree key: {r.rc}: {out} (head {head})")
os.remove(f"{d}/ops/lib.js")
clean = run(["python3", "-c", 'import sys; sys.path.insert(0, sys.argv[1]); import serve; print(serve.tree_key("."))', G], cwd=d).out.rstrip("\n")
ok("the tree exactly at its commit: the key is the commit") if clean == head else fail(f"clean key: {clean} != {head}")

# 7. The foundation's one test, of its placeholder page (rc.17, F): it names no example. A
#    foundation's static step accepts it; a feature sprint's refuses it, saying the first sprint's
#    tests remove it; once the tests' commit removed it, static and the history pass with no line
#    in tests/changes.md.
PH = "the home page shows Coming soon"
SPEC_LINES = "import { test, expect } from '@playwright/test';\n\n" + "".join(
    f"test('step {i}', async ({{ page }}) => {{\n  await page.goto('/');\n}});\n" for i in range(4))


def static(dd, *args):
    r_ = run(["python3", f"{G}/tests.py", "static", *args], cwd=dd, merge=True)
    r_.out = r_.out.rstrip("\n")
    return r_


d = mk("placeholder")
g(d, "rm", "-q", "docs/requirements/home.yaml")
write(f"{d}/tests/case.json", json.dumps({"no_default": True, "tests": [{"title": PH}]}) + "\n")
write(f"{d}/tests/home.spec.js", SPEC_LINES.replace("step 0", PH))
g(d, "add", "-A")
g(d, "commit", "-qm", "the foundation's placeholder test")
r = static(d, "--foundation")
ok("static --foundation: the placeholder's one test, which names no example, is accepted") if r.rc == 0 and "tests static: pass" in r.out \
    else fail(f"static --foundation: rc {r.rc} {r.out}")
r = static(d)
if (r.rc == 1 and f"'{PH}' names no example (@R<n>.<x>); a foundation's placeholder test is removed by the first feature "
        "sprint's tests (tests-format.md, \"The foundation's test\")" in r.out):
    ok("plain static (a feature sprint) refuses a test with no example, and says the first sprint's tests remove the placeholder's")
else:
    fail(f"plain static on the placeholder test: rc {r.rc} {r.out}")
write(f"{d}/tests/case.json", json.dumps({"no_default": True, "tests": [{"title": PH}, {"title": "a feature @R1.a"}]}) + "\n")
r = static(d, "--foundation")
if r.rc == 1 and "'a feature @R1.a' names R1.a, no such browser-checked example" in r.out and "names no example" not in r.out:
    ok("static --foundation still refuses a test that names an example (a foundation has none)")
else:
    fail(f"static --foundation with an example: rc {r.rc} {r.out}")
g(d, "checkout", "-q", "--", "tests/case.json")
founded = g(d, "rev-parse", "HEAD").strip()
g(d, "checkout", "-q", "-b", "sprint")
write(f"{d}/docs/requirements/home.yaml", "rules:\n  - id: R1\n    examples:\n      - id: R1.a\n")
g(d, "add", "-A")
g(d, "commit", "-qm", "requirements")
g(d, "rm", "-q", "tests/case.json")
write(f"{d}/tests/home.spec.js", SPEC_LINES.replace("step 0", T1))
g(d, "add", "-A")
g(d, "commit", "-qm", "tests: the feature's, the placeholder's removed")
write(f"{d}/src/home.txt", "the feature\n")
g(d, "add", "-A")
g(d, "commit", "-qm", "code")
SP = copy_pack(f"{FAKE_ROOT}/pack-history")  # the requirements' own gate stood in: their form is not this case
write(f"{SP}/.shared/gates/requirements.py", 'print("requirements: stand-in, pass")\n')
r = static(d)
h = run(["python3", f"{SP}/.shared/gates/tests.py", "history"], cwd=d, merge=True, extra_env={"BASE": founded})
if (r.rc == 0 and h.rc == 0 and "history: requirements and tests before code at" in h.out and "0 changed after it" in h.out
        and not os.path.exists(f"{d}/tests/changes.md") and left() == "empty"):
    ok("the first sprint's tests' commit removed the placeholder's test: static and the history pass, no tests/changes.md line")
else:
    fail(f"after the placeholder's test is removed: static rc {r.rc} {r.out} | history rc {h.rc} {h.out}")

# 7b. The pack's own records after the code started (rc.18, A; S17-2's merge, run 44ecc896): the
#     ship's seal commits the frozen record alone, and the history passes. An answer that changes
#     no text (rc.18, B) commits its log, the order and the record: the history holds it to a
#     `requirements:` line, which the amendment now writes.
RECORD = "docs/pack/frozen.json"


def history_at(dd):
    return run(["python3", f"{SP}/.shared/gates/tests.py", "history"], cwd=dd, merge=True, extra_env={"BASE": founded})


def commit_all(dd, msg):
    g(dd, "add", "-A")
    g(dd, "commit", "-qm", msg)
    return g(dd, "rev-parse", "HEAD").strip(), g(dd, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").split()


rec = run(["python3", f"{G}/frozen.py", "record"], cwd=d, merge=True)
seal, touched = commit_all(d, "seal")
h = history_at(d)
if rec.rc == 0 and touched == [RECORD] and h.rc == 0 and "history: requirements and tests before code at" in h.out:
    ok(f"the seal's commit changes only {RECORD} after the code: the history passes")
else:
    fail(f"the seal's commit after the code: record rc {rec.rc} {rec.out} | touched {touched} | history rc {h.rc} {h.out}")

g(d, "checkout", "-q", "-b", "answer", seal)
write(f"{d}/docs/requirements/home.owner.md", "# The answers\n\n## Round 2\n\nQ1: none, keep it as it is.\n")
write(f"{d}/docs/order.yaml", "order: 1\nrevision: 2\n")
must(["python3", f"{G}/frozen.py", "record"], cwd=d)
answer, touched = commit_all(d, "clarification")
h = history_at(d)
noted = h.rc == 1 and answer[:8] in h.out and "tests/changes.md has no 'requirements:' line" in h.out
write(f"{d}/tests/changes.md", "requirements: the answer in round 2 of this delivery changed docs/requirements/home.owner.md\n")
commit_all(d, "the answer's line")
h2 = history_at(d)
if noted and h2.rc == 0:
    ok("an answer that changes no text (its log, the order, the record) needs its `requirements:` line, and passes with it")
else:
    fail(f"an answer that changes no text: touched {touched} | without the line rc {h.rc} {h.out} | with it rc {h2.rc} {h2.out}")

# Not the whole of docs/: a requirement changed after the code still needs its line, and the
# message names the commit and the path.
g(d, "checkout", "-q", "-b", "late", seal)
write(f"{d}/docs/requirements/home.yaml", "rules:\n  - id: R1\n    examples:\n      - id: R1.a\n# changed late\n")
late, _ = commit_all(d, "a requirement changed after the code")
h = history_at(d)
named = h.rc == 1 and f"changed after the code started ({late[:8]}: docs/requirements/home.yaml)" in h.out
write(f"{d}/tests/changes.md", "requirements: the owner's answer changed R1\n")
commit_all(d, "its line")
h2 = history_at(d)
if named and h2.rc == 0:
    ok("a requirement changed after the code fails the history, which names the commit and the path; with its line it passes")
else:
    fail(f"a requirement changed after the code: without the line rc {h.rc} {h.out} | with it rc {h2.rc} {h2.out}")

# The pack's foundation record changed by hand after the code, the frozen record made again with it:
# a named file of the frozen set, so the history holds it (step 1 of kind() before step 2).
g(d, "checkout", "-q", "-b", "foundation-late", seal)
write(f"{d}/docs/pack/foundation.json", '{"version": 2}\n')
must(["python3", f"{G}/frozen.py", "record"], cwd=d)
late, _ = commit_all(d, "the foundation's record and the frozen record")
h = history_at(d)
if h.rc == 1 and f"({late[:8]}: docs/pack/foundation.json)" in h.out:
    ok("docs/pack/foundation.json changed after the code, with the record made again: the history fails, naming it alone")
else:
    fail(f"docs/pack/foundation.json changed after the code: history rc {h.rc} {h.out}")

# The order unseals docs/pack/deploy.json (an order that lists it with `unseal`): the record of the
# pack is still the frozen set's, so a late change to it and the record fails the history.
g(d, "checkout", "-q", "-b", "deploy-late", seal)
write(f"{d}/docs/pack/deploy.json", '{"url": "https://late.example"}\n')
must(["python3", f"{G}/frozen.py", "record"], cwd=d)
late, _ = commit_all(d, "the deployment record and the frozen record")
write(f"{d}/docs/order.yaml", "order: 1\nfiles:\n  - {path: docs/pack/deploy.json, unseal: A7}\n")
h = history_at(d)
os.remove(f"{d}/docs/order.yaml")
if h.rc == 1 and f"({late[:8]}: docs/pack/deploy.json)" in h.out:
    ok("docs/pack/deploy.json changed after the code while the order lists it as unsealed: the history fails, naming it")
else:
    fail(f"an unsealed docs/pack/deploy.json changed after the code: history rc {h.rc} {h.out}")
g(d, "checkout", "-q", "sprint")

# 8. rc.23: validate.sh's tests mode, as the tests writer and the pack run it. The lint command of
#    code.yaml runs after the static check (A1): a test file the linter refuses fails the mode on
#    the lint line, though the static check passes. The output ends with one line per gate (A2).
#    `--only` narrows the reference and the red checks to the named test files.
LP = copy_pack(f"{FAKE_ROOT}/pack-tests-mode")  # the forms' own gates stood in: their form is not this case
write(f"{LP}/.shared/gates/requirements.py", 'print("requirements: stand-in, pass")\n')
write(f"{LP}/.shared/gates/architecture.py", 'print("architecture: stand-in, pass")\n')
d = mk("testsmode")
write(f"{d}/docs/requirements/home.yaml", "rules:\n  - id: R1\n    examples:\n      - id: R1.a\n")
write(f"{d}/docs/architecture/code.yaml", "area: code\ndecisions: []\nlint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
write(f"{d}/.lintrc", "rules: none\n")
write(f"{d}/ops/lint.sh", "#!/usr/bin/env bash\nif grep -rln BADLINT tests --include='*.js'; then echo 'lint: BADLINT found'; exit 1; fi\n"
                          "echo 'lint: clean'\n")
g(d, "add", "-A")
g(d, "commit", "-qm", "the quality files")
tbase = g(d, "rev-parse", "HEAD").strip()
write(f"{d}/tests/home.spec.js", SPEC_LINES.replace("step 0", T1) + "// BADLINT\n")
g(d, "add", "-A")
g(d, "commit", "-qm", "tests: round 1")


def vtests(dd, *args):
    r_ = run(["bash", f"{LP}/.shared/gates/validate.sh", "tests", "--base", tbase, *args], cwd=dd, merge=True)
    r_.out = r_.out.rstrip("\n")
    return r_


r = vtests(d)
said = r.out.split("\n")
lint_at = next((i for i, l in enumerate(said) if l.startswith("== python3 ") and "run.py --cmd-json" in l), -1)
static_at = next((i for i, l in enumerate(said) if l.startswith("== python3 ") and l.endswith("tests.py static")), -1)
reference_at = next((i for i, l in enumerate(said) if l.startswith("== python3 ") and l.endswith("tests.py reference")), -1)
if (r.rc == 1 and "lint: BADLINT found" in said and "tests static: pass" in said and -1 < static_at < lint_at < reference_at
        and said[lint_at + 1:lint_at + 3] == ["tests/home.spec.js", "lint: BADLINT found"] and "tests red: pass" in said):
    ok("validate.sh tests: a test file the lint command refuses fails the mode on the lint line, after the static check "
       "(which passes) and before the reference and the red checks")
else:
    fail(f"validate.sh tests with a lint fault: rc {r.rc}: {r.out}")
# A2: the output ends with one line per gate, then the last line as before.
block = said[said.index("== gates") + 1:-1] if "== gates" in said else []
want = ["pass  python3 requirements.py", "pass  python3 architecture.py --form-only", "pass  python3 tests.py static",
        'FAIL  python3 run.py --cmd-json ["bash", "ops/lint.sh"]', "pass  python3 tests.py reference", "pass  python3 tests.py red"]
if block == want and said[-1] == "== a gate fails" and LP not in "\n".join(block):
    ok("validate.sh: the `== gates` block names each gate once, in order, `FAIL` on the failing one, without the pack's path; "
       "the last line is unchanged")
else:
    fail(f"the gates block: {block} | last {said[-1:]}")
write(f"{d}/tests/home.spec.js", SPEC_LINES.replace("step 0", T1))
g(d, "commit", "-qam", "tests: round 2, lint clean")
r = vtests(d)
ok("validate.sh tests: the same tests, lint clean, pass the mode") if r.rc == 0 and "lint: clean" in r.out \
    else fail(f"validate.sh tests, lint clean: rc {r.rc}: {r.out}")
# The narrow run for the tests writer: `--only` with one of two changed test files runs the reference
# and the red checks on that file's tests alone; the forms, the static check and the lint run whole,
# so a static fault in the other file still fails it. The pack's own run (no --only) judges both.
A_T, B_T = "the list shows the item @R1.a", "the list is sorted @R1.a"
g(d, "rm", "-q", "tests/home.spec.js")
write(f"{d}/tests/a.spec.js", SPEC_LINES.replace("step 0", A_T))
write(f"{d}/tests/b.spec.js", SPEC_LINES.replace("step 0", B_T).replace("await page.goto('/');", "await page.waitForTimeout(100);", 1))
write(f"{d}/tests/case.json", json.dumps({"no_default": True, "tests": [
    {"title": A_T, "file": "a.spec.js", "error": "Error: expect(locator).toBeVisible() failed\nExpected: visible"},
    {"title": B_T, "file": "b.spec.js"}]}) + "\n")
g(d, "add", "-A")
g(d, "commit", "-qm", "tests: round 3, two files")
ARGS_LOG = f"{os.environ.get('TMPDIR', '/tmp')}/runner-args.jsonl"
if os.path.exists(ARGS_LOG):
    os.remove(ARGS_LOG)
r = vtests(d, "--only", "tests/a.spec.js")
said = r.out.split("\n")
block = said[said.index("== gates") + 1:-1] if "== gates" in said else []
runs = [json.loads(l) for l in open(ARGS_LOG)] if os.path.exists(ARGS_LOG) else []
red_runs = [a for a in runs if "--list" not in a and "--grep" not in a]
if (r.rc == 1 and "FAIL  python3 tests.py static" in block and "pass  python3 tests.py red --only tests/a.spec.js" in block
        and any("tests/b.spec.js:" in l and "waits a fixed time" in l for l in said) and f"'{B_T}'" not in r.out
        and red_runs and all(a[-1:] == ["tests/a.spec.js"] for a in red_runs)):
    ok("validate.sh tests --only tests/a.spec.js: the red check runs and judges that file's tests alone; the static check, "
       "still whole, fails the other file's fault")
else:
    fail(f"--only: rc {r.rc} | block {block} | red runs {red_runs}: {r.out}")
r = vtests(d)
if r.rc == 1 and f"red: '{B_T}' passes before the code" in r.out and "FAIL  python3 tests.py static" in r.out:
    ok("validate.sh tests without --only (the pack's run): both files' tests are judged")
else:
    fail(f"the whole run: rc {r.rc}: {r.out}")
r = vtests(d, "--only", "tests/none.spec.js")
r2 = run(["bash", f"{LP}/.shared/gates/validate.sh", "all", "--only", "tests/a.spec.js"], cwd=d, merge=True)
if r.rc == 2 and "--only names tests/none.spec.js, which is no test file" in r.out and r2.rc == 2 and "--only is for the tests mode only" in r2.out:
    ok("validate.sh --only: a file that is not there, or another mode, is refused before any gate runs")
else:
    fail(f"--only refused: rc {r.rc} {r.out} | rc {r2.rc} {r2.out}")

if left() == "empty" and records() == 0:
    ok("at the end: nothing of any check is left, no record")
else:
    fail(f"at the end: left {left()}, records {records()}")
finish()
