"""The gates start, reset and stop a product, and run its UI tests' runner, only through run.py.
Runs inside fakes/run's wall; the products are folders in $FAKE_ROOT."""
import os
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403


def mk(name, reset):
    """A small product as the old counters were: a static app served by python3 on $PORT."""
    d = os.path.join(FAKE_ROOT, name)
    for sub in ("app", "docs/architecture", "scripts", "data", "tests"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    write(f"{d}/app/index.html", '<!doctype html><title>counter</title><p id="n">0</p>\n')
    write(f"{d}/data/sentinel", "keep\n")
    write(f"{d}/scripts/reset.sh", f"#!/usr/bin/env bash\n: > reset.marker\n{reset}\n")
    write(f"{d}/scripts/stop.sh", "#!/usr/bin/env bash\n: > stop.marker\n")
    write(f"{d}/docs/architecture/app.yaml", '''app:
  cwd: .
  start: "python3 -m http.server $PORT --bind 127.0.0.1 --directory app"
  ready: /
  reset: "bash scripts/reset.sh"
  stop: [bash, scripts/stop.sh]
''')
    return d


def py(d, code):
    """Python on stdin with the gates' folder as argv[1], in the product; stdout and stderr together."""
    return run(["python3", "-", G], cwd=d, input=code, merge=True)


def out_of(r):
    return r.out.rstrip("\n")


# 1. A good product: starts, answers, resets, stops.
d = mk("good", "echo 0 > data/count")
r = py(d, '''import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app")) as a:
    body = urllib.request.urlopen(a.url + "/", timeout=5).read().decode()
    assert "counter" in body, body
    a.reset()
    print("served", a.url)
print("stopped")
''')
if r.rc == 0 and "stopped" in r.out and read(f"{d}/data/count", "").rstrip("\n") == "0" and os.path.exists(f"{d}/stop.marker"):
    ok("a product starts, answers, resets and stops (its stop hook ran) through the runner")
else:
    fail(f"the good product: exit {r.rc}: {out_of(r)}")

# 3. A start that is not a plain command line is refused before anything runs.
d = mk("shellstart", "true")
y = f"{d}/docs/architecture/app.yaml"
write(y, "\n".join('  start: "python3 -m http.server $PORT; rm -rf data"' if l.startswith("  start: ") else l
                   for l in read(y).splitlines()) + "\n")
r = py(d, '''import sys
sys.path.insert(0, sys.argv[1])
import serve
try:
    with serve.App(serve.spec("app")) as a:
        print("STARTED")
except RuntimeError as e:
    print("refused:", str(e)[:120])
''')
if any(l.startswith("refused: the app's start was refused") for l in r.out.splitlines()) and os.path.isfile(f"{d}/data/sentinel"):
    ok("a start with ';' is refused, not run")
else:
    fail(f"the shell start: exit {r.rc}: {out_of(r)}")

# 4. The UI tests' runner goes through run.py: given BASE_URL and the report path, and, with the
# copy under test, that copy's values as its own commands get them (so each test can set up the
# data it needs in that copy, tests-format.md); never the keys the caller added to the
# app (the mutation switch).
d = mk("runner", "true")
write(f"{d}/tests/run.sh", '''#!/usr/bin/env bash
cd "$(dirname "${BASH_SOURCE[0]}")"
printf '{"suites":[],"errors":[],"base":"%s","home":"%s","name":"%s","file":"%s","port":"%s","switch":"%s"}' \\
  "$BASE_URL" "$HOME" "${NAME:-none}" "${COMPOSE_FILE:-none}" "${PORT:-none}" "${BDD_MUTANT_FILE:-none}" \\
  > "$PLAYWRIGHT_JSON_OUTPUT_FILE"
''')
r = py(d, '''import sys
sys.path.insert(0, sys.argv[1])
import tests
rep, took = tests.playwright([], base_url="http://127.0.0.1:1")
print(rep)
''')
if "'base': 'http://127.0.0.1:1'" in r.out and "'name': 'none'" in r.out and "'port': 'none'" in r.out:
    ok("tests/run.sh runs through the runner, given BASE_URL; with no app, no NAME")
else:
    fail(f"tests/run.sh: exit {r.rc}: {out_of(r)}")

r = py(d, '''import sys
sys.path.insert(0, sys.argv[1])
import tests
class Copy:
    def test_values(self):
        return {"NAME": "bdd-copy-1", "COMPOSE_FILE": "/somewhere/compose.yaml"}
rep, took = tests.playwright([], base_url="http://127.0.0.1:1", app=Copy())
print(rep)
''')
if "'name': 'bdd-copy-1'" in r.out and "'file': '/somewhere/compose.yaml'" in r.out:
    ok("tests/run.sh is given the copy under test (NAME, COMPOSE_FILE) with the app")
else:
    fail(f"tests/run.sh with an app: exit {r.rc}: {out_of(r)}")

r = py(d, '''import sys
sys.path.insert(0, sys.argv[1])
import serve, tests
with serve.App(serve.spec("app"), env={"BDD_MUTANT_FILE": "/control/active"}) as a:
    rep, took = tests.playwright([], base_url=a.url, app=a)
    print(rep)
    print("PORT", a.port, "NAME", a.name)
    print("NONE", serve.App({"start": "true", "ready": "/"}).test_values())
''')
port = next((l.split()[1] for l in r.out.splitlines() if l.startswith("PORT ")), "?")
name = next((l.split()[3] for l in r.out.splitlines() if l.startswith("PORT ")), "?")
if (f"'port': '{port}'" in r.out and f"'name': '{name}'" in r.out and name not in ("?", "None")
        and "'switch': 'none'" in r.out and "NONE {}" in r.out):
    ok("a started app gives the tests its PORT and NAME, never the caller's switch; one not started, nothing")
else:
    fail(f"tests/run.sh with a started app: exit {r.rc}: {out_of(r)}")

# 5a. The linter through validate.sh itself (lint mode), a list and a chain.
d = mk("lintv", "true")
must(["git", "init", "-q"], cwd=d)
git("commit", "-q", "--allow-empty", "-m", "init", cwd=d)
write(f"{d}/docs/architecture/code.yaml", "lint:\n  config: []\n  command: [bash, scripts/lint.sh]\n")
write(f"{d}/scripts/lint.sh", "#!/usr/bin/env bash\necho linted > lint.out\n")
r = run(["bash", f"{G}/validate.sh", "lint"], cwd=d, merge=True)
if r.rc == 0 and read(f"{d}/lint.out", "").rstrip("\n") == "linted":
    ok("validate.sh lint runs a list command through the runner")
else:
    fail(f"validate.sh lint (list): exit {r.rc}: {out_of(r)}")
write(f"{d}/docs/architecture/code.yaml", 'lint:\n  config: []\n  command: "true; rm -rf data"\n')
r = run(["bash", f"{G}/validate.sh", "lint"], cwd=d, merge=True)
if r.rc != 0 and os.path.isfile(f"{d}/data/sentinel") and "refused" in r.out:
    ok("validate.sh lint refuses a string with ';'")
else:
    fail(f"validate.sh lint (';'): exit {r.rc}: {out_of(r)}")

# 5. The linter through validate.sh's runner: an && chain runs; a ';' is refused (exit 3).
d = mk("lint", "true")
r = run(["python3", f"{G}/run.py", "--string", "true && echo second"], cwd=d, merge=True)
if r.rc == 0 and out_of(r) == "second":
    ok("a lint chain with && runs, command by command")
else:
    fail(f"lint chain: exit {r.rc}: {out_of(r)}")
r = run(["python3", f"{G}/run.py", "--string", "true; rm -rf data"], cwd=d, merge=True)
if r.rc == 3 and os.path.isfile(f"{d}/data/sentinel"):
    ok("a lint string with ';' is refused")
else:
    fail(f"lint ';': exit {r.rc}: {out_of(r)}")

# The architecture format's old command strings: plain command lines pass, anything else is refused.
r = run(["python3", "-", G], input='''import sys
sys.path.insert(0, sys.argv[1])
import run
ok = ["python3 -m http.server $PORT --bind 127.0.0.1", "bash scripts/app/start.sh", "npm start -- --port ${PORT}"]
bad = ["rm -rf $TARGET/*", "make && rm -rf x", "echo $(whoami)", "a; b", "x | y", "cat < f", "ls *", "echo `id`", "rm -rf ~",
       "PORT=4000 bash scripts/reset.sh", "echo $PORTABLE"]
bad_ok = 0
for c in ok:
    run.legacy_argv(c)
for c in bad:
    try:
        run.legacy_argv(c)
        print(f"FAIL old string accepted: {c}")
        bad_ok += 1
    except run.Refused:
        pass
print(("ok   " if not bad_ok else "FAIL ") + f"old strings: {len(ok)} plain pass, {len(bad) - bad_ok} of {len(bad)} others refused")
sys.exit(1 if bad_ok else 0)
''')
sys.stdout.write(r.out)
sys.stderr.write(r.err)
sys.stdout.flush()
if r.rc != 0:
    bump()

# What the runner owes every command (function, not a wall): the short environment, no empty
# value, strict bash.
d = f"{FAKE_ROOT}/envcheck"
write(f"{d}/scripts/probe.sh", '''#!/usr/bin/env bash
echo "port=$PORT"
[ "$HOME" = "$EXPECT_HOME" ] && echo home-is-the-accounts || echo "home-is-other $HOME"
printenv GH_TOKEN >/dev/null && echo PARENT-VALUE-GIVEN || echo parent-value-kept-out
printenv HOST >/dev/null && echo HOST-GIVEN || echo host-kept-out
''')
r = run(["python3", f"{G}/run.py", "--cwd", d, "--set", "PORT=4000", "--set", f"EXPECT_HOME={os.environ['HOME']}",
         "--", "bash", "scripts/probe.sh"], merge=True, extra_env={"GH_TOKEN": "not-for-products", "HOST": "0.0.0.0"})
for want in ("port=4000", "home-is-the-accounts", "parent-value-kept-out", "host-kept-out"):
    if r.rc == 0 and want in r.out.splitlines():
        ok(f"short environment: {want}")
    else:
        fail(f"short environment: {want} (exit {r.rc}): {r.out.rstrip()}")
r = run(["python3", f"{G}/run.py", "--cwd", d, "--set", "TARGET_DIR=", "--", "bash", "scripts/probe.sh"], merge=True)
if r.rc == 3 and "empty" in r.out and "port=" not in r.out:
    ok("an empty value is refused, nothing run")
else:
    fail(f"an empty value: exit {r.rc}: {r.out.rstrip()}")
d = f"{FAKE_ROOT}/onepath"
write(f"{d}/data/sentinel", "keep\n")
write(f"{d}/scripts/reset.sh", '''#!/usr/bin/env bash
if [ "$PORT" = never ]; then target=/nowhere; fi
rm -rf "$target"/data
''')
r = run(["python3", f"{G}/run.py", "--cwd", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh"], merge=True)
if r.rc != 0 and "unbound variable" in r.out and os.path.isfile(f"{d}/data/sentinel"):
    ok("a variable set on another path only stops the script (nounset), nothing deleted")
else:
    fail(f"nounset: exit {r.rc}: {r.out.rstrip()}")

# safe.py: what its callers rely on.
S = f"{G}/safe.py"
root = must(["python3", S, "make", "t", "--parent", FAKE_ROOT]).strip()
write(f"{root}/a/b/f", "k\n")
write(f"{FAKE_ROOT}/keep/s", "keep\n")
os.symlink(f"{FAKE_ROOT}/keep", f"{root}/link")
for case, args, gone in (("a nested tree", ["remove", f"{root}/a"], f"{root}/a"),
                         ("a link (the link, not what it points to)", ["remove", "link", "--root", root], f"{root}/link"),
                         ("a missing target is fine", ["remove", f"{root}/none"], f"{root}/none")):
    r = run(["python3", S, *args], merge=True)
    if r.rc == 0 and not os.path.lexists(gone):
        ok(f"safe.py remove: {case}")
    else:
        fail(f"safe.py remove: {case}: exit {r.rc}: {r.out.rstrip()}")
if os.path.isfile(f"{FAKE_ROOT}/keep/s"):
    ok("safe.py remove: what the link pointed to is untouched")
else:
    fail("safe.py remove: the link's target was deleted")
r = run(["python3", S, "discard", root], merge=True)
if r.rc == 0 and not os.path.exists(root):
    ok("safe.py discard: the folder made by make is gone")
else:
    fail(f"safe.py discard: exit {r.rc}: {r.out.rstrip()}")

finish()
