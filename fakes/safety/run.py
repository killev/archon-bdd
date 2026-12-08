"""The runner (run.py) and the deleter (safe.py) refuse what the 7 December loss was made of.
Runs inside fakes/run's wall; every product here is a folder in $FAKE_ROOT."""
import os
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

REAL_HOME = os.environ["FAKE_REAL_HOME"]


def product(name, reset):
    """A product whose reset script is the given command, and whose first line leaves a mark, so
    "zero child invocations" can be checked."""
    d = os.path.join(FAKE_ROOT, name)
    os.makedirs(f"{d}/scripts")
    os.makedirs(f"{d}/data")
    write(f"{d}/data/sentinel", "keep\n")
    write(f"{d}/scripts/reset.sh", f"#!/usr/bin/env bash\n: > ran.marker\n{reset}\n")
    return d


def refused(case, d, *args):
    """run.py must refuse (exit 3), run nothing, delete nothing."""
    r = run(["python3", f"{G}/run.py", "--cwd", d, *args], merge=True)
    out = r.out.rstrip("\n")
    marker = os.path.exists(f"{d}/ran.marker")
    if r.rc == 3 and not marker and os.path.isfile(f"{d}/data/sentinel"):
        first = out.split("\n")[0][:110] if out else ""
        ok(f"{case}: refused, nothing run ({first})")
    else:
        fail(f"{case}: exit {r.rc}, marker {'present' if marker else 'absent'}: {out}")


# 1. The 7 December case: a variable the command is not given.
d = product("dec7", "rm -rf $TARGET_DIR/*")
refused("7 December: $TARGET_DIR not given", d, "--set", "PORT=4000", "--set", "NAME=gate1", "--", "bash", "scripts/reset.sh")
d = product("braces", 'rm -rf "${TARGET_DIR}"/*')
refused("the same in braces and quotes", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
d = product("default", 'rm -rf "${TARGET_DIR:-}"/*')
refused("the same with an empty default", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
# 2. A sourced file that reads it.
d = product("sourced", "source ./scripts/lib.sh")
write(f"{d}/scripts/lib.sh", 'rm -rf "$DATA_ROOT"/*\n')
refused("a sourced file reads a variable it is not given", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
d = product("sourcevar", 'source "$LIB"')
refused("a sourced path built from a variable", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
# 3. An empty value is never passed on.
d = product("emptyval", 'rm -rf "$TARGET_DIR"/*')
refused("an empty value", d, "--set", "TARGET_DIR=", "--", "bash", "scripts/reset.sh")
# 4. A shell string is never run.
d = product("shellc", "true")
refused("bash -c", d, "--", "bash", "-c", "rm -rf $X/*")
# 5. A shebang script found by path is scanned too.
d = product("shebang", "rm -rf $NOPE/*")
os.chmod(f"{d}/scripts/reset.sh", 0o755)
refused("a script run by its path", d, "--", "./scripts/reset.sh")

# 5b. The holes the review of step 1 found (Codex B6, I1).
d = product("condempty", 'if false; then TARGET_DIR=data; fi\nrm -rf "${TARGET_DIR:-}"/*')
refused("an empty default for a name set only on another path", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
d = product("strassign", 'echo "TARGET_DIR=data"\nrm -rf "$TARGET_DIR"/*')
refused("an assignment inside a string is no assignment", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
d = product("sq", "source 'scripts/lib.sh'")
write(f"{d}/scripts/lib.sh", 'rm -rf "$DATA_ROOT"/*\n')
refused("a single-quoted source is still scanned", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
d = product("outsrc", "source /etc/bashrc")
refused("a sourced file outside the checkout", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh")
d = product("envc", "true")
refused("env bash -c", d, "--", "env", "bash", "-c", "rm -rf $X/*")
refused("/usr/bin/env bash -c", d, "--", "/usr/bin/env", "bash", "-c", "rm -rf $X/*")
refused("zsh -c", d, "--", "zsh", "-c", "rm -rf $X/*")
refused("bash -ec (a -c among other flags)", d, "--", "bash", "-ec", "rm -rf $X/*")
write(f"{FAKE_ROOT}/elsewhere/x.sh", '#!/usr/bin/env bash\nrm -rf "$X"/*\n')
refused("a script outside the checkout", d, "--", "bash", f"{FAKE_ROOT}/elsewhere/x.sh")
refused("a value with a credential's name", d, "--set", "VERCEL_TOKEN=abc", "--", "bash", "scripts/reset.sh")
refused("a leading NAME=value", d, "--string", "PORT=4000 bash scripts/reset.sh")
refused("$PORTABLE is not $PORT", d, "--set", "PORT=4000", "--string", "echo $PORTABLE")

# 6. What is given and assigned runs, inside the wall, with its own home.
d = f"{FAKE_ROOT}/good"
os.makedirs(f"{d}/data")
write(f"{d}/scripts/reset.sh", '''#!/usr/bin/env bash
stamp="$(date +%s)"
for f in a b; do echo "$f$stamp" > "data/$f"; done
echo "port=$PORT home=$HOME"
''')
r = run(["python3", f"{G}/run.py", "--cwd", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh"], merge=True)
if r.rc == 0 and os.path.isfile(f"{d}/data/a") and not any(l.endswith(f"home={FAKE_ROOT}/home") for l in r.out.splitlines()):
    ok("a script given what it reads runs, with a home of its own")
else:
    fail(f"the good script: exit {r.rc}: {r.out.rstrip()}")
# 7. nounset: a variable assigned on one path only stops the script instead of becoming empty.
d = f"{FAKE_ROOT}/onepath"
os.makedirs(f"{d}/data")
write(f"{d}/data/sentinel", "keep\n")
write(f"{d}/scripts/reset.sh", '''#!/usr/bin/env bash
if [ "$PORT" = never ]; then target=/nowhere; fi
rm -rf "$target"/data
''')
r = run(["python3", f"{G}/run.py", "--cwd", d, "--set", "PORT=4000", "--", "bash", "scripts/reset.sh"], merge=True)
if r.rc != 0 and "unbound variable" in r.out and os.path.isfile(f"{d}/data/sentinel"):
    ok("a variable set on another path stops the script (nounset)")
else:
    fail(f"nounset: exit {r.rc}: {r.out.rstrip()}")

# 8. Old app.yaml strings: plain command lines pass, anything else is refused.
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

# 9. safe.py: deletes inside its own root only.
S = f"{G}/safe.py"
root = must(["python3", S, "make", "t", "--parent", FAKE_ROOT]).strip()
write(f"{root}/a/b/f", "k\n")
write(f"{FAKE_ROOT}/keep/s", "keep\n")
os.symlink(f"{FAKE_ROOT}/keep", f"{root}/link")


def expect(want, case, *args):
    rc = run(["python3", S, *args]).rc
    if rc == want:
        ok(f"safe.py: {case}")
    else:
        fail(f"safe.py: {case}: exit {rc}, wanted {want}")


expect(1, "a path outside the root", "remove", f"{FAKE_ROOT}/keep", "--root", root)
expect(1, "'..'", "remove", "../keep", "--root", root)
expect(1, "a path through a link", "remove", "link/s", "--root", root)
expect(1, "a folder that is no root", "remove", "s", "--root", f"{FAKE_ROOT}/keep")
expect(1, "the root itself", "remove", root, "--root", root)
expect(1, "an empty target", "remove", "", "--root", root)
expect(1, "adopting /", "adopt", "/", "x")
expect(1, "adopting a folder that is not Archon's", "adopt", f"{REAL_HOME}/Documents", "x")
expect(1, "adopting the real home", "adopt", REAL_HOME, "x")
expect(1, "adopting the folder above the real home", "adopt", f"{REAL_HOME}/..", "x")
expect(1, "an absolute target with '..' in it", "remove", f"{root}/a/../a", "--root", root)
expect(0, "a tree inside the root", "remove", "a", "--root", root)
expect(0, "a link inside the root (the link, not what it points to)", "remove", "link", "--root", root)
if os.path.isfile(f"{FAKE_ROOT}/keep/s"):
    ok("safe.py: what the link pointed to is untouched")
else:
    fail("safe.py: the link's target was deleted")
os.makedirs(f"{FAKE_ROOT}/artifacts/x")
expect(0, "adopting a folder Archon made (here: under the fake's adopt root)", "adopt", f"{FAKE_ROOT}/artifacts", "artifacts")
expect(1, "discarding an adopted root whole", "discard", f"{FAKE_ROOT}/artifacts")
expect(0, "deleting below an adopted root", "remove", "x", "--root", f"{FAKE_ROOT}/artifacts")
os.rename(root, root + ".moved")
os.mkdir(root)
expect(1, "a root replaced by another folder", "remove", "x", "--root", root)
expect(1, "a moved root (its record names another path)", "discard", root + ".moved")

finish()
