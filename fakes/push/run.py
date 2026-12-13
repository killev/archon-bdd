"""Every commit of a sprint is pushed right after it, by a direct command (publish.py), never a hook:
the owner's rule. Runs inside fakes/run's wall, with a bare repository as GitHub."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

P = f"{G}/publish.py"
W = os.path.join(FAKE_ROOT, "push")
CO = f"{W}/co"
os.makedirs(W)
must(["git", "init", "-q", "--bare", f"{W}/remote.git"])
git("clone", "-q", f"{W}/remote.git", CO)
git("commit", "-q", "--allow-empty", "-m", "base", cwd=CO)
must(["git", "push", "-q", "origin", "HEAD:refs/heads/main"], cwd=CO)
must(["git", "switch", "-q", "-c", "sprint"], cwd=CO)
must(["git", "config", "user.email", "f@f"], cwd=CO)
must(["git", "config", "user.name", "f"], cwd=CO)


def g(*args):
    """Plain git in the checkout; its stdout, stripped."""
    return run(["git", *args], cwd=CO).out.strip()


def there():
    out = run(["git", "ls-remote", "origin", "refs/heads/sprint"], cwd=CO).out
    return out.split("\t")[0].strip() if out.strip() else ""


def head():
    return g("rev-parse", "HEAD")


def pub(*args):
    r = run(["python3", P, *args], cwd=CO, merge=True)
    r.out = r.out.rstrip("\n")
    return r


def put(rel, text):
    write(os.path.join(CO, rel), text)


# 1. commit -- <paths>: committed and on the remote at once.
put("docs/a.txt", "a\n")
r = pub("commit", "-m", "requirements: x", "--", "docs/a.txt")
if r.rc == 0 and there() == head():
    ok(f"a commit is on the remote at once ({r.out})")
else:
    fail(f"commit: exit {r.rc}: {r.out}")

# 2. A commit a stopped run made and did not push: the next call pushes it first, commits nothing twice.
put("docs/b.txt", "b\n")
g("add", "docs/b.txt")
git("commit", "-q", "-m", "made, never pushed", cwd=CO)
before = g("rev-list", "--count", "HEAD")
r = pub("commit", "--staged", "-m", "again")
if r.rc == 0 and there() == head() and g("rev-list", "--count", "HEAD") == before:
    ok("a resumed commit node pushes what was left and commits nothing twice")
else:
    fail(f"resume: exit {r.rc}: {r.out}")

# 3. Hooks never run: they would run with the pack's rights.
os.makedirs(f"{CO}/.git/hooks", exist_ok=True)
for h in ("pre-commit", "post-commit", "pre-push"):
    write(f"{CO}/.git/hooks/{h}", f'#!/bin/sh\ntouch "{W}/hook-{h}-ran"\n', mode=0o755)
put("docs/c.txt", "c\n")
r = pub("commit", "-m", "with hooks planted", "--", "docs/c.txt")
ran = "\n".join(sorted(f for f in os.listdir(W) if f.startswith("hook-")))
if r.rc == 0 and not ran:
    ok("planted git hooks did not run (pre-commit, post-commit, pre-push)")
else:
    fail(f"hooks: exit {r.rc}, ran: {ran}")
for h in ("pre-commit", "post-commit", "pre-push"):
    os.remove(f"{CO}/.git/hooks/{h}")

# 4. A pushed commit rewritten (an amend): refused, nothing forced.
git("commit", "-q", "--amend", "-m", "rewritten", cwd=CO)
held = there()
r = pub("push")
if r.rc != 0 and there() == held and "does not descend" in r.out:
    ok("a rewritten history is refused, the remote unchanged")
else:
    fail(f"rewrite: exit {r.rc}: {r.out}")
g("reset", "-q", "--hard", held)

# 5. verify: says how many commits the remote lacks.
put("docs/d.txt", "d\n")
g("add", "docs/d.txt")
git("commit", "-q", "-m", "local", cwd=CO)
r = pub("verify")
if r.rc == 1 and "lacks 1 commit" in r.out:
    ok("verify finds a commit the remote lacks (exit 1)")
else:
    fail(f"verify: exit {r.rc}: {r.out}")
must(["python3", P, "push"], cwd=CO)

# 6. Several remotes: the one whose URL names the repository (--repo), not a name.
must(["git", "init", "-q", "--bare", f"{W}/fork.git"])
g("remote", "add", "fork", f"{W}/fork.git")
put("docs/f.txt", "f\n")
r = pub("--repo", f"file:{W}/remote.git", "commit", "-m", "to the sprint's repository", "--", "docs/f.txt")
if r.rc == 0 and there() == head() and not run(["git", "ls-remote", f"{W}/fork.git", "refs/heads/sprint"], cwd=CO).out.strip():
    ok("--repo pushes to the named repository only (the other remote untouched)")
else:
    fail(f"--repo: exit {r.rc}: {r.out}")
r = pub("--repo", "github.com/acme/shop", "verify")
if r.rc == 2 and "no remote of this checkout names github.com/acme/shop" in r.out:
    ok("a repository no remote names is refused (exit 2)")
else:
    fail(f"unknown --repo: exit {r.rc}: {r.out}")
g("config", "remote.origin.pushurl", f"{W}/fork.git")
r = pub("--repo", f"file:{W}/remote.git", "push")
if r.rc == 2 and "pushes to another repository" in r.out:
    ok("a push URL naming another repository is refused")
else:
    fail(f"pushurl: exit {r.rc}: {r.out}")
g("config", "--unset", "remote.origin.pushurl")
g("remote", "remove", "fork")

# 6b. Named paths: anything else staged is refused, nothing committed.
put("docs/g.txt", "g\n")
put("docs/h.txt", "h\n")
g("add", "docs/h.txt")
before = head()
r = pub("commit", "-m", "only g", "--", "docs/g.txt")
if r.rc == 2 and head() == before and "docs/h.txt" in r.out:
    ok("a stray staged file refuses a named-path commit")
else:
    fail(f"stray: exit {r.rc}: {r.out}")
g("reset", "-q")
g("add", "docs/g.txt", "docs/h.txt")
must(["python3", P, "commit", "--staged", "-m", "g and h"], cwd=CO)

# 6c. verify: 3 for another history.
git("commit", "-q", "--amend", "-m", "rewritten again", cwd=CO)
r = pub("verify")
if r.rc == 3:
    ok("verify: another history is exit 3")
else:
    fail(f"verify diverged: exit {r.rc}: {r.out}")
g("reset", "-q", "--hard", there())

# 6d. A merge is finished through publish.py (started with --no-commit --no-ff).
g("switch", "-q", "-c", "side")
put("docs/s.txt", "s\n")
g("add", "docs/s.txt")
git("commit", "-q", "-m", "side", cwd=CO)
g("switch", "-q", "sprint")
run(["git", "merge", "-q", "--no-commit", "--no-ff", "side"], cwd=CO)
r = pub("commit", "--staged", "-m", "merge side")
if r.rc == 0 and len(g("rev-list", "--parents", "-1", "HEAD").split()) == 3 and there() == head():
    ok("a merge started with --no-commit is committed and pushed by publish.py")
else:
    fail(f"merge: exit {r.rc}: {r.out}")

# 7. The workflow nodes themselves: their bash, as Archon runs it, with the pack's paths.
NODE_BASH = '''import sys, yaml
doc = yaml.safe_load(open(sys.argv[1]))
def walk(o):
    if isinstance(o, dict):
        if o.get("id") == sys.argv[2] and "bash" in o:
            return o["bash"]
        for v in o.values():
            r = walk(v)
            if r: return r
    elif isinstance(o, list):
        for v in o:
            r = walk(v)
            if r: return r
body = walk(doc)
# Archon single-quotes a small node output it substitutes into bash (variables.md, "Shell quoting").
repo = "'file:" + sys.argv[4] + "'"
print(body.replace("$PACK_DIR", sys.argv[3]).replace("$take.output.title", "'Sprint fake'").replace("$INPUTS.features", "'Sprint fake'")
      .replace("$take.output.repo", repo).replace("$INPUTS.repo", repo)
      # bdd-tests' result reads its loop's end (rc.6): a done round, as a delivered run has.
      .replace("$rounds.output.done", "'true'"))
'''


def node_bash(yaml_file, node, out, extra=None):
    """The node's bash, with $PACK_DIR and the claim's title (and `extra`'s references), written to `out`."""
    body = must(["python3", "-", yaml_file, node, PACK, f"{W}/remote.git"], input=NODE_BASH)
    for ref, value in sorted((extra or {}).items(), key=lambda kv: -len(kv[0])):
        body = body.replace(ref, value)
    write(out, body)


def subject():
    return g("log", "-1", "--format=%s")


put("docs/requirements/f.yaml", "x: 1\n")
os.makedirs(f"{CO}/docs/architecture", exist_ok=True)
node_bash(f"{PACK}/bdd-sprint-ship/bdd-sprint-ship.yaml", "freeze", f"{W}/commit_requirements.sh")
r = run(["bash", f"{W}/commit_requirements.sh"], cwd=CO, merge=True)
if r.rc == 0 and there() == head() and subject().startswith("requirements: Sprint fake"):
    ok("freeze (the order committed and frozen) commits and pushes")
else:
    fail(f"freeze: exit {r.rc}: {r.out.rstrip()}")
r = run(["bash", f"{W}/commit_requirements.sh"], cwd=CO, merge=True)
if r.rc == 0 and "nothing to commit" in r.out:
    ok("freeze run again commits nothing")
else:
    fail(f"freeze again: exit {r.rc}: {r.out.rstrip()}")
put("tests/a.spec.ts", "test\n")
# bdd-tests commits each author turn's tests (rc.19), since rc.23 S6 by the shared round's `commit`
# (round.py): its pick, then its commit with the gate's result as the block passes it; `result`
# after the loop commits nothing.
RART = f"{W}/round-art"
os.makedirs(RART)
RENV = {"ARTIFACTS_DIR": RART, "ARCHON_NODE_EXECUTION": json.dumps({"runId": "run-push"}), "PACK_DIR": PACK,
        "THIS_GATE": json.dumps({"verdict": "pass", "output": "pass", "save": False, "record": "", "paths": ""}),
        **{f"INPUTS_{k.upper()}": v for k, v in {"place": "tests", "own": "tests/", "upstream": "order", "gate": "tests",
                                                  "review": "tests", "policy": "tests", "whom": "owner", "bound": "3", "features": "f",
                                                  "base": g("rev-list", "--max-parents=0", "HEAD"),
                                                  "repo": "file:" + f"{W}/remote.git"}.items()}}
r = run(["python3", "-B", f"{PACK}/.shared/gates/round.py", "pick"], cwd=CO, extra_env=RENV)
r = run(["python3", "-B", f"{PACK}/.shared/gates/round.py", "commit"], cwd=CO, extra_env=RENV) if r.rc == 0 else r
if r.rc == 0 and there() == head() and subject() == "tests: round 1":
    ok("the round's commit commits and pushes an author turn's tests")
else:
    fail(f"the round's commit: exit {r.rc}: {r.out.rstrip()} {r.err.rstrip()[-600:]}")
held = head()
ROUND = {"$INPUTS.base": "'" + g("rev-list", "--max-parents=0", "HEAD") + "'"}
node_bash(f"{PACK}/bdd-tests/bdd-tests.yaml", "result", f"{W}/result.sh", ROUND)
r = run(["bash", f"{W}/result.sh"], cwd=CO, merge=True)
if r.rc == 0 and head() == held and there() == head() and '"outcome": "committed"' in r.out:
    ok("result after it commits nothing and passes")
else:
    fail(f"result: exit {r.rc}: {r.out.rstrip()}")
# bdd-deliver's author turn (rc.23 S7: rc.22's commit_round is the shared round's `commit`, place deliver):
# pick, the code writer's files, after, gate, commit, in the same checkout and the same run as the tests'
# turn above (in a ship bdd-tests and bdd-deliver are includes of one run). The delivery reads the order.
put("docs/order.yaml", "order: 1\nrevision: 1\nsprint: 2\nproduct: 1\nkind: coding\nfeatures: [f]\nbase: "
    + g("rev-list", "--max-parents=0", "HEAD") + "\nfiles: []\ndone: all\nreview: []\noperator: []\n")
r = pub("commit", "-m", "requirements: the order, frozen", "--", "docs/order.yaml")
if r.rc != 0 or there() != head():
    fail(f"the order's commit: exit {r.rc}: {r.out}")


def deliver_env(rid):
    return {"ARTIFACTS_DIR": RART, "ARCHON_NODE_EXECUTION": json.dumps({"runId": rid}), "PACK_DIR": PACK,
            **{f"INPUTS_{k.upper()}": v for k, v in {"place": "deliver", "upstream": "order", "review": "code", "policy": "deliver",
                                                      "whom": "ids", "bound": "6", "order": "docs/order.yaml",
                                                      "repo": "file:" + f"{W}/remote.git", "pull_request": "", "base": "", "since": "",
                                                      "mutate": ""}.items()}}


def deliver_turn(rid, writer):
    """One author turn of the delivery up to its commit: the outputs as the block passes them."""
    env, out = deliver_env(rid), {}
    for step in ("pick", "after", "gate", "commit"):
        extra = {"THIS_CODE": json.dumps({"summary": "built e"}), "THIS_WRITE": "", "THIS_APPLY": ""} if step == "after" else \
            {"THIS_GATE": json.dumps(out["gate"])} if step == "commit" else {}
        r = run(["python3", "-B", f"{PACK}/.shared/gates/round.py", step], cwd=CO, extra_env={**env, **extra})
        if r.rc:
            return out, f"{step}: exit {r.rc}: {r.err.rstrip()[-600:]}"
        out[step] = json.loads(r.out)
        if step == "pick":
            writer()
    return out, ""


turn, err = deliver_turn("run-push", lambda: put("src/e.txt", "e\n"))
if not err and there() == head() and subject() == "code: round 1" and turn["commit"]["committed"] \
        and g("show", "--name-only", "--format=", "HEAD") == "src/e.txt" and "turn: run-push deliver author1" in g("log", "-1", "--format=%B"):
    ok("bdd-deliver's author turn commits the writer's files as `code: round 1` and pushes them")
else:
    fail(f"the delivery's commit: {err} {turn.get('commit')} {subject()}")
# The same run's bdd-tests turn committed `turn: run-push tests author1` above: the delivery's own author turn 1
# is not that one, so its code writer runs (a turn found as recorded gets no writer).
if turn.get("pick", {}).get("writer") == "code":
    ok("the delivery's author turn 1 after bdd-tests' in the same run gets its code writer")
else:
    fail(f"the delivery's author turn 1 after bdd-tests' in the same run: pick gave writer {turn.get('pick', {}).get('writer')!r} "
         f"(resumed: the marker of bdd-tests' commit is taken for the delivery's own), want 'code'")
# A writer that committed by itself and did not push (another run: a fresh turn 1).
RART = f"{W}/round-art-2"
os.makedirs(RART)


def own_commit():
    put("src/f.txt", "f\n")
    g("add", "src/f.txt")
    git("commit", "-q", "-m", "the implementer committed and did not push", cwd=CO)


turn, err = deliver_turn("run-push-2", own_commit)
if not err and turn["commit"]["committed"] is True and subject() == "code: round 1" and there() == head() \
        and "src/f.txt" in g("show", "--name-only", "--format=", "HEAD").split() \
        and "the implementer committed and did not push" not in g("log", "--format=%s"):
    ok("a commit the writer made itself is taken back (A1): the pack's `code: round 1` holds its file and is pushed")
else:
    fail(f"the delivery's commit after a writer's commit: {err} {turn.get('commit')} {subject()}")

finish()
