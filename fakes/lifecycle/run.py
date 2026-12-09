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

# 2. The 7 December reset: refused by the scan, nothing deleted, the gate fails.
d = mk("dec7", "rm -rf $TARGET_DIR/*")
r = py(d, '''import sys
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app")) as a:
    try:
        a.reset()
        print("RESET RAN")
    except RuntimeError as e:
        print("refused:", str(e)[:120])
''')
if (any(l.startswith("refused: the app's reset was refused") for l in r.out.splitlines())
        and not os.path.exists(f"{d}/reset.marker") and os.path.isfile(f"{d}/data/sentinel")
        and os.path.isfile(f"{d}/app/index.html")):
    ok("a reset with the 7 December command is refused and deletes nothing")
else:
    fail(f"the 7 December reset: exit {r.rc}: {out_of(r)}")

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

# 4. The UI tests' runner goes through run.py: given BASE_URL and the report path, nothing else.
d = mk("runner", "true")
write(f"{d}/tests/run.sh", '''#!/usr/bin/env bash
cd "$(dirname "${BASH_SOURCE[0]}")"
printf '{"suites":[],"errors":[],"base":"%s","home":"%s"}' "$BASE_URL" "$HOME" > "$PLAYWRIGHT_JSON_OUTPUT_FILE"
''')
r = py(d, '''import sys
sys.path.insert(0, sys.argv[1])
import tests
rep, took = tests.playwright([], base_url="http://127.0.0.1:1")
print(rep)
''')
if "'base': 'http://127.0.0.1:1'" in r.out:
    ok("tests/run.sh runs through the runner, given BASE_URL")
else:
    fail(f"tests/run.sh: exit {r.rc}: {out_of(r)}")
# ... and a runner that reads what it is not given is refused, with the reason in the report.
write(f"{d}/tests/run.sh", '#!/usr/bin/env bash\nrm -rf "$WORKSPACE"/*\n')
r = py(d, '''import sys
sys.path.insert(0, sys.argv[1])
import tests
rep, took = tests.playwright([], base_url="http://127.0.0.1:1")
print(tests.errors(rep))
''')
if "tests/run.sh was refused, not run" in r.out and os.path.isfile(f"{d}/data/sentinel"):
    ok("a tests/run.sh reading $WORKSPACE is refused; the report says why")
else:
    fail(f"the bad tests/run.sh: exit {r.rc}: {out_of(r)}")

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
bad = ["rm -rf $TARGET/*", "make && rm -rf x", "echo $(whoami)", "a; b", "x | y", "cat < f", "ls *", "echo `id`", "rm -rf ~"]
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

finish()
