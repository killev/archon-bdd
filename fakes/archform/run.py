"""The form of docs/architecture/app.yaml (versions 1 and 2, the deploy target), the frozen set's named
files, the history's order and the foundation's history, and tests.yaml's `state` (rc.19; with
S18-1's tests.yaml replayed), the lint configuration sealed with the foundation and refused in
the interview (rc.22), and a sealed file that stays sealed (rc.23 D1): model-free, inside the wall."""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403
import yaml  # noqa: E402

os.environ["GIT_CONFIG_GLOBAL"] = f"{FAKE_ROOT}/gitconfig"
write(os.environ["GIT_CONFIG_GLOBAL"], "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")

V2 = '''version: 2
app:
  cwd: .
  compose: compose.yaml
  services: [web, db]
  web: {service: web, container_port: 3000}
  build: [bash, ops/build.sh]
  start: [bash, ops/start.sh]
  stop: [bash, ops/stop.sh]
  reset: [bash, ops/reset.sh]
  dirty: [bash, ops/dirty.sh]
  fingerprint: [bash, ops/fingerprint.sh]
  ready: {path: /__bdd/ready, timeout_seconds: 180}
  revision: /__bdd/revision
  helpers: [Dockerfile]
  probes:
    - {path: /, status: 200, contains: "<meta name=\\"generator\\""}
    - {path: /__bdd/ready, status: 200, contains: "\\"database\\":\\"ok\\"", needs: [db]}'''
DEPLOY = '''deploy:
  credentials: [HOST_TOKEN, HOST_TEAM]
  provision: [bash, ops/deploy/provision.sh]
  deploy: [bash, ops/deploy/deploy.sh]
  promote: [bash, ops/deploy/promote.sh]
  seed: {endpoint: /__bdd/seed}
  files: [host.json, content/seed.json]
  probes:
    - {path: /, status: 200, contains: "<meta name=\\"generator\\""}'''
# The deploy block of rc.19 and before: refused with one message.
OLD_DEPLOY = '''deploy:
  provider: some-host
  project: my-product
  secret_names: [DATABASE_URL]
  build: some-host
  files: [host.json]
  probes:
    - {path: /, status: 200, contains: marker}'''


def without(text, needle):
    """grep -v: the lines that do not hold `needle`."""
    return "\n".join(l for l in text.split("\n") if needle not in l)


def until(text, line):
    """sed '/^line$/,$d': everything before the first line equal to `line`."""
    lines = text.split("\n")
    return "\n".join(lines[:lines.index(line)] if line in lines else lines)


FORM = '''import sys
sys.path.insert(0, sys.argv[1])
import architecture
problems = []
architecture.app_spec("docs/architecture/app.yaml", problems)
print("\\n".join(problems) if problems else "FORM-OK")
'''


def form(name, text):
    """The problems of app.yaml (architecture.py's app_spec), in $FAKE_ROOT/forms/<name>."""
    d = f"{FAKE_ROOT}/forms/{name}"
    os.makedirs(f"{d}/docs/architecture", exist_ok=True)
    write(f"{d}/docs/architecture/app.yaml", text + "\n")
    return run(["python3", "-", G], cwd=d, input=FORM, merge=True).out.rstrip("\n")


def found(name, text, expected):
    out = form(name, text)
    if expected in out:
        ok(f"{name}: refused ({expected})")
    else:
        fail(f"{name}: expected '{expected}', got: {out}")


def launch_form(d):
    r = run(["python3", f"{G}/launch.py", "form"], cwd=d, merge=True)
    r.out = r.out.rstrip("\n")
    return r


# 1. Accepted forms.
out = form("legacy", '''app:
  cwd: .
  start: "python3 -m http.server $PORT"
  ready: /
  reset: [bash, scripts/reset.sh]''')
ok("a legacy version 1 app.yaml is read as before") if out == "FORM-OK" else fail(f"legacy: {out}")
out = form("v2", V2)
ok("version 2 without a deploy target") if out == "FORM-OK" else fail(f"v2: {out}")
out = form("v2deploy", f"{V2}\n{DEPLOY}")
ok("version 2 with a deploy target") if out == "FORM-OK" else fail(f"v2 deploy: {out}")
r = launch_form(f"{FAKE_ROOT}/forms/v2deploy")
if r.rc == 0 and "launch form (foundation): pass" in r.out:
    ok("launch.py form: a complete version 2 is a foundation's")
else:
    fail(f"launch form: {r.out}")
out = form("v2plain", '''version: 2
app:
  start: [python3, -m, http.server, $PORT]
  stop: [bash, ops/stop.sh]
  ready: {path: /, timeout_seconds: 30}''')
ok("version 2 without services (a foreground start on $PORT)") if out == "FORM-OK" else fail(f"v2 plain: {out}")
r = launch_form(f"{FAKE_ROOT}/forms/v2plain")
if r.rc == 1 and "missing: services, compose, web, build, reset, dirty, fingerprint, revision" in r.out:
    ok("launch.py form: a version 2 without everything the launch check runs is not a foundation's")
else:
    fail(f"launch form incomplete: {r.out}")

# 2. Malformed.
found("string-command", V2.replace("start: [bash, ops/start.sh]", 'start: "bash ops/start.sh"'), "app.start must be a list of words (version 2)")
found("no-stop", without(V2, "  stop:"), "app.stop is required")
found("no-compose", without(V2, "  compose:"), "app.compose is required with services")
found("web-unknown", V2.replace("service: web,", "service: api,"), "app.web.service (api) must be one of app.services")
found("probe-no-contains", V2.replace(', contains: "<meta name=\\"generator\\""', ""), "contains must be text the answer holds")
found("needs-unknown", V2.replace("needs: [db]", "needs: [cache]"), "needs names cache, which is not in app.services")
found("dirty-alone", without(V2, "fingerprint:"), "app.dirty and app.fingerprint come with app.reset")
found("ready-string", V2.replace("ready: {path: /__bdd/ready, timeout_seconds: 180}", "ready: /__bdd/ready"), "app.ready must be {path")
found("port-with-services", V2.replace("start: [bash, ops/start.sh]", "start: [bash, ops/start.sh, $PORT]"), "uses $PORT: with services")
found("unknown-key", f"{V2}\n  deploy_now: true", "app has unknown keys: deploy_now")
found("deploy-url", f"{V2}\n{DEPLOY}\n  url: https://my-product.example.app", "deploy has unknown keys: url")
found("deploy-team", f"{V2}\n{DEPLOY}\n  team: acme", "deploy has unknown keys: team")
found("deploy-old-block", f"{V2}\n{OLD_DEPLOY}", "the deploy block of rc.19 and before is not read any more: the architecture "
      "names `provision`, `deploy` and `promote` (architecture-format.md, `deploy`)")
found("deploy-no-promote", without(f"{V2}\n{DEPLOY}", "  promote:"), "deploy.promote is required")
found("deploy-not-a-script", f"{V2}\n{DEPLOY}".replace("deploy: [bash, ops/deploy/deploy.sh]", "deploy: [npx, some-cli, deploy]"),
      "deploy.deploy must run a script in the repository")
found("deploy-string-command", f"{V2}\n{DEPLOY}".replace("provision: [bash, ops/deploy/provision.sh]", 'provision: "bash ops/deploy/provision.sh"'),
      "deploy.provision is required: a list of words")
found("deploy-credential-value", f"{V2}\n{DEPLOY}".replace("credentials: [HOST_TOKEN, HOST_TEAM]", "credentials: [abc123token]"),
      "deploy.credentials must be a list of variable names")
found("deploy-credential-pack-name", f"{V2}\n{DEPLOY}".replace("credentials: [HOST_TOKEN, HOST_TEAM]", "credentials: [BDD_SEED_KEY]"),
      "deploy.credentials names BDD_SEED_KEY, which the pack sets itself")
found("deploy-credential-placeholder", f"{V2}\n{DEPLOY}".replace("credentials: [HOST_TOKEN, HOST_TEAM]", "credentials: [HOST_TOKEN, PORT]"),
      "deploy.credentials names PORT, which the pack sets itself")
found("deploy-no-probes", f"{V2}\n{until(DEPLOY, '  probes:')}", "deploy.probes must list at least one")
found("version-3", V2.replace("version: 2", "version: 3"), "version must be 1 or 2")

# 2b. A decision's `verify` has exactly one key. A flow-style `{review: a, b}` parses as two keys
# (`b` with no value): the architecture gate refuses it, naming the decision, and so does order.py,
# so the decision never falls out of the order's `review` list without a word.
VK = f"{FAKE_ROOT}/verify-keys"
write(f"{VK}/docs/architecture/data.yaml", """area: data
decisions:
  - id: A1
    decision: the row is the only table
    verify: {review: the row is the only table, one row per day}
  - id: A2
    decision: one row per day
    verify: {review: "one row per day, never more"}
""")
VK_CHECK = '''import sys
sys.path.insert(0, sys.argv[1])
import architecture
problems = []
architecture.check("docs/architecture/data.yaml", {}, [], problems, True, set())
print("\\n".join(x for x in problems if "verify" in x) or "NO-VERIFY-PROBLEM")
'''
out = run(["python3", "-", G], cwd=VK, input=VK_CHECK, merge=True).out
check("decision A1: verify has 2 keys ('review', 'one row per day'), not one" in out and "quote a value that holds a comma" in out
      and "decision A2" not in out,
      "a decision whose verify parses as two keys ({review: a, b}) is refused, naming the decision; a quoted value passes", out)
VK_ORDER = '''import sys
sys.path.insert(0, sys.argv[1])
import order, yaml
try:
    order.decision_kind(yaml.safe_load(open("docs/architecture/data.yaml"))["decisions"][0])
    print("READ")
except SystemExit as e:
    print(e)
print(order.decision_kind(yaml.safe_load(open("docs/architecture/data.yaml"))["decisions"][1]))
'''
out = run(["python3", "-", G], cwd=VK, input=VK_ORDER, merge=True).out
check("order.py: decision A1: verify has 2 keys" in out and out.rstrip().endswith("review"),
      "order.py refuses the same decision rather than leaving it out of `review`; the quoted one is held by review", out)

# 3. Paths that leave the tree.
found("cwd-escape", V2.replace("  cwd: .", "  cwd: ../other"), "app.cwd (../other) must be a path inside the repository")
found("compose-escape", V2.replace("compose: compose.yaml", "compose: ../compose.yaml"), "app.compose (../compose.yaml) must be a path inside the repository")
found("script-escape", V2.replace("reset: [bash, ops/reset.sh]", "reset: [bash, ../../evil.sh]"), "app.reset's script (../../evil.sh) must be a path inside the repository")
found("script-absolute", V2.replace("stop: [bash, ops/stop.sh]", "stop: [/etc/stop.sh]"), "app.stop's script (/etc/stop.sh) must be a path inside the repository")
d = f"{FAKE_ROOT}/forms/helper-link"
os.makedirs(d)
write(f"{FAKE_ROOT}/outside-Dockerfile", "FROM x\n")
os.symlink(f"{FAKE_ROOT}/outside-Dockerfile", f"{d}/Dockerfile")
found("helper-link", V2, "app.helpers entry (Dockerfile) leads outside the repository")
d = f"{FAKE_ROOT}/forms/inner-link"
write(f"{d}/real/Dockerfile", "FROM x\n")
os.symlink("real/Dockerfile", f"{d}/Dockerfile")
found("inner-link", V2, "app.helpers entry (Dockerfile) is a link (or is reached through one)")
found("nested-dotdot", V2.replace("  cwd: .", "  cwd: app").replace("start: [bash, ops/start.sh]", "start: [bash, ../ops/start.sh]"),
      "app.start's script (../ops/start.sh) must be a path inside the repository")
found("numeric-helper", V2.replace("helpers: [Dockerfile]", "helpers: [42]"), "app.helpers entry 42 must be a path")
out = form("d5", V2.replace(", needs: [db]", ""))
r2 = launch_form(f"{FAKE_ROOT}/forms/d5")
if out == "FORM-OK" and r2.rc == 1 and "no probe `needs: [db]`" in r2.out:
    ok("a foundation's probes prove every service (D5); a coding sprint's form does not ask it")
else:
    fail(f"d5: {out} | {r2.out}")
d = f"{FAKE_ROOT}/forms/exe"
write(f"{d}/docs/architecture/app.yaml", V2.replace("build: [bash, ops/build.sh]", "build: [docker, compose, build]") + "\n")
r = launch_form(d)
if r.rc == 1 and "app.build must run a script in the repository" in r.out:
    ok("a foundation's lifecycle commands each run a script in the repository (so they are frozen)")
else:
    fail(f"exe: {r.rc} {r.out}")
d = f"{FAKE_ROOT}/forms/ops-link"
os.makedirs(d)
write(f"{FAKE_ROOT}/outside-ops/start.sh", "true\n")
os.symlink(f"{FAKE_ROOT}/outside-ops", f"{d}/ops")
found("ops-link", V2, "app.start's script (ops/start.sh) leads outside the repository")

# 4. The frozen set's named files.
d = f"{FAKE_ROOT}/frozen"
for sub in ("docs/architecture", "docs/requirements", "ops"):
    os.makedirs(f"{d}/{sub}", exist_ok=True)
write(f"{d}/docs/architecture/app.yaml", V2 + "\n")
write(f"{d}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
write(f"{d}/.lintrc", "rules\n")
write(f"{d}/.alint.yml", "version: 1\n")
write(f"{d}/docs/pack/foundation.json", '{"version": 1}\n')
write(f"{d}/Dockerfile", "FROM scratch\n")
write(f"{d}/compose.yaml", "{}\n")
for c in ("build", "start", "stop", "reset", "dirty", "fingerprint"):
    write(f"{d}/ops/{c}.sh", "#!/usr/bin/env bash\ntrue\n")
write(f"{d}/ops/start.sh", "#!/usr/bin/env bash\nsource ops/lib.sh\ntrue\n")
write(f"{d}/ops/lib.sh", "X=1\n")
must(["git", "init", "-q"], cwd=d)


def frozen(*args):
    r = run(["python3", f"{G}/frozen.py", *args], cwd=d, merge=True)
    r.out = r.out.rstrip("\n")
    return r


def lines(text):
    return text.split("\n")


def same_file(a, b):
    try:
        return open(a, "rb").read() == open(b, "rb").read()
    except OSError:
        return False


r = frozen("record")
try:
    rec = sorted(jload(f"{d}/docs/pack/frozen.json"))
except (OSError, ValueError):
    rec = []
want = sorted("compose.yaml docs/architecture/app.yaml docs/architecture/code.yaml docs/pack/foundation.json Dockerfile .alint.yml .lintrc "
              "ops/build.sh ops/dirty.sh ops/fingerprint.sh ops/lib.sh ops/reset.sh ops/start.sh ops/stop.sh".split())
if r.rc == 0 and rec == want:
    ok("frozen.py record: the files app.yaml names, what they source, its helpers, the lint configuration and docs/pack/foundation.json")
else:
    fail(f"frozen record: exit {r.rc}: {r.out} | recorded: {' '.join(rec)}")
paths = run(["python3", f"{G}/frozen.py", "paths"], cwd=d).out.rstrip("\n")
if '"ops/lib.sh"' in paths and '"docs/pack/deploy.json"' in paths:
    ok("frozen.py paths lists the named files (for the history and the clarification's commit)")
else:
    fail(f"frozen paths: {paths}")
kinds = run(["python3", "-", G], cwd=d, input='''import os, sys
sys.path.insert(0, sys.argv[1])
import tests, frozen
lint = tests.lint_config() | {os.path.normpath(p) for p in frozen.extra_paths()}
print(tests.kind("ops/start.sh", lint), tests.kind("ops/lib.sh", lint), tests.kind("compose.yaml", lint), tests.kind("web/app.py", lint), tests.kind("docs/pack/deploy.json", lint))
''').out.rstrip("\n")
if kinds == "requirements requirements requirements code requirements":
    ok("the history's order: a change to a frozen ops file is the requirements' (it needs its tests/changes.md line)")
else:
    fail(f"kinds: {kinds}")
kinds = run(["python3", "-", G], cwd=d, input='''import os, sys
sys.path.insert(0, sys.argv[1])
import tests, frozen
lint = tests.lint_config() | {os.path.normpath(p) for p in frozen.extra_paths()}
print(tests.kind("docs/pack/frozen.json", lint), tests.kind("docs/pack/deploy.json", lint), tests.kind("docs/pack/foundation.json", lint),
      tests.kind("docs/architecture/system.yaml", lint), tests.kind("docs/order.yaml", lint))
''').out.rstrip("\n")
if kinds == "other requirements requirements requirements requirements":
    ok("the history's order: docs/pack/frozen.json is none of the three; the frozen set's docs/pack/ records and the rest of docs/ are the requirements")
else:
    fail(f"kinds of docs/pack/: {kinds}")
with open(f"{d}/ops/lib.sh", "a") as f:
    f.write("echo changed\n")
r = frozen("check")
if r.rc == 1 and "changed ops/lib.sh" in lines(r.out):
    ok("frozen.py check: a changed helper behind an untouched entry point is a change")
else:
    fail(f"frozen check lib: {r.rc} {r.out}")
r = frozen("check", "--allow", "ops/")
if r.rc == 0 and "changed ops/lib.sh (allowed)" in r.out:
    ok("frozen.py check --allow ops/: the folder's files may differ")
else:
    fail(f"frozen allow: {r.rc} {r.out}")
write(f"{d}/docs/pack/deploy.json", '{"url": "https://x.example.app"}\n')
r = frozen("check", "--allow", "ops/")
if r.rc == 1 and "added docs/pack/deploy.json" in lines(r.out):
    ok("frozen.py check: docs/pack/deploy.json written after the record is a change")
else:
    fail(f"frozen deploy.json: {r.rc} {r.out}")
# The record edited by hand (one hash changed, one entry dropped): check holds it to the disk.
shutil.copy(f"{d}/docs/pack/frozen.json", f"{FAKE_ROOT}/frozen.kept")
frozen("record", "--allow", "ops/")
hand = jload(f"{d}/docs/pack/frozen.json")
hand["docs/architecture/app.yaml"] = "0" * 64
del hand["ops/start.sh"]
write(f"{d}/docs/pack/frozen.json", json.dumps(hand, indent=2, sort_keys=True) + "\n")
r = frozen("check")
if r.rc == 1 and "changed docs/architecture/app.yaml" in lines(r.out) and "added ops/start.sh" in lines(r.out):
    ok("frozen.py check: a record edited by hand (a hash changed, an entry dropped) differs from the disk")
else:
    fail(f"frozen record by hand: {r.rc} {r.out}")
shutil.move(f"{FAKE_ROOT}/frozen.kept", f"{d}/docs/pack/frozen.json")
os.remove(f"{d}/ops/stop.sh")
shutil.copy(f"{d}/docs/pack/frozen.json", f"{FAKE_ROOT}/frozen.before")
r = frozen("record")
if r.rc == 1 and "missing ops/stop.sh: the frozen set names it" in r.out and same_file(f"{d}/docs/pack/frozen.json", f"{FAKE_ROOT}/frozen.before"):
    ok("frozen.py record refuses a missing named file and writes nothing")
else:
    fail(f"frozen missing: {r.rc} {r.out}")
r = frozen("record", "--allow", "ops/stop.sh")
if r.rc == 0 and '"ops/stop.sh"' not in read(f"{d}/docs/pack/frozen.json"):
    ok("frozen.py record --allow: a named file not written yet is left out")
else:
    fail(f"frozen allow missing: {r.rc} {r.out}")
write(f"{d}/ops/stop.sh", "#!/usr/bin/env bash\ntrue\n")
os.symlink("../app.yaml", f"{d}/docs/architecture/link.yaml")
shutil.copy(f"{d}/docs/pack/frozen.json", f"{FAKE_ROOT}/frozen.before")
r = frozen("record")
r2 = frozen("check")
if (r.rc == 1 and "docs/architecture/link.yaml is reached through a link" in r.out
        and same_file(f"{d}/docs/pack/frozen.json", f"{FAKE_ROOT}/frozen.before") and r2.rc == 1 and "through a link" in r2.out):
    ok("frozen.py refuses a link in the frozen set (record and check)")
else:
    fail(f"frozen link: {r.rc} {r.out} | {r2.rc} {r2.out}")
os.remove(f"{d}/docs/architecture/link.yaml")
shutil.move(f"{d}/docs/pack/frozen.json", f"{FAKE_ROOT}/frozen.real")
write(f"{FAKE_ROOT}/frozen-target", "{}\n")
os.symlink(f"{FAKE_ROOT}/frozen-target", f"{d}/docs/pack/frozen.json")
r = frozen("record")
if r.rc != 0 and read(f"{FAKE_ROOT}/frozen-target").rstrip("\n") == "{}" and "is a link or not a regular file: nothing recorded" in r.out:
    ok("frozen.py record never writes through a linked docs/pack/frozen.json")
else:
    fail(f"frozen output link: {r.rc} {r.out}")
os.remove(f"{d}/docs/pack/frozen.json")
shutil.move(f"{FAKE_ROOT}/frozen.real", f"{d}/docs/pack/frozen.json")
shutil.move(f"{d}/docs/pack", f"{FAKE_ROOT}/pack.real")
os.makedirs(f"{FAKE_ROOT}/pack-target")
os.symlink(f"{FAKE_ROOT}/pack-target", f"{d}/docs/pack")
r = frozen("record")
if r.rc != 0 and os.listdir(f"{FAKE_ROOT}/pack-target") == [] and "docs/pack/ is a link or not a folder: nothing recorded" in r.out:
    ok("frozen.py record never writes through a linked docs/pack/")
else:
    fail(f"frozen docs/pack link: {r.rc} {r.out} | {os.listdir(f'{FAKE_ROOT}/pack-target')}")
os.remove(f"{d}/docs/pack")
shutil.move(f"{FAKE_ROOT}/pack.real", f"{d}/docs/pack")
os.makedirs(f"{d}/shared")
shutil.move(f"{d}/ops/lib.sh", f"{d}/shared/lib.sh")
os.symlink("../shared/lib.sh", f"{d}/ops/lib.sh")
r = frozen("check")
if r.rc == 1 and "ops/lib.sh is reached through a link (ops/lib.sh)" in r.out:
    ok("frozen.py: a sourced helper reached through a link is refused (the link is named, not only its target)")
else:
    fail(f"frozen sourced link: {r.rc} {r.out}")
os.remove(f"{d}/ops/lib.sh")
shutil.move(f"{d}/shared/lib.sh", f"{d}/ops/lib.sh")
write(f"{d}/docs/architecture/code.yaml", "lint:\n  config: [../outside.cfg]\n  command: [bash, ops/lint.sh]\n")
r = frozen("check")
if r.rc == 1 and "../outside.cfg: a named file must be a path inside the repository" in r.out:
    ok("frozen.py: a lint configuration path outside the repository is refused, never read")
else:
    fail(f"frozen lint path: {r.rc} {r.out}")
v = run(["python3", f"{G}/frozen.py", "lint-value", "command"], cwd=d).out.rstrip("\n")
if v == '["bash", "ops/lint.sh"]':
    ok("frozen.py lint-value reads code.yaml with the pack's own script")
else:
    fail(f"lint-value: {v}")
write(f"{d}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
write(f"{d}/yaml.py", 'raise SystemExit("PLANTED yaml.py RAN")\n')
r = run(["bash", f"{G}/validate.sh", "lint"], cwd=d, merge=True)
if "PLANTED" not in r.out:
    ok("validate.sh never imports a module the checkout holds (a planted yaml.py does not run)")
else:
    fail(f"planted yaml: {r.out.rstrip()}")
os.remove(f"{d}/yaml.py")


# 4b. rc.23 D1: a sealed file stays sealed (the two traces of rc.21's check, as cases).
s1 = f"{FAKE_ROOT}/sealed"
for sub in ("docs/architecture", "docs/requirements", "ops"):
    os.makedirs(f"{s1}/{sub}", exist_ok=True)
write(f"{s1}/docs/architecture/app.yaml", V2 + "\n")
write(f"{s1}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
write(f"{s1}/docs/architecture/system.yaml", "area: system\ndecisions:\n  - {id: A1, decision: one service}\n")
write(f"{s1}/.lintrc", "rules\n")
write(f"{s1}/.alint.yml", "version: 1\n")
write(f"{s1}/Dockerfile", "FROM scratch\n")
write(f"{s1}/compose.yaml", "{}\n")
for c in ("build", "start", "stop", "reset", "dirty", "fingerprint"):
    write(f"{s1}/ops/{c}.sh", "#!/usr/bin/env bash\ntrue\n")
must(["git", "init", "-q"], cwd=s1)


def sealed_run(*args):
    r = run(["python3", *args], cwd=s1, merge=True)
    r.out = r.out.rstrip("\n")
    return r


def sealed_commit(message):
    must(["git", "add", "-A"], cwd=s1)
    must(["git", "commit", "-qm", message], cwd=s1)


r = sealed_run(f"{G}/frozen.py", "record")
sealed_commit("the foundation, sealed")
held = sealed_run(f"{G}/frozen.py", "held", "--at", "HEAD").out
check(held == json.dumps(sorted("compose.yaml Dockerfile .lintrc ops/build.sh ops/dirty.sh ops/fingerprint.sh ops/reset.sh "
                                "ops/start.sh ops/stop.sh".split())),
      "frozen.py held --at HEAD: the sealed files the commit's record holds (not the trees, not .alint.yml, not docs/pack/)", held)
# Trace 1: a feature sprint's requirements run changes two sealed files.
write(f"{s1}/ops/reset.sh", "#!/usr/bin/env bash\necho changed\n")
write(f"{s1}/.lintrc", "rules, changed\n")
write(f"{s1}/docs/requirements/counter.yaml", "feature: counter\nrules: []\n")
TEXT21 = ("is sealed (the base's docs/pack/frozen.json holds it) and was changed here: an interview changes no sealed file. "
          "Put it back; when a decision of this sprint needs it changed, name it in docs/architecture/interview/unseal.yaml, "
          "and the delivery changes it.")
r = sealed_run(f"{G}/order.py", "unsealed")
check(r.rc == 1 and f"ops/reset.sh {TEXT21}" in r.out and f".lintrc {TEXT21}" in r.out,
      "order.py unsealed: two sealed files changed with no unseal.yaml are refused, each named (text 21)", r.out)
WRITE = [f"{G}/order.py", "write", "--sprint", "2", "--product", "1", "--kind", "coding", "--feature", "counter",
         "--out", f"{FAKE_ROOT}/sealed-order.yaml"]
r = sealed_run(*WRITE)
check(r.rc == 1 and "ops/reset.sh is sealed" in r.out and ".lintrc is sealed" in r.out
      and not os.path.exists(f"{FAKE_ROOT}/sealed-order.yaml"),
      "order.py write: the same run is refused, nothing written, both named", r.out)
write(f"{s1}/docs/architecture/system.yaml",
      "area: system\ndecisions:\n  - {id: A1, decision: one service}\n  - {id: A2, decision: the reset empties history}\n")
os.makedirs(f"{s1}/docs/architecture/interview", exist_ok=True)
write(f"{s1}/docs/architecture/interview/unseal.yaml", "- {path: ops/reset.sh, decision: A2, why: the history is emptied}\n")
must(["git", "checkout", "-q", "--", ".lintrc"], cwd=s1)
r = sealed_run(f"{G}/order.py", "unsealed")
check(r.rc == 1 and f"ops/reset.sh {TEXT21}" in r.out and ".lintrc" not in r.out,
      "order.py unsealed: an unseal.yaml entry does not let the interview change the file itself (the delivery does)", r.out)
must(["git", "checkout", "-q", "--", "ops/reset.sh"], cwd=s1)
r = sealed_run(f"{G}/order.py", "unsealed")
r2 = sealed_run(*WRITE)
order_doc = yaml.safe_load(read(f"{FAKE_ROOT}/sealed-order.yaml", "{}")) or {}
check(r.rc == 0 and '"ops/reset.sh"' in r.out and r2.rc == 0
      and {"path": "ops/reset.sh", "unseal": "A2"} in (order_doc.get("files") or []),
      "with the file put back, the entry passes and the order lists it as unsealed", f"{r.out} | {r2.out}")
must(["git", "reset", "-q", "--hard"], cwd=s1)
must(["git", "clean", "-qfd"], cwd=s1)
# Trace 2: a path dropped from app.yaml stays sealed while its file is there.
write(f"{s1}/docs/architecture/app.yaml", re.sub(r"\n  dirty: \[bash, ops/dirty.sh\]", "", V2) + "\n")
r = sealed_run(f"{G}/frozen.py", "record")
rec = jload(f"{s1}/docs/pack/frozen.json")
check(r.rc == 0 and "ops/dirty.sh" in rec, "frozen.py record: a sealed file app.yaml no longer names stays in the record", r.out)
sealed_commit("app.yaml drops dirty")
write(f"{s1}/ops/dirty.sh", "#!/usr/bin/env bash\necho changed\n")
r = sealed_run(f"{G}/frozen.py", "check")
check(r.rc == 1 and "changed ops/dirty.sh" in r.out.split("\n"), "frozen.py check: the dropped file, changed, is a change", r.out)
os.remove(f"{s1}/ops/dirty.sh")
r = sealed_run(f"{G}/frozen.py", "check")
check(r.rc == 1 and "removed ops/dirty.sh" in r.out.split("\n"), "frozen.py check: the dropped file, deleted, is `removed`", r.out)
r = sealed_run(f"{G}/frozen.py", "check", "--allow", "ops/dirty.sh")
r2 = sealed_run(f"{G}/frozen.py", "record")
check(r.rc == 0 and "removed ops/dirty.sh (allowed)" in r.out and r2.rc == 0
      and "ops/dirty.sh" not in jload(f"{s1}/docs/pack/frozen.json"),
      "frozen.py check --allow: its removal passes (an unseal entry), and the next record no longer holds it", f"{r.out} | {r2.out}")


# 5. The foundation's history.
def repo(name):
    """A product repository with a base commit; its folder."""
    r_ = f"{FAKE_ROOT}/h/{name}"
    os.makedirs(r_)
    must(["git", "init", "-q"], cwd=r_)
    write(f"{r_}/README.md", "# p\n")
    must(["git", "add", "-A"], cwd=r_)
    must(["git", "commit", "-qm", "base"], cwd=r_)
    return r_


def commit(r_, message):
    must(["git", "add", "-A"], cwd=r_)
    must(["git", "commit", "-qm", message], cwd=r_)


def head(r_):
    return must(["git", "rev-parse", "HEAD"], cwd=r_).strip()


def arch(r_):
    write(f"{r_}/docs/architecture/app.yaml", V2 + "\n")
    write(f"{r_}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc]\n")


def impl(r_):
    """The foundation's implementation; the lint configuration with it (rc.22: the delivery writes it)."""
    write(f"{r_}/ops/start.sh", "true\n")
    write(f"{r_}/compose.yaml", "{}\n")
    write(f"{r_}/.lintrc", "r\n")


def hist(r_, base):
    res = run(["python3", f"{G}/foundation_history.py", "foundation", "--base", base], cwd=r_, merge=True)
    res.out = res.out.rstrip("\n")
    return res


r = repo("good")
b = head(r)
arch(r)
commit(r, "architecture")
impl(r)
write(f"{r}/tests/changes.md", "requirements: x\n")
commit(r, "implementation")
h = hist(r, b)
if h.rc == 0 and "foundation history: the architecture at" in h.out:
    ok("foundation history: the architecture, then the implementation with the lint configuration, tests/changes.md only")
else:
    fail(f"history good: {h.rc} {h.out}")
r = repo("lint-in-architecture")
b = head(r)
arch(r)
write(f"{r}/.lintrc", "r\n")
commit(r, "architecture")
impl(r)
commit(r, "implementation")
h = hist(r, b)
if h.rc == 0 and "foundation history: the architecture at" in h.out:
    ok("foundation history: the older shape (the lint configuration in the architecture's commit, rc.21 and before) still passes")
else:
    fail(f"history lint-in-architecture: {h.rc} {h.out}")
r = repo("early")
b = head(r)
impl(r)
commit(r, "implementation")
arch(r)
commit(r, "architecture")
h = hist(r, b)
if h.rc == 1 and "writes implementation (compose.yaml, ops/start.sh) before the architecture commit" in h.out:
    ok("foundation history: implementation before the architecture fails")
else:
    fail(f"history early: {h.rc} {h.out}")
r = repo("mixed")
b = head(r)
arch(r)
impl(r)
commit(r, "all at once")
h = hist(r, b)
if h.rc == 1 and "before the architecture commit" in h.out:
    ok("foundation history: the architecture committed with the implementation fails")
else:
    fail(f"history mixed: {h.rc} {h.out}")
r = repo("tests")
b = head(r)
arch(r)
commit(r, "architecture")
impl(r)
write(f"{r}/tests/home.spec.ts", "test()\n")
write(f"{r}/tests/run.sh", "true\n")
commit(r, "implementation")
h = hist(r, b)
if h.rc == 0 and "foundation history: the architecture at" in h.out and "no feature since" in h.out:
    ok("foundation history: the placeholder's test and the tests' setup after the architecture pass")
else:
    fail(f"history tests: {h.rc} {h.out}")
r = repo("tests-early")
b = head(r)
write(f"{r}/tests/home.spec.ts", "test()\n")
commit(r, "the test first")
arch(r)
commit(r, "architecture")
impl(r)
commit(r, "implementation")
h = hist(r, b)
if h.rc == 1 and "writes implementation (tests/home.spec.ts) before the architecture commit" in h.out:
    ok("foundation history: a test written before the architecture commit fails (tests/ is implementation)")
else:
    fail(f"history tests-early: {h.rc} {h.out}")
r = repo("feature-base")
write(f"{r}/docs/requirements/search.yaml", "x\n")
write(f"{r}/tests/a.spec.ts", "x\n")
commit(r, "an old product")
b = head(r)
arch(r)
commit(r, "architecture")
h = hist(r, b)
if h.rc == 1 and re.search(r"the base .* holds a feature requirement", h.out) and "holds tests/a.spec.ts under tests/" in h.out:
    ok("foundation history: a base with a feature or tests is no foundation's")
else:
    fail(f"history base: {h.rc} {h.out}")
r = repo("noarch")
b = head(r)
h = hist(r, b)
if h.rc == 1 and "no architecture commit on the branch" in h.out:
    ok("foundation history: no architecture commit fails")
else:
    fail(f"history noarch: {h.rc} {h.out}")
r = repo("untracked")
b = head(r)
arch(r)
commit(r, "architecture")
write(f"{r}/docs/requirements/nav.yaml", "x\n")
h = hist(r, b)
if h.rc == 1 and "the tree holds a feature requirement (docs/requirements/nav.yaml)" in h.out:
    ok("foundation history: a feature file not yet committed fails too")
else:
    fail(f"history untracked: {h.rc} {h.out}")

# 6. A coding sprint keeps the base's features; the base's kind is read from the base.
r = repo("features")
write(f"{r}/docs/pack/frozen.json", '{"docs/requirements/a.yaml": "1", "docs/requirements/b.yaml": "2", "docs/requirements/questions.yaml": "3"}\n')
write(f"{r}/docs/requirements/a.yaml", "a\n")
write(f"{r}/docs/requirements/b.yaml", "b\n")
arch(r)
commit(r, "two features, a v2 foundation")
b = head(r)


def features(r_, base):
    res = run(["python3", f"{G}/foundation_history.py", "features", "--base", base], cwd=r_, merge=True)
    res.out = res.out.rstrip("\n")
    return res


f_ = features(r, b)
if f_.rc == 0:
    ok("features: the tree records the base's features")
else:
    fail(f"features same: {f_.rc} {f_.out}")
os.remove(f"{r}/docs/requirements/b.yaml")
write(f"{r}/docs/pack/frozen.json", '{"docs/requirements/a.yaml": "1"}\n')
commit(r, "a feature and its record removed together")
f_ = features(r, b)
if f_.rc == 1 and "records 1 feature(s), fewer than the base's 2" in f_.out and "docs/requirements/b.yaml is no longer recorded" in f_.out:
    ok("features: a feature removed with its record fails (the record cannot vouch for itself)")
else:
    fail(f"features fewer: {f_.rc} {f_.out}")
v2 = run(["python3", f"{G}/foundation_history.py", "base-v2", "--base", b], cwd=r).out.rstrip("\n")
r2 = repo("legacy")
b2 = head(r2)
v1 = run(["python3", f"{G}/foundation_history.py", "base-v2", "--base", b2], cwd=r2).out.rstrip("\n")
if v2 == "yes" and v1 == "no":
    ok("base-v2: a version 2 foundation on the base is read from the base")
else:
    fail(f"base-v2: {v2} {v1}")


# 4. tests.yaml's `state` (rc.19): what a test's setup writes directly, by the names the code uses.
TB = '''import sys, yaml
sys.path.insert(0, sys.argv[1])
import architecture
problems = []
architecture.tests_block(yaml.safe_load(sys.stdin.read()), problems.append)
print("\\n".join(problems) if problems else "TESTS-OK")
'''
TESTS = """environment: "one instance"
budget: { suite_seconds: 90, test_seconds: 30 }
costs: { default: 1.5 }
"""
STATE = """state:
  - { table: counter, columns: [value] }
  - { table: changes, columns: [id, direction, value, created_at] }
"""


def tests_form(text):
    return must(["python3", "-c", TB, G], input=text).rstrip("\n")


for what, text, want in [
        ("no `state`", TESTS, "TESTS-OK"),
        ("the plan's `state` block", TESTS + STATE, "TESTS-OK"),
        ("`state` not a list", TESTS + "state: { counter: [value] }\n", "state must be a list"),
        ("an entry without `columns`", TESTS + "state:\n  - { table: counter }\n", "must be {table, columns}"),
        ("an empty `columns`", TESTS + "state:\n  - { table: counter, columns: [] }\n", "columns must be a list of the columns"),
        ("a name with a space", TESTS + "state:\n  - { table: counter, columns: [created at] }\n", "is not a column name"),
        ("a table name with a space", TESTS + "state:\n  - { table: the counter, columns: [value] }\n", "is not a name"),
        ("a column twice", TESTS + "state:\n  - { table: changes, columns: [id, value, id] }\n", "column id is listed twice"),
        ("a table twice", TESTS + STATE + "  - { table: counter, columns: [id] }\n", "table counter is listed twice"),
        ("a table name ending in a newline", TESTS + 'state:\n  - { table: "counter\\n", columns: [value] }\n', "is not a name"),
        ("a column name ending in a newline", TESTS + 'state:\n  - { table: counter, columns: ["value\\n"] }\n', "is not a column name")]:
    out = tests_form(text)
    if (want == "TESTS-OK" and out == want) or (want != "TESTS-OK" and want in out):
        ok(f"tests.yaml {what}: {'passes' if want == 'TESTS-OK' else 'refused'}")
    else:
        fail(f"tests.yaml {what}: expected {want!r}, got {out!r}")

# 5. The deploy scripts (rc.20): frozen with what they source, unsealed until the foundation's
#    seal; the word gate (launch.py deploy-words) refuses each word that deletes, in a script or a
#    file it sources, comments included, and passes a clean script.
DP = f"{FAKE_ROOT}/deploy-scripts"
for sub in ("docs/architecture", "ops/deploy", "content"):
    os.makedirs(f"{DP}/{sub}", exist_ok=True)
write(f"{DP}/docs/architecture/app.yaml", f"{V2}\n{DEPLOY}\n")
write(f"{DP}/docs/pack/foundation.json", '{"version": 1}\n')
write(f"{DP}/Dockerfile", "FROM scratch\n")
write(f"{DP}/compose.yaml", "{}\n")
write(f"{DP}/host.json", "{}\n")
write(f"{DP}/content/seed.json", "{}\n")
for c in ("build", "start", "stop", "reset", "dirty", "fingerprint"):
    write(f"{DP}/ops/{c}.sh", "#!/usr/bin/env bash\ntrue\n")
CLEAN = "#!/usr/bin/env bash\nsource ops/deploy/lib.sh\necho \"https://$NAME_OF_IT.example.app\"\n"
for c in ("provision", "deploy", "promote"):
    write(f"{DP}/ops/deploy/{c}.sh", CLEAN)
write(f"{DP}/ops/deploy/lib.sh", "# the record of what this product created\nRECORD=1\n")
must(["git", "init", "-q"], cwd=DP)
unsealed = json.loads(run(["python3", f"{G}/frozen.py", "unsealed"], cwd=DP).out or "[]")
want = {"ops/deploy/provision.sh", "ops/deploy/deploy.sh", "ops/deploy/promote.sh", "ops/deploy/lib.sh", "host.json"}
if want <= set(unsealed) and "docs/pack/deploy.json" not in unsealed:
    ok("frozen.py unsealed: the deploy scripts and what they source are the foundation's, sealed with the lifecycle scripts")
else:
    fail(f"deploy scripts unsealed: {unsealed}")
r = run(["python3", f"{G}/frozen.py", "record"], cwd=DP, merge=True)
rec = jload(f"{DP}/docs/pack/frozen.json") if r.rc == 0 else {}
if want <= set(rec):
    ok("frozen.py record: the deploy scripts and what they source are frozen")
else:
    fail(f"deploy scripts frozen: {r.out} {sorted(rec)}")


def words(*args):
    r_ = run(["python3", f"{G}/launch.py", "deploy-words", *args], cwd=DP, merge=True)
    r_.out = r_.out.rstrip("\n")
    return r_


r = words()
ok("deploy-words: clean scripts pass") if r.rc == 0 and "deploy-words: pass" in r.out else fail(f"clean words: {r.rc} {r.out}")
for word, line in (("delete", "curl -X DELETE https://api.example.app/x"), ("remove", "tool project remove old"),
                   ("destroy", "# destroy nothing here"), ("purge", "tool cache purge"), ("prune", "tool images Prune"),
                   ("rm", "rm -f tmp.json"), ("rm", "tool env RM X")):
    write(f"{DP}/ops/deploy/promote.sh", CLEAN + line + "\n")
    r = words()
    if r.rc == 1 and f"ops/deploy/promote.sh:4: " in r.out and "they run in a copy the pack throws away" in r.out:
        ok(f"deploy-words: {word!r} refused, in any letter case and in a comment ({line!r})")
    else:
        fail(f"deploy-words {word}: {r.rc} {r.out}")
write(f"{DP}/ops/deploy/promote.sh", CLEAN + "echo transform terminal formal\n")
r = words()
ok("deploy-words: rm inside another word passes") if r.rc == 0 else fail(f"rm inside a word: {r.out}")
write(f"{DP}/ops/deploy/promote.sh", CLEAN + "docker run --rm -v x:/y img; compose up --remove-orphans -d\n")
r = words()
ok("deploy-words: the flags --rm and --remove-orphans pass") if r.rc == 0 else fail(f"flags: {r.out}")
for line in ("rsync -a --delete src/ dst/", "find . -name x -delete", "git push --delete origin x", "tool --prune",
             "tool --purge", "tool -destroy", "docker run --rm-all x"):
    write(f"{DP}/ops/deploy/promote.sh", CLEAN + line + "\n")
    r = words()
    if r.rc == 1 and "ops/deploy/promote.sh:4: " in r.out:
        ok(f"deploy-words: another flag is refused ({line!r})")
    else:
        fail(f"deploy-words flag {line}: {r.rc} {r.out}")
write(f"{DP}/ops/deploy/promote.sh", CLEAN)
write(f"{DP}/ops/deploy/lib.sh", "RECORD=1\nunset RECORD; rm -rf \"$BDD_STATE_DIR/x\"\n")
r = words()
ok("deploy-words: a sourced file is read too") if r.rc == 1 and "ops/deploy/lib.sh:2:" in r.out else fail(f"sourced: {r.out}")
r = words("--if-unsealed", "ops/reset.sh")
if r.rc == 0 and "unseals no deploy script" in r.out:
    ok("deploy-words --if-unsealed: an order that unseals no deploy script is not held to it")
else:
    fail(f"if-unsealed none: {r.out}")
r = words("--if-unsealed", "ops/deploy/lib.sh")
ok("deploy-words --if-unsealed: an unsealed sourced file is checked") if r.rc == 1 else fail(f"if-unsealed lib: {r.out}")

# 7. The lint configuration (rc.22): named by the architecture, written by the foundation's
#    delivery, sealed with the lifecycle and deploy scripts. frozen.py leaves it out of the record
#    until the seal; architecture.py --interview refuses one written or changed in the interview.
LC = f"{FAKE_ROOT}/lint-config"
for sub in ("docs/architecture", "docs/pack", "ops"):
    os.makedirs(f"{LC}/{sub}", exist_ok=True)
write(f"{LC}/docs/architecture/app.yaml", V2 + "\n")
write(f"{LC}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc, .lintignore]\n  command: [bash, ops/lint.sh]\n")
write(f"{LC}/.alint.yml", "version: 1\n")
write(f"{LC}/Dockerfile", "FROM scratch\n")
write(f"{LC}/compose.yaml", "{}\n")
for c in ("build", "start", "stop", "reset", "dirty", "fingerprint"):
    write(f"{LC}/ops/{c}.sh", "#!/usr/bin/env bash\ntrue\n")
must(["git", "init", "-q"], cwd=LC)


def lc(*args):
    r_ = run(["python3", f"{G}/frozen.py", *args], cwd=LC, merge=True)
    r_.out = r_.out.rstrip("\n")
    return r_


unsealed = json.loads(lc("unsealed").out or "[]")
if ".lintrc" in unsealed and ".lintignore" in unsealed and "ops/start.sh" in unsealed:
    ok("frozen.py unsealed: the lint configuration is the foundation's, sealed with the lifecycle scripts")
else:
    fail(f"lint unsealed: {unsealed}")
r = lc("record", "--unsealed")
rec = jload(f"{LC}/docs/pack/frozen.json") if r.rc == 0 else {}
if r.rc == 0 and ".lintrc" not in rec and "docs/architecture/code.yaml" in rec:
    ok("frozen.py record --unsealed: the architecture's commit records no lint configuration file while there is none")
else:
    fail(f"record --unsealed, no lint file: {r.rc} {r.out} {sorted(rec)}")
write(f"{LC}/.lintrc", "rules: recommended\n")
write(f"{LC}/.lintignore", "docs/\n")
r = lc("record", "--unsealed")
rec = jload(f"{LC}/docs/pack/frozen.json") if r.rc == 0 else {}
if r.rc == 0 and ".lintrc" not in rec and ".lintignore" not in rec:
    ok("frozen.py record --unsealed: a lint configuration file on disk is left out too (an older order that carries one)")
else:
    fail(f"record --unsealed, lint file there: {r.rc} {r.out} {sorted(rec)}")
r = lc("check", "--unsealed")
if r.rc == 0 and "unsealed .lintrc (allowed)" in lines(r.out):
    ok("frozen.py check --unsealed: the foundation's rounds may add and change the lint configuration before the seal")
else:
    fail(f"check --unsealed, lint added: {r.rc} {r.out}")
r = lc("check")
if r.rc == 1 and "added .lintrc" in lines(r.out):
    ok("frozen.py check: a strict check names the unrecorded lint configuration added")
else:
    fail(f"strict check, lint added: {r.rc} {r.out}")
os.remove(f"{LC}/.lintignore")
r = lc("record")
if r.rc == 1 and "missing .lintignore: the frozen set names it" in r.out:
    ok("frozen.py record (the seal) refuses a lint configuration file the architecture names and nobody wrote")
else:
    fail(f"seal, lint file missing: {r.rc} {r.out}")
write(f"{LC}/.lintignore", "docs/\n")
r = lc("record")
rec = jload(f"{LC}/docs/pack/frozen.json") if r.rc == 0 else {}
if r.rc == 0 and ".lintrc" in rec and ".lintignore" in rec:
    ok("frozen.py record (the seal): the lint configuration is recorded")
else:
    fail(f"seal, lint: {r.rc} {r.out} {sorted(rec)}")
write(f"{LC}/.lintrc", "rules: recommended\nno-unused-vars: off\n")
r = lc("check", "--unsealed")
if r.rc == 1 and "changed .lintrc" in lines(r.out):
    ok("frozen.py check --unsealed: once recorded (after the seal, or an older product's record) the lint configuration is held")
else:
    fail(f"check --unsealed, lint recorded: {r.rc} {r.out}")
r = lc("check", "--allow", ".lintrc")
if r.rc == 0 and "changed .lintrc (allowed)" in r.out:
    ok("frozen.py check --allow: a feature sprint's order that unseals a lint configuration file lets it change")
else:
    fail(f"check --allow .lintrc: {r.rc} {r.out}")
write(f"{LC}/.lintrc", "rules: recommended\n")

LINT = '''import sys, yaml
sys.path.insert(0, sys.argv[1])
import architecture
problems = []
architecture.lint_block(yaml.safe_load(open("docs/architecture/code.yaml")), problems.append, None if sys.argv[2] == "plain" else sys.argv[2])
print("\\n".join(problems) if problems else "LINT-OK")
'''
LI = f"{FAKE_ROOT}/lint-interview"
os.makedirs(f"{LI}/docs/architecture")
write(f"{LI}/README.md", "# p\n")
must(["git", "init", "-q"], cwd=LI)
must(["git", "add", "-A"], cwd=LI)
must(["git", "commit", "-qm", "base"], cwd=LI)
write(f"{LI}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc, conf/lint.ignore]\n  command: [bash, ops/lint.sh]\n")


def lint_gate(mode):
    return run(["python3", "-c", LINT, G, mode], cwd=LI, merge=True).out.rstrip("\n")


WROTE = "is written or changed here: the architecture names the lint configuration files and writes none"
out = lint_gate("plain")
ok("architecture.py: the validation wants each lint configuration file on disk") if "lint.config: .lintrc is not on disk" in out else fail(f"plain missing: {out}")
out = lint_gate("--form-only")
ok("architecture.py --form-only: the lint configuration is not looked for") if out == "LINT-OK" else fail(f"form-only: {out}")
out = lint_gate("--interview")
ok("architecture.py --interview: a foundation's interview passes with no lint configuration file") if out == "LINT-OK" else fail(f"interview none: {out}")
write(f"{LI}/.lintrc", "rules: recommended\n")
os.makedirs(f"{LI}/conf")
write(f"{LI}/conf/lint.ignore", "docs/\n")
out = lint_gate("--interview")
if f"lint.config: .lintrc {WROTE}" in out and f"lint.config: conf/lint.ignore {WROTE}" in out:
    ok("architecture.py --interview: a lint configuration file the interview wrote (untracked) is refused, each named")
else:
    fail(f"interview untracked: {out}")
out = lint_gate("plain")
ok("architecture.py: with every file on disk the validation passes the lint block") if out == "LINT-OK" else fail(f"plain on disk: {out}")
must(["git", "add", "-A"], cwd=LI)
must(["git", "commit", "-qm", "the foundation, merged"], cwd=LI)
out = lint_gate("--interview")
ok("architecture.py --interview: a feature sprint's interview passes the base's lint configuration, untouched") if out == "LINT-OK" else fail(f"interview tracked: {out}")
write(f"{LI}/.lintrc", "rules: recommended\nno-unused-vars: off\n")
out = lint_gate("--interview")
if f"lint.config: .lintrc {WROTE}" in out and "conf/lint.ignore" not in out:
    ok("architecture.py --interview: a feature sprint's interview that changes the base's lint configuration is refused (unseal.yaml is the way)")
else:
    fail(f"interview modified: {out}")
must(["git", "checkout", "-q", "--", ".lintrc"], cwd=LI)
os.remove(f"{LI}/conf/lint.ignore")
out = lint_gate("--interview")
ok("architecture.py --interview: a deleted lint configuration file is a change too") if f"lint.config: conf/lint.ignore {WROTE}" in out else fail(f"interview deleted: {out}")
must(["git", "checkout", "-q", "--", "conf/lint.ignore"], cwd=LI)


def staged(what, setup, refused):
    """A change git has staged (the tree as the index), compared with HEAD; then put back."""
    for cmd in setup:
        must(cmd, cwd=LI)
    out = lint_gate("--interview")
    if all(f"lint.config: {p} {WROTE}" in out for p in refused):
        ok(f"architecture.py --interview: a staged {what} is refused")
    else:
        fail(f"interview staged {what}: {out}")
    must(["git", "reset", "-q", "--hard"], cwd=LI)
    must(["git", "clean", "-qfdx"], cwd=LI)


staged("edit (the index and the tree both changed, as `git add` leaves them)",
       [["bash", "-c", "printf 'rules: none\\n' > .lintrc && git add .lintrc"]], [".lintrc"])
staged("edit put back on disk", [["bash", "-c", "printf 'rules: none\\n' > .lintrc && git add .lintrc && git show HEAD:.lintrc > .lintrc"]], [".lintrc"])
staged("delete", [["git", "rm", "-q", "conf/lint.ignore"]], ["conf/lint.ignore"])
staged("delete with the file left on disk", [["git", "rm", "-q", "--cached", "conf/lint.ignore"]], ["conf/lint.ignore"])
staged("rename away from a lint path", [["git", "mv", ".lintrc", "other.cfg"]], [".lintrc"])
write(f"{LI}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc, conf/lint.ignore, conf/new.cfg]\n  command: [bash, ops/lint.sh]\n")
must(["git", "add", "-A"], cwd=LI)
must(["git", "commit", "-qm", "a third lint path, not written"], cwd=LI)
out = lint_gate("--interview")
ok("architecture.py --interview: a named path in neither HEAD nor the tree passes") if out == "LINT-OK" else fail(f"interview absent path: {out}")
write(f"{LI}/spare.cfg", "x\n")
must(["git", "add", "spare.cfg"], cwd=LI)
must(["git", "commit", "-qm", "a spare file"], cwd=LI)
staged("rename onto a lint path", [["git", "mv", "spare.cfg", "conf/new.cfg"]], ["conf/new.cfg"])
staged("add", [["bash", "-c", "echo x > conf/new.cfg && git add conf/new.cfg"]], ["conf/new.cfg"])
write(f"{LI}/.gitignore", "conf/new.cfg\n")
must(["git", "add", ".gitignore"], cwd=LI)
must(["git", "commit", "-qm", "an ignore"], cwd=LI)
write(f"{LI}/conf/new.cfg", "x\n")
out = lint_gate("--interview")
ok("architecture.py --interview: a lint file git ignores is still seen when written") if f"lint.config: conf/new.cfg {WROTE}" in out else fail(f"interview ignored: {out}")
os.remove(f"{LI}/conf/new.cfg")
LU = f"{FAKE_ROOT}/lint-unborn"
os.makedirs(f"{LU}/docs/architecture")
must(["git", "init", "-q"], cwd=LU)
write(f"{LU}/docs/architecture/code.yaml", "lint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
out = run(["python3", "-c", LINT, G, "--interview"], cwd=LU, merge=True).out.rstrip("\n")
ok("architecture.py --interview: a repository with no commit and no lint file passes") if out == "LINT-OK" else fail(f"unborn none: {out}")
write(f"{LU}/.lintrc", "x\n")
must(["git", "add", ".lintrc"], cwd=LU)
out = run(["python3", "-c", LINT, G, "--interview"], cwd=LU, merge=True).out.rstrip("\n")
ok("architecture.py --interview: with no commit, a staged lint file is refused") if f"lint.config: .lintrc {WROTE}" in out else fail(f"unborn staged: {out}")

# lint.config names only the linter's and the formatter's own files: a path the pack writes would
# leave the seal (and code.yaml itself) out of the architecture's record.
for path in ("docs/architecture/code.yaml", "./docs/x.cfg", "docs", ".alint.yml", "tests/changes.md", "tests/mutations.md"):
    write(f"{LI}/docs/architecture/code.yaml", f"lint:\n  config: [.lintrc, {path!r}]\n  command: [bash, ops/lint.sh]\n")
    outs = [lint_gate(m) for m in ("plain", "--form-only", "--interview")]
    if all(f"lint.config: {path} is a file the pack writes" in o for o in outs):
        ok(f"architecture.py: lint.config naming {path} is refused, whatever the flag")
    else:
        fail(f"lint.config {path}: {outs}")
must(["git", "checkout", "-q", "--", "docs/architecture/code.yaml"], cwd=LI)
out = lint_gate("plain")
ok("architecture.py: the linter's own files at the root and in a folder pass") if "is a file the pack writes" not in out else fail(f"own files: {out}")

# The replay: S18-1's tests.yaml (bdd-v4-s18-1, run 9ccba59c) with the `state` block of the plan
# passes the architecture gate's check of that file (its architect's quotes in a log of their own).
S18 = f"{FAKE_ROOT}/s18-1"
os.makedirs(f"{S18}/docs/architecture")
shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "s18-1-tests.yaml"), f"{S18}/docs/architecture/tests.yaml")
write(f"{S18}/docs/architecture/architecture.owner.md", (
    "# The answers\n\n## Round 1\n\n### Asked\n\nQ9, Q19\n\n### Answered\n\n"
    "every question I do not answer in words above takes the standard answer it shows\n\n"
    "before it acts, each test sets the state its example's given names by writing the counter row and the changes table "
    "directly in the database of the local copy it runs against (that copy's own Compose project), never through the app's "
    "presses, never through a test-only route and never on the deployment.\n"))
CHECK = '''import sys
sys.path.insert(0, sys.argv[1])
import architecture
problems = []
n = architecture.check("docs/architecture/tests.yaml", {}, [], problems, None, set())
print("\\n".join(problems) if problems else f"CHECK-OK {n}")
'''
out = run(["python3", "-c", CHECK, G], cwd=S18, merge=True).out.rstrip("\n")
if out == "CHECK-OK 7":
    ok("replay: S18-1's tests.yaml with the `state` block passes the architecture gate (7 decisions)")
else:
    fail(f"replay S18-1 tests.yaml: {out}")

finish()
