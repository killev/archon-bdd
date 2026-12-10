"""The foundation sprint's own build (plan step 6), in fakes/run's disposable root. Three parts
(the dry runs of both ships' graphs moved to fakes/ships with v4's ships):

  A. the shared sprint scripts on a foundation ticket and a coding one, through the fake host
     (backed by real refs): the claim of each kind refuses the other; the labels leave another
     kind's ticket alone; the draft pull request opens from the pushed branch; the fake host
     refuses what GitHub's adapter refuses;
  B. the seal: the frozen set without the foundation's unsealed files until the seal, the
     deploy files named by the architecture, validate.sh's mode when none is given;
  C. the author's check (author_check.py) with a stand-in validation: a failing gate is for the
     author's next round, a missing credential stops; against the fake Vercel, only what a change
     of code can mend is a repair (a build that ends ERROR or does not finish, a 400), and a
     deployment canceled or still queued, a 404 or a 409 stop; the build log reaches the writer
     whole; a feature sprint's check runs `validate.sh all` with the order's unsealed paths; the
     real validation's foundation mode runs the placeholder's test (static --foundation, then
     final) before the launch check, and a foundation tree with no test fails static --foundation.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

os.environ["GIT_CONFIG_GLOBAL"] = f"{FAKE_ROOT}/gitconfig"
write(os.environ["GIT_CONFIG_GLOBAL"], "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")

# =============================================================================================
# A. The shared sprint scripts.
F = f"{FAKE_ROOT}/forge"
os.makedirs(F)
STATE = f"{F}/state.json"
os.environ["FAKE_FORGE_STATE"] = STATE
must(["git", "init", "-q", "--bare", "-b", "main", f"{F}/shop.git"])
write(STATE, r'''{"repos": [{"host": "github.com", "path": "acme/shop", "git": "shop.git",
  "labels": [{"name": "bdd-sprint"}],
  "issues": [
    {"number": 1, "title": "the product", "body": "<!-- bdd:product -->", "labels": ["bdd-product"]},
    {"number": 4, "title": "Foundation", "body": "<!-- bdd:sprint 1 @foundation -->\nThe foundation.", "labels": ["bdd-sprint"]},
    {"number": 6, "title": "Sprint home", "body": "<!-- bdd:sprint 1 home -->\nA coding sprint.", "labels": ["bdd-sprint"]}]}],
 "items": [{"key": "issue-4", "projectKey": "acme/shop", "runs": ["run-f", "run-f-coding"]},
           {"key": "issue-6", "projectKey": "acme/shop", "runs": ["run-c"]}]}
''')
write(f"{F}/publish.ts", f'''import {{ readFileSync }} from 'node:fs';
import {{ emit }} from 'archon:script';
import {{ publish }} from '{PACK}/.bdd/tickets.ts';
const spec = JSON.parse(readFileSync(process.argv[2], 'utf8'));
emit(publish({{ repo: {{ host: 'github.com', path: 'acme/shop' }}, number: spec.number }}, spec.sections, {{ progress: ['requirements'] }}));
''')
C = f"{FAKE_ROOT}/checkout"
must(["git", "init", "-q", "-b", "main", C])
must(["git", "-C", C, "remote", "add", "origin", "https://github.com/acme/shop.git"])
must(["git", "-C", C, "config", f"url.{F}/shop.git.insteadOf", "https://github.com/acme/shop.git"])
write(f"{C}/README.md", "# shop\n")
git("-C", C, "add", "-A")
git("-C", C, "commit", "-qm", "base")
git("-C", C, "push", "-q", "origin", "main")
git("-C", C, "switch", "-q", "-c", "foundation")
BASE = git("-C", C, "rev-parse", "HEAD").out.strip()
# The tickets as a requirements workflow publishes them (v4): whole files and the sprint order
# (C4) at docs/order.yaml, gathered against the checkout's base.
must(["python3", "-", F, BASE], input=r'''import hashlib, json, sys
f, base = sys.argv[1], sys.argv[2]
files = {"docs/architecture/app.yaml": "version: 2\napp: {}\n", ".alint.yml": "rules: []\n",
         "docs/requirements/plan/features.yaml": "features: []\n"}
order = {"order": 1, "revision": 1, "sprint": 4, "product": 1, "kind": "foundation", "features": [], "base": base,
         "files": [{"path": p, "sha256": hashlib.sha256(c.encode()).hexdigest()} for p, c in files.items()],
         "done": "foundation", "review": [], "operator": []}
json.dump({"number": 4, "sections": [{"kind": "file", "path": p, "content": c} for p, c in files.items()]
           + [{"kind": "file", "path": "docs/order.yaml", "content": json.dumps(order)}]}, open(f"{f}/spec4.json", "w"))
json.dump({"number": 6, "sections": [
    {"kind": "file", "path": "docs/requirements/home.yaml", "content": "feature: home\n"}]}, open(f"{f}/spec6.json", "w"))
''')
for n in (4, 6):
    r = host(f"{F}/publish.ts", f"{F}/spec{n}.json", state=STATE, log=f"{F}/publish.log", cwd=F)
    write(f"{F}/publish{n}.out", r.out)
    write(f"{F}/publish{n}.err", r.err)
    if r.rc != 0:
        fail(f"publish {n}: {r.err.rstrip()}")


def run_host(name, run_id, script, inputs=None, engine=None):
    """A pack script in the checkout; out/err/log in F/<name>.*; True when it exited 0."""
    os.makedirs(f"{F}/art-{name}", exist_ok=True)
    eng = {"WORKFLOW_ID": run_id, "ARTIFACTS_DIR": f"{F}/art-{name}", "BASE_BRANCH": "main", **(engine or {})}
    r = host(script, state=STATE, log=f"{F}/{name}.log", cwd=C, inputs=inputs, engine=eng)
    write(f"{F}/{name}.out", r.out)
    write(f"{F}/{name}.err", r.err)
    return r.rc == 0


def writes(name):
    try:
        return sum(1 for l in open(f"{F}/{name}.log") if json.loads(l)["write"])
    except (OSError, ValueError):
        return 0


def err(name):
    return read(f"{F}/{name}.err", "").rstrip("\n")


if run_host("claim-f", "run-f", ".shared/scripts/sprint-claim.ts", {"kind": "foundation"}):
    judge(r'''import json, os, sys
out, base, c = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
ok = out["kind"] == "foundation" and out["features"] == [] and out["base"] == base and out["product"] == 1 \
    and os.path.isfile(os.path.join(c, "docs/architecture/app.yaml")) and os.path.isfile(os.path.join(c, "docs/requirements/plan/features.yaml")) \
    and out["order"] == "docs/order.yaml" and out["revision"] == 1 and out["unseal"] == [] and out["mutate"] == ""
print("ok   taking the order (foundation): no feature, the base it branches from, its files whole, the order checked" if ok else f"FAIL claim {out}")
''', f"{F}/claim-f.out", BASE, C)
else:
    fail(f"claim foundation: {err('claim-f')}")
if run_host("claim-fc", "run-f-coding", ".shared/scripts/sprint-claim.ts", {"kind": "coding"}):
    fail("the coding claim took the foundation")
elif "which bdd-foundation-ship builds, not bdd-sprint-ship" in err("claim-fc") and writes("claim-fc") == 0:
    ok("the coding claim refuses the foundation, writing nothing")
else:
    fail(f"claim-fc: {err('claim-fc')}")
if run_host("claim-c", "run-c", ".shared/scripts/sprint-claim.ts", {"kind": "foundation"}):
    fail("the foundation's claim took a coding sprint")
elif "which bdd-sprint-ship builds, not bdd-foundation-ship" in err("claim-c") and writes("claim-c") == 0:
    ok("the foundation's claim refuses a coding sprint, writing nothing")
else:
    fail(f"claim-c: {err('claim-c')}")
if run_host("labels-c", "run-c", ".shared/scripts/sprint-labels.ts", {"kind": "foundation"}) and writes("labels-c") == 0:
    ok("the foundation's labels node leaves a coding sprint's labels alone")
else:
    fail(f"labels-c: {err('labels-c')}")
if run_host("labels-f", "run-f", ".shared/scripts/sprint-labels.ts", {"kind": "foundation"}) and "bdd-sprint-blocked" in read(f"{F}/labels-f.out", ""):
    ok("a foundation still open at the run's end is labelled blocked")
else:
    fail(f"labels-f: {read(f'{F}/labels-f.out', '')}{err('labels-f')}")
git("-C", C, "add", "-A")
git("-C", C, "commit", "-qm", "architecture: foundation")
if run_host("open-f", "run-f", ".shared/scripts/sprint-open-pr.ts", {"kind": "foundation", "title": "Foundation", "create": "true"}):
    judge(r'''import json, sys
st, head = json.load(open(sys.argv[1])), sys.argv[2]
pr = [p for p in st["repos"][0]["pulls"] if p["head"] == "foundation"]
ok = len(pr) == 1 and pr[0]["draft"] and pr[0]["head_revision"] == head and "`seal:`" in pr[0]["body"]
print("ok   sprint-open-pr (foundation) pushes the branch and opens the draft from it, worded for the foundation" if ok else f"FAIL pr {pr}")
''', STATE, git("-C", C, "rev-parse", "HEAD").out.strip())
else:
    fail(f"open-pr: {err('open-f')}")
# The fake host refuses what GitHub's adapter refuses (step 2 review, I4).
write(f"{F}/faithful.ts", r'''import { forge, ForgeError } from 'archon:script';
const repo = { host: 'github.com', path: 'acme/shop' };
const out: Record<string, string> = {};
const tryOp = (name: string, f: () => unknown) => {
  try { f(); out[name] = 'applied'; } catch (e) { out[name] = e instanceof ForgeError ? `${e.kind}/${e.mutation?.outcome ?? '-'}` : String(e); }
};
tryOp('upsert-without-marker', () => forge('workitem.comment.upsert', { subject: { kind: 'issue', ref: { repo, number: 4 } }, marker: '<!-- m -->', body: 'no marker here' }));
tryOp('pr-missing-branch', () => forge('pr.create', { repo, headRepo: repo, head: 'never-pushed', headRevision: '1'.repeat(40), base: 'main', title: 't', body: '', draft: true }));
tryOp('pr-other-revision', () => forge('pr.create', { repo, headRepo: repo, head: 'main', headRevision: '1'.repeat(40), base: 'foundation', title: 't', body: '', draft: true }));
tryOp('merge-base-condition', () => forge('pr.merge', { ref: { repo, number: 7 }, method: 'merge', conditions: { head: '1'.repeat(40), base: 'main' } }));
console.log(JSON.stringify(out));
''')
if not run_host("faithful", "run-f", f"{F}/faithful.ts"):
    fail(f"faithful: {err('faithful')}")
judge(r'''import json, sys
out, st = json.loads(open(sys.argv[1]).read()), json.load(open(sys.argv[2]))
issue = next(i for i in st["repos"][0]["issues"] if i["number"] == 4)
ok = out["upsert-without-marker"] == "invalid_request/refused" and not any(c["body"] == "no marker here" for c in issue["comments"])
print("ok   a comment upsert whose body does not begin with its marker is refused, nothing written" if ok else f"FAIL upsert {out}")
print("ok   a pull request from a branch the forge lacks is refused" if out["pr-missing-branch"].startswith("not_found") else f"FAIL missing branch {out}")
print("ok   a pull request created at another revision than asked is applied but unverified" if out["pr-other-revision"] == "invalid_response/verification_failed" else f"FAIL revision {out}")
print("ok   a merge condition other than head is refused (GitHub enforces only head)" if out["merge-base-condition"].startswith("unsupported_op") else f"FAIL merge base {out}")
''', f"{F}/faithful.out", STATE)

# =============================================================================================
# B. The seal and the mode.
T = f"{FAKE_ROOT}/tree"
os.makedirs(f"{T}/docs/architecture")
os.makedirs(f"{T}/ops")
must(["git", "init", "-q", "-b", "main", T])
write(f"{T}/README.md", "# t\n")
git("-C", T, "add", "-A")
git("-C", T, "commit", "-qm", "base")
APP = '''version: 2
app:
  compose: compose.yaml
  services: [web]
  web: {service: web, container_port: 8000}
  build: [bash, ops/build.sh]
  start: [bash, ops/start.sh]
  stop: [bash, ops/stop.sh]
  reset: [bash, ops/reset.sh]
  dirty: [bash, ops/dirty.sh]
  fingerprint: [bash, ops/fingerprint.sh]
  ready: {path: /__bdd/ready, timeout_seconds: 20}
  revision: /__bdd/revision
  probes: [{path: /, status: 200, contains: marker}]
deploy:
  provider: vercel
  project: tree
  build: vercel
  files: [vercel.json, content/seed.json]
  probes: [{path: /, status: 200, contains: marker}]
'''
write(f"{T}/docs/architecture/app.yaml", APP)
write(f"{T}/docs/foundation.json", '{"base": "x", "kind": "foundation"}\n')


def fz(*args):
    r = run(["python3", f"{G}/frozen.py", *args], cwd=T, merge=True)
    r.out = r.out.rstrip("\n")
    return r


r = fz("record")
if r.rc == 0:
    fail("a full record passed with the foundation's files missing")
else:
    ok(f"a full record refuses while a named file is missing ({r.out.split(chr(10))[0]})")
r = fz("record", "--unsealed")
if r.rc == 0:
    ok("record --unsealed: the architecture frozen without the files the foundation writes later")
else:
    fail(f"record --unsealed: {r.out}")
judge(r'''import json, sys
rec, unsealed = json.load(open(sys.argv[1])), json.loads(sys.argv[2])
ok = "docs/architecture/app.yaml" in rec and "docs/foundation.json" in rec and not any(p in rec for p in unsealed)
want = {"compose.yaml", "ops/build.sh", "vercel.json", "content/seed.json", "docs/deploy.json"}
print("ok   the unsealed set: the lifecycle scripts, the Compose file, the deploy files, docs/deploy.json; none recorded" if ok and want <= set(unsealed) else f"FAIL {sorted(rec)} {unsealed}")
''', f"{T}/docs/frozen.json", fz("unsealed").out)
for f in ("compose.yaml", "ops/build.sh", "ops/start.sh", "ops/stop.sh", "ops/reset.sh", "ops/dirty.sh", "ops/fingerprint.sh",
          "vercel.json", "content/seed.json", "docs/deploy.json"):
    write(f"{T}/{f}", "x\n")
r = fz("check", "--unsealed")
ok("check --unsealed: the foundation's files may be added before the seal") if r.rc == 0 else fail(f"check --unsealed: {r.out}")
r = fz("check")
fail("a strict check let the unsealed files through") if r.rc == 0 else ok("a strict check names them added")
with open(f"{T}/docs/foundation.json", "a") as fh:
    fh.write("changed\n")
r = fz("check", "--unsealed")
fail("check --unsealed let docs/foundation.json change") if r.rc == 0 else ok("docs/foundation.json stays frozen before the seal")
git("-C", T, "checkout", "-q", "--", ".", check_=False)
write(f"{T}/docs/foundation.json", '{"base": "x", "kind": "foundation"}\n')
r = fz("record")
ok("the seal: a full record once every file is there") if r.rc == 0 else fail(f"seal: {r.out}")
with open(f"{T}/vercel.json", "a") as fh:
    fh.write("y\n")
r = fz("check", "--unsealed")
if r.rc == 0:
    fail("after the seal a deploy file changed unnoticed")
elif "changed vercel.json" in r.out:
    ok("after the seal, check --unsealed is strict: a changed deploy file is named")
else:
    fail(f"after seal: {r.out}")
write(f"{T}/vercel.json", "x\n")
T0 = git("-C", T, "rev-parse", "HEAD").out.strip()


def kind(base):
    return run(["python3", f"{G}/foundation_history.py", "kind", "--base", base], cwd=T).out.rstrip("\n")


out = kind(T0)
ok("validate.sh with no mode: an uncommitted docs/foundation.json steers nothing") if out == "coding" else fail(f"kind uncommitted: {out}")
git("-C", T, "add", "-A")
git("-C", T, "commit", "-qm", "foundation")
out = kind(T0)
ok("validate.sh with no mode: the base lacks docs/foundation.json and HEAD has it: foundation") if out == "foundation" else fail(f"kind: {out}")
with open(f"{T}/content/seed.json", "a") as fh:
    fh.write("z\n")
run(["python3", f"{G}/frozen.py", "record"], cwd=T)
r = fz("check", "--unsealed", "--committed")
fail("a rewritten record passed --committed") if r.rc == 0 else ok("check --committed: a record rewritten in the tree (not committed) is refused")
git("-C", T, "checkout", "-q", "--", "docs/frozen.json", "content/seed.json")
r = fz("check", "--unsealed", "--committed")
ok("check --committed passes on the committed record") if r.rc == 0 else fail(f"committed: {r.out}")
out = kind("HEAD")
ok("a base that holds the foundation: coding") if out == "coding" else fail(f"kind after: {out}")
run(["python3", f"{G}/launch.py", "form", "--kind", "foundation"], cwd=T, merge=True)
r = run(["python3", "-", T], input='''import sys, yaml
sys.path.insert(0, __import__("os").environ["PACK"] + "/.shared/gates")
import appform
doc = yaml.safe_load(open(sys.argv[1] + "/docs/architecture/app.yaml"))
del doc["deploy"]["files"]
problems = []
appform.deploy_problems(doc["deploy"], problems, sys.argv[1])
sys.exit(0 if any("deploy.files" in p for p in problems) else 1)
''')
ok("the deploy section requires deploy.files") if r.rc == 0 else fail("deploy.files not required")

# =============================================================================================
# C. The author's check, with a stand-in validation.
AP = copy_pack(f"{FAKE_ROOT}/pack")
write(f"{AP}/.shared/gates/validate.sh",
      '#!/usr/bin/env bash\nset -euo pipefail\necho "== stand-in: $*"\nexit "$(cat "$(dirname "$0")/validate.exit" 2>/dev/null || echo 0)"\n')
os.environ["BDD_LIVE_DIR"] = f"{FAKE_ROOT}/live"
os.environ["BDD_DEPLOY_ENV"] = f"{FAKE_ROOT}/no-such-credential"


def ac():
    r_ = run(["python3", f"{AP}/.shared/deploy/author_check.py", "--repo", "github.com/acme/tree", "--pr", "2", "--base", BASE],
             cwd=T, merge=True, extra_env={"WORKFLOW_ID": "run-a"})
    r_.out = r_.out.rstrip("\n")
    return r_


write(f"{AP}/.shared/gates/validate.exit", "1\n")
r = ac()
if r.rc == 0 and '"verdict": "repair"' in r.out and '"stage": "gates"' in r.out:
    ok("a failing gate: verdict repair, for the author's next round (no rehearsal)")
else:
    fail(f"gates: rc {r.rc} {r.out}")
write(f"{AP}/.shared/gates/validate.exit", "0\n")
r = ac()
if r.rc == 1 and '"verdict": "stop"' in r.out and '"class": "token"' in r.out:
    ok("the gates pass, the rehearsal has no credential: stop (no author round can fix it)")
else:
    fail(f"token: rc {r.rc} {r.out}")

# The rehearsal's classes against the fake Vercel (rc.17 L2, L3): only what a change of code can
# mend goes to the writer; the provider's build log reaches it whole.
import atexit  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

os.makedirs(f"{os.environ['HOME']}/.bdd-pack", 0o700, exist_ok=True)
os.environ["BDD_DEPLOY_ENV"] = f"{os.environ['HOME']}/.bdd-pack/deploy.env"
os.environ["BDD_DEPLOY_POLL_SECONDS"] = "0.1"
VS = f"{FAKE_ROOT}/vercel/state.json"
os.makedirs(f"{FAKE_ROOT}/vercel")
must(["python3", "-", os.environ["BDD_DEPLOY_ENV"], VS], input='''import hashlib, json, os, secrets, sys
cred, vs = sys.argv[1:]
token = "vcp_fake_" + secrets.token_hex(20)
fd = os.open(cred, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(f"VERCEL_TOKEN={token}\\nVERCEL_TEAM=factory\\n")
json.dump({"token_sha256": hashlib.sha256(token.encode()).hexdigest()}, open(vs, "w"))
''')
VPID = subprocess.Popen(["python3", f"{FAKES}/lib/vercel-fake.py", "--state", VS, "--port-file", f"{FAKE_ROOT}/vercel/port"])
atexit.register(VPID.kill)
for _ in range(100):
    if os.path.isfile(f"{FAKE_ROOT}/vercel/port") and os.path.getsize(f"{FAKE_ROOT}/vercel/port") > 0:
        break
    time.sleep(0.1)
os.environ["BDD_VERCEL_API"] = f"http://127.0.0.1:{read(f'{FAKE_ROOT}/vercel/port').strip()}"
# A build that never ends is judged after 2 s here, not 25 minutes.
settings = read(f"{AP}/.shared/gates/settings.yaml")
write(f"{AP}/.shared/gates/settings.yaml", settings.replace("deploy: {build_seconds: 1500,", "deploy: {build_seconds: 2,"))
r = run(["python3", f"{AP}/.shared/deploy/vercel.py", "provision", "--repo", "github.com/acme/tree", "--phase", "provision"],
        cwd=T, merge=True)
check(r.rc == 0, "the tree's project provisioned on the fake Vercel", r.out[-400:])


def vset(statement):
    """Change the fake Vercel's state under its own lock: a Python statement on `st`."""
    import fcntl
    with open(VS + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        st = json.load(open(VS))
        exec(statement, {"st": st})
        write(VS, json.dumps(st))


def rehearsal(conf, failure=None):
    """author_check with the gates passing and the tree's vercel.json `conf`; its JSON document."""
    write(f"{T}/vercel.json", json.dumps({"fake": conf}) + "\n")
    if failure:
        vset(f'st["failures"] = [{json.dumps(failure)}]')
    r_ = ac()
    vset('st["failures"] = []')
    try:
        return r_.rc, json.loads(r_.out.splitlines()[-1])
    except (ValueError, IndexError):
        return r_.rc, {"raw": r_.out[-600:]}


rc, doc = rehearsal({"build": "error", "log_lines": 200})
reason = doc.get("reason", "")
check(rc == 0 and doc.get("verdict") == "repair" and doc.get("class") == "build" and "BUILD_FAILED" in reason,
      "a deployment that ends ERROR: repair (class build), its errorCode in the reason", json.dumps(doc)[-400:])
check("build line 00060 " in reason and "deploy configuration is broken" in reason and len(reason) > 3000,
      "the build log reaches the writer whole: a line 8000 characters before its end is in the reason",
      f"{len(reason)} characters: {reason[:200]!r}")
rc, doc = rehearsal({"state": "BUILDING"})
check(rc == 0 and doc.get("verdict") == "repair" and doc.get("class") == "build",
      "a build that does not finish in time: repair (class build)", json.dumps(doc)[-400:])
rc, doc = rehearsal({"build": "canceled"})
check(rc == 1 and doc.get("verdict") == "stop" and doc.get("class") == "provider",
      "a deployment that ends CANCELED: stop (class provider), not a writer's repair", json.dumps(doc)[-400:])
rc, doc = rehearsal({"build": "canceled", "once": True})
rc2, doc2 = rehearsal({"build": "canceled", "once": True})
# The second run's new deployment is READY; this tree serves no page, so it ends at the probes.
check(rc == 1 and doc.get("verdict") == "stop" and doc.get("class") == "provider"
      and doc2.get("class") not in (None, "provider") and doc2.get("candidate") == doc.get("candidate"),
      "a canceled deployment: stop; run again on the same files: a new deployment, not the canceled one again",
      json.dumps(doc)[:300] + " || " + json.dumps(doc2)[:300])
rc, doc = rehearsal({"state": "QUEUED"})
check(rc == 1 and doc.get("verdict") == "stop" and doc.get("class") == "provider" and "QUEUED" in doc.get("reason", ""),
      "a deployment still QUEUED past the limit: stop (class provider), not a writer's repair", json.dumps(doc)[-400:])
for status in (404, 409):
    rc, doc = rehearsal({"n": status}, {"method": "POST", "path": "/v13/deployments", "status": status, "times": 1})
    check(rc == 1 and doc.get("verdict") == "stop" and doc.get("class") == "config",
          f"a {status} on the deployment's create: stop (class config), not a writer's repair", json.dumps(doc)[-400:])
rc, doc = rehearsal({"n": 400}, {"method": "POST", "path": "/v13/deployments", "status": 400, "times": 1})
check(rc == 0 and doc.get("verdict") == "repair" and doc.get("class") == "script",
      "a 400 on the deployment's create (an invalid request): repair (class script)", json.dumps(doc)[-400:])
r = run(["python3", f"{AP}/.shared/deploy/author_check.py", "--repo", "github.com/acme/tree", "--pr", "2", "--base", BASE,
         "--mode", "all", "--allow", "ops/reset.sh"], cwd=T, merge=True, extra_env={"WORKFLOW_ID": "run-a"})
check(f"== stand-in: all --base {BASE} --allow ops/reset.sh" in r.out,
      "a feature sprint's check: validate.sh all, with the order's unsealed paths allowed", r.out[-400:])
write(f"{T}/vercel.json", "x\n")
app = read(f"{T}/docs/architecture/app.yaml").split("\n")
write(f"{T}/docs/architecture/app.yaml", "\n".join(app[:app.index("deploy:")]) + "\n")
r = ac()
if r.rc == 0 and '"verdict": "pass"' in r.out:
    ok("no deploy target: the gates alone decide")
else:
    fail(f"nodeploy: rc {r.rc} {r.out}")

# The real validation's steps for a foundation: the tests' form with at least one test (the
# placeholder page's), then that test against the started app, both before the launch check; the
# placeholder step only in a feature sprint's full validation.
judge(r'''import re, sys
text = open(sys.argv[1] + "/.shared/gates/validate.sh").read()
found = re.search(r"\n  foundation\)(.*?);;", text, re.S).group(1)
at = [found.find(w) for w in ("linter", 'tests.py" static --foundation', 'tests.py" final', 'launch.py" local')]
print("ok   validate.sh foundation: the linter, static --foundation, final, then the launch check (no --no-placeholder)"
      if -1 not in at and at == sorted(at) and "--no-placeholder" not in found else f"FAIL foundation mode: {found}")
v2 = re.search(r"launch_if_base_v2\(\) \{(.*?)\n\}", text, re.S).group(1)
print("ok   validate.sh all: the launch check with --no-placeholder (a feature sprint replaces the placeholder)"
      if 'launch.py" local --no-placeholder' in v2 else f"FAIL all mode: {v2}")
''', PACK)
r = run(["python3", f"{G}/tests.py", "static", "--foundation"], cwd=T, merge=True)
if r.rc == 1 and "a foundation lists no test: it writes one, of its placeholder page" in r.out:
    ok("a foundation tree with no test fails static --foundation")
else:
    fail(f"static --foundation with no test: rc {r.rc} {r.out}")

# The loops' ends (a dry run without code does not run them): each loop ends only on a pass.
judge(r'''import subprocess, sys, yaml
pack = sys.argv[1]
def until(path, group):
    doc = yaml.safe_load(open(f"{pack}/{path}"))
    return next(n for n in doc["nodes"] if n["id"] == group)["loop_group"]["until_bash"]
cases = [("bdd-snapshot/bdd-snapshot.yaml", "attempts", "$remote.output.verdict")]
for path, group, ref in cases:
    body = until(path, group)
    got = {v: subprocess.run(["bash", "-c", body.replace(ref, f"'{v}'")]).returncode == 0 for v in ("pass", "repair", "stop")}
    print(f"ok   {group}: ends on pass only (repair: another round; stop: the node failed before)" if got == {"pass": True, "repair": False, "stop": False} else f"FAIL {group} until {got}")
''', PACK)

finish()
