"""The snapshot before a merge (plan step 7), inside fakes/run's wall: the pack's provider operations
(.shared/deploy/vercel.py) against a fake Vercel API on this machine (fakes/lib/vercel-fake.py), the
kept copy (live.py) against the Docker and Tailscale shims, the snapshot's steps (snapshot.py), and
its scripts and the merge (snapshot-*.ts, sprint-merge.ts) through the fake host with a forge backed
by real refs. No network, no Docker daemon, no real deploy. The full validation is a stand-in here
(the other fakes and step 9 hold the real one)."""
import atexit
import fcntl
import json
import os
import shlex
import signal
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

W = f"{FAKE_ROOT}/w"
os.makedirs(W)


def bare(rc):
    """A step the bash version ran as a plain command under `set -e`: a failure ends the scenario."""
    if rc != 0:
        sys.stderr.write(f"a step failed (exit {rc}); the scenario stops here\n")
        sys.exit(rc)


# The pack, with a stand-in full validation that records how it was called.
AP = copy_pack(f"{FAKE_ROOT}/pack")
write(f"{AP}/.shared/gates/validate.sh", '''#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
echo "validate.sh $* @ $(git rev-parse HEAD)" >> "$here/validate.log"
case "${1:-}" in lint|requirements|tests|all|foundation) ;; *) echo "validate.sh: no mode $1"; exit 2 ;; esac
code=0
if [ -f "$here/validate.exit" ]; then code="$(cat "$here/validate.exit")"; fi
echo "== the stand-in validation: exit $code"
exit "$code"
''')
D = f"{AP}/.shared/deploy"

# Shims for Docker and Tailscale; git's own identity.
DS = f"{FAKE_ROOT}/docker-state.json"
TS = f"{FAKE_ROOT}/tailscale-state.json"
for name, shim, state in (("docker", "docker-shim.py", DS), ("tailscale", "tailscale-shim.py", TS)):
    write(f"{FAKE_ROOT}/bin/{name}", f'''#!/usr/bin/python3
import os, sys
os.execv("/usr/bin/python3", ["/usr/bin/python3", {os.path.join(FAKES, "lib", shim)!r}, "--state", {state!r}, *sys.argv[1:]])
''', mode=0o755)
os.environ["PATH"] = f"{FAKE_ROOT}/bin:{os.environ['PATH']}"
os.environ["GIT_CONFIG_GLOBAL"] = f"{FAKE_ROOT}/gitconfig"
write(os.environ["GIT_CONFIG_GLOBAL"], "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")

# The credential: written by python, never held in a variable of this scenario, an argument or an
# environment value.
os.mkdir(f"{os.environ['HOME']}/.bdd-pack", 0o700)
os.environ["BDD_DEPLOY_ENV"] = f"{os.environ['HOME']}/.bdd-pack/deploy.env"
os.environ["BDD_LIVE_DIR"] = f"{FAKE_ROOT}/live"
os.environ["BDD_DEPLOY_POLL_SECONDS"] = "0.1"
CRED = os.environ["BDD_DEPLOY_ENV"]
LIVE = os.environ["BDD_LIVE_DIR"]
VS = f"{FAKE_ROOT}/vercel/state.json"
os.makedirs(f"{FAKE_ROOT}/vercel")
must(["python3", "-", CRED, VS], input='''import hashlib, json, os, secrets, sys
cred, vs = sys.argv[1:]
token = "vcp_fake_" + secrets.token_hex(20)
fd = os.open(cred, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(f"VERCEL_TOKEN={token}\\nVERCEL_TEAM=factory\\n")
json.dump({"token_sha256": hashlib.sha256(token.encode()).hexdigest(),
           "integrations": [{"id": "icfg_1", "slug": "neon"}]}, open(vs, "w"))
''')
VPID = subprocess.Popen(["python3", f"{FAKES}/lib/vercel-fake.py", "--state", VS, "--port-file", f"{FAKE_ROOT}/vercel/port"])


@atexit.register
def cleanup():
    VPID.terminate()
    try:
        VPID.wait(timeout=10)
    except subprocess.TimeoutExpired:
        VPID.kill()
    for path, key in ((DS, "containers"), (TS, "foreground")):
        try:
            st = jload(path)
        except (OSError, ValueError):
            continue
        for o in (st.get(key) or {}).values():
            pid = o.get("pid")
            if pid:
                for kill in (lambda: os.killpg(pid, signal.SIGTERM), lambda: os.kill(pid, signal.SIGTERM)):
                    try:
                        kill()
                    except (OSError, TypeError):
                        pass


for _ in range(100):
    if os.path.isfile(f"{FAKE_ROOT}/vercel/port") and os.path.getsize(f"{FAKE_ROOT}/vercel/port") > 0:
        break
    time.sleep(0.1)
os.environ["BDD_VERCEL_API"] = f"http://127.0.0.1:{read(f'{FAKE_ROOT}/vercel/port').strip()}"


def vset(statement):
    """Change the fake Vercel's state: a Python statement on `st`."""
    with open(VS + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        st = jload(VS)
        exec(statement, {"st": st})
        write(VS, json.dumps(st))


# ---------------------------------------------------------------------------------------------
# The forge: a git-backed repository per product, its issues and pull requests.
F = f"{FAKE_ROOT}/forge"
os.makedirs(F)
FSTATE = f"{F}/state.json"
os.environ["FAKE_FORGE_STATE"] = FSTATE
write(FSTATE, json.dumps({"repos": [{"host": "github.com", "path": f"acme/{name}", "git": f"{name}.git",
                          "labels": [{"name": n} for n in ("bdd-sprint", "bdd-sprint-active", "bdd-sprint-blocked", "bdd-product",
                                                           "bdd-in-delivery", "bdd-ready-for-split")],
                          "issues": [{"number": 1, "title": "the product", "body": "<!-- bdd:product -->", "labels": ["bdd-product", "bdd-in-delivery"]}],
                          "pulls": []} for name in ("shop", "plain")], "items": []}))


def fset(statement):
    """Change the fake forge's state: a Python statement on `st`, with repo(name)."""
    with open(os.path.join(F, ".fake-forge.lock"), "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        st = jload(FSTATE)

        def repo(name):
            return next(r for r in st["repos"] if r["path"] == f"acme/{name}")
        exec(statement, {"st": st, "repo": repo})
        write(FSTATE, json.dumps(st, indent=1))


def sprint(product, issue, pr, branch_, run_id):
    """The sprint's issue, its pull request, the run's item."""
    fset(f"r = repo('{product}'); r['issues'].append({{'number': {issue}, 'title': 'Sprint {issue}', 'body': '<!-- bdd:sprint 1 home -->', "
         f"'labels': ['bdd-sprint', 'bdd-sprint-active']}}); r['pulls'].append({{'number': {pr}, 'head': '{branch_}', 'base': 'main', "
         f"'title': 'Sprint {issue}', 'draft': False}}); st['items'].append({{'key': 'issue-{issue}', 'projectKey': 'acme/{product}', 'runs': ['{run_id}']}})")


def gitc(*args):
    return git(*args)


def gitc_ok(*args):
    return git(*args, check_=False).rc == 0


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


def frozen_record(c):
    bare(run(["python3", f"{AP}/.shared/gates/frozen.py", "record"], cwd=c).rc)


def mkproduct(name, wished, nodeploy=False):
    """A product: app.yaml version 2 (services in Docker, the deploy target unless nodeploy), its
    lifecycle scripts (the build records the environment it is given), the deploy files."""
    P = f"{FAKE_ROOT}/p/{name}"
    must(["git", "init", "-q", "--bare", "-b", "main", f"{F}/{name}.git"])
    for sub in ("docs/architecture", "ops", "content", "public", "tests"):
        os.makedirs(f"{P}/{sub}", exist_ok=True)
    must(["git", "-C", P, "init", "-q", "-b", "main"])
    must(["git", "-C", P, "remote", "add", "origin", f"https://github.com/acme/{name}.git"])
    must(["git", "-C", P, "config", f"url.{F}/{name}.git.insteadOf", f"https://github.com/acme/{name}.git"])
    app = APP
    if not nodeploy:
        app += f'''deploy:
  provider: vercel
  project: {wished}
  resources: [{{id: db, integration: neon, plan: free}}]
  secret_names: [DATABASE_URL, APP_SECRET]
  build: vercel
  seed: {{endpoint: /__bdd/seed}}
  files: [vercel.json, content/seed.json, public/index.html]
  probes:
    - {{path: /, status: 200, contains: fake-framework-marker}}
    - {{path: /, status: 200, contains: "seeded 3"}}
'''
    write(f"{P}/docs/architecture/app.yaml", app)
    write(f"{P}/compose.yaml", COMPOSE)
    write(f"{P}/ops/build.sh", f"#!/usr/bin/env bash\nenv | sort >> {shlex.quote(FAKE_ROOT + '/envdump.txt')}\n{COMPOSE_CMD} build\n")
    write(f"{P}/ops/start.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} up -d\n")
    write(f"{P}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down -v\n")
    for c in ("reset", "dirty", "fingerprint"):
        write(f"{P}/ops/{c}.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} exec -T db {c}\n")
    write(f"{P}/vercel.json", "{}\n")
    write(f"{P}/content/seed.json", '{"items": [1, 2, 3]}\n')
    write(f"{P}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p>\n")
    write(f"{P}/README.md", f"# {name}\n")
    write(f"{P}/tests/changes.md", "# changes\n")
    if not nodeploy:
        r_ = run(["python3", f"{D}/vercel.py", "provision", "--repo", f"github.com/acme/{name}", "--phase", "provision"], cwd=P)
        write(f"{W}/provision-{name}.json", r_.out)
        write(f"{W}/provision-{name}.err", r_.err)
        if r_.rc != 0:
            fail(f"provision {name}: {r_.out}{r_.err}".rstrip("\n"))
    frozen_record(P)
    gitc("-C", P, "add", "-A")
    gitc("-C", P, "commit", "-qm", "the foundation")
    gitc("-C", P, "push", "-q", "origin", "main")


def branch(c, name):
    """A sprint branch from the remote's main."""
    gitc("-C", c, "fetch", "-q", "origin")
    gitc("-C", c, "switch", "-q", "-c", name, "origin/main")
    gitc("-C", c, "push", "-q", "origin", name)


def commit(c, message):
    """Everything, committed and pushed."""
    gitc("-C", c, "add", "-A")
    gitc("-C", c, "commit", "-qm", message)
    gitc("-C", c, "push", "-q", "origin", "HEAD")


def repo_of(c):
    return f"github.com/acme/{os.path.basename(c)}"


def head(c):
    return run(["git", "-C", c, "rev-parse", "HEAD"]).out.strip()


def snap(c, run_id, pr, step, *args, extra_env=None):
    """snapshot.py; JSON in W/<run>-<step>.json; its exit status."""
    os.makedirs(f"{W}/art-{run_id}", exist_ok=True)
    env = {"WORKFLOW_ID": run_id, "ARTIFACTS_DIR": f"{W}/art-{run_id}", **(extra_env or {})}
    r_ = run(["python3", f"{D}/snapshot.py", step, "--repo", repo_of(c), "--pr", str(pr), *args], cwd=c, extra_env=env)
    write(f"{W}/{run_id}-{step}.json", r_.out)
    write(f"{W}/{run_id}-{step}.err", r_.err)
    return r_.rc


def ok_(rc):
    return rc == 0


def field(name, key):
    """A field of the JSON a step (<name>.json) or a script (<name>.out) printed, as Python prints it."""
    f = f"{W}/{name}.json"
    if not os.path.isfile(f):
        f = f"{W}/{name}.out"
    try:
        v = jload(f).get(key)
    except (OSError, ValueError, AttributeError):
        return "?"
    return json.dumps(v) if isinstance(v, (dict, list)) else str(v)


def cat(*names):
    return "".join(read(f"{W}/{n}", "") for n in names).rstrip("\n")


def h(name, c, run_id, script, **inputs):
    """A pack script through the fake host, from the pack copy; out/err in W/<name>.*, log in F."""
    os.makedirs(f"{W}/art-{run_id}", exist_ok=True)
    sprint_n = next(i["key"][6:] for i in jload(FSTATE)["items"] if run_id in i["runs"])
    r_ = host(script, state=FSTATE, log=f"{F}/{name}.log", cwd=c, pack=AP,
              inputs={"repo": repo_of(c), "sprint": sprint_n, **inputs},
              engine={"WORKFLOW_ID": run_id, "ARTIFACTS_DIR": f"{W}/art-{run_id}", "BASE_BRANCH": "main"})
    write(f"{W}/{name}.out", r_.out)
    write(f"{W}/{name}.err", r_.err)
    return r_.rc == 0


def base_of(c):
    gitc("-C", c, "fetch", "-q", "origin")
    return run(["git", "-C", c, "merge-base", "origin/main", "HEAD"]).out.strip()


def serves(url, sha):
    """The URL's revision answers the commit."""
    try:
        return urllib.request.urlopen(url + "/__bdd/revision", timeout=5).read().decode().strip() == sha
    except Exception:
        return False


def live_state(name):
    return json.dumps(jload(f"{LIVE}/acme__{name}/state.json"))


def provision(c, repo, env=None, merge=False):
    r_ = run(["python3", f"{D}/vercel.py", "provision", "--repo", repo, "--phase", "provision"], cwd=c, env=env, merge=merge)
    return r_


# =============================================================================================
# B. Provision: created once, read back after; a name the pack did not create is never adopted;
#    a create whose answer was lost is found again, not made twice.
S = f"{FAKE_ROOT}/p/shop"
mkproduct("shop", "shop")
judge(r'''import json, os, sys
out, s, vs = json.load(open(sys.argv[1])), sys.argv[2], json.load(open(sys.argv[3]))
dj = json.load(open(os.path.join(s, "docs/deploy.json")))
ok = out["ok"] and out["project"]["name"] == "shop" and any("project shop" in c for c in out["created"]) \
    and any("neon store shop-db" in c for c in out["created"]) and sorted(out["generated"]) == ["APP_SECRET", "BDD_SEED_KEY"]
print("ok   provision created the project, the neon store, APP_SECRET and the seed key (DATABASE_URL came with the store)" if ok else f"FAIL provision: {out}")
ok = dj["project"]["id"] == out["project"]["id"] and dj["team"] == "factory" and dj["git_auto_deploy"] is False \
    and dj["url"].endswith("/a/shop.vercel.app") and dj["resources"][0]["store"].startswith("store_")
print("ok   docs/deploy.json records the ids and the permanent address, team factory, no Git auto-deploy" if ok else f"FAIL deploy.json {dj}")
text = json.dumps(dj)
values = [e["value"] for envs in vs["envs"].values() for e in envs.values()]
print("ok   docs/deploy.json holds no secret value" if values and not any(v in text for v in values) else f"FAIL secret in {dj}")
p = vs["projects"][out["project"]["id"]]
print("ok   the project has no Git repository linked" if p.get("link") is None else "FAIL linked")
''', f"{W}/provision-shop.json", S, VS)
r = provision(S, "github.com/acme/shop")
try:
    counts = (lambda d: f"{len(d['created'])} {len(d['generated'])}")(json.loads(r.out))
except (ValueError, KeyError):
    counts = "?"
if r.rc == 0 and counts == "0 0" and not run(["git", "-C", S, "status", "--porcelain"]).out.strip():
    ok("provision again creates nothing and writes docs/deploy.json the same")
else:
    fail(f"provision again: exit {r.rc}: {r.out.rstrip()}")
O = f"{FAKE_ROOT}/p/other"
os.makedirs(f"{O}/docs/architecture")
write(f"{O}/docs/architecture/app.yaml", read(f"{S}/docs/architecture/app.yaml"))
must(["git", "-C", O, "init", "-q"])
r = provision(O, "github.com/acme/other")
if '"name": "shop-bdd-' in r.out:
    ok("a wished name taken by a project the pack did not create for this product gets the product's suffix")
else:
    fail(f"taken name: {r.out.rstrip()}")
vset('st["failures"].append({"method": "POST", "path": "/v11/projects", "status": 502, "times": 1, "after": True})')
C2 = f"{FAKE_ROOT}/p/crashy"
os.makedirs(f"{C2}/docs/architecture")
write(f"{C2}/docs/architecture/app.yaml", read(f"{S}/docs/architecture/app.yaml").replace("project: shop", "project: crashy"))
must(["git", "-C", C2, "init", "-q"])
r1 = provision(C2, "github.com/acme/crashy")
r2 = provision(C2, "github.com/acme/crashy")
judge(r'''import json, sys
vs, rc1, rc2, out2 = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
named = [p for p in vs["projects"].values() if p["name"].startswith("crashy")]
ok = rc1 == "1" and rc2 == "0" and len(named) == 1 and named[0]["name"] == "crashy" and out2["project"]["name"] == "crashy"
print("ok   a create whose answer was lost: the run fails (provider), the next finds its project by its intent: one project, no suffix"
      if ok else f"FAIL lost create: {rc1} {rc2} {[p['name'] for p in named]} {out2}")
''', VS, r1.rc, r2.rc, r2.out.rstrip("\n"))

# =============================================================================================
# A. The credential and the API base: refused before anything is sent.
CR = f"{FAKE_ROOT}/creds"
os.makedirs(f"{CR}/dir")
os.symlink(CRED, f"{CR}/link.env")
write(f"{CR}/dir/open.env", read(CRED))
os.chmod(f"{CR}/dir/open.env", 0o644)
write(f"{CR}/dir/empty.env", "VERCEL_TEAM=factory\n")
os.chmod(f"{CR}/dir/empty.env", 0o600)
os.symlink(f"{CR}/dir", f"{CR}/linkdir")
fd = os.open(f"{CR}/dir/wrong.env", os.O_WRONLY | os.O_CREAT, 0o600)
os.write(fd, b"VERCEL_TOKEN=not-the-accepted-one\n")
os.close(fd)
os.chmod(f"{CR}/dir", 0o700)
CK = f"{FAKE_ROOT}/cred-ck"
write(f"{CK}/docs/architecture/app.yaml", read(f"{S}/docs/architecture/app.yaml").replace("project: shop", "project: credck"))


def cred_case(why, cred_file, cls, words):
    r_ = run(["python3", f"{D}/vercel.py", "provision", "--repo", "github.com/acme/credck", "--phase", "provision"], cwd=CK, merge=True,
             extra_env={"BDD_DEPLOY_ENV": cred_file})
    if f'"class": "{cls}"' in r_.out and words in r_.out:
        ok(f"credential: {why} ({cls})")
    else:
        fail(f"credential {why}: {r_.out.rstrip()}")


cred_case("a credential file reached through a link is refused", f"{CR}/link.env", "token", "is a link")
cred_case("a credential file open to others is refused", f"{CR}/dir/open.env", "token", "mode 600")
cred_case("a credential folder reached through a link is refused", f"{CR}/linkdir/wrong.env", "token", "is a link")
cred_case("a credential file without a token stops (no token)", f"{CR}/dir/empty.env", "token", "no VERCEL_TOKEN")
r = run(["python3", f"{D}/vercel.py", "status", "--repo", "github.com/acme/shop"], cwd=FAKE_ROOT, merge=True,
        extra_env={"BDD_VERCEL_API": "https://evil.example"})
if r.rc == 2 and "127.0.0.1" in r.out:
    ok("an API base other than this machine is refused (exit 2)")
else:
    fail(f"api base: exit {r.rc}: {r.out.rstrip()}")
no_cred = {k: v for k, v in os.environ.items() if k != "BDD_DEPLOY_ENV"}
r = run(["python3", f"{D}/vercel.py", "provision", "--repo", "github.com/acme/credck", "--phase", "provision"], cwd=CK, merge=True, env=no_cred)
if r.rc == 2 and "never the real one" in r.out:
    ok("the fake's transport never takes the real credential file")
else:
    fail(f"real credential over the fake: exit {r.rc}: {r.out.rstrip()}")
r = run(["python3", f"{D}/vercel.py", "remove", "--repo", "github.com/acme/shop"], cwd=FAKE_ROOT, merge=True)
if r.rc == 2 and "none deletes" in r.out:
    ok("there is no delete operation")
else:
    fail(f"delete op: exit {r.rc}: {r.out.rstrip()}")

# =============================================================================================
# C. S1: a snapshot that passes, then the merge.
sprint("shop", 2, 3, "sprint-1", "run-s1")
branch(S, "sprint-1")
write(f"{S}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 1</p>\n")
frozen_record(S)
commit(S, "sprint 1")
A = head(S)
if h("t1", S, "run-s1", ".shared/scripts/snapshot-target.ts", pr=3, kind="coding"):
    if field("t1", "deploy") == "True" and field("t1", "head") == A:
        ok("target: the pull request at HEAD, clean and published; a deploy target")
    else:
        fail(f"target: {cat('t1.out')}")
else:
    fail(f"target: {cat('t1.err')}")
ok("reserve: the product reserved for run-s1") if ok_(snap(S, "run-s1", 3, "reserve")) else fail(f"reserve: {cat('run-s1-reserve.json')}")
if ok_(snap(S, "run-s1", 3, "begin")) and field("run-s1-begin", "attempt") == "1":
    ok("begin: attempt 1 debited")
else:
    fail(f"begin: {cat('run-s1-begin.json', 'run-s1-begin.err')}")
ok(f"local: a candidate copy of {A} staged") if ok_(snap(S, "run-s1", 3, "local")) else fail(f"local: {cat('run-s1-local.json', 'run-s1-local.err')}")
L1 = field("run-s1-local", "url")
ok(f"the candidate answers {A} on 127.0.0.1") if serves(L1, A) else fail(f"candidate revision at {L1}")
if ok_(snap(S, "run-s1", 3, "remote")) and field("run-s1-remote", "verdict") == "pass":
    ok("remote: deployed, revision, seeded (3), content and probes pass")
else:
    fail(f"remote: {cat('run-s1-remote.json', 'run-s1-remote.err')}")
if ok_(snap(S, "run-s1", 3, "cutover")):
    ok("cutover: the permanent address and the kept copy switched")
else:
    fail(f"cutover: {cat('run-s1-cutover.json', 'run-s1-cutover.err')}")
B1 = base_of(S)
if ok_(snap(S, "run-s1", 3, "evidence", "--base", B1, "--product", "1", "--sprint", "2")):
    ok("evidence recorded")
else:
    fail(f"evidence: {cat('run-s1-evidence.json', 'run-s1-evidence.err')}")
judge(r'''import json, sys, urllib.request
ev, a, st, ts, vs = json.load(open(sys.argv[1])), sys.argv[2], json.loads(sys.argv[3]), json.load(open(sys.argv[4])), json.load(open(sys.argv[5]))
ok = ev["head"] == a and ev["local"]["revision"] == a and ev["remote"]["revision"] == a and ev["deploy"] is True and ev["database"]
print("ok   the evidence: head, base, both serving revisions, the deployment and the database ids" if ok else f"FAIL evidence {ev}")
rev = urllib.request.urlopen(ev["remote"]["url"] + "/__bdd/revision", timeout=5).read().decode()
print("ok   the permanent address answers the head" if rev == a else f"FAIL permanent answers {rev}")
fg = [f for f in (ts.get("foreground") or {}).values()]
ok = len(fg) == 1 and fg[0]["target"] == st["current"]["url"] and str(st["tailscale"]["port"]) == str(fg[0]["port"])
print("ok   one Tailscale serve session maps the kept copy, its process recorded" if ok else f"FAIL tailscale {fg} {st['tailscale']}")
dep = [d for d in vs["deployments"].values() if d["meta"].get("bddSha") == a]
ok = len(dep) == 1 and dep[0]["target"] == "production" and dep[0]["autoAssignCustomDomains"] is False and dep[0]["env"]["BDD_REVISION"] == a
print("ok   one production deployment that took no domain, built with BDD_REVISION" if ok else f"FAIL deployments {dep}")
''', f"{W}/run-s1-evidence.json", A, live_state("shop"), TS, VS)
EVIDENCE1 = read(f"{W}/run-s1-evidence.json").rstrip("\n")
if h("pub1", S, "run-s1", ".shared/scripts/snapshot-publish.ts", evidence=EVIDENCE1):
    ok("publish: the links on the issue and the pull request")
else:
    fail(f"publish: {cat('pub1.err')}")
if not h("pub1b", S, "run-s1", ".shared/scripts/snapshot-publish.ts", evidence=EVIDENCE1):
    fail(f"publish again: {cat('pub1b.err')}")
if h("rep1", S, "run-s1", ".shared/scripts/snapshot-report.ts", pr=3) and field("rep1", "passed") == "True":
    ok("report: passed at the head")
else:
    fail(f"report: {cat('rep1.out', 'rep1.err')}")
judge(r'''import json, sys
st = json.load(open(sys.argv[1]))
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
issue = next(i for i in r["issues"] if i["number"] == 2)
pr = next(p for p in r["pulls"] if p["number"] == 3)
mark = lambda cs: [c for c in cs if c["body"].startswith("<!-- bdd:snapshot -->")]
ok = len(mark(issue["comments"])) == 1 and len(mark(pr["comments"])) == 1 and "fake-mac.tail0000.ts.net" in mark(issue["comments"])[0]["body"]
print("ok   one snapshot comment on the issue and one on the pull request (published twice), with the Tailscale address" if ok else f"FAIL comments {issue['comments']} {pr['comments']}")
''', FSTATE)
# Another run of the same product while run-s1 holds it: refused.
if ok_(snap(S, "run-other", 3, "reserve")):
    fail("a second run reserved a reserved product")
elif "reserved by run run-s1" in cat("run-other-reserve.json"):
    ok("a concurrent run of the same product is refused while the reservation holds")
else:
    fail(f"concurrent: {cat('run-other-reserve.json')}")
# Stale evidence: the head moved after the snapshot; another base.
gitc("-C", S, "commit", "-q", "--allow-empty", "-m", "after the snapshot")
if ok_(snap(S, "run-s1", 3, "recheck", "--base", B1)):
    fail("recheck passed a head the snapshot did not cover")
elif "stale" in cat("run-s1-recheck.json"):
    ok("stale evidence: a head after the snapshot is refused at the merge")
else:
    fail(f"stale: {cat('run-s1-recheck.json')}")
gitc("-C", S, "reset", "-q", "--hard", A)
fail("recheck passed another base") if ok_(snap(S, "run-s1", 3, "recheck", "--base", A)) else ok("evidence for another base is refused")
if ok_(snap(S, "run-s1", 3, "recheck", "--base", B1)):
    ok("recheck: the evidence is for HEAD and its base; both copies answer it")
else:
    fail(f"recheck: {cat('run-s1-recheck.json')}")
# The merge, then its bookkeeping from the forge's own merge commit.
write(f"{W}/art-run-s1/pr", "3\n")
ok("sprint-merge merges #3") if h("m1", S, "run-s1", ".shared/scripts/sprint-merge.ts", product=1, pr=3, kind="coding") else fail(f"merge: {cat('m1.err')}")
judge(r'''import json, subprocess, sys
st, g, a, vlog, live = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], open(sys.argv[4]).read(), json.loads(sys.argv[5])
main = subprocess.run(["git", "--git-dir", g, "rev-parse", "refs/heads/main"], capture_output=True, text=True).stdout.strip()
parents = subprocess.run(["git", "--git-dir", g, "rev-parse", f"{main}^2"], capture_output=True, text=True).stdout.strip()
print("ok   the forge's main is a merge commit of the head" if parents == a else f"FAIL main {main} ^2 {parents}")
it = next(i for i in st["items"] if i["key"] == "issue-2")
ok = it.get("merged", {}).get("via") == "forge" and it["merged"]["commit"] == main and it.get("landing", {}).get("branch") == "main"
print("ok   the item records the merge from the forge (its landed commit) and the landing" if ok else f"FAIL item {it}")
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
issue = next(i for i in r["issues"] if i["number"] == 2)
prod = next(i for i in r["issues"] if i["number"] == 1)
ok = issue["state"] == "closed" and "bdd-sprint-active" not in issue["labels"] and "bdd-ready-for-split" in prod["labels"]
print("ok   the sprint closed, its labels set, the product ready for the next split" if ok else f"FAIL labels {issue} {prod}")
print("ok   the merge ran the full validation (mode all, a coding sprint) against the base" if f"validate.sh all --base" in vlog else f"FAIL validate log {vlog}")
print("ok   the reservation is released at the merge" if live["reservation"] is None else f"FAIL reservation {live['reservation']}")
''', FSTATE, f"{F}/shop.git", A, f"{AP}/.shared/gates/validate.log", live_state("shop"))

# =============================================================================================
# D. S2: fail → repair → pass; the copy before is retired. Its stop script refuses (for E below).
sprint("shop", 4, 5, "sprint-2", "run-s2")
branch(S, "sprint-2")
write(f"{S}/vercel.json", '{"fake": {"build": "error"}}\n')
write(f"{S}/ops/stop.sh", '#!/usr/bin/env bash\necho "this copy refuses to stop"\nexit 1\n')
frozen_record(S)
commit(S, "sprint 2")
B = head(S)
if not ok_(snap(S, "run-s2", 5, "reserve")):
    fail(f"reserve s2: {cat('run-s2-reserve.json')}")
bare(snap(S, "run-s2", 5, "begin"))
if not ok_(snap(S, "run-s2", 5, "local")):
    fail(f"local s2: {cat('run-s2-local.json')}")
if ok_(snap(S, "run-s2", 5, "remote")) and field("run-s2-remote", "verdict") == "repair" and field("run-s2-remote", "class") == "build":
    ok("a build error is repairable: verdict repair (class build), the log's reason given")
else:
    fail(f"s2 remote: {cat('run-s2-remote.json', 'run-s2-remote.err')}")
if "deploy configuration is broken" in cat("run-s2-remote.json"):
    ok("the build log's line is in the reason")
else:
    fail(f"reason: {cat('run-s2-remote.json')}")
judge(r'''import json, sys
st, b = json.loads(sys.argv[1]), sys.argv[2]
ok = b not in st["candidates"] and st["current"]["sha"] != b
print("ok   the failed attempt's candidate copy is retired; the copy before still serves" if ok else f"FAIL candidates {list(st['candidates'])} current {st['current']['sha']}")
''', live_state("shop"), B)
ok(f"the previous copy still answers {A}") if serves(L1, A) else fail("previous copy")
write(f"{S}/vercel.json", "{}\n")  # the repair (an agent's edit, here by hand)
if ok_(snap(S, "run-s2", 5, "scope")) and field("run-s2-scope", "paths") == '["vercel.json"]':
    ok("scope: the repair changed a deploy file only")
else:
    fail(f"scope: {cat('run-s2-scope.json')}")
B2B = base_of(S)
if ok_(snap(S, "run-s2", 5, "commit", "--kind", "coding", "--base", B2B, "--approved", "true", "--why", "vercel.json no longer breaks the build")):
    ok("commit: the approved repair committed and pushed, then validated")
else:
    fail(f"commit: {cat('run-s2-commit.json', 'run-s2-commit.err')}")
B2 = head(S)
judge(r'''import json, os, subprocess, sys
s, b2, g = sys.argv[1:]
there = subprocess.run(["git", "--git-dir", g, "rev-parse", "refs/heads/sprint-2"], capture_output=True, text=True).stdout.strip()
print("ok   the repair's commit is on the remote at once" if there == b2 else f"FAIL remote {there} {b2}")
lines = open(os.path.join(s, "tests/changes.md")).read().splitlines()
print("ok   tests/changes.md gained its requirements: line" if any(l.startswith("requirements: deploy repair (snapshot attempt 1") for l in lines) else f"FAIL changes.md {lines}")
files = subprocess.run(["git", "-C", s, "show", "--name-only", "--format=", "HEAD"], capture_output=True, text=True).stdout.split()
print("ok   the commit holds the deploy file, the line and the frozen record only" if sorted(files) == ["docs/frozen.json", "tests/changes.md", "vercel.json"] else f"FAIL files {files}")
''', S, B2, f"{F}/shop.git")
if ok_(snap(S, "run-s2", 5, "begin")) and field("run-s2-begin", "attempt") == "2":
    ok("attempt 2 at the repaired head")
else:
    fail(f"begin 2: {cat('run-s2-begin.json', 'run-s2-begin.err')}")
if ok_(snap(S, "run-s2", 5, "local")) and ok_(snap(S, "run-s2", 5, "remote")) and field("run-s2-remote", "verdict") == "pass":
    ok("attempt 2 passes")
else:
    fail(f"attempt 2: {cat('run-s2-remote.json')}")
vset('st["alias_lag"] = 2')
if ok_(snap(S, "run-s2", 5, "cutover")):
    ok("cutover at the repaired head, after the address answered 404 twice right after the switch")
else:
    fail(f"cutover s2: {cat('run-s2-cutover.json', 'run-s2-cutover.err')}")
if not ok_(snap(S, "run-s2", 5, "evidence", "--base", B2B, "--product", "1", "--sprint", "4")):
    fail("evidence s2")
judge(r'''import json, os, sys
st, a, b2, ds, ev = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3], json.load(open(sys.argv[4])), json.load(open(sys.argv[5]))
ok = st["current"]["sha"] == b2 and a not in st["candidates"]
print("ok   the repaired head serves; the copy of the sprint before is retired" if ok else f"FAIL current {st['current']['sha']}")
left = [c for c in ds["containers"].values() if c["labels"].get("com.docker.compose.project", "").endswith(a[:8])]
print("ok   nothing of the retired copy is left in Docker" if not left else f"FAIL left {left}")
print("ok   its tree is removed" if not any(a[:12] in n for n in os.listdir(os.path.dirname(st["current"]["tree"]))) else "FAIL tree left")
print("ok   the evidence says the validation ran at the repaired head" if "repair" in ev["validation"] and ev["attempts"] == 2 else f"FAIL evidence {ev}")
''', live_state("shop"), A, B2, DS, f"{W}/run-s2-evidence.json")

# Merge drift and a lost merge answer (the PR of S2).
write(f"{W}/art-run-s2/pr", "5\n")
if not h("t2a", S, "run-s2", ".shared/scripts/snapshot-target.ts", pr=5, kind="coding"):
    fail(f"target s2: {cat('t2a.err')}")
# The forge lags behind a push that has landed (exec smoke 6: right after the seal's push the pull
# request still read the round's head): the target reads it again, saying so, until it catches up.
fset("p = next(x for x in repo('shop')['pulls'] if x['number'] == 5); p['head_revision'] = 'f' * 40; p['lag_reads'] = 2")
os.makedirs(f"{W}/art-run-s2", exist_ok=True)
lag = host(".shared/scripts/snapshot-target.ts", state=FSTATE, log=f"{F}/t2lag.log", cwd=S, pack=AP,
           inputs={"repo": repo_of(S), "sprint": next(i["key"][6:] for i in jload(FSTATE)["items"] if "run-s2" in i["runs"]),
                   "pr": 5, "kind": "coding"},
           engine={"WORKFLOW_ID": "run-s2", "ARTIFACTS_DIR": f"{W}/art-run-s2", "BASE_BRANCH": "main", "BDD_FORGE_LAG_MS": "3000"})
if lag.rc == 0 and "reading it again" in lag.err:
    ok("the forge lags behind a landed push: the target reads the pull request again until it catches up")
else:
    fail(f"forge lag: exit {lag.rc}: {lag.err[-400:]}")
TMP = f"{FAKE_ROOT}/other-clone"
gitc("clone", "-q", f"{F}/shop.git", TMP)
MAIN0 = run(["git", "--git-dir", f"{F}/shop.git", "rev-parse", "refs/heads/main"]).out.strip()
if gitc_ok("-C", TMP, "commit", "-q", "--allow-empty", "-m", "someone else's commit on main"):
    gitc("-C", TMP, "push", "-q", "origin", "HEAD:main")
if h("m2a", S, "run-s2", ".shared/scripts/sprint-merge.ts", product=1, pr=5, kind="coding"):
    fail("merged with a moved base")
elif "moved after the branch was cut" in cat("m2a.err"):
    ok("base drift: the merge stops, saying so on the issue")
else:
    fail(f"base drift: {cat('m2a.err')}")
must(["git", "--git-dir", f"{F}/shop.git", "update-ref", "refs/heads/main", MAIN0])
if gitc_ok("-C", TMP, "fetch", "-q", "origin") and gitc_ok("-C", TMP, "switch", "-q", "-c", "x", "origin/sprint-2") \
        and gitc_ok("-C", TMP, "commit", "-q", "--allow-empty", "-m", "pushed past the snapshot"):
    gitc("-C", TMP, "push", "-q", "origin", "HEAD:sprint-2")
if h("m2b", S, "run-s2", ".shared/scripts/sprint-merge.ts", product=1, pr=5, kind="coding"):
    fail("merged with a moved head")
elif "is not this checkout's" in cat("m2b.err"):
    ok("head drift: the merge stops")
else:
    fail(f"head drift: {cat('m2b.err')}")
must(["git", "--git-dir", f"{F}/shop.git", "update-ref", "refs/heads/sprint-2", B2])
fset("st.setdefault('failures', []).append({'op': 'pr.merge', 'kind': 'unavailable', 'times': 1, 'apply': True, 'outcome': 'outcome_unknown'})")
if h("m2c", S, "run-s2", ".shared/scripts/sprint-merge.ts", product=1, pr=5, kind="coding"):
    fail("a lost merge answer passed")
else:
    ok("a lost merge answer: the run stops (the forge may have merged)")
# A workflow resume runs the snapshot's target again (always_run) before the merge node: on the
# pull request merged at this head it answers as before, so nothing after it is redone.
if (h("t2b", S, "run-s2", ".shared/scripts/snapshot-target.ts", pr=5, kind="coding")
        and field("t2b", "head") == field("t2a", "head") and field("t2b", "base") == field("t2a", "base") and field("t2b", "deploy") == "True"):
    ok("resumed after the lost answer: the target of the merged pull request answers as before")
else:
    fail(f"target after merge: {cat('t2b.out', 't2b.err')}")
if h("m2d", S, "run-s2", ".shared/scripts/sprint-merge.ts", product=1, pr=5, kind="coding"):
    ok("resumed: the merged pull request is reconciled, not merged again")
else:
    fail(f"resume: {cat('m2d.err')}")
judge(r'''import json, subprocess, sys
st, g, b2, out = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], json.loads(open(sys.argv[4]).read())
main = subprocess.run(["git", "--git-dir", g, "rev-parse", "refs/heads/main"], capture_output=True, text=True).stdout.strip()
merges = int(subprocess.run(["git", "--git-dir", g, "rev-list", "--count", "--merges", main], capture_output=True, text=True).stdout)
it = next(i for i in st["items"] if i["key"] == "issue-4")
ok = out["commit"] == main and it["merged"]["commit"] == main and it["merged"]["via"] == "forge" and merges == 2
print("ok   the bookkeeping uses the forge's merge commit; one merge only" if ok else f"FAIL {out} {it.get('merged')} merges {merges}")
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
print("ok   the sprint is closed" if next(i for i in r["issues"] if i["number"] == 4)["state"] == "closed" else "FAIL not closed")
''', FSTATE, f"{F}/shop.git", B2, f"{W}/m2d.out")

# =============================================================================================
# E. S3: three failures: no merge, the reason on the issue, the previous copy still serving.
sprint("shop", 6, 7, "sprint-3", "run-s3")
branch(S, "sprint-3")
write(f"{S}/vercel.json", '{"fake": {"build": "error"}}\n')
frozen_record(S)
commit(S, "sprint 3")
if not ok_(snap(S, "run-s3", 7, "reserve")):
    fail(f"reserve s3: {cat('run-s3-reserve.json')}")
B3 = base_of(S)
for n in (1, 2, 3):
    bare(snap(S, "run-s3", 7, "begin"))
    if not ok_(snap(S, "run-s3", 7, "local")):
        fail(f"local s3/{n}")
    rc = snap(S, "run-s3", 7, "remote")
    if n < 3:
        if field("run-s3-remote", "verdict") != "repair":
            fail(f"s3 attempt {n}: {cat('run-s3-remote.json')}")
        write(f"{S}/vercel.json", f'{{"fake": {{"build": "error"}}, "tries": {n}}}\n')  # a repair that does not repair
        if not (ok_(snap(S, "run-s3", 7, "scope")) and ok_(snap(S, "run-s3", 7, "commit", "--kind", "coding", "--base", B3, "--approved", "true", "--why", f"try {n}"))):
            fail(f"s3 commit {n}: {cat('run-s3-commit.json')}")
    else:
        if rc == 1 and field("run-s3-remote", "verdict") == "stop" and "3 attempts failed" in cat("run-s3-remote.json"):
            ok("the third failure stops the snapshot: no attempt left")
        else:
            fail(f"s3 attempt 3: rc {rc} {cat('run-s3-remote.json')}")
if ok_(snap(S, "run-s3", 7, "begin")) and field("run-s3-begin", "attempt") == "3":
    ok("run again, the spent attempt is continued, never a fourth")
else:
    fail(f"begin after 3: {cat('run-s3-begin.json', 'run-s3-begin.err')}")
if ok_(snap(S, "run-s3", 7, "remote")):
    fail("a spent attempt passed")
if h("rep3", S, "run-s3", ".shared/scripts/snapshot-report.ts", pr=7):
    fail("the report passed a stopped snapshot")
else:
    ok("report: the run fails, no merge")
judge(r'''import json, sys, urllib.request
st, live, b2 = json.load(open(sys.argv[1])), json.loads(sys.argv[2]), sys.argv[3]
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
c = [x for x in next(i for i in r["issues"] if i["number"] == 6)["comments"] if x["body"].startswith("<!-- bdd:snapshot-stopped -->")]
ok = len(c) == 1 and "3 attempts failed" in c[0]["body"] and b2 in c[0]["body"]
print("ok   the reason is on the issue, with the copy that still serves" if ok else f"FAIL stop comment {c}")
rev = urllib.request.urlopen(live["current"]["url"] + "/__bdd/revision", timeout=5).read().decode()
print("ok   the previous copy still serves its commit" if live["current"]["sha"] == b2 and rev == b2 else f"FAIL current {live['current']['sha']} answers {rev}")
print("ok   no candidate of the stopped run is left" if not live["candidates"] else f"FAIL candidates {list(live['candidates'])}")
print("ok   the stopped run gave the reservation back" if live["reservation"] is None else f"FAIL reservation {live['reservation']}")
''', FSTATE, live_state("shop"), B2)
write(f"{W}/art-run-s3/pr", "7\n")
if h("m3", S, "run-s3", ".shared/scripts/sprint-merge.ts", product=1, pr=7, kind="coding"):
    fail("merged without evidence")
elif "no snapshot evidence" in cat("m3.err"):
    ok("the merge refuses a pull request without snapshot evidence")
else:
    fail(f"m3: {cat('m3.err')}")

# =============================================================================================
# F. S4: an outage stops the run, the attempt stays open; resumed, it continues (no debit) and
#    the old copy, whose stop refuses, is removed by its label.
sprint("shop", 8, 9, "sprint-4", "run-s4")
branch(S, "sprint-4")
write(f"{S}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 4</p>\n")
write(f"{S}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down -v\n")
frozen_record(S)
commit(S, "sprint 4")
C4 = head(S)
bare(snap(S, "run-s4", 9, "reserve"))
bare(snap(S, "run-s4", 9, "begin"))
if not ok_(snap(S, "run-s4", 9, "local")):
    fail("local s4")
vset('st["failures"].append({"method": "POST", "path": "/v13/deployments", "status": 503, "times": 1})')
rc = snap(S, "run-s4", 9, "remote")
if rc == 1 and field("run-s4-remote", "class") == "provider" and field("run-s4-remote", "verdict") == "stop":
    ok("an outage (503) stops the run with the reason: class provider, no repair")
else:
    fail(f"outage: rc {rc} {cat('run-s4-remote.json')}")
vset('st["failures"].append({"method": "GET", "path": "/v9/projects", "status": 401, "times": 1})')
r = provision(S, "github.com/acme/shop")
if '"class": "auth"' in r.out and '"repairable": false' in r.out:
    ok("a refused credential (401) is class auth, not repairable")
else:
    fail(f"auth: {r.out.rstrip()}")
if ok_(snap(S, "run-s4", 9, "begin")) and field("run-s4-begin", "attempt") == "1" and field("run-s4-begin", "resumed") == "True":
    ok("resumed after the outage: the same attempt, nothing debited")
else:
    fail(f"resume s4: {cat('run-s4-begin.json')}")
if ok_(snap(S, "run-s4", 9, "local")) and ok_(snap(S, "run-s4", 9, "remote")) and field("run-s4-remote", "verdict") == "pass":
    ok("the resumed attempt passes")
else:
    fail(f"s4 remote: {cat('run-s4-remote.json')}")
if ok_(snap(S, "run-s4", 9, "cutover")):
    ok("cutover s4")
else:
    fail(f"cutover s4: {cat('run-s4-cutover.json', 'run-s4-cutover.err')}")
judge(r'''import json, sys
out, st, b2, c4, ds = json.load(open(sys.argv[1])), json.loads(sys.argv[2]), sys.argv[3], sys.argv[4], json.load(open(sys.argv[5]))
ok = any("its stop failed" in p for p in out["problems"]) and st["current"]["sha"] == c4
print("ok   an old copy that refuses to stop is reported, and removed by its project's label" if ok else f"FAIL problems {out}")
left = [c for c in ds["containers"].values() if c["labels"].get("com.docker.compose.project", "").endswith(b2[:8])]
print("ok   nothing of it is left in Docker; its record is gone" if not left and b2 not in st["candidates"] else f"FAIL left {left} {list(st['candidates'])}")
''', f"{W}/run-s4-cutover.json", live_state("shop"), B2, C4, DS)
snap(S, "run-s4", 9, "release")

# =============================================================================================
# G. Crash mid-attempt: the attempt is continued, the deployment found again, not made twice.
sprint("shop", 10, 11, "sprint-5", "run-s5")
branch(S, "sprint-5")
write(f"{S}/content/seed.json", '{"items": [1, 2, 3], "five": true}\n')
frozen_record(S)
commit(S, "sprint 5")
D5 = head(S)
bare(snap(S, "run-s5", 11, "reserve"))
bare(snap(S, "run-s5", 11, "begin"))
if not ok_(snap(S, "run-s5", 11, "local")):
    fail("local s5")
vset('st["build_delay"] = 30')
with open(f"{W}/s5-crash.out", "w") as fh:
    RP = subprocess.Popen(["python3", f"{D}/snapshot.py", "remote", "--repo", "github.com/acme/shop", "--pr", "11"], cwd=S,
                          env={**os.environ, "WORKFLOW_ID": "run-s5", "ARTIFACTS_DIR": f"{W}/art-run-s5"}, stdout=fh, stderr=subprocess.STDOUT)
for _ in range(100):
    try:
        if any(d_["meta"].get("bddSha") == D5 for d_ in jload(VS)["deployments"].values()):
            break
    except (OSError, ValueError):
        pass
    time.sleep(0.1)
time.sleep(0.5)
RP.kill()
RP.wait()
vset('st["build_delay"] = 0')
if ok_(snap(S, "run-s5", 11, "begin")) and field("run-s5-begin", "attempt") == "1":
    ok("after the crash: the same attempt, the budget kept")
else:
    fail(f"s5 begin: {cat('run-s5-begin.json')}")
if not (ok_(snap(S, "run-s5", 11, "local")) and ok_(snap(S, "run-s5", 11, "remote")) and field("run-s5-remote", "verdict") == "pass"):
    fail(f"s5 remote: {cat('run-s5-remote.json', 'run-s5-remote.err')}")
judge(r'''import json, sys
st, d5 = json.load(open(sys.argv[1])), sys.argv[2]
n = sum(1 for d in st["deployments"].values() if d["meta"].get("bddSha") == d5)
print("ok   one deployment of the head: the crashed attempt's, found again" if n == 1 else f"FAIL {n} deployments of {d5}")
''', VS, D5)
snap(S, "run-s5", 11, "release")

# =============================================================================================
# H. A repair outside its scope; a wrong commit; a seed that loads nothing; a failed alias switch.
sprint("shop", 12, 13, "sprint-6", "run-s6")
branch(S, "sprint-6")
write(f"{S}/vercel.json", '{"fake": {"build": "error"}}\n')
frozen_record(S)
commit(S, "sprint 6")
for step in ("reserve", "begin", "local", "remote"):
    bare(snap(S, "run-s6", 13, step))
write(f"{S}/vercel.json", "{}\n")
with open(f"{S}/README.md", "a") as fh:
    fh.write("changed by the repair\n")
rc = snap(S, "run-s6", 13, "scope")
if rc == 1 and "README.md is not a deploy file" in cat("run-s6-scope.json"):
    ok("a repair outside its scope stops the snapshot, naming the file")
else:
    fail(f"scope: rc {rc} {cat('run-s6-scope.json')}")
gitc("-C", S, "checkout", "-q", "--", "README.md")
os.symlink("/etc/hosts", f"{S}/content/seed.json.new")
os.replace(f"{S}/content/seed.json.new", f"{S}/content/seed.json")
rc = snap(S, "run-s6", 13, "scope")
if rc == 1 and "content/seed.json is a link" in cat("run-s6-scope.json"):
    ok("a deploy file turned into a link is out of scope")
else:
    fail(f"link scope: rc {rc} {cat('run-s6-scope.json')}")
rc = snap(S, "run-s6", 13, "commit", "--kind", "coding", "--base", base_of(S), "--approved", "true", "--why", "x")
ok("nothing out of scope is committed") if rc == 1 else fail("committed out of scope")
gitc("-C", S, "checkout", "-q", "--", "content/seed.json", "vercel.json")
snap(S, "run-s6", 13, "release")

sprint("shop", 14, 15, "sprint-7", "run-s7")
branch(S, "sprint-7")
write(f"{S}/vercel.json", '{"fake": {"revision": "wrong"}}\n')
frozen_record(S)
commit(S, "sprint 7")
for step in ("reserve", "begin", "local", "remote"):
    bare(snap(S, "run-s7", 15, step))
if field("run-s7-remote", "verdict") == "repair" and field("run-s7-remote", "class") == "revision":
    ok("a deployment answering another commit: class revision, repairable")
else:
    fail(f"wrong sha: {cat('run-s7-remote.json')}")
snap(S, "run-s7", 15, "release")

sprint("shop", 16, 17, "sprint-8", "run-s8")
branch(S, "sprint-8")
write(f"{S}/content/seed.json", '{"items": []}\n')
frozen_record(S)
commit(S, "sprint 8")
for step in ("reserve", "begin", "local", "remote"):
    bare(snap(S, "run-s8", 17, step))
if field("run-s8-remote", "verdict") == "repair" and field("run-s8-remote", "class") == "seed" and "loaded no content" in cat("run-s8-remote.json"):
    ok("a seed that answers 200 and loads nothing: class seed")
else:
    fail(f"empty seed: {cat('run-s8-remote.json')}")
snap(S, "run-s8", 17, "release")

sprint("shop", 18, 19, "sprint-9", "run-s9")
branch(S, "sprint-9")
write(f"{S}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 9</p>\n")
frozen_record(S)
commit(S, "sprint 9")
H9 = head(S)
before = jload(VS)["aliases"]["shop.vercel.app"]
for step in ("reserve", "begin", "local", "remote"):
    bare(snap(S, "run-s9", 19, step))
vset('st["failures"].append({"method": "POST", "path": "/v2/deployments", "status": 500, "times": 1})')
rc = snap(S, "run-s9", 19, "cutover")
judge(r'''import json, sys
rc, out, st, c4, h9, vs, before = sys.argv[1], json.load(open(sys.argv[2])), json.loads(sys.argv[3]), sys.argv[4], sys.argv[5], json.load(open(sys.argv[6])), sys.argv[7]
ok = rc == "1" and "permanent address was not switched" in out.get("reason", "")
print("ok   a failed alias switch stops the run with the reason" if ok else f"FAIL alias {rc} {out}")
ok = st["current"]["sha"] == c4 and vs["aliases"]["shop.vercel.app"] == before and h9 not in st["candidates"]
print("ok   the permanent address and the kept copy stay where they were; the candidate is retired" if ok else f"FAIL after alias failure {st['current']['sha']} {vs['aliases']} {list(st['candidates'])}")
''', rc, f"{W}/run-s9-cutover.json", live_state("shop"), C4, H9, VS, before)
# The fakes' rule after 3b: a step that fails in the middle must not write what makes its own next run
# refuse. A resume runs the reservation again, skips the passed attempt and runs the cutover again:
# the attempt is still `pass`, the retired candidate is staged again, the switch is made.
bare(snap(S, "run-s9", 19, "reserve"))
rc = snap(S, "run-s9", 19, "cutover")
judge(r'''import json, sys
rc, out, st, h9 = sys.argv[1], json.load(open(sys.argv[2])), json.loads(sys.argv[3]), sys.argv[4]
ok = rc == "0" and out.get("ok") and st["current"]["sha"] == h9 and st["remote"]["sha"] == h9
print("ok   the cutover run again after its failure switches both copies: it refuses nothing it wrote itself" if ok
      else f"FAIL cutover again {rc} {out} {st.get('current', {}).get('sha')} {st.get('remote', {}).get('sha')}")
''', rc, f"{W}/run-s9-cutover.json", live_state("shop"), H9)
snap(S, "run-s9", 19, "release")

# =============================================================================================
# I. A product without a deploy target: no deployment and no kept copy; the evidence says so.
mkproduct("plain", "plain", nodeploy=True)
PL = f"{FAKE_ROOT}/p/plain"
sprint("plain", 2, 3, "sprint-1", "run-p1")
branch(PL, "sprint-1")
with open(f"{PL}/README.md", "a") as fh:
    fh.write("more\n")
commit(PL, "plain sprint")
if h("tp", PL, "run-p1", ".shared/scripts/snapshot-target.ts", pr=3, kind="coding") and field("tp", "deploy") == "False":
    ok("target: no deploy target")
else:
    fail(f"plain target: {cat('tp.out', 'tp.err')}")
if (ok_(snap(PL, "run-p1", 3, "reserve")) and ok_(snap(PL, "run-p1", 3, "evidence", "--base", base_of(PL), "--product", "1", "--sprint", "2"))
        and field("run-p1-evidence", "deploy") == "False"):
    ok("the evidence of a product without a deploy target")
else:
    fail(f"plain evidence: {cat('run-p1-evidence.json', 'run-p1-evidence.err')}")
if ok_(snap(PL, "run-p1", 3, "recheck", "--base", base_of(PL))):
    ok("its merge recheck passes without copies")
else:
    fail(f"plain recheck: {cat('run-p1-recheck.json')}")
judge(r'''import json, sys
st = json.loads(sys.argv[1])
print("ok   no kept copy and no candidate for it" if st["current"] is None and not st["candidates"] else f"FAIL {st}")
''', live_state("plain"))

# =============================================================================================
# J. The foundation's rehearsal: the working tree (tracked and untracked) as a candidate, deployed
#    once per tree; git, the one program vercel.py starts, never sees the token.
write(f"{FAKE_ROOT}/gitspy/git", f'''#!/usr/bin/python3
import os, shlex, sys
with open({FAKE_ROOT + "/gitspy.log"!r}, "a") as log:
    log.write("argv:" + "".join(" " + shlex.quote(a) for a in sys.argv[1:]) + "\\n")
    log.write("".join(f"{{k}}={{v}}\\n" for k, v in os.environ.items()))
os.execv("/usr/bin/git", ["/usr/bin/git", *sys.argv[1:]])
''', mode=0o755)
write(f"{S}/public/extra.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>untracked</p>\n")
if ok_(snap(S, "run-r", 19, "rehearse")) and field("run-r-rehearse", "verdict") == "pass":
    ok("rehearse: the working tree deployed and checked")
else:
    fail(f"rehearse: {cat('run-r-rehearse.json', 'run-r-rehearse.err')}")
CAND = field("run-r-rehearse", "candidate")
if not ok_(snap(S, "run-r", 19, "rehearse", extra_env={"PATH": f"{FAKE_ROOT}/gitspy:{os.environ['PATH']}"})):
    fail("rehearse again")
judge(r'''import base64, json, subprocess, sys
vs, cand, s = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
deps = [d for d in vs["deployments"].values() if d["meta"].get("bddSha") == cand]
print("ok   the same tree is deployed once" if len(deps) == 1 else f"FAIL {len(deps)} deployments of the candidate")
files = {f["file"] for f in deps[0]["files"]} if deps else set()
print("ok   the untracked file went with the candidate" if "public/extra.html" in files else f"FAIL files {sorted(files)}")
head = subprocess.run(["git", "-C", s, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
status = subprocess.run(["git", "-C", s, "status", "--porcelain"], capture_output=True, text=True).stdout
print("ok   HEAD and the index are untouched" if cand != head and "?? public/extra.html" in status else f"FAIL {head} {status}")
''', VS, CAND, S)
os.remove(f"{S}/public/extra.html")

# =============================================================================================
# K. The token: in no file, log, issue comment, product environment or argument but its own file.
judge(r'''import json, os, sys
root, cred, vs = sys.argv[1:]
token = next(l.split("=", 1)[1].strip() for l in open(cred) if l.startswith("VERCEL_TOKEN="))
skip = {os.path.realpath(cred), os.path.realpath(os.path.join(root, "creds", "dir", "open.env"))}
hits, scanned = [], 0
for base, dirs, files in os.walk(root):
    for f in files:
        p = os.path.join(base, f)
        if os.path.islink(p) or os.path.realpath(p) in skip:
            continue
        try:
            data = open(p, "rb").read()
        except OSError:
            continue
        scanned += 1
        if token.encode() in data:
            hits.append(os.path.relpath(p, root))
print(f"ok   the token is in no file but its own ({scanned} files: logs, the forge, the ledger, the states, the product's environment)" if not hits else f"FAIL the token is in {hits}")
env = open(os.path.join(root, "envdump.txt")).read() if os.path.isfile(os.path.join(root, "envdump.txt")) else ""
print("ok   the product's build ran and its environment holds no token and no VERCEL_ name" if env and "VERCEL" not in env else f"FAIL envdump {env[:300]}")
spy = open(os.path.join(root, "gitspy.log")).read() if os.path.isfile(os.path.join(root, "gitspy.log")) else ""
print("ok   git, started by the provider operations, got no token in its arguments or environment" if "argv:" in spy and token not in spy and "VERCEL_TOKEN" not in spy else f"FAIL gitspy {spy[:200]}")
st = json.load(open(vs))
print("ok   the API calls carried the token, in their header only" if any(a["ok"] for a in st["auth"]) else "FAIL auth")
print("ok   nothing was ever deleted on the provider" if not st["deletes"] else f"FAIL deletes {st['deletes']}")
''', FAKE_ROOT, CRED, VS)

finish()
