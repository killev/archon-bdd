"""The foundation sprint's own build (plan step 6), in fakes/run's disposable root. Three parts
(the dry runs of both ships' graphs moved to fakes/ships with v4's ships):

  A. the shared sprint scripts on a foundation ticket and a coding one, through the fake host
     (backed by real refs): the claim of each kind refuses the other; the labels leave another
     kind's ticket alone; the draft pull request opens from the pushed branch; the fake host
     refuses what GitHub's adapter refuses;
  B. the seal: the frozen set without the foundation's unsealed files until the seal, the
     deploy files and the lint configuration named by the architecture, validate.sh's mode when
     none is given;
  C. the author's check (author_check.py) with a stand-in validation: a failing gate is for the
     author's next round, a missing credential stops; against the stand-in provider, the classes
     the pack decides from what the product's own deploy scripts did (rc.20): a script that exits
     1, runs past its deadline or a promote the permanent address does not follow is a repair, an
     exit 2 a stop; the script's output reaches the writer whole; a foundation's rehearsal
     promotes, a feature sprint's does not; a feature sprint's check runs `validate.sh all` with
     the order's unsealed paths; the
     real validation's foundation mode runs the placeholder's test (static --foundation, then
     final) before the launch check, and a foundation tree with no test fails static --foundation.
"""
import json
import os
import sys
import urllib.request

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
  address: {scheme: http, host: 127.0.0.1}
  credentials: [FAKE_TOKEN, FAKE_STATE]
  provision: [bash, ops/deploy/provision.sh]
  deploy: [bash, ops/deploy/deploy.sh]
  promote: [bash, ops/deploy/promote.sh]
  files: [host.json, content/seed.json]
  probes: [{path: /, status: 200, contains: marker}]
'''
write(f"{T}/docs/architecture/app.yaml", APP)
write(f"{T}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc, .lintignore]\n  command: [bash, ops/lint.sh]\n")
write(f"{T}/docs/pack/foundation.json", '{"base": "x", "kind": "foundation"}\n')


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
ok = "docs/architecture/app.yaml" in rec and "docs/pack/foundation.json" in rec and not any(p in rec for p in unsealed)
want = {"compose.yaml", "ops/build.sh", "host.json", "content/seed.json", "ops/deploy/provision.sh", "ops/deploy/promote.sh", ".lintrc", ".lintignore"}
ok = ok and "docs/architecture/code.yaml" in rec
print("ok   the unsealed set: the lint configuration, the lifecycle and deploy scripts, the Compose file, the deploy files; none recorded" if ok and want <= set(unsealed) else f"FAIL {sorted(rec)} {unsealed}")
''', f"{T}/docs/pack/frozen.json", fz("unsealed").out)
for f in ("compose.yaml", "ops/build.sh", "ops/start.sh", "ops/stop.sh", "ops/reset.sh", "ops/dirty.sh", "ops/fingerprint.sh",
          "host.json", "content/seed.json", "ops/deploy/provision.sh", "ops/deploy/deploy.sh", "ops/deploy/promote.sh",
          ".lintrc", ".lintignore"):
    write(f"{T}/{f}", "x\n")
r = fz("check", "--unsealed")
ok("check --unsealed: the foundation's files may be added before the seal") if r.rc == 0 else fail(f"check --unsealed: {r.out}")
r = fz("check")
fail("a strict check let the unsealed files through") if r.rc == 0 else ok("a strict check names them added")
with open(f"{T}/docs/pack/foundation.json", "a") as fh:
    fh.write("changed\n")
r = fz("check", "--unsealed")
fail("check --unsealed let docs/pack/foundation.json change") if r.rc == 0 else ok("docs/pack/foundation.json stays frozen before the seal")
git("-C", T, "checkout", "-q", "--", ".", check_=False)
write(f"{T}/docs/pack/foundation.json", '{"base": "x", "kind": "foundation"}\n')
r = fz("record")
ok("the seal: a full record once every file is there") if r.rc == 0 else fail(f"seal: {r.out}")
with open(f"{T}/host.json", "a") as fh:
    fh.write("y\n")
r = fz("check", "--unsealed")
if r.rc == 0:
    fail("after the seal a deploy file changed unnoticed")
elif "changed host.json" in r.out:
    ok("after the seal, check --unsealed is strict: a changed deploy file is named")
else:
    fail(f"after seal: {r.out}")
write(f"{T}/host.json", "x\n")
with open(f"{T}/.lintrc", "a") as fh:
    fh.write("rule: off\n")
r = fz("check", "--unsealed")
if r.rc == 0:
    fail("after the seal a lint configuration file changed unnoticed")
elif "changed .lintrc" in r.out:
    ok("after the seal, a changed lint configuration file is named (sealed with the deploy files)")
else:
    fail(f"after seal, lint: {r.out}")
write(f"{T}/.lintrc", "x\n")
T0 = git("-C", T, "rev-parse", "HEAD").out.strip()


def kind(base):
    return run(["python3", f"{G}/foundation_history.py", "kind", "--base", base], cwd=T).out.rstrip("\n")


out = kind(T0)
ok("validate.sh with no mode: an uncommitted docs/pack/foundation.json steers nothing") if out == "coding" else fail(f"kind uncommitted: {out}")
git("-C", T, "add", "-A")
git("-C", T, "commit", "-qm", "foundation")
out = kind(T0)
ok("validate.sh with no mode: the base lacks docs/pack/foundation.json and HEAD has it: foundation") if out == "foundation" else fail(f"kind: {out}")
with open(f"{T}/content/seed.json", "a") as fh:
    fh.write("z\n")
run(["python3", f"{G}/frozen.py", "record"], cwd=T)
r = fz("check", "--unsealed", "--committed")
fail("a rewritten record passed --committed") if r.rc == 0 else ok("check --committed: a record rewritten in the tree (not committed) is refused")
git("-C", T, "checkout", "-q", "--", "docs/pack/frozen.json", "content/seed.json")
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
# rc.24 S1: a product that names no credential (`credentials: []`): no credential file is read, so
# with none on the machine the rehearsal runs its scripts. Here provision says its place cannot
# be reached (exit 2): the stop is class provider, after the script ran, never class token.
NOCRED = f"{FAKE_ROOT}/nocred-ran"
APP_T = read(f"{T}/docs/architecture/app.yaml")
SCRIPTS_T = {c: read(f"{T}/ops/deploy/{c}.sh") for c in ("provision", "deploy", "promote")
             if os.path.isfile(f"{T}/ops/deploy/{c}.sh")}
write(f"{T}/docs/architecture/app.yaml", APP_T.replace("credentials: [FAKE_TOKEN, FAKE_STATE]", "credentials: []"))
for c in ("provision", "deploy", "promote"):
    write(f"{T}/ops/deploy/{c}.sh", f"#!/usr/bin/env bash\necho {c} >> {NOCRED}\necho 'nothing answers here' >&2\nexit 2\n")
r = ac()
ran = read(NOCRED, "").split()
if (r.rc == 1 and '"verdict": "stop"' in r.out and '"class": "provider"' in r.out and ran == ["provision"]
        and not os.path.exists(os.environ["BDD_DEPLOY_ENV"])):
    ok("credentials: [] with no credential file: the rehearsal runs the product's scripts (provision ran; its exit 2 "
       "stops the run, class provider), never class token")
else:
    fail(f"no credential named: rc {r.rc} ran {ran} {r.out}")
write(f"{T}/docs/architecture/app.yaml", APP_T)
for c in ("provision", "deploy", "promote"):
    if c in SCRIPTS_T:
        write(f"{T}/ops/deploy/{c}.sh", SCRIPTS_T[c])
    elif os.path.exists(f"{T}/ops/deploy/{c}.sh"):
        os.remove(f"{T}/ops/deploy/{c}.sh")
# And product.command itself: with no name the file is not opened (a path that cannot be read is
# no stop), and only the seed key is redacted; with a name and no file, class token as before.
r = run(["python3", "-", f"{AP}/.shared/deploy", FAKE_ROOT], input='''import os, sys
sys.path.insert(0, sys.argv[1])
import product
root = sys.argv[2]
os.environ["BDD_DEPLOY_ENV"] = os.path.join(root, "no-such-credential")
os.environ["BDD_LIVE_DIR"] = os.path.join(root, "live-nocred")
t = os.path.join(root, "nocred-tree")
os.makedirs(t + "/ops", exist_ok=True)
open(t + "/ops/d.sh", "w").write("echo http://127.0.0.1:1/x\\n")
d = {"address": {"scheme": "http", "host": "127.0.0.1"}, "deploy": ["bash", "ops/d.sh"], "credentials": []}
url, _ = product.command("deploy", t, "github.com/acme/nocred", d)
try:
    product.command("deploy", t, "github.com/acme/nocred", {**d, "credentials": ["SOME_TOKEN"]})
    named = "ran"
except product.Failed as e:
    named = e.cls
print("NOCRED-OK" if url == "http://127.0.0.1:1/x" and named == "token" else f"NOCRED {url} {named}")
''', merge=True)
ok("product.command: no credential named, no file read; a name with no file is class token") \
    if r.out.strip().endswith("NOCRED-OK") else fail(f"product.command no credential: {r.out[-600:]}")

# The rehearsal's classes against the stand-in provider (rc.20, 3.3): the pack runs the tree's own
# deploy scripts; what a change of the files can mend goes to the writer, with the end of what the
# script printed, whole; an exit 2 stops.
import atexit  # noqa: E402
import hashlib  # noqa: E402
import secrets  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402

HS = f"{FAKE_ROOT}/host"
os.makedirs(HS)
os.makedirs(f"{os.environ['HOME']}/.bdd-pack", 0o700, exist_ok=True)
os.environ["BDD_DEPLOY_ENV"] = f"{os.environ['HOME']}/.bdd-pack/deploy.env"
os.environ["BDD_DEPLOY_POLL_SECONDS"] = "0.1"
must(["python3", "-", os.environ["BDD_DEPLOY_ENV"], HS], input='''import hashlib, os, secrets, sys
cred, hs = sys.argv[1:]
token = "fake_tok_" + secrets.token_hex(20)
fd = os.open(cred, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(f"FAKE_TOKEN={token}\\nFAKE_STATE={hs}\\n")
open(os.path.join(hs, "token.sha256"), "w").write(hashlib.sha256(token.encode()).hexdigest())
''')
HPID = subprocess.Popen(["python3", f"{FAKES}/lib/deploy-fake.py", "serve", "--state", HS])
atexit.register(HPID.kill)
for _ in range(100):
    if os.path.isfile(f"{HS}/port") and os.path.getsize(f"{HS}/port") > 0:
        break
    time.sleep(0.1)
PORT = read(f"{HS}/port").strip()
# A script past its deadline is judged after 3 s here, not 30 minutes; a promote the address does
# not follow after 2 s.
settings = read(f"{AP}/.shared/gates/settings.yaml")
write(f"{AP}/.shared/gates/settings.yaml", settings.replace("deploy_seconds: 1800", "deploy_seconds: 3")
      .replace("settle_seconds: 120", "settle_seconds: 2"))
for c in ("provision", "deploy", "promote"):
    write(f"{T}/ops/deploy/{c}.sh", f"#!/usr/bin/env bash\npython3 ops/deploy/tool.py {c}\n")
shutil.copy(f"{FAKES}/lib/deploy-fake.py", f"{T}/ops/deploy/tool.py")
write(f"{T}/ops/deploy/name", "tree\n")
write(f"{T}/public/index.html", "<p>marker</p>\n")


def aliased():
    try:
        return json.load(open(f"{HS}/aliases.json")).get("tree")
    except (OSError, ValueError):
        return None


def rehearsal(flt, *extra):
    """author_check with the gates passing and the tree's fault file `flt`; (exit, its JSON document)."""
    write(f"{T}/fault.json", json.dumps(flt) + "\n")
    r_ = run(["python3", f"{AP}/.shared/deploy/author_check.py", "--repo", "github.com/acme/tree", "--pr", "2", "--base", BASE,
              *extra], cwd=T, merge=True, extra_env={"WORKFLOW_ID": "run-a"})
    try:
        return r_.rc, json.loads(r_.out.splitlines()[-1])
    except (ValueError, IndexError):
        return r_.rc, {"raw": r_.out[-600:]}


rc, doc = rehearsal({})
check(rc == 0 and doc.get("verdict") == "pass" and doc.get("stage") == "rehearsal" and aliased() is not None
      and urllib.request.urlopen(f"http://127.0.0.1:{PORT}/a/tree/__bdd/revision", timeout=5).read().decode() == doc.get("candidate"),
      "a foundation's round: provision, deploy, the checks, then promote: the permanent address answers the candidate",
      json.dumps(doc)[-400:])
rc, doc = rehearsal({"deploy": {"exit": 1, "log_lines": 300}})
reason = doc.get("reason", "")
check(rc == 0 and doc.get("verdict") == "repair" and doc.get("class") == "script" and "deploy.deploy exited 1" in reason,
      "a deploy script that exits 1: repair (class script)", json.dumps(doc)[-400:])
check("build line 00150 " in reason and "deploy failed as fault.json says" in reason and len(reason) > 11000,
      "the script's output reaches the writer whole: a line 8000 characters before its end is in the reason",
      f"{len(reason)} characters: {reason[:200]!r}")
rc, doc = rehearsal({"deploy": {"sleeps": True}})
check(rc == 0 and doc.get("verdict") == "repair" and doc.get("class") == "script" and "ran past its 3 s" in doc.get("reason", ""),
      "a deploy that does not finish in time: repair (class script), stopped", json.dumps(doc)[-400:])
rc, doc = rehearsal({"deploy": {"exit": 2}})
check(rc == 1 and doc.get("verdict") == "stop" and doc.get("class") == "provider",
      "a deploy script's exit 2 (nothing in the files can mend it): stop (class provider), not a writer's repair", json.dumps(doc)[-400:])
rc, doc = rehearsal({"promote": {"exit": 1}})
check(rc == 0 and doc.get("verdict") == "repair" and doc.get("class") == "script" and "promote exited 1" in doc.get("reason", ""),
      "a foundation's promote that fails: repair (the foundation writes it; the base holds none)", json.dumps(doc)[-400:])
rc, doc = rehearsal({"promote": {"noop": True}})
check(rc == 0 and doc.get("verdict") == "repair" and doc.get("class") == "promote" and "after promote the permanent address" in doc.get("reason", ""),
      "a promote the permanent address does not follow in time: repair (class promote)", json.dumps(doc)[-400:])
before = aliased()
rc, doc = rehearsal({}, "--mode", "all", "--allow", "ops/reset.sh")
check("== stand-in: all --base" in doc.get("gates", "") and "--allow ops/reset.sh" in doc.get("gates", "")
      and doc.get("verdict") == "pass" and aliased() == before,
      "a feature sprint's check: validate.sh all, with the order's unsealed paths allowed; its rehearsal runs no promote",
      json.dumps(doc)[-400:])
os.remove(f"{T}/fault.json")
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

# The snapshot's attempts loop is gone (rc.17, L4): its shape is checked in fakes/snapshot, section L.

finish()
