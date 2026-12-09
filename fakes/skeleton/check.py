#!/usr/bin/env python3
"""The reviewer's skeleton runner (.shared/gates/skeleton.py, plan R8), inside fakes/run's wall,
against the Docker stand-in (fakes/lib/docker-shim.py): a product with a web service and a db.

What must hold:
- `open` allocates two projects, recorded with the owner it is given (the engine process, in a
  run), checks the head out apart, and leaves nothing running;
- the reviewer's commands reach only its copies: lifecycle commands, the web address, one HTTP
  request, a few compose commands; `compose up` and a session outside the artifacts are refused;
- two commands run side by side;
- `compose stop db` takes the database away, and the copy says so;
- `close` stops both copies and leaves nothing with their label, no record and no checkout;
- after `close`, a command says the copy is closed (exit 3), not a product failure.
"""
import json
import os
import subprocess
import sys

ROOT = os.environ["FAKE_ROOT"]
PACK = os.environ["PACK"]
FAKES = os.environ["FAKES"]
G = os.path.join(PACK, ".shared", "gates")
SK = os.path.join(G, "skeleton.py")
DS = os.path.join(ROOT, "docker-state.json")
fails = 0


def ok(msg):
    print(f"ok   {msg}")


def bad(msg):
    global fails
    fails += 1
    print(f"FAIL {msg}")


def run(args, cwd, env=None):
    p = subprocess.run([sys.executable, SK, *args], cwd=cwd, capture_output=True, text=True, env=env or ENV, timeout=600)
    return p.returncode, p.stdout + p.stderr


# The Docker stand-in, on PATH, as a Python script of its own.
bindir = os.path.join(ROOT, "bin")
os.makedirs(bindir, exist_ok=True)
shim = os.path.join(bindir, "docker")
with open(shim, "w") as f:
    f.write("#!/usr/bin/env python3\nimport os, sys\n"
            f"os.execv(sys.executable, [sys.executable, {os.path.join(FAKES, 'lib', 'docker-shim.py')!r}, '--state', {DS!r}, *sys.argv[1:]])\n")
os.chmod(shim, 0o755)
ENV = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", GIT_CONFIG_GLOBAL=os.path.join(ROOT, "gitconfig"),
           ARTIFACTS_DIR=os.path.join(ROOT, "artifacts"))
with open(ENV["GIT_CONFIG_GLOBAL"], "w") as f:
    f.write("[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")
os.makedirs(ENV["ARTIFACTS_DIR"], exist_ok=True)

# A product: a web service and a db with a volume, started by ops/ scripts through Compose.
prod = os.path.join(ROOT, "p", "good")
os.makedirs(os.path.join(prod, "docs", "architecture"))
os.makedirs(os.path.join(prod, "ops"))
open(os.path.join(prod, "docs", "architecture", "app.yaml"), "w").write("""version: 2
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
""")
json.dump({"services": {
    "web": {"build": {"context": ".", "args": ["BDD_REVISION"]}, "ports": ["127.0.0.1::8000"], "restart": "unless-stopped",
            "x-fake": {"role": "web"}},
    "db": {"image": "fake/db", "volumes": ["data:/data"], "restart": "unless-stopped",
           "healthcheck": {"test": ["CMD", "true"]}, "x-fake": {"role": "db"}}},
    "volumes": {"data": {}}}, open(os.path.join(prod, "compose.yaml"), "w"))
compose = 'docker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE"'
scripts = {"build": "build", "start": "up -d", "stop": "down -v"}
for name, sub in scripts.items():
    open(os.path.join(prod, "ops", f"{name}.sh"), "w").write(f"#!/usr/bin/env bash\n{compose} {sub}\n")
for c in ("reset", "dirty", "fingerprint"):
    open(os.path.join(prod, "ops", f"{c}.sh"), "w").write(f"#!/usr/bin/env bash\n{compose} exec -T db {c}\n")
for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "product"]):
    subprocess.run(["git", *a], cwd=prod, check=True, env=ENV, capture_output=True)
head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=prod, capture_output=True, text=True, env=ENV).stdout.strip()
sess = os.path.join(ENV["ARTIFACTS_DIR"], "bdd-review", "skeleton")
S = ["--session", sess]


def ours():
    """What the stand-in still holds of the gates' projects."""
    try:
        st = json.load(open(DS))
    except OSError:
        return {}
    out = {}
    for kind in ("containers", "networks", "volumes", "images"):
        for k, o in (st.get(kind) or {}).items():
            lab = o.get("labels") or o.get("Labels") or {}
            if lab.get("com.docker.compose.project", "").startswith("bdd-launch-"):
                out.setdefault(kind, []).append(k[:12])
    return out


sys.path.insert(0, G)
import projects  # noqa: E402

# 0. A session outside the run's artifacts is refused.
OWNER = str(os.getpid())
rc, out = run(["open", "--session", os.path.join(os.path.dirname(ROOT), "elsewhere"), "--revision", head, "--owner", OWNER], prod)
ok("a session outside the artifacts is refused") if rc == 2 and "not under this run's artifacts" in out else bad(f"outside: {rc} {out}")

# 1. open: two projects, recorded with the given owner; nothing left running.
rc, out = run(["open", *S, "--revision", head, "--owner", OWNER], prod)
state = json.load(open(os.path.join(sess, "session.json"))) if os.path.isfile(os.path.join(sess, "session.json")) else {}
pa, pb = (state.get("projects") or {}).get("a", ""), (state.get("projects") or {}).get("b", "")
recs = {r["project"]: r for r in projects.records()}
running = subprocess.run(["pgrep", "-f", "skeleton.py"], capture_output=True, text=True).stdout.strip()
if (rc == 0 and pa.startswith("bdd-launch-") and pa.endswith("-a") and pb.endswith("-b")
        and recs.get(pa, {}).get("pid") == os.getpid() and recs.get(pb, {}).get("pid") == os.getpid()
        and os.path.isdir(state.get("tree", "")) and not running):
    ok(f"open: copies {pa} and {pb}, recorded with the owner given, the head apart; nothing left running")
else:
    bad(f"open: {rc} {out} {state} {list(recs)} running {running!r}")
rc, out = run(["open", *S, "--revision", head, "--owner", OWNER], prod)
ok("a second open of the same session is refused") if rc == 1 and "already open" in out else bad(f"second open: {rc} {out}")

# 2. The lifecycle, the address and a request, run by the agent directly.
steps = [(["a", "build"], 0), (["a", "start"], 0), (["b", "build"], 0), (["b", "start"], 0)]
for args, want in steps:
    rc, out = run([*S, *args], prod)
    ok(f"{' '.join(args)}") if rc == want else bad(f"{' '.join(args)}: {rc} {out}")
rc, url = run([*S, "a", "url"], prod)
ok(f"a url: {url.strip()}") if rc == 0 and url.startswith("http://127.0.0.1:") else bad(f"a url: {rc} {url}")
rc, out = run([*S, "a", "http", "GET", "/"], prod)
ok("a http GET /: the framework's page") if rc == 0 and "HTTP 200" in out and "fake-framework-marker" in out else bad(f"http /: {rc} {out}")
rc, out = run([*S, "a", "fingerprint"], prod)
fp = out.strip()
run([*S, "b", "dirty"], prod)
rc2, out2 = run([*S, "a", "fingerprint"], prod)
ok("dirty on b leaves a's fingerprint as it was") if rc == 0 and rc2 == 0 and out2.strip() == fp else bad(f"isolation: {fp!r} {out2!r}")

# Two commands side by side (one may hold what the other needs).
procs = [subprocess.Popen([sys.executable, SK, *S, c, "fingerprint"], cwd=prod, env=ENV, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True) for c in ("a", "b")]
outs = [p.communicate(timeout=300)[0] for p in procs]
ok("two commands side by side") if all(p.returncode == 0 for p in procs) else bad(f"side by side: {outs}")

# 3. compose: allowed commands for that copy only; others refused.
rc, out = run([*S, "a", "compose", "ps"], prod)
ok("a compose ps") if rc == 0 else bad(f"compose ps: {rc} {out}")
rc, out = run([*S, "a", "compose", "up", "-d"], prod)
ok("compose up is refused") if rc == 2 and "compose takes one of" in out else bad(f"compose up: {rc} {out}")
rc, out = run([*S, "a", "compose", "stop", "db"], prod)
rc2, out2 = run([*S, "a", "http", "GET", "/__bdd/ready"], prod)
ok("compose stop db: the database is away, and ready says so") if rc == 0 and "HTTP 200" not in out2 else bad(f"db away: {rc} {out} / {out2}")

# 4. close: nothing left, records and checkout released; later commands say the copy is closed.
rc, out = run(["close", *S], prod)
left = ours()
recs = {r["project"] for r in projects.records()}
if rc == 0 and "nothing left" in out and not left and pa not in recs and pb not in recs:
    ok("close: both copies stopped and removed by label; records released")
else:
    bad(f"close: {rc} {out} left {left} records {recs}")
wt = subprocess.run(["git", "worktree", "list"], cwd=prod, capture_output=True, text=True, env=ENV).stdout.strip().splitlines()
ok("the apart checkout is gone") if len(wt) == 1 and not os.path.isdir(state.get("tree", "")) else bad(f"worktrees left: {wt}")
rc, out = run([*S, "a", "url"], prod)
ok("after close: the copy is closed (exit 3)") if rc == 3 and "is closed" in out else bad(f"after close: {rc} {out}")
rc, out = run(["close", *S], prod)
ok("a second close says nothing is left") if rc == 0 and "nothing left" in out else bad(f"second close: {rc} {out}")

# 5. A later round opens again where the last round closed (stage 3a, run 3ac46c91, round 2:
# round 1's closed session.json made open refuse, and the run failed).
rc, out = run(["open", *S, "--revision", head, "--owner", OWNER], prod)
state2 = json.load(open(os.path.join(sess, "session.json"))) if os.path.isfile(os.path.join(sess, "session.json")) else {}
ok("a second round opens again after close") if rc == 0 and not state2.get("closed") and state2.get("projects") else bad(f"reopen: {rc} {out}")
rc, out = run(["open", *S, "--revision", head, "--owner", OWNER], prod)
ok("open over a session still open is refused") if rc == 1 and "already open" in out else bad(f"open over open: {rc} {out}")
rc, out = run(["close", *S], prod)
ok("the second round's session closes: nothing left") if rc == 0 and "nothing left" in out and not ours() else bad(f"close 2: {rc} {out} {ours()}")

# 6. The reviewer's own commands without $ARTIFACTS_DIR (run 3ac46c91, round 1): a session the open
# step made inside a run's artifacts folder is enough; a folder outside any run is still refused.
RUNDIR = os.path.join(ROOT, "ws", "artifacts", "runs", "r-6")
os.makedirs(RUNDIR)
sess6 = os.path.join(RUNDIR, "bdd-review", "skeleton")
rc, out = run(["open", "--session", sess6, "--revision", head, "--owner", OWNER], prod, env=dict(ENV, ARTIFACTS_DIR=RUNDIR))
no_env = {k: v for k, v in ENV.items() if k not in ("ARTIFACTS_DIR", "BDD_ADOPT_ROOT")}
rc2, out2 = run(["--session", sess6, "a", "url"], prod, env=no_env)
ok("without $ARTIFACTS_DIR, a command on the pack's open session is accepted") if rc == 0 and "not under this run's artifacts" not in out2 and rc2 != 2 else bad(f"no env: {rc} {out} / {rc2} {out2}")
rc3, out3 = run(["--session", os.path.join(ROOT, "elsewhere2"), "a", "url"], prod, env=no_env)
ok("without $ARTIFACTS_DIR, a folder outside any run is still refused") if rc3 == 2 and "not under this run's artifacts" in out3 else bad(f"outside no env: {rc3} {out3}")
run(["close", "--session", sess6], prod, env=dict(ENV, ARTIFACTS_DIR=RUNDIR))
ok("nothing of the gates' copies is left") if not ours() else bad(f"left: {ours()}")

print(f"== {fails} failed")
sys.exit(1 if fails else 0)
