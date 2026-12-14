"""The launch check (launch.py) and the version 2 app (serve.App), inside fakes/run's wall, against
a stand-in for Docker (fakes/lib/docker-shim.py): the products are folders in $FAKE_ROOT, their
"containers" processes the shim starts, its world a JSON file."""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time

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
    """What the shim still holds of the gates' projects (bdd-*), "empty" when nothing."""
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
    try:
        return sum(1 for f in os.listdir(REC) if f.endswith(".json"))
    except OSError:
        return 0


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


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
    - {path: /admin, status: 200, contains: fake-admin-marker}
    - {path: /__bdd/ready, status: 200, contains: '"database":"ok"', needs: [db]}
'''
COMPOSE = '''{"services": {
   "web": {"build": {"context": ".", "args": ["BDD_REVISION"]}, "ports": ["127.0.0.1::8000"], "restart": "unless-stopped", "x-fake": {"role": "web"}},
   "db": {"image": "fake/db", "volumes": ["data:/data"], "restart": "unless-stopped", "healthcheck": {"test": ["CMD", "true"]}, "x-fake": {"role": "db"}}},
 "volumes": {"data": {}}}
'''
COMPOSE_CMD = 'docker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE"'


def mk(name):
    """A product: a web service and a db with a volume, started by ops/ scripts through Compose."""
    d = f"{FAKE_ROOT}/p/{name}"
    write(f"{d}/docs/architecture/app.yaml", APP)
    write(f"{d}/compose.yaml", COMPOSE)
    write(f"{d}/ops/build.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} build\n")
    write(f"{d}/ops/start.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} up -d\n")
    write(f"{d}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down -v\n")
    for c in ("reset", "dirty", "fingerprint"):
        write(f"{d}/ops/{c}.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} exec -T db {c}\n")
    must(["git", "init", "-q"], cwd=d)
    must(["git", "add", "-A"], cwd=d)
    must(["git", "commit", "-qm", f"product {name}"], cwd=d)
    return d


def jset(d, statement):
    """Change a product's Compose file: a Python statement on `c`."""
    c = jload(f"{d}/compose.yaml")
    exec(statement, {"c": c})
    write(f"{d}/compose.yaml", json.dumps(c))


def launch(d, *args):
    r_ = run(["python3", f"{G}/launch.py", "local", *args], cwd=d, merge=True)
    r_.out = r_.out.rstrip("\n")
    return r_


def calls():
    return jload(DS)["calls"]


# 1. A good product passes every step; afterwards nothing of it is left anywhere.
d = mk("good")
r = launch(d)
missing = "".join(f" [{w}]" for w in (
    "ok   form: app.yaml version 2, complete", "ok   A: start, detached", "ok   A: revision",
    "ok   A: probe /", "ok   A: probe /admin", "ok   A: probe /__bdd/ready needs db",
    "ok   A: reset (fingerprint", "ok   B: dirty on B leaves A as it was",
    "ok   B: stopped by its stop", "ok   A: stopped by its stop", "launch local: pass") if w not in r.out)
if not missing and r.rc == 0 and left() == "empty" and records() == 0 and "Tailscale" not in r.out:
    ok("a good product: every step passes, none through Tailscale; no container, network, volume or image left; records released")
else:
    fail(f"the good product: exit {r.rc}, missing{missing}, left {left()}, records {records()}: {r.out}")
images_built = sum(1 for c in calls() if c[:2] == ["image", "rm"])
if images_built >= 2:
    ok(f"the images built for A and B were removed by their label ({images_built} image rm)")
else:
    fail(f"images removed: {images_built}")

# 2. serve.App with version 2 (what the test gates use): build, detached start, the port Docker
#    chose, reset; afterwards its project is removed by label, images too.
r = run(["python3", "-", G], cwd=d, merge=True, input='''import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app"), strict_stop=True) as a:
    body = urllib.request.urlopen(a.url + "/", timeout=5).read().decode()
    assert "fake-framework-marker" in body, body
    a.reset()
    print("served", a.url, a.name)
print("stopped")
''')
out = r.out.rstrip("\n")
if r.rc == 0 and re.search(r"^served http://127\.0\.0\.1:[0-9]* bdd-gate-", out, re.M) and left() == "empty" and records() == 0:
    ok("serve.App (version 2): builds, starts detached, serves on the port Docker chose, resets, and leaves nothing")
else:
    fail(f"serve.App v2: exit {r.rc}, left {left()}, records {records()}: {out}")


# 3-12. Each misbehaviour fails the check at its step, and the cleanup still leaves nothing.
def expect_fail(name, stepw, what):
    r_ = launch(d)
    lines = r_.out.split("\n")
    at_step = [l for l in lines if f"FAIL {stepw}" in l]
    if (r_.rc == 1 and any(what in l for l in at_step) and f"launch local: FAIL at {stepw}" in lines[-1]
            and left() == "empty" and records() == 0):
        ok(f"{name}: fails at '{stepw}' ({what}), and nothing is left")
    else:
        fail(f"{name}: exit {r_.rc}, left {left()}, records {records()}: {r_.out}")


d = mk("bogus")
jset(d, 'c["services"]["web"]["x-fake"]["bogus"] = True')
expect_fail("a bogus 200 (the page without its marker)", "A: probe /:", "does not contain 'fake-framework-marker'")
d = mk("needless")
jset(d, 'c["services"]["web"]["x-fake"]["ignore_db"] = True')
expect_fail("a probe that does not need the service it names", "A: probe /__bdd/ready needs db", "still passes while db is stopped")
d = mk("noreset")
write(f"{d}/ops/reset.sh", '#!/usr/bin/env bash\necho "reset: nothing to do"\n')
expect_fail("an ineffective reset", "A: reset", "does not put the data back")
d = mk("nodirty")
write(f"{d}/ops/dirty.sh", "#!/usr/bin/env bash\ntrue\n")
expect_fail("a dirty that changes nothing", "A: reset", "dirty changed nothing")
d = mk("unhealthy")
jset(d, 'c["services"]["db"]["x-fake"]["health"] = "unhealthy"')
expect_fail("an unhealthy service", "A: every service runs", "service db: unhealthy, not healthy")
d = mk("fixedport")
jset(d, 'c["services"]["web"]["ports"] = ["127.0.0.1:18080:8000"]')
expect_fail("a fixed host port (two copies would collide)", "A: every service runs", "asks for host port 18080")
# rc.24 S3: which services publish a port, and on which address, is the product's decision (base
# question D3), held by review: the gates read the web port wherever it is bound and refuse only a
# fixed host port, which two copies side by side cannot share.
d = mk("everyaddr")
jset(d, 'c["services"]["web"]["ports"] = ["::8000"]')
r = launch(d)
if r.rc == 0 and "ok   A: every service runs" in r.out and left() == "empty" and records() == 0:
    ok("the web port on every address passes the launch check (loopback-only is the decision's, not the gate's)")
else:
    fail(f"everyaddr: exit {r.rc}, left {left()}, records {records()}: {r.out}")
d = mk("dbport")
jset(d, 'c["services"]["db"]["ports"] = ["127.0.0.1::5432"]')
r = launch(d)
if r.rc == 0 and "ok   A: every service runs" in r.out and left() == "empty" and records() == 0:
    ok("a second service that publishes a port Docker chose passes (web-only is the decision's, not the gate's)")
else:
    fail(f"dbport: exit {r.rc}, left {left()}, records {records()}: {r.out}")
d = mk("dbfixed")
jset(d, 'c["services"]["db"]["ports"] = ["127.0.0.1:15432:5432"]')
expect_fail("a fixed host port on another service", "A: every service runs", "service db asks for host port 15432")
d = mk("unclean")
write(f"{d}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down\n")
expect_fail("an unclean stop (its volume left)", "B: stopped by its stop", "the stop left {'volume'")
d = mk("wrongrev")
jset(d, 'c["services"]["web"]["x-fake"]["wrong_revision"] = True')
expect_fail("a revision that is not the commit", "A: revision", "not the commit")
d = mk("badstart")
write(f"{d}/ops/start.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} up -d\nexit 3\n")
expect_fail("a start that fails after its first container", "A: start, detached", "failed (exit 3)")
d = mk("badbuild")
write(f"{d}/ops/build.sh", "#!/usr/bin/env bash\necho broken >&2\nexit 2\n")
expect_fail("a failed build", "A: build", "failed (exit 2)")
# rc.24 S2: no restart policy is asked of a service, and a foundation's probes need not name
# every service; a probe that names `needs` is still proved by stopping the service.
d = mk("norestart")
jset(d, 'del c["services"]["db"]["restart"]; del c["services"]["web"]["restart"]')
r = launch(d)
if r.rc == 0 and "ok   A: every service runs" in r.out and left() == "empty" and records() == 0:
    ok("services with no restart policy pass the launch check (restart: unless-stopped is not the pack's)")
else:
    fail(f"norestart: exit {r.rc}, left {left()}, records {records()}: {r.out}")
d = mk("noneeds")
write(f"{d}/docs/architecture/app.yaml", APP.replace(", needs: [db]", ""))
r = launch(d)
if (r.rc == 0 and "ok   form: app.yaml version 2, complete" in r.out and "needs db" not in r.out
        and left() == "empty" and records() == 0):
    ok("a foundation whose db is named in no probe's needs passes the form and the launch check")
else:
    fail(f"noneeds: exit {r.rc}, left {left()}, records {records()}: {r.out}")
# rc.24 S4: a command's own limit (app.timeouts), under the pack's ceiling: a build that takes
# longer than its declared limit is stopped there, and nothing is left.
d = mk("slowbuild")
write(f"{d}/docs/architecture/app.yaml", APP.replace("app:\n", "app:\n  timeouts: {build: 2}\n", 1))
write(f"{d}/ops/build.sh", f"#!/usr/bin/env bash\nsleep 6\n{COMPOSE_CMD} build\n")
expect_fail("a build past its declared limit (app.timeouts)", "A: build", "did not end within 2 s (the product's own limit, `app.timeouts` in app.yaml)")
d = mk("othercompose")
shutil.copyfile(f"{d}/compose.yaml", f"{d}/other.yaml")
write(f"{d}/ops/start.sh", '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f other.yaml -f "$BDD_COMPOSE_OVERRIDE" up -d\n')
expect_fail("services started from another Compose file than app.compose", "A: every service runs", "was started from")
d = mk("nooverride")
write(f"{d}/ops/start.sh", '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml up -d\n')
expect_fail("services started without the gates' override (no mutation switch could reach them)", "A: every service runs", "not started with the gates' override")
d = mk("twolines")
write(f"{d}/ops/fingerprint.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} exec -T db fingerprint\necho second\n")
expect_fail("a fingerprint of two lines", "A: reset", "must print one line")
d = mk("oldimage")
write(f"{d}/ops/build.sh", "#!/usr/bin/env bash\ntrue\n")
expect_fail("an image not built from this tree (no build: the revision built in is not the commit)", "A: revision", "not the commit")

# 12b. The copies are built from the files a commit would hold, never from the checkout as it is.
#      An ignored file the build needs (installed modules, say) is not there: FAIL at A: build. A
#      new file that is not ignored is there. Neither HEAD nor the checkout's index moves.
d = mk("ignoredneed")
write(f"{d}/.gitignore", "vendor/\n")
must(["git", "add", ".gitignore"], cwd=d)
must(["git", "commit", "-qm", "vendor is ignored"], cwd=d)
write(f"{d}/vendor/needed", "installed here only\n")
write(f"{d}/ops/build.sh", f"#!/usr/bin/env bash\ntest -f vendor/needed || {{ echo 'vendor/needed: no such file' >&2; exit 2; }}\n{COMPOSE_CMD} build\n")
must(["git", "commit", "-qam", "the build needs vendor/"], cwd=d)
expect_fail("a build that needs an ignored file (it works only in this checkout)", "A: build", "vendor/needed: no such file")
d = mk("newfile")
head0 = must(["git", "rev-parse", "HEAD"], cwd=d).strip()
write(f"{d}/ops/build.sh", f"#!/usr/bin/env bash\ntest -f src/new.txt || {{ echo 'src/new.txt: no such file' >&2; exit 2; }}\n{COMPOSE_CMD} build\n")
write(f"{d}/src/new.txt", "new, not yet committed, not ignored\n")
r = launch(d)
st = must(["git", "status", "--porcelain"], cwd=d)
if (r.rc == 0 and "ok   the tree as a commit would hold it, copied apart" in r.out
        and must(["git", "rev-parse", "HEAD"], cwd=d).strip() == head0
        and " M ops/build.sh" in st and "?? src/" in st and left() == "empty" and records() == 0):
    ok("a new file that is not ignored, and a changed one, are built; HEAD and the checkout's index do not move")
else:
    fail(f"new file: exit {r.rc}, status {st!r}, left {left()}: {r.out}")

# 12b'. The user's own ignore file (core.excludesFile) decides what a commit holds too: a file it
#       ignores is not in the build either.
d = mk("globalignore")
write(f"{FAKE_ROOT}/global-ignore", "vendor2/\n")
must(["git", "config", "--global", "core.excludesFile", f"{FAKE_ROOT}/global-ignore"])
write(f"{d}/vendor2/needed", "installed here only\n")
write(f"{d}/ops/build.sh", f"#!/usr/bin/env bash\ntest -f vendor2/needed || {{ echo 'vendor2/needed: no such file' >&2; exit 2; }}\n{COMPOSE_CMD} build\n")
must(["git", "commit", "-qam", "the build needs vendor2/"], cwd=d)
expect_fail("a build that needs a file the user's own ignore file ignores", "A: build", "vendor2/needed: no such file")
must(["git", "config", "--global", "--unset", "core.excludesFile"])

# 12c. A failed build keeps the end of its output whole enough for the writer: the cause that
#      sits 5000 characters before the end is in the failure.
d = mk("longbuild")
write(f"{d}/ops/build.sh", "#!/usr/bin/env bash\necho 'error TS2307: the cause, far up' >&2\n"
      "for i in $(seq 1 100); do echo \"$(printf 'x%.0s' $(seq 1 49))\" >&2; done\nexit 2\n")
must(["git", "commit", "-qam", "a long build failure"], cwd=d)
r = launch(d)
if (r.rc == 1 and "FAIL A: build" in r.out and "error TS2307: the cause, far up" in r.out
        and "launch local: FAIL at A: build" in r.out and left() == "empty" and records() == 0):
    ok("a failed build whose cause is 5000 characters before its end: the cause is in the failure, nothing left")
else:
    fail(f"long build failure: exit {r.rc}, left {left()}: {r.out[:600]}")

# 12d. --no-placeholder (a feature sprint's full validation): after A's probes, the home address
#      must not show the foundation's placeholder ("Coming soon", letter case ignored). The home
#      probe's marker is on the page either way. Without the word the same app passes.
d = mk("placeholder")
jset(d, 'c["services"]["web"]["x-fake"]["greeting"] = "Coming SOON"')
r = launch(d, "--no-placeholder")
lines = r.out.split("\n")
if (r.rc == 1 and "ok   A: probe /" in r.out
        and any("FAIL A: the home page is not the placeholder" in l and "the home address still shows the foundation's "
                "placeholder (\"Coming soon\"): a feature sprint puts a page of the product's own there (the task text, "
                "\"Fixed by the pack\")" in l for l in lines)
        and "launch local: FAIL at A: the home page is not the placeholder" in lines[-1]
        and left() == "empty" and records() == 0):
    ok("--no-placeholder: a home page that still says \"Coming soon\" fails at its own step after the probes; nothing left")
else:
    fail(f"placeholder with --no-placeholder: exit {r.rc}, left {left()}: {r.out}")
r = launch(d)
if r.rc == 0 and "launch local: pass" in r.out and "the home page is not the placeholder" not in r.out and left() == "empty":
    ok("without --no-placeholder (the foundation, the base check) the placeholder passes: no such step")
else:
    fail(f"placeholder without the word: exit {r.rc}, left {left()}: {r.out}")
jset(d, 'c["services"]["web"]["x-fake"]["greeting"] = "the product\'s own page"')
r = launch(d, "--no-placeholder")
if r.rc == 0 and "ok   A: the home page is not the placeholder" in r.out and "launch local: pass" in r.out and left() == "empty":
    ok("--no-placeholder: a home page of the product's own passes the step")
else:
    fail(f"own page with --no-placeholder: exit {r.rc}, left {left()}: {r.out}")
jset(d, 'c["services"]["web"]["x-fake"]["greeting"] = "Coming <b>soon</b>"')
r = launch(d, "--no-placeholder")
if r.rc == 1 and "FAIL A: the home page is not the placeholder" in r.out and left() == "empty":
    ok("--no-placeholder: the words split by markup (Coming <b>soon</b>) still fail the step")
else:
    fail(f"placeholder in markup: exit {r.rc}, left {left()}: {r.out}")

# 13. A version 1 app.yaml: the launch check and the foundation's form refuse it.
d = mk("v1")
write(f"{d}/docs/architecture/app.yaml", 'app:\n  start: "python3 -m http.server $PORT"\n  ready: /\n')
r = launch(d)
r2 = run(["python3", f"{G}/launch.py", "form"], cwd=d, merge=True)
r3 = run(["python3", f"{G}/launch.py", "form", "--kind", "coding"], cwd=d, merge=True)
if (r.rc == 1 and "needs version 2" in r.out and r2.rc == 1 and "a foundation writes version 2" in r2.out
        and r3.rc == 0 and len(calls()) > 0):
    ok("a version 1 app.yaml: refused by launch local and by the foundation's form; accepted as a coding sprint's")
else:
    fail(f"version 1: {r.rc}/{r2.rc}/{r3.rc}: {r.out} | {r2.out.rstrip()} | {r3.out.rstrip()}")

# 14. A cancel (SIGTERM) after the first container started: the check stops, cleans up, leaves nothing.
d = mk("cancel")
write(f"{d}/ops/start.sh", f"#!/usr/bin/env bash\necho $$ > {d}/start.pid\n{COMPOSE_CMD} up -d\nsleep 30\n")


def started_container():
    st = jload(DS)
    return sum(1 for c in st["containers"].values()
               if c["labels"]["com.docker.compose.project"].startswith("bdd-launch") and c["state"] == "running")


def background(out_file):
    with open(out_file, "w") as fh:
        return subprocess.Popen(["python3", f"{G}/launch.py", "local"], cwd=d, stdout=fh, stderr=subprocess.STDOUT)


def status(p):
    """The exit status as a shell's `wait` reports it (128 + the signal when killed by one)."""
    return p.returncode if p.returncode >= 0 else 128 - p.returncode


def wait_started():
    for _ in range(100):
        if started_container() > 0:
            break
        time.sleep(0.2)


lp = background(f"{FAKE_ROOT}/cancel.out")
wait_started()
lp.send_signal(signal.SIGTERM)
lp.wait()
rc = status(lp)
if rc == 143 and left() == "empty" and records() == 0 and "launch local: FAIL at stopped" in read(f"{FAKE_ROOT}/cancel.out"):
    ok("a cancel after the first container started: the check stops its start, runs the stop, removes the project by label")
else:
    fail(f"the cancel: exit {rc}, left {left()}, records {records()}: {read(f'{FAKE_ROOT}/cancel.out').rstrip()}")

# 15. A kill (SIGKILL: no cleanup) after the first container started: the record stays; the
#     janitor finds its owner gone and removes exactly that project.
lp = background(f"{FAKE_ROOT}/kill.out")
wait_started()
lp.send_signal(signal.SIGKILL)
lp.wait()
sp = read(f"{d}/start.pid", "").strip()


def worker_alive():
    return "yes" if sp and alive(int(sp)) else "no"


before, nrec, wbefore = left(), records(), worker_alive()
r = run(["python3", f"{G}/launch.py", "janitor"], merge=True)
if (before != "empty" and nrec == 1 and wbefore == "yes" and r.rc == 0 and "is gone): removed" in r.out
        and worker_alive() == "no" and left() == "empty" and records() == 0):
    ok("a killed check leaves its record and its start still running; the janitor ends that recorded command, then removes exactly its project")
else:
    fail(f"the janitor after a kill: before {before} ({nrec} records), exit {r.rc}, left {left()}, records {records()}: {r.out.rstrip()}")

# 16. The janitor and process identity: a record whose process number was reused (same number,
#     another start time) is reclaimed; one whose owner lives is left; a project no record names
#     (an operator's own copy of a product, counter-local) is never touched.
d = mk("janitor")
for project in ("bdd-gate-00000000aa", "bdd-gate-00000000bb", "bdd-gate-00000000cc", "counter-local"):
    must(["docker", "compose", "-p", project, "-f", "compose.yaml", "up", "-d"], cwd=d)
os.makedirs(REC, exist_ok=True)
must(["python3", "-", REC, str(os.getpid()), G], input='''import json, os, sys
rec, pid = sys.argv[1], int(sys.argv[2])
sys.path.insert(0, sys.argv[3])
import projects
start = projects.process_start(pid)
assert start, "no start time for a living process"
here = "fake-daemon-id@unix:///fake/docker.sock"
json.dump({"project": "bdd-gate-00000000aa", "kind": "gate", "pid": pid, "pid_start": "1.000000", "daemon": here}, open(os.path.join(rec, "bdd-gate-00000000aa.json"), "w"))
json.dump({"project": "bdd-gate-00000000bb", "kind": "gate", "pid": pid, "pid_start": start, "daemon": here}, open(os.path.join(rec, "bdd-gate-00000000bb.json"), "w"))
json.dump({"project": "bdd-gate-00000000cc", "kind": "gate", "pid": 2147483, "pid_start": "1.0", "daemon": "other@unix:///x"}, open(os.path.join(rec, "bdd-gate-00000000cc.json"), "w"))
''')
r = run(["python3", f"{G}/launch.py", "janitor"], merge=True)


def containers_of(project):
    return sum(1 for c in jload(DS)["containers"].values() if c["labels"]["com.docker.compose.project"] == project)


own, bb = containers_of("counter-local"), containers_of("bdd-gate-00000000bb")
aa, cc = containers_of("bdd-gate-00000000aa"), containers_of("bdd-gate-00000000cc")
if (r.rc == 1 and aa == 0 and not os.path.isfile(f"{REC}/bdd-gate-00000000aa.json") and bb == 2 and os.path.isfile(f"{REC}/bdd-gate-00000000bb.json")
        and own == 2 and cc == 2 and os.path.isfile(f"{REC}/bdd-gate-00000000cc.json")
        and "bdd-gate-00000000cc: recorded on another Docker daemon" in r.out):
    ok("the janitor: a reused process number is a gone owner (reclaimed); a living owner's project, a record of another daemon and a project no record names (an operator's copy) are untouched")
else:
    fail(f"the janitor: exit {r.rc}, aa {aa}, bb {bb}, own {own}: {r.out.rstrip()}")
for f in ("bdd-gate-00000000bb.json", "bdd-gate-00000000cc.json"):
    try:
        os.remove(f"{REC}/{f}")
    except FileNotFoundError:
        pass
must(["docker", "compose", "-p", "counter-local", "-f", "compose.yaml", "down", "-v"], cwd=d)
run(["python3", "-c", 'import sys; sys.path.insert(0, sys.argv[1]); import projects; d = projects.Docker(); '
     'print(d.purge("bdd-gate-00000000bb"), d.purge("bdd-gate-00000000cc")); d.close()', G])

# 17. launch.py remote: the deployment answers the commit and its probes, at the address given.
d = mk("remote")
sha = must(["git", "rev-parse", "HEAD"], cwd=d).strip()
with open(f"{d}/docs/architecture/app.yaml", "a") as fh:
    fh.write('''deploy:
  credentials: [HOST_TOKEN]
  provision: [bash, ops/deploy/provision.sh]
  deploy: [bash, ops/deploy/deploy.sh]
  promote: [bash, ops/deploy/promote.sh]
  seed: {endpoint: /__bdd/seed}
  files: [host.json]
  probes:
    - {path: /, status: 200, contains: remote-marker}
''')
write(f"{d}/site/index.html", "<html>remote-marker</html>\n")
write(f"{d}/site/__bdd/revision", sha + "\n")
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
hp = subprocess.Popen(["python3", "-m", "http.server", str(port), "--bind", "127.0.0.1", "--directory", f"{d}/site"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):
    try:
        socket.create_connection(("127.0.0.1", port), 1).close()
        break
    except OSError:
        time.sleep(0.1)
URL = f"http://127.0.0.1:{port}"


def remote(*args):
    r_ = run(["python3", f"{G}/launch.py", "remote", *args], cwd=d, merge=True)
    r_.out = r_.out.rstrip("\n")
    return r_


r = remote(sha, "--url", URL)
r2 = remote("0" * 39 + "7", "--url", URL)
r6 = remote(sha, "--url", f"HTTP://LOCALHOST:{port}")
APP_REMOTE = read(f"{d}/docs/architecture/app.yaml")


def declare(line):
    """The tree's deploy block with `line` as its address (None: none)."""
    write(f"{d}/docs/architecture/app.yaml", APP_REMOTE.replace("deploy:\n", "deploy:\n" + (f"  {line}\n" if line else ""), 1))


declare("address: {scheme: http, host: 127.0.0.1}")
d1 = remote(sha, "--url", URL)
d2 = remote(sha, "--url", f"HTTP://127.0.0.1:{port}/")
d3 = remote(sha, "--url", f"http://localhost:{port}")
d4 = remote(sha, "--url", f"{URL}/?x=1")
declare("address: {scheme: https, host: 127.0.0.1}")
d5 = remote(sha, "--url", URL)
declare("address: {scheme: http, host: LOCALHOST}")
d6 = remote(sha, "--url", f"http://localhost:{port}")
declare(None)
write(f"{d}/site/index.html", "<html>gone</html>\n")
r3 = remote(sha, "--url", URL)
r4 = remote(sha, "--url", "http://user:pw@example.com")
r5 = remote(sha)
hp.terminate()
hp.wait()
if (r.rc == 0 and "launch remote: pass" in r.out and r2.rc == 1 and "FAIL revision" in r2.out
        and r3.rc == 1 and "FAIL probe /" in r3.out and r4.rc == 1
        and "is no address the product declares (app.yaml declares no `deploy.address`, so an address is "
            "https://<any host>, or http on 127.0.0.1 or localhost, with no credential, query or fragment)" in r4.out
        and r5.rc == 2 and "--url" in r5.out and r6.rc == 0):
    ok("launch remote: the right commit and probes pass; another commit, a failed probe and an address with credentials "
       "fail; no address given is refused (no docs/pack/deploy.json is read); with no deploy.address, http on loopback "
       "is taken as in rc.23, in any letter case")
else:
    fail(f"launch remote: {r.rc}/{r2.rc}/{r3.rc}/{r4.rc}/{r5.rc}/{r6.rc}: {r.out} | {r2.out} | {r3.out} | {r4.out} | "
         f"{r5.out} | {r6.out}")
WANT = "is no address the product declares (`deploy.address`: "
if (d1.rc == 0 and "launch remote: pass" in d1.out and d2.rc == 0 and d6.rc == 0
        and d3.rc == 1 and WANT + "http://127.0.0.1, no credential, query or fragment)" in d3.out
        and d4.rc == 1 and WANT + "http://127.0.0.1," in d4.out
        and d5.rc == 1 and WANT + "https://127.0.0.1," in d5.out):
    ok("launch remote with deploy.address: the declared http host is taken with no switch, in any letter case; another "
       "host, a query and http where https is declared are refused, the declared form named")
else:
    fail(f"launch remote declared: {d1.rc}/{d2.rc}/{d3.rc}/{d4.rc}/{d5.rc}/{d6.rc}: {d1.out} | {d2.out} | {d3.out} | "
         f"{d4.out} | {d5.out} | {d6.out}")
r = run(["python3", "-", G], input='''import sys
sys.path.insert(0, sys.argv[1])
import appform
t = appform.address_taken
cases = [(t("http://127.0.0.1:8081", None, loopback_http=True), True), (t("http://localhost:8081", None, loopback_http=True), True),
         (t("http://10.0.0.1:8081", None, loopback_http=True), False), (t("https://shop.example.app", None, loopback_http=True), True),
         (t("http://127.0.0.1:8081", None), False), (t("http://[::1]:8081", {"scheme": "http", "host": "::1"}), True),
         (t("http://[::1]:8081", {"scheme": "http", "host": "[::1]"}), True), (t("http://[::2]:8081", {"scheme": "http", "host": "::1"}), False),
         (t("https://a.example.test", {"scheme": "https", "host": ".example.test"}), True),
         (t("https://example.test", {"scheme": "https", "host": ".example.test"}), False),
         (t("https://a.example.test.evil", {"scheme": "https", "host": ".example.test"}), False),
         (t("https://a.example.test x", {"scheme": "https", "host": ".example.test"}), False)]
# rc.24 S4: the hosts as a list, or the permanent address's and the deployments' apart (by command).
L = {"scheme": "https", "host": ["shop.example.org", ".example.app"]}
A = {"scheme": "https", "permanent": "shop.example.org", "deployments": [".example.app"]}
cases += [(t("https://shop.example.org", L), True), (t("https://d1.example.app", L), True), (t("https://other.example.org", L), False),
          (t("https://shop.example.org", A, command="provision"), True), (t("https://shop.example.org", A, command="promote"), True),
          (t("https://d1.example.app", A, command="deploy"), True), (t("https://shop.example.org", A, command="deploy"), False),
          (t("https://d1.example.app", A, command="provision"), False), (t("https://d1.example.app", A), True),
          (t("https://shop.example.org", A), True), (t("https://other.example.org", A), False),
          (t("http://shop.example.org", A, command="provision"), False)]
f = appform.address_form
forms = [f(A, command="deploy") == "`deploy.address` (deploy.deploy's: `deployments`): https://*.example.app, no credential, query or fragment",
         f(L) == "`deploy.address`: https://shop.example.org or https://*.example.app, no credential, query or fragment"]
print("ALL-OK" if all(a == b for a, b in cases) and all(forms) else [i for i, (a, b) in enumerate(cases) if a != b] + [forms])
''', merge=True)
ok("appform.address_taken: loopback http only without a declaration and only for launch remote; IPv6 without brackets; "
   "a suffix; a list of hosts; the permanent address's and the deployments' hosts apart, by command") \
    if r.out.strip() == "ALL-OK" else fail(f"address_taken: {r.out}")

# 18. validate.sh foundation, end to end: the architecture commit, then the implementation (with
#     the placeholder page and tests/ whole: a stand-in runner with its one test, which names no
#     example, and a stand-in of the runner's package for the standard checks, installed and
#     ignored); the frozen set recorded with the ops files allowed, then sealed. And the same
#     tree with a feature file fails the foundation's history.
PLACEHOLDER_RUNNER = r'''import json, os, sys, urllib.request
base, out = os.environ["BASE_URL"], os.environ["PLAYWRIGHT_JSON_OUTPUT_FILE"]
res, status = [], "expected"
if "--list" not in sys.argv:
    err = None
    try:
        body = urllib.request.urlopen(base + "/", timeout=5).read().decode()
        if "Coming soon" not in body:
            err = "Error: expect(locator).toBeVisible() failed\nLocator: getByText('Coming soon')"
        # What page-report.js does in a browser: the page's address, through the gates' proxy.
        urllib.request.urlopen(urllib.request.Request(base + "/__bdd/page", method="POST", data=json.dumps(
            {"url": "/", "size": [1280, 720], "cut": []}).encode()), timeout=5).read()
    except OSError as e:
        err = f"Error: page.goto: net::ERR_CONNECTION_REFUSED at {base}/ ({e})"
    res, status = [{"duration": 10, "errors": [{"message": err}] if err else []}], "unexpected" if err else "expected"
json.dump({"suites": [{"title": "home.spec.js", "file": "home.spec.js", "suites": [], "specs": [
    {"title": "the home page shows Coming soon", "file": "home.spec.js", "line": 3, "tags": [],
     "tests": [{"status": status, "results": res}]}]}], "errors": []}, open(out, "w"))
sys.exit(0 if status == "expected" else 1)
'''
# The runner's package as standard.mjs loads it (tests/node_modules): each page answers, nothing is cut.
PLAYWRIGHT_STANDIN = '''const tab = () => {
  let at = '';
  return {
    goto: async (u) => { at = u; const r = await fetch(u); return { ok: () => r.ok }; },
    url: () => at,
    waitForTimeout: async () => {},
    evaluate: async () => [],
    close: async () => {},
  };
};
exports.chromium = {
  launch: async () => ({ newContext: async () => ({ newPage: async () => tab(), close: async () => {} }), close: async () => {} }),
};
'''
if shutil.which("alint"):
    d = f"{FAKE_ROOT}/p/foundation"
    os.makedirs(d)
    must(["git", "init", "-q"], cwd=d)
    write(f"{d}/README.md", "# product\n")
    must(["git", "add", "-A"], cwd=d)
    must(["git", "commit", "-qm", "base"], cwd=d)
    base = must(["git", "rev-parse", "HEAD"], cwd=d).strip()
    src = mk("foundation-src")
    os.makedirs(f"{d}/docs/architecture")
    shutil.copy(f"{src}/docs/architecture/app.yaml", f"{d}/docs/architecture/")
    write(f"{d}/docs/architecture/code.yaml", "area: code\ndecisions: []\nlint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
    write(f"{d}/docs/architecture/tests.yaml", '''area: tests
decisions: []
environment: "The app starts from app.yaml with the seeded data."
budget: {suite_seconds: 110, test_seconds: 30}
costs: {default: 1.5}
''')
    write(f"{d}/.alint.yml", '''version: 1
rules:
  - id: readme-exists
    kind: file_exists
    level: error
    message: "the README is missing"
    paths: README.md
    root_only: true
''')
    write(f"{d}/.lintrc", "rules: none\n")
    write(f"{d}/docs/pack/foundation.json", '{"version": 1}\n')
    must(["python3", f"{G}/frozen.py", "record", "--allow", "ops/", "--allow", "compose.yaml"], cwd=d)
    must(["git", "add", "-A"], cwd=d)
    must(["git", "commit", "-qm", "architecture"], cwd=d)
    shutil.copytree(f"{src}/ops", f"{d}/ops")
    shutil.copy(f"{src}/compose.yaml", f"{d}/")
    jset(d, 'c["services"]["web"]["x-fake"]["greeting"] = "Coming soon"')
    write(f"{d}/ops/lint.sh", "#!/usr/bin/env bash\necho linted\n")
    write(f"{d}/.gitignore", "tests/node_modules/\ntests/test-results/\n")
    write(f"{d}/tests/run.sh", '#!/usr/bin/env bash\npython3 "$(dirname "${BASH_SOURCE[0]}")/report.py" "$@"\n')
    write(f"{d}/tests/report.py", PLACEHOLDER_RUNNER)
    write(f"{d}/tests/package.json", '{"private": true, "devDependencies": {"@playwright/test": "0.0.0-fake"}}\n')
    write(f"{d}/tests/home.spec.js", "import { test, expect } from '@playwright/test';\n\n"
          "test('the home page shows Coming soon', async ({ page }) => {\n  await page.goto('/');\n"
          "  await expect(page.getByText('Coming soon')).toBeVisible();\n});\n")
    write(f"{d}/tests/node_modules/@playwright/test/package.json", '{"name": "@playwright/test", "main": "index.js"}\n')
    write(f"{d}/tests/node_modules/@playwright/test/index.js", PLAYWRIGHT_STANDIN)
    must(["git", "add", "-A"], cwd=d)
    must(["git", "commit", "-qm", "implementation"], cwd=d)

    def validate(*args):
        r_ = run(["bash", f"{G}/validate.sh", *args], cwd=d, merge=True)
        r_.out = r_.out.rstrip("\n")
        return r_

    r = validate("foundation", "--base", base, "--allow", "ops/", "--allow", "compose.yaml")
    must(["python3", f"{G}/frozen.py", "record"], cwd=d)
    must(["git", "add", "-A"], cwd=d)
    must(["git", "commit", "-qm", "seal"], cwd=d)
    r2 = validate("foundation", "--base", base)
    order = [r.out.find(w) for w in ("linted", "tests.py static --foundation", "tests static: pass",
                                      "tests.py final", "suite: 1 tests", "standard: 1 pages",
                                      "foundation history: the architecture at", "launch local: pass")]
    if (r.rc == 0 and -1 not in order and order == sorted(order)
            and "allowed path(s) differ" in r.out and r2.rc == 0 and "== all gates pass" in r2.out):
        ok("validate.sh foundation: architecture, form, alint, lint, the tests' form with the placeholder's one test "
           "(static --foundation), that test passing on the started app with the standard checks (final), history, "
           "launch check, frozen set (ops allowed before the seal, sealed after)")
    else:
        fail(f"validate.sh foundation: {r.rc}/{r2.rc}: {r.out}\n---\n{r2.out}")
    # rc.24 S3: tests.yaml's standard_checks (base question T9). The sizes it names are the ones read;
    # `none` runs no standard check and says so. tests.yaml is frozen, so the case changes it, runs the
    # final gate alone, and puts it back.
    tests_yaml = read(f"{d}/docs/architecture/tests.yaml")
    for value, said in (("{sizes: [[390, 844]]}", "standard: 1 pages in the tests' own state, 1 of them also at 1 sizes; 0 cut off"),
                        ("none", "standard: tests.yaml says standard_checks: none, so no standard check runs")):
        write(f"{d}/docs/architecture/tests.yaml", tests_yaml + f"standard_checks: {value}\n")
        r = run(["python3", f"{G}/tests.py", "final"], cwd=d, merge=True)
        if r.rc == 0 and said in r.out and (value != "none" or "also at" not in r.out):
            ok(f"tests.py final with standard_checks: {value}: {said.split(': ', 1)[1]}")
        else:
            fail(f"tests.py final with standard_checks: {value}: exit {r.rc}: {r.out}")
    write(f"{d}/docs/architecture/tests.yaml", tests_yaml)
    write(f"{d}/docs/requirements/search.yaml", "rules: []\n")
    must(["git", "add", "-A"], cwd=d)
    must(["git", "commit", "-qm", "a feature"], cwd=d)
    r = validate("foundation", "--base", base)
    if r.rc == 1 and "writes a feature requirement (docs/requirements/search.yaml)" in r.out and "== a gate fails" in r.out:
        ok("validate.sh foundation fails a tree with a feature requirement (the foundation's history)")
    else:
        fail(f"validate.sh foundation with a feature: exit {r.rc}: {r.out}")
    r = validate("foundation", "--allow", "x", "requirements")
    if r.rc == 2 and "one mode only" in r.out:
        ok("validate.sh takes one mode, bound to the kind the caller names")
    else:
        fail(f"validate.sh modes: {r.rc} {r.out}")
else:
    fail("alint is not installed: validate.sh foundation was not run")
if left() == "empty" and records() == 0:
    ok("at the end: nothing of any check is left, no record")
else:
    fail(f"at the end: left {left()}, records {records()}")
finish()
