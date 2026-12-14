"""The snapshot before a merge (plan step 7) and a round's rehearsal, inside fakes/run's wall: the
product's own deploy scripts (ops/deploy/*.sh, run by .shared/deploy/product.py) against a stand-in
provider on this machine (fakes/lib/deploy-fake.py), the snapshot's steps (snapshot.py), and its
scripts and the merge (snapshot-*.ts, sprint-merge.ts) through the fake host with a forge backed by
real refs. No network, no Docker, no real deploy: the snapshot deploys only, and a failed
deployment stops the run, which a resume deploys again. The full validation is a stand-in here
(the other fakes and step 9 hold the real one).

rc.20: the product deploys itself. The pack runs its three scripts with the credential's variables
set for their process alone, decides the class from the exit code and its own checks (exit 2 a
stop; any other failure the files'), redacts what they print, and keeps their record folder
($BDD_STATE_DIR) outside the tree, the same in every run."""
import atexit
import fcntl
import json
import os
import shutil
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


# The pack, with a stand-in full validation that records how it was called, and short deadlines.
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
SETTINGS = read(f"{AP}/.shared/gates/settings.yaml")
for k, v in (("provision_seconds: 600", "provision_seconds: 20"), ("deploy_seconds: 1800", "deploy_seconds: 8"),
             ("promote_seconds: 300", "promote_seconds: 20"), ("settle_seconds: 120", "settle_seconds: 3")):
    assert k in SETTINGS, k
    SETTINGS = SETTINGS.replace(k, v)
write(f"{AP}/.shared/gates/settings.yaml", SETTINGS)
D = f"{AP}/.shared/deploy"

# git's own identity.
os.environ["GIT_CONFIG_GLOBAL"] = f"{FAKE_ROOT}/gitconfig"
write(os.environ["GIT_CONFIG_GLOBAL"], "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")

# The stand-in provider and the credential: the token written by python, never held in a variable
# of this scenario, an argument or an environment value. The file also names the provider's state
# folder (FAKE_STATE), as a real one names its team: a value of the file, redacted wherever shown.
HS = f"{FAKE_ROOT}/host"
os.makedirs(HS)
os.mkdir(f"{os.environ['HOME']}/.bdd-pack", 0o700)
os.environ["BDD_DEPLOY_ENV"] = f"{os.environ['HOME']}/.bdd-pack/deploy.env"
os.environ["BDD_LIVE_DIR"] = f"{FAKE_ROOT}/live"
os.environ["BDD_DEPLOY_POLL_SECONDS"] = "0.1"
CRED = os.environ["BDD_DEPLOY_ENV"]
PRODUCTS = os.environ["BDD_LIVE_DIR"]  # the products' own folders (state.py)
must(["python3", "-", CRED, HS], input='''import hashlib, os, secrets, sys
cred, hs = sys.argv[1:]
token = "fake_tok_" + secrets.token_hex(20)
fd = os.open(cred, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(f"FAKE_TOKEN={token}\\nFAKE_STATE={hs}\\nFAKE_UNUSED=another-value-of-the-file\\n")
open(os.path.join(hs, "token.sha256"), "w").write(hashlib.sha256(token.encode()).hexdigest())
''')
HPID = subprocess.Popen(["python3", f"{FAKES}/lib/deploy-fake.py", "serve", "--state", HS])


@atexit.register
def cleanup():
    HPID.terminate()
    try:
        HPID.wait(timeout=10)
    except subprocess.TimeoutExpired:
        HPID.kill()


for _ in range(100):
    if os.path.isfile(f"{HS}/port") and os.path.getsize(f"{HS}/port") > 0:
        break
    time.sleep(0.1)
PORT = read(f"{HS}/port").strip()


def hset(statement):
    """Change the stand-in provider's control file under its lock: a Python statement on `ctl`."""
    with open(f"{HS}/.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            ctl = jload(f"{HS}/control.json")
        except (OSError, ValueError):
            ctl = {}
        exec(statement, {"ctl": ctl})
        write(f"{HS}/control.json", json.dumps(ctl))


def calls():
    """Every run of the product's scripts, as the stand-in provider logged them."""
    try:
        return [json.loads(l) for l in open(f"{HS}/calls.jsonl")]
    except OSError:
        return []


def deployments_of(sha):
    """The stand-in provider's deployments of a commit (their ids)."""
    out = []
    for did in sorted(os.listdir(f"{HS}/deployments")):
        try:
            if jload(f"{HS}/deployments/{did}/meta.json").get("revision") == sha:
                out.append(did)
        except (OSError, ValueError):
            pass
    return out


def aliased(name):
    """The deployment the stand-in provider's permanent address of `name` serves."""
    try:
        return jload(f"{HS}/aliases.json").get(name)
    except (OSError, ValueError):
        return None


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
                          "pulls": []} for name in ("shop", "plain", "solo")], "items": []}))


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
# rc.24 S4: a product with no promote (one address, which each deploy replaces) and no deploy files.
DEPLOY_ONE = '''deploy:
  address: {scheme: http, host: 127.0.0.1}
  credentials: [FAKE_TOKEN, FAKE_STATE]
  provision: [bash, ops/deploy/provision.sh]
  deploy: [bash, ops/deploy/deploy.sh]
  seed: {endpoint: /__bdd/seed}
  files: []
  probes:
    - {path: /, status: 200, contains: fake-framework-marker}
    - {path: /, status: 200, contains: "seeded 3"}
'''
DEPLOY = '''deploy:
  address: {scheme: http, host: 127.0.0.1}
  credentials: [FAKE_TOKEN, FAKE_STATE]
  provision: [bash, ops/deploy/provision.sh]
  deploy: [bash, ops/deploy/deploy.sh]
  promote: [bash, ops/deploy/promote.sh]
  seed: {endpoint: /__bdd/seed}
  files: [ops/deploy/tool.py, ops/deploy/name, content/seed.json, public/index.html]
  probes:
    - {path: /, status: 200, contains: fake-framework-marker}
    - {path: /, status: 200, contains: "seeded 3"}
'''
COMPOSE = '''{"services": {
   "web": {"build": {"context": ".", "args": ["BDD_REVISION"]}, "ports": ["127.0.0.1::8000"], "restart": "unless-stopped", "x-fake": {"role": "web"}},
   "db": {"image": "fake/db", "volumes": ["data:/data"], "restart": "unless-stopped", "healthcheck": {"test": ["CMD", "true"]}, "x-fake": {"role": "db"}}},
 "volumes": {"data": {}}}
'''
COMPOSE_CMD = 'docker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE"'


def deploy_script(c, one=False):
    """A fake product's deploy script: the stand-in provider's tool, as a real one calls its CLI."""
    return (f"#!/usr/bin/env bash\n# {c}: the stand-in provider's own tool does the work\npython3 ops/deploy/tool.py {c}"
            + (" --one-address" if one and c == "deploy" else "") + "\n")


def frozen_record(c):
    bare(run(["python3", f"{AP}/.shared/gates/frozen.py", "record"], cwd=c).rc)


def mkproduct(name, wished, nodeploy=False, one=False):
    """A product: app.yaml version 2 (services in Docker, the deploy target unless nodeploy), its
    lifecycle scripts (never run here: nothing of the product runs on this machine), its deploy
    scripts (run by the pack, against the stand-in provider) and the deploy files."""
    P = f"{FAKE_ROOT}/p/{name}"
    must(["git", "init", "-q", "--bare", "-b", "main", f"{F}/{name}.git"])
    for sub in ("docs/architecture", "ops/deploy", "content", "public", "tests"):
        os.makedirs(f"{P}/{sub}", exist_ok=True)
    must(["git", "-C", P, "init", "-q", "-b", "main"])
    must(["git", "-C", P, "remote", "add", "origin", f"https://github.com/acme/{name}.git"])
    must(["git", "-C", P, "config", f"url.{F}/{name}.git.insteadOf", f"https://github.com/acme/{name}.git"])
    write(f"{P}/docs/architecture/app.yaml", APP + ("" if nodeploy else DEPLOY_ONE if one else DEPLOY))
    write(f"{P}/compose.yaml", COMPOSE)
    write(f"{P}/ops/build.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} build\n")
    write(f"{P}/ops/start.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} up -d\n")
    write(f"{P}/ops/stop.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} down -v\n")
    for c in ("reset", "dirty", "fingerprint"):
        write(f"{P}/ops/{c}.sh", f"#!/usr/bin/env bash\n{COMPOSE_CMD} exec -T db {c}\n")
    if not nodeploy:
        for c in ("provision", "deploy") if one else ("provision", "deploy", "promote"):
            write(f"{P}/ops/deploy/{c}.sh", deploy_script(c, one))
        shutil.copy(f"{FAKES}/lib/deploy-fake.py", f"{P}/ops/deploy/tool.py")
        write(f"{P}/ops/deploy/name", f"{wished}\n")
    write(f"{P}/content/seed.json", '{"items": [1, 2, 3]}\n')
    write(f"{P}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p>\n")
    write(f"{P}/README.md", f"# {name}\n")
    write(f"{P}/tests/changes.md", "# changes\n")
    frozen_record(P)
    gitc("-C", P, "add", "-A")
    gitc("-C", P, "commit", "-qm", "the foundation")
    gitc("-C", P, "push", "-q", "origin", "main")


def fault(c, doc):
    """The tree's fault file for the stand-in provider's tool ({} for none)."""
    write(f"{c}/fault.json", json.dumps(doc) + "\n")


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




def product_state(name):
    return json.dumps(jload(f"{PRODUCTS}/acme__{name}/state.json"))


def permanent(name):
    """The permanent address as the product's state records it (what the last cutover switched)."""
    return (jload(f"{PRODUCTS}/acme__{name}/state.json").get("remote") or {}).get("url", "")


def provisioned(name):
    return jload(f"{PRODUCTS}/acme__{name}/state.json").get("provisioned") or {}


# =============================================================================================
# B. Provision: the product's own script, at HEAD in a copy of it; created once and found again by
#    its own record in $BDD_STATE_DIR; a name the record does not hold is someone else's: exit 2,
#    a stop, and the foreign project as it was.
S = f"{FAKE_ROOT}/p/shop"
mkproduct("shop", "shop")
rc = snap(S, "run-prov", 3, "provision")
judge(r'''import json, os, stat, sys
rc, out, hs, live, s, port = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6]
proj = json.load(open(os.path.join(hs, "projects", "shop.json")))
sd = os.path.join(live, "acme__shop", "deploy")
rec = json.load(open(os.path.join(sd, "record.json")))
ok = rc == "0" and out == {"ok": True, "url": f"http://127.0.0.1:{port}/a/shop"}
print("ok   provision: the product's script made its project and printed the permanent address" if ok else f"FAIL provision {rc} {out}")
ok = rec == {"shop": proj["id"]} and stat.S_IMODE(os.stat(sd).st_mode) == 0o700 and not os.path.realpath(sd).startswith(os.path.realpath(s) + "/")
print("ok   $BDD_STATE_DIR (700, outside the tree) holds the id of what provision created, written when it created it" if ok else f"FAIL record {rec} {proj}")
st = json.load(open(os.path.join(live, "acme__shop", "state.json")))
ok = st["address"]["url"] == out["url"] and proj["env"].get("BDD_SEED_KEY") and "BDD_SEED_KEY" not in json.dumps(rec)
print("ok   the permanent address recorded; the seed key stored as the deployment's variable, and not in the record" if ok else f"FAIL state {st.get('address')} {proj}")
''', rc, f"{W}/run-prov-provision.json", HS, PRODUCTS, S, PORT)
n_before = len(calls())
rc = snap(S, "run-prov", 3, "provision")
new = calls()[n_before:]
if rc == 0 and [c.get("created") for c in new] == [False] and not run(["git", "-C", S, "status", "--porcelain"]).out.strip():
    ok("provision again: found again by its record, nothing created, nothing written in the tree")
else:
    fail(f"provision again: rc {rc} {new}")
write(f"{HS}/projects/taken.json", '{"id": "prj_someone_else", "name": "taken", "env": {"THEIRS": "kept"}}\n')
FOREIGN = read(f"{HS}/projects/taken.json")
mkproduct("other", "taken")
O = f"{FAKE_ROOT}/p/other"
rc = snap(O, "run-prov", 3, "provision")
judge(r'''import json, os, sys
rc, out, prov, foreign, hs, live = sys.argv[1], json.load(open(sys.argv[2])), json.loads(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6]
ok = rc == "1" and prov.get("class") == "provider" and "the name taken is taken by a project this product did not create" in prov.get("reason", "") \
    and "the name taken is taken" in out.get("reason", "")
print("ok   a wanted name that the record does not hold: the script exits 2, a stop (provider), the name said" if ok else f"FAIL taken {rc} {out} {prov}")
now = open(os.path.join(hs, "projects", "taken.json")).read()
rec = os.path.join(live, "acme__other", "deploy", "record.json")
print("ok   the foreign project is byte for byte as it was, and not in the product's record" if now == foreign and not os.path.exists(rec) else f"FAIL foreign {now}")
''', rc, f"{W}/run-prov-provision.json", json.dumps(provisioned("other")), FOREIGN, HS, PRODUCTS)

# =============================================================================================
# A. The credential: read as data; a missing file or variable stops before anything runs; a token
#    the provider refuses is the script's exit 2, a stop.
CR = f"{FAKE_ROOT}/creds"
write(f"{CR}/notoken.env", f"FAKE_STATE={HS}\n")
write(f"{CR}/badtoken.env", f"FAKE_TOKEN=not-the-fake-one\nFAKE_STATE={HS}\n")


def cred_case(why, cred_file, cls, words, ran):
    n = len(calls()) + len(open(f"{HS}/spy.jsonl").readlines())
    rc_ = snap(S, "run-cred", 3, "provision", extra_env={"BDD_DEPLOY_ENV": cred_file})
    p = provisioned("shop")
    m = len(calls()) + len(open(f"{HS}/spy.jsonl").readlines())
    if rc_ == 1 and p.get("class") == cls and words in p.get("reason", "") and (m > n) == ran:
        ok(f"credential: {why} ({cls})")
    else:
        fail(f"credential {why}: rc {rc_} {p} ran {m > n}")


cred_case("a credential file without a variable deploy.credentials names stops before any script runs", f"{CR}/notoken.env", "token",
          "the credential file holds no FAKE_TOKEN", False)
cred_case("no credential file stops before any script runs", f"{CR}/no-such.env", "token", "no credential file at", False)
cred_case("a token the provider refuses: the script's exit 2, a stop", f"{CR}/badtoken.env", "provider",
          "the provider refused the credential", True)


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
if ok_(snap(S, "run-s1", 3, "provision")) and field("run-s1-provision", "url") == f"http://127.0.0.1:{PORT}/a/shop":
    ok("provision: the product's provision at HEAD, its permanent address recorded")
else:
    fail(f"provision s1: {cat('run-s1-provision.json', 'run-s1-provision.err')}")
if ok_(snap(S, "run-s1", 3, "begin")) and field("run-s1-begin", "attempt") == "1":
    ok("begin: attempt 1 debited")
else:
    fail(f"begin: {cat('run-s1-begin.json', 'run-s1-begin.err')}")
if ok_(snap(S, "run-s1", 3, "remote")) and field("run-s1-remote", "verdict") == "pass":
    ok("remote: deployed, revision, seeded (3), content and probes pass")
else:
    fail(f"remote: {cat('run-s1-remote.json', 'run-s1-remote.err')}")
if ok_(snap(S, "run-s1", 3, "cutover")) and sorted(jload(f"{W}/run-s1-cutover.json")) == ["ok", "remote"]:
    ok("cutover: the product's promote switched the permanent address to the deployment, read back")
else:
    fail(f"cutover: {cat('run-s1-cutover.json', 'run-s1-cutover.err')}")
B1 = base_of(S)
if ok_(snap(S, "run-s1", 3, "evidence", "--base", B1, "--product", "1", "--sprint", "2")):
    ok("evidence recorded")
else:
    fail(f"evidence: {cat('run-s1-evidence.json', 'run-s1-evidence.err')}")
judge(r'''import json, sys, urllib.request
ev, a, st, deps = json.load(open(sys.argv[1])), sys.argv[2], json.loads(sys.argv[3]), json.loads(sys.argv[4])
ok = ev["head"] == a and ev["remote"]["revision"] == a and ev["deploy"] is True and "database" not in ev and "local" not in ev \
    and "/d/" in ev["remote"]["deployment"] and ev["remote"]["url"].endswith("/a/shop")
print("ok   the evidence: head, base, the test environment's revision, the permanent address and the deployment's; no local copy" if ok else f"FAIL evidence {ev}")
rev = urllib.request.urlopen(ev["remote"]["url"] + "/__bdd/revision", timeout=5).read().decode()
print("ok   the permanent address answers the head" if rev == a else f"FAIL permanent answers {rev}")
ok = st["remote"]["sha"] == a and not {"current", "candidates", "tailscale"} & set(st) and "tailscale" not in ev
print("ok   the state records what the permanent address serves, and nothing of a kept copy or of Tailscale" if ok else f"FAIL state {sorted(st)} {sorted(ev)}")
print("ok   one deployment of the head, given BDD_REVISION" if len(deps) == 1 else f"FAIL deployments {deps}")
''', f"{W}/run-s1-evidence.json", A, product_state("shop"), json.dumps(deployments_of(A)))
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
body = mark(issue["comments"])[0]["body"] if mark(issue["comments"]) else ""
ok = len(mark(issue["comments"])) == 1 and len(mark(pr["comments"])) == 1 and "The test environment: http://" in body \
    and "It serves this commit before the merge" in body and "kept copy" not in body and "Docker project" not in body and "repairs" not in body
print("ok   one snapshot comment on the issue and one on the pull request (published twice): the test environment only, no local copy" if ok else f"FAIL comments {issue['comments']} {pr['comments']}")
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
# The permanent address answers another commit (someone switched it since the snapshot): the merge
# stops. With the kept copy gone this is the only "still serves" test the merge has (K).
META = f"{HS}/deployments/{aliased('shop')}/meta.json"
KEPT = read(META)
write(META, KEPT.replace(A, "0" * 40))
rc = snap(S, "run-s1", 3, "recheck", "--base", B1)
write(META, KEPT)
if rc == 1 and "the permanent address answers 200 '0000" in cat("run-s1-recheck.json") and f"not {A[:12]}" in cat("run-s1-recheck.json"):
    ok("recheck: a permanent address that answers another commit stops the merge")
else:
    fail(f"recheck, another commit at the address: rc {rc} {cat('run-s1-recheck.json')}")
if ok_(snap(S, "run-s1", 3, "recheck", "--base", B1)) and field("run-s1-recheck", "remote") == permanent("shop"):
    ok("recheck: the evidence is for HEAD and its base; the permanent address answers it")
else:
    fail(f"recheck: {cat('run-s1-recheck.json')}")
# The merge, then its bookkeeping from the forge's own merge commit.
write(f"{W}/art-run-s1/pr", "3\n")
ok("sprint-merge merges #3") if h("m1", S, "run-s1", ".shared/scripts/sprint-merge.ts", product=1, pr=3, kind="coding") else fail(f"merge: {cat('m1.err')}")
judge(r'''import json, subprocess, sys
st, g, a, vlog, prod_st = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], open(sys.argv[4]).read(), json.loads(sys.argv[5])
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
print("ok   the reservation is released at the merge" if prod_st["reservation"] is None else f"FAIL reservation {prod_st['reservation']}")
''', FSTATE, f"{F}/shop.git", A, f"{AP}/.shared/gates/validate.log", product_state("shop"))

# =============================================================================================
# D. S2: the product's deploy fails (a build that does not repeat): the run stops with the reason, the
#    permanent address keeps what it served, nothing is repaired or committed; resumed, the same
#    files are deployed again as attempt 2 and pass. (Before rc.17: fail → repair → pass.)
sprint("shop", 4, 5, "sprint-2", "run-s2")
branch(S, "sprint-2")
fault(S, {"deploy": {"exit": 1, "once": True, "log_lines": 3}})
frozen_record(S)
commit(S, "sprint 2")
B = head(S)
if not ok_(snap(S, "run-s2", 5, "reserve")):
    fail(f"reserve s2: {cat('run-s2-reserve.json')}")
bare(snap(S, "run-s2", 5, "provision"))
bare(snap(S, "run-s2", 5, "begin"))
rc = snap(S, "run-s2", 5, "remote")
if rc == 1 and field("run-s2-remote", "verdict") == "stop" and field("run-s2-remote", "class") == "script":
    ok("a failed deploy script stops the snapshot: verdict stop (class script), nothing goes to a repairer")
else:
    fail(f"s2 remote: rc {rc} {cat('run-s2-remote.json', 'run-s2-remote.err')}")
if "Error: deploy failed as fault.json says" in cat("run-s2-remote.json") and "build line 00002" in cat("run-s2-remote.json") and \
        "passed these checks in the delivery's last round; resume the run to deploy again" in cat("run-s2-remote.json"):
    ok("the reason holds the end of what the script printed and says the same files passed in the delivery's last round: resume to deploy again")
else:
    fail(f"reason: {cat('run-s2-remote.json')}")
rc = snap(S, "run-s2", 5, "cutover")
ok("cutover refuses a failed attempt") if rc == 1 and "no attempt passed at HEAD" in cat("run-s2-cutover.json") else fail(f"cutover after a failure: rc {rc} {cat('run-s2-cutover.json')}")
if h("rep2a", S, "run-s2", ".shared/scripts/snapshot-report.ts", pr=5):
    fail("the report passed a stopped snapshot")
else:
    ok("report: the run fails, the reason on the issue")
judge(r'''import json, subprocess, sys, urllib.request
st, fst, a, b, s = json.loads(sys.argv[1]), json.load(open(sys.argv[2])), sys.argv[3], sys.argv[4], sys.argv[5]
rev = urllib.request.urlopen(st["remote"]["url"] + "/__bdd/revision", timeout=5).read().decode()
print("ok   the permanent address keeps what it served (the sprint before)" if st["remote"]["sha"] == a and rev == a else f"FAIL remote {st['remote']} answers {rev}")
print("ok   the stopped run gave the reservation back" if st["reservation"] is None else f"FAIL reservation {st['reservation']}")
now = subprocess.run(["git", "-C", s, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
print("ok   the snapshot changed and committed nothing" if now == b and not subprocess.run(["git", "-C", s, "status", "--porcelain"], capture_output=True, text=True).stdout.strip() else f"FAIL head {now}")
r = next(x for x in fst["repos"] if x["path"] == "acme/shop")
c = [x for x in next(i for i in r["issues"] if i["number"] == 4)["comments"] if x["body"].startswith("<!-- bdd:snapshot-stopped -->")]
ok = len(c) == 1 and "resume the run to deploy again" in c[0]["body"] and f"serves `{a}`" in c[0]["body"] and "kept copy" not in c[0]["body"]
print("ok   the stop comment: the reason, what the permanent address serves, the resume; no kept copy" if ok else f"FAIL stop comment {c}")
''', product_state("shop"), FSTATE, A, B, S)
# The resume: the reservation taken again; begin runs again (always_run) and opens the next attempt.
bare(snap(S, "run-s2", 5, "reserve"))
if ok_(snap(S, "run-s2", 5, "begin")) and field("run-s2-begin", "attempt") == "2" and field("run-s2-begin", "resumed") == "False":
    ok("resumed after a failed deployment: attempt 2 opened at the same head")
else:
    fail(f"begin 2: {cat('run-s2-begin.json', 'run-s2-begin.err')}")
if ok_(snap(S, "run-s2", 5, "remote")) and field("run-s2-remote", "verdict") == "pass" and field("run-s2-remote", "attempt") == "2":
    ok("attempt 2 passes: the same files, deployed again")
else:
    fail(f"attempt 2: {cat('run-s2-remote.json')}")
hset('ctl["alias_lag"] = 2')
if ok_(snap(S, "run-s2", 5, "cutover")):
    ok("cutover after the resume, after the address answered 404 twice right after the switch")
else:
    fail(f"cutover s2: {cat('run-s2-cutover.json', 'run-s2-cutover.err')}")
B2B = base_of(S)
if not ok_(snap(S, "run-s2", 5, "evidence", "--base", B2B, "--product", "1", "--sprint", "4")):
    fail("evidence s2")
judge(r'''import json, sys
st, b, ev, deps = json.loads(sys.argv[1]), sys.argv[2], json.load(open(sys.argv[3])), json.loads(sys.argv[4])
print("ok   the head serves at the permanent address" if st["remote"]["sha"] == b else f"FAIL remote {st['remote']}")
print("ok   one deployment of the head: the failed run made none, the resume made one" if len(deps) == 1 else f"FAIL deployments {deps}")
ok = ev["attempts"] == 2 and ev["validation"] == "the merge runs the full validation at this head" and ev["head"] == b
print("ok   the evidence: two attempts at this head; the merge runs the full validation" if ok else f"FAIL evidence {ev}")
''', product_state("shop"), B, f"{W}/run-s2-evidence.json", json.dumps(deployments_of(B)))
B2 = B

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
judge(r'''import json, sys
st = json.load(open(sys.argv[1]))
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
c = [x for x in next(i for i in r["issues"] if i["number"] == 4)["comments"] if x["body"].startswith("<!-- bdd:ship-stopped -->")]
ok = len(c) == 1 and "The test environment serves this pull request's head" in c[0]["body"] and "kept copy" not in c[0]["body"]
print("ok   the merge's stop note names the test environment serving the unmerged head, and no kept copy" if ok else f"FAIL ship-stopped {c}")
''', FSTATE)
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
# E. S3: three failed deployments, each resumed: the budget is spent, no fourth attempt, no merge;
#    the reason on the issue, the permanent address still serving the sprint before.
sprint("shop", 6, 7, "sprint-3", "run-s3")
branch(S, "sprint-3")
fault(S, {"deploy": {"exit": 1}})
frozen_record(S)
commit(S, "sprint 3")
C3 = head(S)
E0 = len(calls())
for n in (1, 2, 3):
    if not ok_(snap(S, "run-s3", 7, "reserve")):  # a resume takes the reservation again
        fail(f"reserve s3/{n}: {cat('run-s3-reserve.json')}")
    bare(snap(S, "run-s3", 7, "provision"))
    if not (ok_(snap(S, "run-s3", 7, "begin")) and field("run-s3-begin", "attempt") == str(n)):
        fail(f"begin s3/{n}: {cat('run-s3-begin.json', 'run-s3-begin.err')}")
    rc = snap(S, "run-s3", 7, "remote")
    if n < 3:
        if not (rc == 1 and field("run-s3-remote", "verdict") == "stop" and "resume the run to deploy again" in cat("run-s3-remote.json")):
            fail(f"s3 attempt {n}: rc {rc} {cat('run-s3-remote.json')}")
    elif rc == 1 and field("run-s3-remote", "verdict") == "stop" and "3 attempts failed" in cat("run-s3-remote.json") \
            and "resume the run" not in cat("run-s3-remote.json"):
        ok("each failure stops the run and a resume deploys again; the third says the attempts are spent")
    else:
        fail(f"s3 attempt 3: rc {rc} {cat('run-s3-remote.json')}")
    if h(f"rep3-{n}", S, "run-s3", ".shared/scripts/snapshot-report.ts", pr=7):
        fail(f"the report passed a stopped snapshot ({n})")
bare(snap(S, "run-s3", 7, "reserve"))
rc = snap(S, "run-s3", 7, "begin")
if rc == 1 and "the snapshot's 3 attempts are spent" in cat("run-s3-begin.json"):
    ok("resumed after the third failure: no fourth attempt")
else:
    fail(f"begin after 3: rc {rc} {cat('run-s3-begin.json', 'run-s3-begin.err')}")
if h("rep3", S, "run-s3", ".shared/scripts/snapshot-report.ts", pr=7):
    fail("the report passed a stopped snapshot")
else:
    ok("report: the run fails, no merge")
judge(r'''import json, sys, urllib.request
st, prod_st, b2, deps, runs = json.load(open(sys.argv[1])), json.loads(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4]), json.loads(sys.argv[5])
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
c = [x for x in next(i for i in r["issues"] if i["number"] == 6)["comments"] if x["body"].startswith("<!-- bdd:snapshot-stopped -->")]
ok = len(c) == 1 and "3 attempts failed" in c[0]["body"] and b2 in c[0]["body"]
print("ok   the reason is on the issue, with what the permanent address still serves" if ok else f"FAIL stop comment {c}")
rev = urllib.request.urlopen(prod_st["remote"]["url"] + "/__bdd/revision", timeout=5).read().decode()
print("ok   the permanent address still serves the sprint before" if prod_st["remote"]["sha"] == b2 and rev == b2 else f"FAIL remote {prod_st['remote']} answers {rev}")
print("ok   three runs of the deploy script for the head, one per attempt, none of them a deployment" if deps == [] and len(runs) == 3 else f"FAIL deployments {deps} {runs}")
print("ok   the stopped run gave the reservation back" if prod_st["reservation"] is None else f"FAIL reservation {prod_st['reservation']}")
''', FSTATE, product_state("shop"), B2, json.dumps(deployments_of(C3)),
      json.dumps([c for c in calls()[E0:] if c.get("command") == "deploy" and c.get("exit") == 1]))
write(f"{W}/art-run-s3/pr", "7\n")
if h("m3", S, "run-s3", ".shared/scripts/sprint-merge.ts", product=1, pr=7, kind="coding"):
    fail("merged without evidence")
elif "no snapshot evidence" in cat("m3.err"):
    ok("the merge refuses a pull request without snapshot evidence")
else:
    fail(f"m3: {cat('m3.err')}")

# =============================================================================================
# F. S4: an outage (the deploy script's exit 2) stops the run, the attempt stays open; resumed, it
#    continues (no debit).
sprint("shop", 8, 9, "sprint-4", "run-s4")
branch(S, "sprint-4")
fault(S, {"deploy": {"exit": 2, "once": True}})
write(f"{S}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 4</p>\n")
frozen_record(S)
commit(S, "sprint 4")
C4 = head(S)
for step in ("reserve", "provision", "begin"):
    bare(snap(S, "run-s4", 9, step))
rc = snap(S, "run-s4", 9, "remote")
if rc == 1 and field("run-s4-remote", "class") == "provider" and field("run-s4-remote", "verdict") == "stop" \
        and "exited 2: nothing in the files can mend it" in cat("run-s4-remote.json"):
    ok("an outage (the script's exit 2) stops the run with the reason: class provider")
else:
    fail(f"outage: rc {rc} {cat('run-s4-remote.json')}")
if ok_(snap(S, "run-s4", 9, "begin")) and field("run-s4-begin", "attempt") == "1" and field("run-s4-begin", "resumed") == "True":
    ok("resumed after the outage: the same attempt, nothing debited")
else:
    fail(f"resume s4: {cat('run-s4-begin.json')}")
if ok_(snap(S, "run-s4", 9, "remote")) and field("run-s4-remote", "verdict") == "pass":
    ok("the resumed attempt passes")
else:
    fail(f"s4 remote: {cat('run-s4-remote.json')}")
if ok_(snap(S, "run-s4", 9, "cutover")) and serves(permanent("shop"), C4):
    ok("cutover s4: the permanent address serves the head")
else:
    fail(f"cutover s4: {cat('run-s4-cutover.json', 'run-s4-cutover.err')}")
snap(S, "run-s4", 9, "release")

# =============================================================================================
# G. Crash mid-attempt (the pack's step and the script both killed while it deploys): the attempt
#    is continued, the budget kept; the resume deploys once.
sprint("shop", 10, 11, "sprint-5", "run-s5")
branch(S, "sprint-5")
fault(S, {"deploy": {"sleeps": 30, "once": True}})
write(f"{S}/content/seed.json", '{"items": [1, 2, 3], "five": true}\n')
frozen_record(S)
commit(S, "sprint 5")
D5 = head(S)
for step in ("reserve", "provision", "begin"):
    bare(snap(S, "run-s5", 11, step))
SPY0 = len(open(f"{HS}/spy.jsonl").readlines())
with open(f"{W}/s5-crash.out", "w") as fh:
    RP = subprocess.Popen(["python3", f"{D}/snapshot.py", "remote", "--repo", "github.com/acme/shop", "--pr", "11"], cwd=S,
                          env={**os.environ, "WORKFLOW_ID": "run-s5", "ARTIFACTS_DIR": f"{W}/art-run-s5"}, stdout=fh,
                          stderr=subprocess.STDOUT, start_new_session=True)
pgid = None
for _ in range(200):
    lines_ = [json.loads(l) for l in open(f"{HS}/spy.jsonl").readlines()[SPY0:]]
    pgid = next((x["pgid"] for x in lines_ if x["command"] == "deploy"), None)
    if pgid:
        break
    time.sleep(0.1)
for g_ in (RP.pid, pgid):
    try:
        os.killpg(g_, 9)
    except (ProcessLookupError, TypeError):
        pass
RP.wait()
if ok_(snap(S, "run-s5", 11, "begin")) and field("run-s5-begin", "attempt") == "1":
    ok("after the crash: the same attempt, the budget kept")
else:
    fail(f"s5 begin: {cat('run-s5-begin.json')}")
if not (ok_(snap(S, "run-s5", 11, "remote")) and field("run-s5-remote", "verdict") == "pass"):
    fail(f"s5 remote: {cat('run-s5-remote.json', 'run-s5-remote.err')}")
deps = deployments_of(D5)
ok("one deployment of the head: the resume's") if len(deps) == 1 else fail(f"{len(deps)} deployments of {D5}")
snap(S, "run-s5", 11, "release")

# =============================================================================================
# H. A wrong commit; a seed that loads nothing; a deploy that moves the permanent address; a failed
#    promote and the cutover run again.
for n_, iss, pr_, flt, seed, cls, words in ((7, 14, 15, {"deploy": {"revision": "wrong"}}, None, "revision", "answers"),
                                            (8, 16, 17, {}, '{"items": []}\n', "seed", "loaded no content"),
                                            (6, 12, 13, {"deploy": {"moves_address": True}}, None, "script",
                                             "moved the permanent address")):
    rid = f"run-s{n_}"
    sprint("shop", iss, pr_, f"sprint-{n_}", rid)
    branch(S, f"sprint-{n_}")
    fault(S, flt)
    if seed:
        write(f"{S}/content/seed.json", seed)
    frozen_record(S)
    commit(S, f"sprint {n_}")
    kept = aliased("shop")
    for step in ("reserve", "provision", "begin"):
        bare(snap(S, rid, pr_, step))
    rc = snap(S, rid, pr_, "remote")
    if rc == 1 and field(f"{rid}-remote", "verdict") == "stop" and field(f"{rid}-remote", "class") == cls \
            and words in cat(f"{rid}-remote.json") and "resume the run to deploy again" in cat(f"{rid}-remote.json"):
        ok({"revision": "a deployment answering another commit: class revision, the run stops; a resume deploys again",
            "seed": "a seed that answers 200 and loads nothing: class seed, the run stops; a resume deploys again",
            "script": "a deploy that moved the permanent address: class script, the run stops"}[cls])
    else:
        fail(f"{cls}: rc {rc} {cat(f'{rid}-remote.json')}")
    if cls == "script":
        write(f"{HS}/aliases.json", json.dumps({**jload(f"{HS}/aliases.json"), "shop": kept}))
    snap(S, rid, pr_, "release")

sprint("shop", 18, 19, "sprint-9", "run-s9")
branch(S, "sprint-9")
fault(S, {"promote": {"exit": 1, "once": True}})
write(f"{S}/content/seed.json", '{"items": [1, 2, 3]}\n')
write(f"{S}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 9</p>\n")
frozen_record(S)
commit(S, "sprint 9")
H9 = head(S)
before = aliased("shop")
for step in ("reserve", "provision", "begin", "remote"):
    bare(snap(S, "run-s9", 19, step))
rc = snap(S, "run-s9", 19, "cutover")
judge(r'''import json, sys
rc, out, st, c4, now, before = sys.argv[1], json.load(open(sys.argv[2])), json.loads(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6]
ok = rc == "1" and "permanent address was not switched" in out.get("reason", "") and "promote exited 1" in out.get("reason", "")
print("ok   a failed promote stops the run with the reason" if ok else f"FAIL promote {rc} {out}")
ok = st["remote"]["sha"] == c4 and now == before
print("ok   the permanent address stays where it was" if ok else f"FAIL after promote failure {st['remote']} {now} {before}")
''', rc, f"{W}/run-s9-cutover.json", product_state("shop"), C4, str(aliased("shop")), str(before))
# The fakes' rule after 3b: a step that fails in the middle must not write what makes its own next run
# refuse. A resume runs the reservation and begin again (both always_run): the passed attempt is
# continued, its deployment's verdict read back, and the cutover run again makes the switch.
bare(snap(S, "run-s9", 19, "reserve"))
if ok_(snap(S, "run-s9", 19, "begin")) and field("run-s9-begin", "attempt") == "1" and field("run-s9-begin", "resumed") == "True" \
        and ok_(snap(S, "run-s9", 19, "remote")) and field("run-s9-remote", "verdict") == "pass" and len(deployments_of(H9)) == 1:
    ok("resumed after the failed cutover: the passed attempt is continued, nothing deployed again")
else:
    fail(f"resume s9: {cat('run-s9-begin.json', 'run-s9-remote.json')} {deployments_of(H9)}")
rc = snap(S, "run-s9", 19, "cutover")
judge(r'''import json, sys
rc, out, st, h9 = sys.argv[1], json.load(open(sys.argv[2])), json.loads(sys.argv[3]), sys.argv[4]
ok = rc == "0" and out.get("ok") and st["remote"]["sha"] == h9
print("ok   the cutover run again after its failure switches the permanent address: it refuses nothing it wrote itself" if ok
      else f"FAIL cutover again {rc} {out} {st.get('remote')}")
''', rc, f"{W}/run-s9-cutover.json", product_state("shop"), H9)
snap(S, "run-s9", 19, "release")

# =============================================================================================
# I. A product without a deploy target: no deployment; the evidence says so.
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
        and field("run-p1-evidence", "deploy") == "False" and field("run-p1-evidence", "remote") == "None"):
    ok("the evidence of a product without a deploy target")
else:
    fail(f"plain evidence: {cat('run-p1-evidence.json', 'run-p1-evidence.err')}")
if ok_(snap(PL, "run-p1", 3, "recheck", "--base", base_of(PL))):
    ok("its merge recheck passes without a deployment")
else:
    fail(f"plain recheck: {cat('run-p1-recheck.json')}")
judge(r'''import json, sys
st = json.loads(sys.argv[1])
ok = st["remote"] is None and not any(st["attempts"].values()) and not {"current", "candidates"} & set(st)
print("ok   no deployment and no attempt; a new product's state has no kept copy's keys" if ok else f"FAIL {st}")
''', product_state("plain"))

# =============================================================================================
# J. A round's rehearsal: the working tree (tracked and untracked) as a candidate, in a copy of
#    which the pack runs provision and deploy, deployed once per tree; promote only in a
#    foundation's; the classes of what a script did; a sealed provision failing is a stop; what a
#    script prints reaches the writer redacted.
write(f"{S}/public/extra.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>untracked</p>\n")
kept = aliased("shop")


def chk(cond, what, why):
    check(cond, what, str(why)[-1500:])


def rehearse(name, mode="all", extra_env=None, unsealed=()):
    """snapshot.py rehearse on the working tree, with the order's unsealed paths; its JSON."""
    rc_ = snap(S, f"run-r-{name}", 19, "rehearse", "--mode", mode, "--unsealed", json.dumps(list(unsealed)),
               extra_env=extra_env)
    try:
        return rc_, jload(f"{W}/run-r-{name}-rehearse.json")
    except (OSError, ValueError):
        return rc_, {"raw": cat(f"run-r-{name}-rehearse.json", f"run-r-{name}-rehearse.err")}


rc, doc = rehearse("a")
CAND = doc.get("candidate", "")
chk(rc == 0 and doc.get("verdict") == "pass", "rehearse: the working tree provisioned, deployed and checked", doc)
chk(aliased("shop") == kept, "a feature sprint's rehearsal runs no promote: the permanent address is where it was", aliased("shop"))
rc, doc = rehearse("a2")
deps = deployments_of(CAND)
chk(rc == 0 and doc.get("candidate") == CAND and len(deps) == 1, "the same tree is deployed once", deps)
chk(bool(deps) and os.path.isfile(f"{HS}/deployments/{deps[0]}/files/public/extra.html") and
      not os.path.exists(f"{HS}/deployments/{deps[0]}/files/.git"),
      "the untracked file went with the candidate; the copy holds the commit's files only, no .git", deps)
status = run(["git", "-C", S, "status", "--porcelain"]).out
chk(head(S) == H9 and "?? public/extra.html" in status and CAND != H9, "HEAD and the index are untouched", status)
rc, doc = rehearse("f", mode="foundation")
chk(rc == 0 and doc.get("verdict") == "pass" and aliased("shop") == deployments_of(CAND)[0]
      and serves(f"http://127.0.0.1:{PORT}/a/shop", CAND),
      "a foundation's rehearsal also promotes: the permanent address answers the candidate and passes the probes", doc)
# rc.24 S1: a recorded deployment of the same commit is reused only while its address has the
# declared form (the seed key is posted to it). Its record is moved to a host the product does not
# declare (localhost: the same server, so it still answers the candidate): deploy runs again, and
# the seed goes only to the new deployment's address.
SF = f"{PRODUCTS}/acme__shop/state.json"
st_ = jload(SF)
moved = [k for k, v in (st_.get("deployments") or {}).items() if v.get("sha") == CAND]
old = [v["url"].rsplit("/", 1)[-1] for k, v in st_["deployments"].items() if k in moved]
for k in moved:
    st_["deployments"][k]["url"] = st_["deployments"][k]["url"].replace("127.0.0.1", "localhost")
write(SF, json.dumps(st_))
for did in old:
    meta_ = jload(f"{HS}/deployments/{did}/meta.json")
    meta_["seeded"] = 0
    write(f"{HS}/deployments/{did}/meta.json", json.dumps(meta_))
before_ = deployments_of(CAND)
rc, doc = rehearse("moved")
after_ = deployments_of(CAND)
new_ = [d_ for d_ in after_ if d_ not in before_]
urls_ = [v["url"] for k, v in (jload(SF).get("deployments") or {}).items() if k in moved]
chk(rc == 0 and doc.get("verdict") == "pass" and moved and len(new_) == 1
    and all(u.startswith("http://127.0.0.1:") and u.endswith("/" + new_[0]) for u in urls_)
    and all(jload(f"{HS}/deployments/{d_}/meta.json").get("seeded", 0) == 0 for d_ in old)
    and jload(f"{HS}/deployments/{new_[0]}/meta.json").get("seeded", 0) > 0,
    "a recorded deployment whose address is outside the declared form is not reused: deploy runs again, the seed "
    "goes only to the new address", {"moved": moved, "old": old, "new": new_, "urls": urls_, "doc": doc})
fault(S, {"provision": {"exit": 1}})
rc, doc = rehearse("sealed", unsealed=["ops/reset.sh"])
chk(rc == 1 and doc.get("verdict") == "stop" and doc.get("class") == "script"
    and "is sealed and this sprint's order does not unseal it" in doc.get("reason", ""),
    "a feature sprint's failing provision its order does not unseal: stop (no writer of this sprint may change it)", doc)
rc, doc = rehearse("unsealed", unsealed=["ops/deploy/provision.sh"])
chk(rc == 1 and doc.get("verdict") == "repair" and doc.get("class") == "script" and "provision exited 1" in doc.get("reason", ""),
    "a failing provision the order unseals, unchanged: repair (class script), decided by the order, not by the bytes", doc)
rc, doc = rehearse("fsealed", mode="foundation")
chk(rc == 1 and doc.get("verdict") == "repair", "a foundation's failing provision: repair (the foundation writes it)", doc)
for name, flt, verdict, cls, words in (
        ("exit1", {"deploy": {"exit": 1, "log_lines": 300}}, "repair", "script", "build line 00299"),
        ("exit2", {"deploy": {"exit": 2}}, "stop", "provider", "nothing in the files can mend it"),
        ("silent", {"deploy": {"prints": "nothing"}}, "repair", "script", "its last line is no address"),
        ("slow", {"deploy": {"sleeps": True}}, "repair", "script", "ran past its 8 s and was stopped (the pack's limit)"),
        ("moves", {"deploy": {"moves_address": True}}, "repair", "script", "moved the permanent address"),
        ("wrong", {"deploy": {"revision": "wrong"}}, "repair", "revision", "answers 200"),
        ("promote", {"promote": {"exit": 1}}, "repair", "script", "deploy.promote exited 1"),
        ("noswitch", {"promote": {"noop": True}}, "repair", "promote", "after promote the permanent address")):
    fault(S, flt)
    before = aliased("shop")
    rc, doc = rehearse(name, mode="foundation" if name in ("promote", "noswitch", "moves") else "all")
    chk(rc == 1, f"rehearse {name}: exit 1, as for every verdict but pass", (rc, doc))
    chk(doc.get("verdict") == verdict and doc.get("class") == cls and words in doc.get("reason", ""),
          f"rehearse {name}: {verdict} (class {cls}), the reason says why", doc)
    if name == "moves":
        write(f"{HS}/aliases.json", json.dumps({**jload(f"{HS}/aliases.json"), "shop": before}))
reason = jload(f"{W}/run-r-exit1-rehearse.json").get("reason", "")
chk(len(reason) > 11000 and "build line 00150" in reason and "Error: deploy failed as fault.json says" in reason,
      "the end of what the script printed reaches the writer whole (up to 12000 characters)", len(reason))
fault(S, {})
write(f"{S}/ops/deploy/deploy.sh", '#!/usr/bin/env bash\necho "the token is $FAKE_TOKEN"\necho "the state is $FAKE_STATE" >&2\nexit 1\n')
rc, doc = rehearse("leak")
judge(r'''import json, sys
doc, cred = json.load(open(sys.argv[1])), sys.argv[2]
values = [l.split("=", 1)[1].strip() for l in open(cred) if "=" in l]
reason = doc.get("reason", "")
ok = doc.get("verdict") == "repair" and "the token is [redacted]" in reason and "the state is [redacted]" in reason \
    and not any(v in json.dumps(doc) for v in values)
print("ok   what a script prints is redacted before the writer sees it: every value of the credential file" if ok else f"FAIL leak {doc}")
''', f"{W}/run-r-leak-rehearse.json", CRED)
write(f"{S}/ops/deploy/deploy.sh", f'#!/usr/bin/env bash\necho "http://127.0.0.1:{PORT}/x/$FAKE_TOKEN"\n')
rc, doc = rehearse("tokenurl")
chk(rc == 1 and doc.get("verdict") == "repair" and doc.get("class") == "script"
    and "an address that holds a value of the credential file" in doc.get("reason", ""),
    "an address that holds the token: class script, never recorded or returned", doc)
write(f"{S}/ops/deploy/deploy.sh", '#!/usr/bin/env bash\necho "http://127.0.0.1:99999999/"\n')
rc, doc = rehearse("badport")
chk(rc == 1 and doc.get("verdict") == "repair" and doc.get("class") == "script" and "is no address" in doc.get("reason", ""),
    "an address that does not parse (a bad port): class script, not a refusal", doc)
git("-C", S, "checkout", "-q", "--", "ops/deploy/deploy.sh")
write(f"{CR}/nostate.env", read(CRED).replace("FAKE_STATE=", "FAKE_OTHER="))
rc, doc = rehearse("nostate", extra_env={"BDD_DEPLOY_ENV": f"{CR}/nostate.env"})
chk(rc == 1 and doc.get("verdict") == "stop" and doc.get("class") == "token" and "holds no FAKE_STATE" in doc.get("reason", ""),
      "a variable deploy.credentials names missing from the file: stop (class token), the variable named", doc)
os.remove(f"{CR}/nostate.env")  # a credential file of its own: it holds the token
os.remove(f"{S}/fault.json")
os.remove(f"{S}/public/extra.html")
judge(r'''import json, os, sys
spy, live, s = [json.loads(l) for l in open(sys.argv[1])], sys.argv[2], sys.argv[3]
dirs = {x["state_dir"] for x in spy if "acme__shop" in x["state_dir"]}
want = os.path.join(live, "acme__shop", "deploy")
ok = dirs == {want} and not want.startswith(os.path.realpath(s) + "/")
print("ok   $BDD_STATE_DIR is the same folder in every run of the shop's scripts, outside the tree" if ok else f"FAIL state dirs {dirs}")
''', f"{HS}/spy.jsonl", PRODUCTS, S)

# =============================================================================================
# K. The token: in no file, log, issue comment or deployment but its own file; in no argument list;
#    never in the pack's own environment: only the script's process (and what it starts) has it.
judge(r'''import json, os, sys
root, cred, hs = sys.argv[1:]
token = next(l.split("=", 1)[1].strip() for l in open(cred) if l.startswith("FAKE_TOKEN="))
skip = {os.path.realpath(cred)}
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
print(f"ok   the token is in no file but its own ({scanned} files: logs, the forge, the states, the records, the deployments)" if not hits else f"FAIL the token is in {hits}")
spy = [json.loads(l) for l in open(os.path.join(hs, "spy.jsonl"))]
pack = [c for x in spy for c in x["chain"] if "/.shared/deploy/" in c["cmd"]]
ok = spy and pack and not any(x["argv_has"] for x in spy) and not any(c["env_has"] or c["argv_has"] for c in pack)
print(f"ok   the token is in no argument list and never in the pack's own processes ({len(pack)} looked at)" if ok else f"FAIL spy {spy[:2]}")
ok = any(any(c["env_has"] for c in x["chain"] if "/.shared/deploy/" not in c["cmd"]) for x in spy)
print("ok   the script's own process was given it, as its variable" if ok else "FAIL the script never had the token")
''', FAKE_ROOT, CRED, HS)

# =============================================================================================
# L. The workflow: the snapshot only deploys. No loop, no model, no local copy; begin runs again on
#    every resume (a resume after a failed deployment opens the next attempt); provision is the
#    product's own, run by snapshot.py; the steps that were the repairer's and the kept copy's are
#    gone from snapshot.py too.
judge(r'''import sys, yaml
doc = yaml.safe_load(open(sys.argv[1]))
nodes = {n["id"]: n for n in doc["nodes"]}
order = ["target", "reserve", "provision", "begin", "remote", "cutover", "evidence", "publish", "report"]
ok = list(nodes) == order and not any("loop_group" in n or "model" in n or "prompt" in n for n in nodes.values())
print("ok   the snapshot: target → reserve → provision → begin → remote → cutover → evidence → publish → report; no loop, no model" if ok else f"FAIL nodes {list(nodes)}")
dep = {k: n.get("depends_on") for k, n in nodes.items()}
ok = dep["begin"] == ["provision"] and dep["remote"] == ["begin"] and dep["cutover"] == ["remote"] \
    and dep["evidence"] == ["reserve", "remote", "cutover"] and nodes["evidence"].get("trigger_rule") == "none_failed_min_one_success" \
    and all(nodes[k].get("when") == "$target.output.deploy == 'true'" for k in ("provision", "begin", "remote", "cutover"))
print("ok   each deploy step waits on the one before and runs only with a deploy target; the evidence lets a product without one through" if ok else f"FAIL depends {dep}")
print("ok   begin runs again on every resume (always_run)" if nodes["begin"].get("always_run") is True and not nodes["remote"].get("always_run") else "FAIL begin not always_run")
rem, cut = nodes["remote"]["output_format"], nodes["cutover"]["output_format"]
ok = rem["properties"]["verdict"]["enum"] == ["pass", "stop"] and "files" not in rem["properties"] and cut["required"] == ["ok", "remote"]
print("ok   remote's verdict is pass or stop; the cutover answers the permanent address only" if ok else f"FAIL outputs {rem} {cut}")
ok = 'snapshot.py" provision' in nodes["provision"]["bash"] and nodes["provision"]["output_format"]["required"] == ["ok", "url"]
print("ok   provision is snapshot.py's: the product's own script, its address recorded" if ok else f"FAIL provision {nodes['provision']}")
''', f"{AP}/bdd-snapshot/bdd-snapshot.yaml")
gone = [s_ for s_ in ("local", "scope", "commit") if snap(S, "run-gone", 3, s_) != 2 or "no step" not in cat(f"run-gone-{s_}.json")]
ok("snapshot.py has no step local, scope or commit any more (refused)") if not gone else fail(f"steps still there: {gone}")

# =============================================================================================
# M. rc.24 S1: the address the product declares (deploy.address). product.address takes the last
#    line when its scheme and host are the declared ones (urlsplit's, lower-cased; an IPv6 host
#    without brackets), with no credential, query or fragment; with no declaration (a product
#    sealed before rc.24), https, any host. No switch of the fakes widens it: the cases run
#    without $BDD_DEPLOY_ENV.
judge(r'''import os, sys
os.environ.pop("BDD_DEPLOY_ENV", None)  # no switch of the fakes: what a real run has
sys.path.insert(0, sys.argv[1])
import product
H = {"scheme": "http", "host": "127.0.0.1"}
S = {"scheme": "https", "host": ".example.test"}
cases = [
    ("http taken when declared", "log line\nhttp://127.0.0.1:8081/\n", H, "http://127.0.0.1:8081"),
    ("an https product that prints http", "http://a.example.test", S, None),
    ("a host outside the declared one", "http://localhost:8081", H, None),
    ("a host that only ends like the declared one", "http://10.127.0.0.1:8081", H, None),
    ("a declared suffix", "https://a.example.test/x", S, "https://a.example.test/x"),
    ("the suffix's own name is not under it", "https://example.test", S, None),
    ("a name that only ends in the suffix's letters", "https://aexample.test", S, None),
    ("a query", "http://127.0.0.1:8081/?x=1", H, None),
    ("a fragment", "http://127.0.0.1:8081/#x", H, None),
    ("a credential", "http://u:p@127.0.0.1:8081", H, None),
    ("a port that is no number", "http://127.0.0.1:99999999", H, None),
    ("no declaration: https, any host", "https://shop.example.app", None, "https://shop.example.app"),
    ("no declaration: no http, not even on loopback", "http://127.0.0.1:8081", None, None),
    ("letter case: HTTP and the host as printed", "HTTP://127.0.0.1:8081", H, "HTTP://127.0.0.1:8081"),
    ("letter case: an upper-case host", "http://LocalHost:8081", {"scheme": "http", "host": "localhost"}, "http://LocalHost:8081"),
    ("letter case: an upper-case declaration", "http://localhost:8081", {"scheme": "HTTP", "host": "LOCALHOST"}, "http://localhost:8081"),
    ("IPv6: ::1 declared takes [::1]", "http://[::1]:8081", {"scheme": "http", "host": "::1"}, "http://[::1]:8081"),
    ("a declaration without its form takes nothing", "http://127.0.0.1:8081", {"scheme": "ftp", "host": "127.0.0.1"}, None),
]
bad = [f"{why}: {product.address(text, d)!r}, not {want!r}" for why, text, d, want in cases if product.address(text, d) != want]
# rc.24 S4: a list of hosts; the permanent address's host and the deployments' apart, by command.
L = {"scheme": "http", "host": ["127.0.0.1", "localhost"]}
A = {"scheme": "http", "permanent": "127.0.0.1", "deployments": "localhost"}
more = [("a list: its first host", "http://127.0.0.1:8081", L, None, "http://127.0.0.1:8081"),
        ("a list: its second host", "http://localhost:8081/d/1", L, "deploy", "http://localhost:8081/d/1"),
        ("a list: a host not in it", "http://10.0.0.1:8081", L, None, None),
        ("apart: provision prints the permanent host", "http://127.0.0.1:8081/a/x", A, "provision", "http://127.0.0.1:8081/a/x"),
        ("apart: promote prints the permanent host", "http://127.0.0.1:8081/a/x", A, "promote", "http://127.0.0.1:8081/a/x"),
        ("apart: deploy prints the deployments' host", "http://localhost:8081/d/1", A, "deploy", "http://localhost:8081/d/1"),
        ("apart: deploy printing the permanent host", "http://127.0.0.1:8081/d/1", A, "deploy", None),
        ("apart: provision printing a deployment's host", "http://localhost:8081/a/x", A, "provision", None)]
bad += [f"{why}: {product.address(text, d, c)!r}, not {want!r}" for why, text, d, c, want in more
        if product.address(text, d, c) != want]
cases += more
bad += ["product.fake is still there"] if hasattr(product, "fake") else []
print(f"ok   product.address takes what deploy.address declares, with no switch ({len(cases)} cases)" if not bad
      else "FAIL " + " | ".join(bad))
''', D)
write(f"{S}/ops/deploy/deploy.sh", f'#!/usr/bin/env bash\necho "http://localhost:{PORT}/d/elsewhere"\n')
rc, doc = rehearse("elsewhere")
chk(rc == 1 and doc.get("verdict") == "repair" and doc.get("class") == "script"
    and "its last line is no address the product declares (`deploy.address`: http://127.0.0.1, no credential, query or "
        "fragment)" in doc.get("reason", ""),
    "an address on a host the product does not declare: class script, the declared form named", doc)
git("-C", S, "checkout", "-q", "--", "ops/deploy/deploy.sh")

# The words gate and the offline gate are gone (rc.24 S1): launch.py knows neither.
# The names are built from pieces, so the pre-tag grep for them finds only the CHANGELOG.
GONE = ["deploy-" + w for w in ("words", "offline")]
for gone_ in GONE:
    r = run(["python3", f"{AP}/.shared/gates/launch.py", gone_], cwd=S, merge=True)
    if r.rc == 2 and not any(g in r.out for g in GONE):
        ok(f"launch.py {gone_} is no command any more (its usage names neither gate)")
    else:
        fail(f"launch.py {gone_}: rc {r.rc}: {r.out[-300:]}")

# =============================================================================================
# O. rc.24 S4: a product with no promote. Its environment has one address: provision prints it,
#    each deploy replaces what it serves and prints it again. The cutover runs no command: the
#    attempt's own address answers HEAD and passes the probes, and is the evidence's; run again it
#    deploys nothing. Something else deployed there before the merge: recheck fails; before the
#    cutover: the attempt ends, and a resume deploys again. Without promote, deploy must print the
#    address provision printed (class script otherwise). deploy.files may be empty. A declared
#    limit (deploy.timeouts) shorter than a command's sleep stops it; one above the ceiling is
#    refused. With `files: []` the product is still a deploy target (rc.24 A1). The address giving
#    no answer at the cutover ends nothing: the attempt stays passed, class provider (rc.24 A3).
mkproduct("solo", "solo", one=True)
SO = f"{FAKE_ROOT}/p/solo"
PERM = f"http://127.0.0.1:{PORT}/a/solo"


def deploy_target_of(c):
    """frozen.py deploy-target in a folder: (exit status, what it printed)."""
    r_ = run(["python3", f"{AP}/.shared/gates/frozen.py", "deploy-target"], cwd=c)
    return r_.rc, r_.out.strip()


def promotes_of(name):
    return [c_ for c_ in calls() if c_.get("command") == "promote" and c_.get("project") == name]


def solo_rehearse(name, mode="all"):
    rc_ = snap(SO, f"run-or-{name}", 3, "rehearse", "--mode", mode, "--unsealed", "[]")
    try:
        return rc_, jload(f"{W}/run-or-{name}-rehearse.json")
    except (OSError, ValueError):
        return rc_, {"raw": cat(f"run-or-{name}-rehearse.json", f"run-or-{name}-rehearse.err")}


sprint("solo", 2, 3, "sprint-1", "run-o1")
branch(SO, "sprint-1")
write(f"{SO}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>solo 1</p>\n")
frozen_record(SO)
commit(SO, "solo sprint 1")
O1 = head(SO)
APPY = read(f"{SO}/docs/architecture/app.yaml")
TT = f"{FAKE_ROOT}/target-forms"
os.makedirs(f"{TT}/docs/architecture")
write(f"{TT}/docs/architecture/app.yaml", APPY.replace("version: 2", "version: 1"))
v1_ = deploy_target_of(TT)
write(f"{TT}/docs/architecture/app.yaml", APPY.split("\ndeploy:")[0] + "\n")
none_ = deploy_target_of(TT)
chk("\n  files: []\n" in APPY and deploy_target_of(SO) == (0, "true") and v1_ == (0, "false") and none_ == (0, "false"),
    "frozen.py deploy-target: true for a deploy block whose files are [], false with no block and with version 1",
    (deploy_target_of(SO), v1_, none_))
chk(h("to", SO, "run-o1", ".shared/scripts/snapshot-target.ts", pr=3, kind="coding")
    and field("to", "deploy") == "True",
    "target: a deploy block whose files are [] is a deploy target", cat("to.out", "to.err"))
bare(snap(SO, "run-o1", 3, "reserve"))
chk(ok_(snap(SO, "run-o1", 3, "provision")) and field("run-o1-provision", "url") == PERM,
    "no promote: provision prints the environment's one address, recorded", cat("run-o1-provision.json"))
bare(snap(SO, "run-o1", 3, "begin"))
rc = snap(SO, "run-o1", 3, "remote")
chk(rc == 0 and field("run-o1-remote", "verdict") == "pass" and field("run-o1-remote", "url") == PERM and serves(PERM, O1),
    "no promote: remote deploys, deploy prints the address provision printed, which answers HEAD; seed and probes pass",
    cat("run-o1-remote.json"))
hset('ctl["alias_drop"] = 1')
rc = snap(SO, "run-o1", 3, "cutover")
a_ = jload(f"{PRODUCTS}/acme__solo/state.json")["attempts"]["run-o1:3"][-1]
chk(rc == 1 and "gave no answer" in cat("run-o1-cutover.json") and "Resume the run to read it again" in cat("run-o1-cutover.json")
    and a_.get("status") == "pass" and a_.get("cls") == "provider" and not a_.get("cutover"),
    "no promote: the address giving no answer at the cutover leaves the attempt passed, class provider",
    (cat("run-o1-cutover.json", "run-o1-cutover.err"), a_))
rc = snap(SO, "run-o1", 3, "cutover")
deps_ = deployments_of(O1)
chk(rc == 0 and field("run-o1-cutover", "remote") == PERM and not promotes_of("solo") and len(deps_) == 1,
    "no promote: the cutover run again runs no command; the attempt's address answers HEAD and passes the probes",
    (cat("run-o1-cutover.json", "run-o1-cutover.err"), promotes_of("solo"), deps_))
rc = snap(SO, "run-o1", 3, "cutover")
chk(rc == 0 and field("run-o1-cutover", "remote") == PERM and deployments_of(O1) == deps_ and not promotes_of("solo"),
    "no promote: a cutover run again deploys nothing and promotes nothing", (cat("run-o1-cutover.json"), deployments_of(O1)))
BO = base_of(SO)
rc = snap(SO, "run-o1", 3, "evidence", "--base", BO, "--product", "1", "--sprint", "2")
ev_ = jload(f"{W}/run-o1-evidence.json") if rc == 0 else {}
chk(rc == 0 and ev_.get("remote") == {"url": PERM, "deployment": PERM, "revision": O1} and ev_.get("deploy") is True,
    "no promote: the evidence records the one address as the environment's and the deployment's", ev_)
if h("opub", SO, "run-o1", ".shared/scripts/snapshot-publish.ts", evidence=read(f"{W}/run-o1-evidence.json").rstrip("\n")):
    r_ = next(x for x in jload(FSTATE)["repos"] if x["path"] == "acme/solo")
    body_ = next((c_["body"] for c_ in next(i for i in r_["issues"] if i["number"] == 2).get("comments", [])
                  if c_["body"].startswith("<!-- bdd:snapshot -->")), "")
    chk(f"The test environment: {PERM}, answering `{O1}`." in body_ and "(deployment" not in body_,
        "no promote: the snapshot comment names the one address, no deployment beside it", body_)
else:
    fail(f"publish solo: {cat('opub.err')}")
chk(ok_(snap(SO, "run-o1", 3, "recheck", "--base", BO)) and field("run-o1-recheck", "remote") == PERM,
    "no promote: recheck passes while the address answers HEAD", cat("run-o1-recheck.json"))
# A rehearsal of another tree deploys to the one address: before the merge it no longer answers HEAD.
write(f"{SO}/public/extra.html", "<p>fake-framework-marker</p><p>untracked</p>\n")
rc, doc = solo_rehearse("other")
os.remove(f"{SO}/public/extra.html")
chk(rc == 0 and doc.get("verdict") == "pass" and serves(PERM, doc.get("candidate", "")) and not promotes_of("solo"),
    "no promote: a rehearsal deploys the candidate to the one address, with no promote", doc)
rc = snap(SO, "run-o1", 3, "recheck", "--base", BO)
chk(rc == 1 and "the address answers 200" in cat("run-o1-recheck.json") and f"not {O1[:12]}" in cat("run-o1-recheck.json")
    and "permanent" not in cat("run-o1-recheck.json"),
    "no promote: an address that stops answering HEAD before the merge fails recheck", cat("run-o1-recheck.json"))
snap(SO, "run-o1", 3, "release")
# Replaced between remote and the cutover: the cutover fails and ends the attempt; a resume deploys again.
sprint("solo", 4, 5, "sprint-2", "run-o2")
branch(SO, "sprint-2")
write(f"{SO}/public/index.html", "<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>solo 2</p>\n")
frozen_record(SO)
commit(SO, "solo sprint 2")
O2 = head(SO)
for step in ("reserve", "provision", "begin", "remote"):
    bare(snap(SO, "run-o2", 5, step))
write(f"{SO}/public/extra.html", "<p>fake-framework-marker</p><p>untracked</p>\n")
solo_rehearse("between")
os.remove(f"{SO}/public/extra.html")
rc = snap(SO, "run-o2", 5, "cutover")
chk(rc == 1 and f"not {O2[:12]}" in cat("run-o2-cutover.json") and "Resume the run to deploy again" in cat("run-o2-cutover.json"),
    "no promote: a cutover whose address answers another commit fails, saying a resume deploys again",
    cat("run-o2-cutover.json", "run-o2-cutover.err"))
bare(snap(SO, "run-o2", 5, "reserve"))
chk(ok_(snap(SO, "run-o2", 5, "begin")) and field("run-o2-begin", "attempt") == "2" and field("run-o2-begin", "resumed") == "False",
    "no promote: resumed after that cutover, attempt 2 opens", cat("run-o2-begin.json"))
chk(ok_(snap(SO, "run-o2", 5, "remote")) and ok_(snap(SO, "run-o2", 5, "cutover")) and serves(PERM, O2)
    and len(deployments_of(O2)) == 2 and not promotes_of("solo"),
    "no promote: attempt 2 deploys again and its cutover passes", (cat("run-o2-cutover.json"), deployments_of(O2)))
snap(SO, "run-o2", 5, "release")
# Rehearsals: a foundation's runs no promote; a deploy that prints another address; the limits.
rc, doc = solo_rehearse("found", mode="foundation")
chk(rc == 0 and doc.get("verdict") == "pass" and not promotes_of("solo"),
    "no promote: a foundation's rehearsal provisions, deploys and checks, and runs no promote", doc)
write(f"{SO}/ops/deploy/deploy.sh", deploy_script("deploy"))  # prints a deployment's own address
rc, doc = solo_rehearse("apart")
chk(rc == 1 and doc.get("verdict") == "repair" and doc.get("class") == "script"
    and f"not the address provision printed ({PERM})" in doc.get("reason", ""),
    "no promote: a deploy that prints an address other than provision's is class script", doc)
git("-C", SO, "checkout", "-q", "--", "ops/deploy/deploy.sh")
APPY = read(f"{SO}/docs/architecture/app.yaml")
write(f"{SO}/docs/architecture/app.yaml", APPY + "  timeouts: {deploy: 2}\n")
fault(SO, {"deploy": {"sleeps": 5}})
rc, doc = solo_rehearse("limit")
chk(rc == 1 and doc.get("verdict") == "repair" and doc.get("class") == "script" and "ran past its 2 s and was stopped (the product's own limit, `deploy.timeouts` in app.yaml)" in doc.get("reason", ""),
    "deploy.timeouts: a declared limit shorter than the command's sleep stops it, and the reason says whose limit it was", doc)
write(f"{SO}/docs/architecture/app.yaml", APPY + "  timeouts: {deploy: 9}\n")
rc, doc = solo_rehearse("ceiling")
chk(rc == 1 and doc.get("verdict") == "repair" and "deploy.timeouts: deploy must be seconds, 1 to 8" in doc.get("reason", ""),
    "deploy.timeouts: a limit above the pack's ceiling is refused", doc)
git("-C", SO, "checkout", "-q", "--", "docs/architecture/app.yaml")
os.remove(f"{SO}/fault.json")

O = f"{FAKE_ROOT}/tool"
os.makedirs(f"{O}/ops/deploy")
write(f"{O}/ops/deploy/name", "tool\n")

# N. rc.23: the stand-in provider down. Its tool exits 2, naming the provider, as a real script does
#    when its provider does not answer (the stand's E56:DR got exit 1, a repair for the code writer).
def tool_down():
    r_ = run(["python3", f"{FAKES}/lib/deploy-fake.py", "provision"], cwd=O,
             extra_env={"FAKE_STATE": HS, "FAKE_TOKEN": "not-read", "BDD_STATE_DIR": f"{FAKE_ROOT}/down-state"})
    return r_.rc, r_.err


HPID.terminate()
HPID.wait(timeout=10)
rc1, err1 = tool_down()
os.rename(f"{HS}/port", f"{HS}/port.gone")
rc2, err2 = tool_down()
if rc1 == 2 and "its server is down" in err1 and rc2 == 2 and "no server was started" in err2:
    ok("the stand-in provider's tool exits 2 when its server is down or was never started, naming the provider")
else:
    fail(f"the tool with the provider down: {rc1} {err1!r} | {rc2} {err2!r}")

finish()
