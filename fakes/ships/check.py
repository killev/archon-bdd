#!/usr/bin/env python3
"""The two ships, model-free (plan step 8, E3): their own scripts on a scratch repository, and
Archon's dry run of both graphs on a copy of the pack whose agent nodes are bash nodes.

What must hold:
- taking the order (.shared/gates/order.py take): a whole order of this sprint is taken; another
  sprint's, another kind's, a file not as hashed or not carried, a base not in the history, a
  base under which the default branch changed an order file, an `unseal` naming no sealed file,
  or a hashed file the base's record seals (rc.23 D1) is refused; an `unseal` of a file only the
  base's record holds is taken; the default branch moving elsewhere is accepted (the base rule);
- the ships have no provision step (rc.20: the product's own provision runs in the rounds'
  rehearsal and the snapshot);
- bdd-tests' round: a finding on an example is asked at once, a finding on a test from the third
  round on; the owner's log of each feature is named; done only when the gates pass and nothing is
  open; a review not done is not a clean one;
- the amendment in bdd-tests: the tests in progress are the writer's, not the answer's: neither
  refused nor carried; bdd-tests' turns and bdd-deliver's are kept apart in one run of a ship (both
  on the shared round since rc.23 S7, one run id): after bdd-tests' turns and its answer are
  committed, the delivery's first author turn still gets its code writer, and an answer in the
  delivery its writer, logged once beside bdd-tests' answer;
- bdd-tests commits every round (rc.19), since rc.23 S6 by the shared round's script (round.py's
  steps as the block runs them) on a scratch product: the placeholder test removed in four ways
  (`rm`, `git rm`, `git mv`, `rm` then `git add -A tests`) ends in the same tests/ at HEAD, with no
  answer (author turn 1's commit, `result`) and with one (the answer's own turn, then author turn
  2); the answer's commit passes, holds the log and the order's files and no test (at rc.18 the
  round's tests stayed uncommitted, and `git rm` staged the deletion, so the amendment's commit
  refused it: S18-1), and carries its key (`bdd-round-amendment`); the review's range runs from the
  last round's commit; a commit run again commits nothing, and a turn pushes a commit left
  unpushed; `result` without a done round fails, and nothing after it runs; the writer's contract
  (contract.py alone, rc.22's); after the writer, a path changed, deleted or staged outside tests/
  stops the run, the same with and without an answer;
- an `unseal` file of the order is code for the history gate (no `requirements:` line needed);
- the delivery's validation reads the history from the ship's own base, the `unseal` files
  allowed; with a deploy target, the rehearsal of the ship's pull request follows it in a feature
  sprint as in a foundation (rc.17 L1), and both ships give bdd-deliver that pull request;
- the dry runs: both ships reach `merged` with the same steps in the same order, the foundation
  with no tests and no mutation, the feature sprint with bdd-tests before bdd-deliver; a delivery that ends without delivering (here: its report fails, as
  report.ts refuses rounds that are not done) never reaches the seal, the snapshot or the merge
  (E3: a resumed round that runs again and does not deliver fails the ship);
- the shape: the ships' steps after the delivery run only on its success.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import yaml

ROOT = os.environ["FAKE_ROOT"]
PACK = os.environ["PACK"]
FAKES = os.environ["FAKES"]
BUN = os.environ.get("BDD_BUN", "bun")
if os.path.isdir(BUN):
    BUN = os.path.join(BUN, "bin", "bun") if os.path.isfile(os.path.join(BUN, "bin", "bun")) else os.path.join(BUN, "bun")
GATES = os.path.join(PACK, ".shared", "gates")
PRELOAD = os.path.join(FAKES, "lib", "archon-script.preload.ts")
fails = 0


def check(cond, msg, detail=""):
    global fails
    if cond:
        print(f"ok   {msg}")
    else:
        fails += 1
        print(f"FAIL {msg}{': ' + str(detail)[:700] if detail else ''}")


GITCFG = os.path.join(ROOT, "gitconfig")
open(GITCFG, "w").write("[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")
GITENV = dict(os.environ, GIT_CONFIG_GLOBAL=GITCFG)


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True, env=GITENV).stdout.strip()


def write(repo, path, text):
    p = os.path.join(repo, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)


def sha(repo, path):
    return hashlib.sha256(open(os.path.join(repo, path), "rb").read()).hexdigest()


def py(repo, script, *args):
    p = subprocess.run([sys.executable, "-B", script, *args], cwd=repo, capture_output=True, text=True, env=GITENV, timeout=300)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def _state(cwd, artifacts):
    """The checkout's head and status and every artifact's content: what a run left."""
    import hashlib
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True).stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=cwd, capture_output=True, text=True).stdout
    files = {}
    for root, _, names in os.walk(artifacts):
        for n in names:
            f = os.path.join(root, n)
            files[os.path.relpath(f, artifacts)] = hashlib.sha256(open(f, "rb").read()).hexdigest()
    return head, status, files


def bun(name, cwd, artifacts, **inputs):
    """A loop-body script, run twice (E1, the twice rule): the second run must give the same
    result and leave the checkout and the artifacts as the first did."""
    first = _bun(name, cwd, artifacts, **inputs)
    before = _state(cwd, artifacts)
    second = _bun(name, cwd, artifacts, **inputs)
    after = _state(cwd, artifacts)
    check(first[:2] == second[:2] and before == after,
          f"twice {os.path.basename(name)}: a second run gives the same result and changes nothing",
          f"{first[:2]} / {second[:2]}; state same: {before == after}")
    return first


def _bun(name, cwd, artifacts, **inputs):
    env = {k: v for k, v in GITENV.items() if not k.startswith("INPUTS_")}
    env.update({f"INPUTS_{k.upper()}": v for k, v in inputs.items()})
    env.update(ARTIFACTS_DIR=artifacts, WORKFLOW_ID="run-ship-1", PACK_DIR=PACK)
    p = subprocess.run([BUN, "--preload", PRELOAD, name], cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    try:
        out = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else None
    except (ValueError, IndexError):
        out = None
    return p.returncode, out, p.stderr.strip()


# ------------------------------------------------------------------ taking the order
repo = os.path.join(ROOT, "repo")
os.makedirs(repo)
git(repo, "init", "-q")
write(repo, "README.md", "product\n")
write(repo, "docs/architecture/app.yaml", "version: 2\napp:\n  reset: [bash, ops/reset.sh]\n")
write(repo, "ops/reset.sh", "#!/bin/bash\necho reset\n")
write(repo, "docs/architecture/code.yaml", "lint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n")
write(repo, ".lintrc", "rules: recommended\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "base")
base = git(repo, "rev-parse", "HEAD")
# The sprint's files, as the ticket writes them into the checkout.
write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules: []\n")
write(repo, "docs/architecture/data.yaml", "area: data\ndecisions: []\n")
FILES = ["docs/architecture/data.yaml", "docs/requirements/counter.yaml"]


def order(**over):
    o = {"order": 1, "revision": 1, "sprint": 6, "product": 1, "kind": "coding", "features": ["counter"], "base": base,
         "files": [{"path": p, "sha256": sha(repo, p)} for p in FILES], "done": "all", "review": [], "operator": []}
    o.update(over)
    write(repo, "docs/order.yaml", yaml.safe_dump(o, sort_keys=False))
    return o


TAKE = os.path.join(GATES, "order.py")
ARGS = ["take", "--sprint", "6", "--product", "1", "--kind", "coding", "--feature", "counter"]
order()
rc, out, err = py(repo, TAKE, *ARGS)
got = json.loads(out) if rc == 0 else {}
check(rc == 0 and got.get("base") == base and got.get("revision") == 1 and got.get("unseal") == [] and got.get("files") == 2,
      "a whole order of this sprint is taken: its base, revision, files", (rc, out, err))
for what, over, args, word in [
        ("another sprint's order", {"sprint": 7}, ARGS, "sprint"),
        ("another kind's order", {"kind": "foundation", "features": [], "done": "foundation"}, ARGS, "kind"),
        ("a feature list that is not the ticket's", {"features": ["other"]}, ARGS, "features"),
        ("a base that is no commit", {"base": "f" * 40}, ARGS, "no commit")]:
    order(**over)
    rc, out, err = py(repo, TAKE, *args)
    check(rc == 1 and word in err, f"{what} is refused", (rc, err))
o = order()
write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules: [changed]\n")
rc, out, err = py(repo, TAKE, *ARGS)
check(rc == 1 and "not the file the order hashed" in err, "a file the ticket carries otherwise than the order hashed is refused", (rc, err))
write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules: []\n")
os.remove(os.path.join(repo, "docs/architecture/data.yaml"))
rc, out, err = py(repo, TAKE, *ARGS)
check(rc == 1 and "did not carry it" in err, "a file the order lists and the ticket did not carry is refused", (rc, err))
write(repo, "docs/architecture/data.yaml", "area: data\ndecisions: []\n")
order(files=[{"path": p, "sha256": sha(repo, p)} for p in FILES] + [{"path": "ops/other.sh", "unseal": "A3"}])
rc, out, err = py(repo, TAKE, *ARGS)
check(rc == 1 and "no sealed file" in err, "an `unseal` entry naming no sealed file is refused", (rc, err))
order(files=[{"path": p, "sha256": sha(repo, p)} for p in FILES] + [{"path": "ops/reset.sh", "unseal": "A3"}])
rc, out, err = py(repo, TAKE, *ARGS)
check(rc == 0 and json.loads(out)["unseal"] == ["ops/reset.sh"], "an `unseal` entry naming a sealed file is taken, and named", (rc, out, err))
rc, out, err = py(repo, TAKE, "unseals")
check(rc == 0 and json.loads(out) == ["ops/reset.sh"], "`order.py unseals` lists what the ship seals again", (rc, out, err))
order(files=[{"path": p, "sha256": sha(repo, p)} for p in FILES] + [{"path": ".lintrc", "unseal": "A3"}])
rc, out, err = py(repo, TAKE, *ARGS)
check(rc == 0 and json.loads(out)["unseal"] == [".lintrc"], "an `unseal` entry naming a lint configuration file (sealed with the foundation since rc.22) is taken", (rc, out, err))
# rc.23 D1: a file the base's record seals stays sealed, also once app.yaml no longer names it.
held_repo = os.path.join(ROOT, "repo-held")
os.makedirs(held_repo)
git(held_repo, "init", "-q")
write(held_repo, "docs/architecture/app.yaml", "version: 2\napp:\n  reset: [bash, ops/reset.sh]\n")
write(held_repo, "ops/reset.sh", "#!/bin/bash\necho reset\n")
write(held_repo, "ops/old.sh", "#!/bin/bash\necho old\n")  # named by an earlier app.yaml, sealed then
write(held_repo, "docs/pack/frozen.json", json.dumps({p: sha(held_repo, p) for p in
                                                      ("docs/architecture/app.yaml", "ops/reset.sh", "ops/old.sh")}) + "\n")
git(held_repo, "add", "-A")
git(held_repo, "commit", "-qm", "base, sealed")
held_base = git(held_repo, "rev-parse", "HEAD")
write(held_repo, "docs/requirements/counter.yaml", "feature: counter\nrules: []\n")


def held_order(extra):
    o = {"order": 1, "revision": 1, "sprint": 6, "product": 1, "kind": "coding", "features": ["counter"], "base": held_base,
         "files": [{"path": "docs/requirements/counter.yaml", "sha256": sha(held_repo, "docs/requirements/counter.yaml")}, *extra],
         "done": "all", "review": [], "operator": []}
    write(held_repo, "docs/order.yaml", yaml.safe_dump(o, sort_keys=False))


write(held_repo, "ops/old.sh", "#!/bin/bash\necho changed\n")
held_order([{"path": "ops/old.sh", "sha256": sha(held_repo, "ops/old.sh")}])
rc, out, err = py(held_repo, TAKE, *ARGS)
check(rc == 1 and "ops/old.sh: sealed (the base's docs/pack/frozen.json holds it)" in err,
      "a hashed entry for a file the base's record seals (no longer named by app.yaml) is refused", (rc, err))
git(held_repo, "checkout", "-q", "--", "ops/old.sh")
held_order([{"path": "ops/old.sh", "unseal": "A3"}])
rc, out, err = py(held_repo, TAKE, *ARGS)
check(rc == 0 and json.loads(out)["unseal"] == ["ops/old.sh"],
      "an `unseal` entry for a file only the base's record holds is taken", (rc, out, err))
# The base rule: the default branch moved after the order was gathered; the ticket's files are
# written over its tip.
def tip(path, text, msg):
    git(repo, "reset", "-q", "--hard")
    git(repo, "clean", "-qfd")
    write(repo, path, text)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", msg)
    write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules: []\n")
    write(repo, "docs/architecture/data.yaml", "area: data\ndecisions: []\n")
    order()


tip("NOTES.md", "elsewhere\n", "the default branch moved elsewhere")
rc, out, err = py(repo, TAKE, *ARGS)
check(rc == 0 and json.loads(out)["base"] == base and json.loads(out)["head"] != base,
      "the default branch moved, but under no file of the order: taken", (rc, out, err))
tip("docs/architecture/data.yaml", "area: data\ndecisions: [moved]\n", "the default branch changed an order file")
rc, out, err = py(repo, TAKE, *ARGS)
check(rc == 1 and "changed files of the order after it was gathered" in err and "docs/architecture/data.yaml" in err
      and "start bdd-sprint-requirements by hand" in err and "`redo=architecture`" in err and "`reset=true`" in err,
      "the default branch changed a file of the order after its base: refused, naming the way out (the requirements "
      "workflow started by hand with redo or reset)", (rc, err))
git(repo, "reset", "-q", "--hard", base)
git(repo, "clean", "-qfd")

# ------------------------------------------------------------------ no provision step (rc.20)
for name in ("bdd-foundation-ship", "bdd-sprint-ship"):
    ids = [n["id"] for n in yaml.safe_load(open(os.path.join(PACK, name, f"{name}.yaml")))["nodes"]]
    check("provision" not in ids and "deploy_note" not in ids and not os.path.exists(os.path.join(PACK, ".shared", "deploy", "ship_provision.py")),
          f"{name} has no provision step and no provision note: the product's own provision runs in the rehearsal and the snapshot", ids)

# ------------------------------------------------------------------ bdd-tests' round
art = os.path.join(ROOT, "art")
os.makedirs(art)
write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules:\n  - id: R1\n  - id: R2\n")
write(repo, "docs/requirements/history.yaml", "feature: history\nrules:\n  - id: R5\n")
RJ, WJ, GT = (os.path.join(art, n) for n in ("review.json", "replies.json", "gate.txt"))


def tround(n, verdict, findings, replies=(), reviewed=True, gate=""):
    json.dump({"reviewed": reviewed, "not_reviewed_reason": "" if reviewed else "x", "findings": list(findings)}, open(RJ, "w"))
    json.dump({"replies": list(replies), "summary": "s"}, open(WJ, "w"))
    open(GT, "w").write(gate)
    args = [os.path.join(GATES, "tests_round.py"), "--round", str(n), "--verdict", verdict,
            "--features", "counter,history", "--review", RJ, "--replies", WJ, "--gate", GT]
    rc, out, err = py(repo, *args)
    rc2, out2, _ = py(repo, *args)  # E1, the twice rule: the round's decision does not move
    if (rc, out) != (rc2, out2):
        check(False, f"twice tests_round.py round {n}", f"{out} / {out2}")
    return json.loads(out) if rc == 0 else {"error": err}


T1 = {"id": "T1", "kind": "test", "example_id": "R1.a", "example": "then", "test": "line", "what": "too loose"}
T2 = {"id": "T2", "kind": "example", "example_id": "R5.b", "example": "then", "test": "", "what": "no test can check it"}
r = tround(1, "pass", [])
check(r.get("done") is True and r.get("ask") is False, "no finding and the gates pass: done", r)
r = tround(1, "fail", [])
check(r.get("done") is False and r.get("ask") is False, "the gates fail: another round, nobody asked", r)
r = tround(1, "pass", [T1], replies=[{"id": "T1", "done": "declined", "why": "it checks the then"}])
check(r.get("done") is False and r.get("ask") is False and r.get("open_count") == 1,
      "a finding on a test in round 1: the writer's next round, the owner not asked", r)
r = tround(1, "pass", [T1, T2], gate="reference: [R5.b] fails on the reference: the source shows 3\n")
asks = json.loads(r.get("asks", "[]"))
check(r.get("ask") is True and "T2" in r.get("questions", "") and "T1" not in r.get("questions", "")
      and asks == [{"role": "owner", "ids": ["history/R5.b"], "question": asks[0]["question"] if asks else ""}]
      and "on the source" in r.get("questions", ""),
      "a finding on an example goes to the owner at once, with what the gates saw on the source; its feature's log is named", r)
r = tround(3, "pass", [T1], replies=[{"id": "T1", "done": "declined", "why": "it checks the then"}])
check(r.get("ask") is True and "the writer declined it: it checks the then" in r.get("questions", ""),
      "from the third round on, every open finding goes to the owner, with the writer's word on it", r)
r = tround(1, "pass", [], reviewed=False)
check(r.get("done") is False and r.get("open_count") == 1, "a review not done is not a clean one", r)

# ------------------------------------------------------------------ the amendment in bdd-tests
git(repo, "add", "-A")
git(repo, "commit", "-qm", "requirements")
o = {"order": 1, "revision": 1, "sprint": 6, "product": 1, "kind": "coding", "features": ["counter", "history"], "base": base,
     "files": [{"path": p, "sha256": sha(repo, p)} for p in ("docs/requirements/counter.yaml", "docs/requirements/history.yaml")],
     "done": "all", "review": [], "operator": []}
write(repo, "docs/order.yaml", yaml.safe_dump(o, sort_keys=False))
git(repo, "add", "-A")
git(repo, "commit", "-qm", "the order")
write(repo, "tests/counter.spec.ts", "// the writer's test in progress\n")
write(repo, "docs/requirements/history.yaml", "feature: history\nrules:\n  - id: R5\n    by: owner\n")
rc, out, err = py(repo, os.path.join(GATES, "amend.py"), "order", "--round", "2", "--stage", "tests")
got = json.loads(out) if rc == 0 else {}
check(rc == 0 and got.get("amended") is True and not any(p.startswith("tests/") for p in got.get("paths", []))
      and "docs/requirements/history.yaml" in got.get("paths", []),
      "bdd-tests' amendment carries the order's changed file, never the tests in progress", (rc, out, err))
rc, out, err = py(repo, os.path.join(GATES, "amend.py"), "check", "--kind", "coding", "--round", "2", "--stage", "tests")
check("outside the order" not in err and not os.path.isfile(os.path.join(repo, "tests", "changes.md")),
      "bdd-tests' amendment check does not refuse the tests in progress, and writes no `requirements:` line before code", (rc, err[-400:]))
git(repo, "checkout", "-q", "--", ".")
git(repo, "clean", "-qfd")
# The answer's record in bdd-tests and in bdd-deliver (rc.22's amend-record.ts keys) is the shared round's
# since rc.23 S6 and S7: the two places kept apart in one run are checked after bdd-tests' rounds below.

# ------------------------------------------------------------------ the history gate and `unseal`
probe = ("import os, sys; sys.path.insert(0, sys.argv[1]); os.chdir(sys.argv[2]); import tests; "
         "print(sorted(tests.unsealed_by_order()))")
write(repo, "docs/order.yaml", yaml.safe_dump({**o, "files": o["files"] + [{"path": "ops/reset.sh", "unseal": "A3"}]}, sort_keys=False))
p = subprocess.run([sys.executable, "-B", "-c", probe, GATES, repo], capture_output=True, text=True, env=GITENV)
check(p.returncode == 0 and p.stdout.strip() == "['ops/reset.sh']",
      "the history gate counts the order's `unseal` files as code (no `requirements:` line for them)", (p.stdout, p.stderr[-300:]))

# ------------------------------------------------------------------ an answer opens a sealed file; the seal seals it again
U = os.path.join(ROOT, "unseal")
os.makedirs(U)
git(U, "init", "-q")
write(U, "docs/architecture/app.yaml", "version: 2\napp:\n  reset: [bash, ops/reset.sh]\n")
write(U, "ops/reset.sh", "#!/bin/bash\necho reset\n")
write(U, "docs/architecture/data.yaml", "area: data\ndecisions: []\n")
git(U, "add", "-A")
git(U, "commit", "-qm", "the foundation, sealed")
ubase = git(U, "rev-parse", "HEAD")
BARE = os.path.join(ROOT, "unseal.git")
subprocess.run(["git", "init", "-q", "--bare", "-b", "main", BARE], check=True, env=GITENV)
git(U, "remote", "add", "origin", BARE)
git(U, "push", "-q", "origin", "HEAD:main")
write(U, "docs/architecture/data.yaml", "area: data\ndecisions:\n  - id: A3\n    decision: the history is kept per day\n")
rc, out, err = py(U, os.path.join(GATES, "frozen.py"), "record")
check(rc == 0, "the scratch product's frozen record", (rc, out, err))
uorder = {"order": 1, "revision": 1, "sprint": 6, "product": 1, "kind": "coding", "features": ["counter"], "base": ubase,
          "files": [{"path": "docs/architecture/data.yaml", "sha256": sha(U, "docs/architecture/data.yaml")}],
          "done": "all", "review": [], "operator": []}
write(U, "docs/order.yaml", yaml.safe_dump(uorder, sort_keys=False))
git(U, "add", "-A")
git(U, "commit", "-qm", "requirements: the order, frozen")
git(U, "push", "-q", "origin", "HEAD:main")
AMEND = os.path.join(GATES, "amend.py")
UNSEAL_YAML = "docs/architecture/interview/unseal.yaml"


def answer_entry(entries):
    write(U, UNSEAL_YAML, yaml.safe_dump(entries, sort_keys=False))


for what, entries, args, word in [
        ("a file that is not sealed", [{"path": "ops/other.sh", "decision": "A3", "why": "the answer"}], [], "no sealed file"),
        ("a decision this sprint did not add or change", [{"path": "ops/reset.sh", "decision": "A1", "why": "the answer"}], [],
         "no decision this sprint adds or changes"),
        ("an entry with no reason", [{"path": "ops/reset.sh", "decision": "A3"}], [], "each entry has path, decision and why"),
        ("an answer in bdd-tests (answers there are on examples)", [{"path": "ops/reset.sh", "decision": "A3", "why": "w"}],
         ["--stage", "tests"], "only an answer in a feature sprint's delivery")]:
    answer_entry(entries)
    rc, out, err = py(U, AMEND, "check", "--kind", "coding", "--round", "2", *args)
    check(rc == 1 and word in err, f"an answer opening {what} is refused", (rc, err[-400:]))
answer_entry([{"path": "ops/reset.sh", "decision": "A3", "why": "the architect: the reset empties the history too"}])
rc, out, err = py(U, AMEND, "check", "--kind", "coding", "--round", "2")
check("refused" not in err and "outside the order" not in err,
      "an answer opening a sealed file for this sprint's decision, with its reason, passes the amendment's check", (rc, err[-400:]))
rc, out, err = py(U, AMEND, "order", "--round", "2")
new = yaml.safe_load(open(os.path.join(U, "docs/order.yaml"))) if rc == 0 else {}
entries = {f["path"]: f for f in new.get("files", [])}
check(rc == 0 and entries.get("ops/reset.sh") == {"path": "ops/reset.sh", "unseal": "A3"} and "sha256" in entries.get(UNSEAL_YAML, {})
      and new.get("revision") == 2 and "ops/reset.sh" not in json.loads(out)["paths"],
      "the order written again lists the opened file as `unseal` (revision 2); the file itself is not the answer's", (rc, out, err[-300:]))
# The amendment's check records the frozen set again once its gates pass (here the scratch
# product has no gates to pass: the record is written as that step writes it).
rc, out, err = py(U, os.path.join(GATES, "frozen.py"), "record")
git(U, "add", "-A")
git(U, "commit", "-qm", "clarification", "-m", "bdd-deliver-amendment: run-ship-1:round-1")
git(U, "push", "-q", "origin", "HEAD:main")
rc, out, err = py(U, os.path.join(GATES, "order.py"), "unseals")
check(rc == 0 and json.loads(out) == ["ops/reset.sh"], "the ship's seal finds the file the answer opened", (rc, out, err))
write(U, "ops/reset.sh", "#!/bin/bash\necho reset\necho the history too\n")
git(U, "add", "-A")
git(U, "commit", "-qm", "the writer changes the opened file")
git(U, "push", "-q", "origin", "HEAD:main")
rc, out, err = py(U, os.path.join(GATES, "frozen.py"), "check", "--allow", "ops/reset.sh")
rc0, out0, err0 = py(U, os.path.join(GATES, "frozen.py"), "check")
check(rc == 0 and rc0 == 1, "during the delivery the opened file may differ from the frozen record (--allow), and only so", (rc, out, rc0, out0))
ship = yaml.safe_load(open(os.path.join(PACK, "bdd-sprint-ship", "bdd-sprint-ship.yaml")))
seal = next(n for n in ship["nodes"] if n["id"] == "seal")["bash"]
seal_bad = seal.replace("$PACK_DIR", PACK).replace("$take.output.repo", f"'file:{ROOT}/no-such-remote.git'")
seal = seal.replace("$PACK_DIR", PACK).replace("$take.output.repo", f"'file:{BARE}'")
# The fakes' rule after 3b: a step that fails in the middle (here its push) must not write what makes
# its own next run refuse. The seal fails once, then runs again and passes below.
p0 = subprocess.run(["bash", "-c", seal_bad], cwd=U, capture_output=True, text=True, env=GITENV, timeout=120)
check(p0.returncode != 0, "the seal fails when its push fails", (p0.returncode, p0.stdout[-200:], p0.stderr[-200:]))
p = subprocess.run(["bash", "-c", seal], cwd=U, capture_output=True, text=True, env=GITENV, timeout=120)
rc, out, err = py(U, os.path.join(GATES, "frozen.py"), "check")
pushed = subprocess.run(["git", "--git-dir", BARE, "rev-parse", "main"], capture_output=True, text=True).stdout.strip()
check(p.returncode == 0 and '"sealed": true' in p.stdout.replace("True", "true") and rc == 0 and pushed == git(U, "rev-parse", "HEAD")
      and git(U, "log", "-1", "--format=%s").startswith("seal:"),
      "the feature ship's seal, run again after a failed push, seals the opened file: the frozen record holds it as delivered, committed and pushed",
      (p.returncode, p.stdout[-300:], p.stderr[-300:], rc, out))

# ------------------------------------------------------------------ one base: the ship's, through to the validation
STAND = os.path.join(ROOT, "standin")
shutil.copytree(os.path.join(PACK, ".shared"), os.path.join(STAND, ".shared"),
                ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
open(os.path.join(STAND, ".shared", "gates", "validate.sh"), "w").write(
    '#!/usr/bin/env bash\necho "validate.sh $*" >> "$STANDIN_LOG"\nexit 0\n')
LOG = os.path.join(ROOT, "validate.log")
write(U, "docs/order.yaml", yaml.safe_dump({**new, "base": ubase}, sort_keys=False))
shipbase = git(U, "rev-parse", "HEAD~1")


def standin_check(*extra):
    open(LOG, "w").close()
    p = subprocess.run([sys.executable, "-B", os.path.join(STAND, ".shared", "gates", "deliver_check.py"), "--order", "docs/order.yaml",
                        "--out", os.path.join(ROOT, "v.txt"), *extra], cwd=U, capture_output=True, text=True,
                       env=dict(GITENV, STANDIN_LOG=LOG), timeout=120)
    return p.returncode, open(LOG).read().strip()


rc, logged = standin_check("--base", shipbase)
check(rc == 0 and logged == f"validate.sh all --base {shipbase} --allow ops/reset.sh",
      "the validation reads the history from the ship's own base, with the opened file allowed", (rc, logged))
rc, logged = standin_check()
check(rc == 0 and logged == f"validate.sh all --base {ubase} --allow ops/reset.sh", "with no base given, the order's", (rc, logged))
# A feature sprint whose architecture names a deploy target (rc.17 L1): the stand-in validation is
# followed by the rehearsal of the ship's pull request, as a foundation's is.
open(os.path.join(STAND, ".shared", "deploy", "snapshot.py"), "w").write(
    'import os, sys\nopen(os.environ["STANDIN_LOG"], "a").write("snapshot.py " + " ".join(sys.argv[1:]) + "\\n")\n'
    'print(\'{"verdict": "pass", "class": "", "reason": ""}\')\n')
app_before = open(os.path.join(U, "docs/architecture/app.yaml")).read()
write(U, "docs/architecture/app.yaml", app_before + "deploy:\n  deploy: [bash, ops/deploy/deploy.sh]\n  files: [host.json]\n")
rc, logged = standin_check("--base", shipbase, "--repo", "github.com/acme/unseal", "--pr", "5")
check(rc == 0 and logged.splitlines() == [f"validate.sh all --base {shipbase} --allow ops/reset.sh",
                                          'snapshot.py rehearse --repo github.com/acme/unseal --pr 5 --mode all --unsealed ["ops/reset.sh"]'],
      "a feature sprint with a deploy target: its validation, then the rehearsal of the ship's pull request", (rc, logged))
write(U, "docs/architecture/app.yaml", app_before)
for name in ("bdd-foundation-ship", "bdd-sprint-ship"):
    wf = yaml.safe_load(open(os.path.join(PACK, name, f"{name}.yaml")))
    d = next(n for n in wf["nodes"] if n["id"] == "deliver")
    check(d["with"].get("pull_request") == "$open_pr.output.number" and d["with"].get("repo") == "$take.output.repo",
          f"{name} gives bdd-deliver the repository and the pull request the rehearsal needs", d["with"])
# rc.23 S7: the validation is the shared round's `validate` node; bdd-deliver gives the block its `base`.
deliver_wf = yaml.safe_load(open(os.path.join(PACK, "bdd-deliver", "bdd-deliver.yaml")))
round_wf = yaml.safe_load(open(os.path.join(PACK, "bdd-round", "bdd-round.yaml")))
vbody = next(n for n in round_wf["nodes"] if n["id"] == "validate")["bash"]
inc = next(n for n in deliver_wf["nodes"][0]["loop_group"]["nodes"] if n["id"] == "round")
check("base=$INPUTS.base" in vbody and '--base "$base"' in vbody and inc.get("include") == "bdd-round"
      and inc["with"].get("base") == "$INPUTS.base",
      "bdd-deliver's validation passes its `base` on (bdd-deliver to the block, the block's validate to deliver_check.py)",
      (vbody[-300:], inc.get("with")))
for name in ("bdd-foundation-ship", "bdd-sprint-ship"):
    wf = yaml.safe_load(open(os.path.join(PACK, name, f"{name}.yaml")))
    d = next(n for n in wf["nodes"] if n["id"] == "deliver")
    check(d["with"].get("base") == "$take.output.base", f"{name} gives bdd-deliver the base it took the order on", d["with"])

# ------------------------------------------------------------------ a published sprint gathered again: the revision
R = os.path.join(ROOT, "republish")
os.makedirs(R)
git(R, "init", "-q")
write(R, "README.md", "x\n")
git(R, "add", "-A")
git(R, "commit", "-qm", "base")
write(R, "docs/requirements/counter.yaml", "feature: counter\nrules: []\n")
OUT, PREV = os.path.join(ROOT, "o.yaml"), os.path.join(ROOT, "prev.yaml")
WARGS = ["write", "--sprint", "6", "--product", "1", "--kind", "coding", "--feature", "counter", "--out", OUT]
rc, out, err = py(R, os.path.join(GATES, "order.py"), *WARGS)
first = open(OUT).read() if rc == 0 else ""
shutil.copy(OUT, PREV)
rc2, out2, err2 = py(R, os.path.join(GATES, "order.py"), *WARGS, "--previous", PREV)
check(rc == 0 and rc2 == 0 and json.loads(out)["revision"] == 1 and json.loads(out2)["revision"] == 1 and open(OUT).read() == first,
      "a publish run again over the same order writes it the same, revision 1 (a resumed run)", (out, out2, err, err2))
write(R, "docs/requirements/counter.yaml", "feature: counter\nrules: [gathered again]\n")
rc, out, err = py(R, os.path.join(GATES, "order.py"), *WARGS, "--previous", PREV)
check(rc == 0 and json.loads(out)["revision"] == 2 and yaml.safe_load(open(OUT))["revision"] == 2,
      "gathered again with something changed: the order republished with revision 2", (rc, out, err))
shutil.copy(OUT, PREV)
rc, out, err = py(R, os.path.join(GATES, "order.py"), *WARGS, "--previous", PREV)
check(rc == 0 and json.loads(out)["revision"] == 2, "and that publish run again stays at revision 2", (rc, out, err))
yaml.safe_dump({**yaml.safe_load(open(PREV)), "sprint": 9, "revision": 7}, open(PREV, "w"))
rc, out, err = py(R, os.path.join(GATES, "order.py"), *WARGS, "--previous", PREV)
check(rc == 0 and json.loads(out)["revision"] == 1, "another sprint's order is no previous one", (rc, out, err))

# ------------------------------------------------------------------ bdd-tests commits every round (rc.19)
# Since rc.23 S6 the rounds are the shared round's: round.py's steps (pick, after, gate, commit, decide)
# run as the block runs them, on a scratch product with a bare remote as GitHub, a pack copy whose
# validate.sh is a stand-in (the gates pass), and a function standing for the writer; `result`'s own
# bash after the loop. Archon single-quotes a node output it substitutes into bash.
import shlex  # noqa: E402

TESTS_YAML = yaml.safe_load(open(os.path.join(PACK, "bdd-tests", "bdd-tests.yaml")))


def tests_node(node_id):
    nodes = list(TESTS_YAML["nodes"]) + list(TESTS_YAML["nodes"][0]["loop_group"]["nodes"])
    return next(n for n in nodes if n["id"] == node_id)


def run_node(cwd, node_id, art, values):
    """A bdd-tests node's bash with the engine's references replaced by `values` (quoted)."""
    body = tests_node(node_id)["bash"].replace("$PACK_DIR", PACK)
    for ref in sorted(values, key=len, reverse=True):
        body = body.replace(ref, shlex.quote(values[ref]))
    env = dict(GITENV, ARTIFACTS_DIR=art)
    p = subprocess.run(["bash", "-c", body], cwd=cwd, capture_output=True, text=True, env=env, timeout=120)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


SPEC = "import { test } from '@playwright/test';\ntest('R1.a: the counter starts at 0', async () => {});\n"
REQ = ("feature: counter\nrules:\n  - id: R1\n    rule: the counter counts\n    examples:\n"
       "      - id: R1.a\n        given: a new counter\n        when: it is opened\n        then: it shows 0\n")


def tests_product(name):
    """A product whose placeholder test is committed, with its order; the remote holds it."""
    d = os.path.join(ROOT, "tw", name)
    bare = d + ".git"
    os.makedirs(d)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True, env=GITENV)
    git(d, "init", "-q")
    write(d, "README.md", "product\n")
    write(d, "tests/foundation.spec.ts", "// the foundation's placeholder test\n")
    write(d, "tests/run.sh", "#!/bin/bash\nexit 0\n")
    write(d, "docs/requirements/counter.yaml", REQ)
    git(d, "add", "-A")
    git(d, "commit", "-qm", "the foundation")
    b = git(d, "rev-parse", "HEAD")
    write(d, "docs/order.yaml", yaml.safe_dump(
        {"order": 1, "revision": 1, "sprint": 6, "product": 1, "kind": "coding", "features": ["counter"], "base": b,
         "files": [{"path": "docs/requirements/counter.yaml", "sha256": sha(d, "docs/requirements/counter.yaml")}],
         "done": "all", "review": [], "operator": []}, sort_keys=False))
    git(d, "add", "-A")
    git(d, "commit", "-qm", "requirements: the order, frozen")
    git(d, "remote", "add", "origin", bare)
    git(d, "switch", "-q", "-c", "sprint")
    git(d, "push", "-q", "origin", "HEAD:refs/heads/sprint")
    art = os.path.join(ROOT, "tw", name + ".art")
    os.makedirs(art)
    return d, bare, b, art


def the_writer(d, way):
    """The test writer: the placeholder removed, the sprint's test added, in one of four ways."""
    if way == "rm":
        os.remove(os.path.join(d, "tests/foundation.spec.ts"))
    elif way == "git rm":
        git(d, "rm", "-q", "tests/foundation.spec.ts")
    elif way == "git mv":
        git(d, "mv", "tests/foundation.spec.ts", "tests/counter.spec.ts")
    elif way == "rm, git add -A tests":
        os.remove(os.path.join(d, "tests/foundation.spec.ts"))
    write(d, "tests/counter.spec.ts", SPEC)
    if way == "rm, git add -A tests":
        git(d, "add", "-A", "tests")


def remote_head(bare):
    return subprocess.run(["git", "--git-dir", bare, "rev-parse", "refs/heads/sprint"], capture_output=True, text=True).stdout.strip()


def clean(d):
    return git(d, "status", "--porcelain", "--untracked-files=all") == ""


# The pack as the round sees it here: .shared with a stand-in validate.sh, and the round's texts.
STAND_A = os.path.join(ROOT, "tw-standin")
shutil.copytree(os.path.join(PACK, ".shared"), os.path.join(STAND_A, ".shared"), ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
shutil.copytree(os.path.join(PACK, "bdd-round", "texts"), os.path.join(STAND_A, "bdd-round", "texts"))
open(os.path.join(STAND_A, ".shared", "gates", "validate.sh"), "w").write("#!/usr/bin/env bash\necho \"stand-in gates: $*\"\nexit 0\n")
REPLY0 = {"replies": [], "unchecked": [], "blocked": [], "upward": [], "rewritten": [], "unmarked": [], "questions": "",
          "ask": False, "summary": "s"}
CLEAN = {"reviewed": True, "not_reviewed_reason": "", "findings": []}
EXAMPLE = {"reviewed": True, "not_reviewed_reason": "",
           "findings": [{"id": "T1", "kind": "example", "example_id": "R1.a", "example": "it shows 0", "test": "", "what": "how large?"}]}


class Rounds:
    """bdd-tests' loop on the shared round, node by node: the engine's outputs passed as the block passes them."""

    def __init__(self, d, bare, b, art):
        self.d, self.art, self.prev_ask, self.prev_decide = d, art, "", ""
        self.env = {**GITENV, "ARTIFACTS_DIR": art, "ARCHON_NODE_EXECUTION": json.dumps({"runId": "run-ship-1"}), "PACK_DIR": STAND_A,
                    **{f"INPUTS_{k.upper()}": v for k, v in {
                        "place": "tests", "own": "tests/", "upstream": "order", "gate": "tests", "review": "tests", "policy": "tests",
                        "whom": "owner", "bound": "3", "features": "counter", "base": b, "repo": f"file:{bare}"}.items()}}

    def step(self, node, **env):
        p = subprocess.run([sys.executable, "-B", os.path.join(STAND_A, ".shared", "gates", "round.py"), node], cwd=self.d,
                           capture_output=True, text=True, env={**self.env, **env}, timeout=120)
        return (json.loads(p.stdout) if p.returncode == 0 else None), p.stderr

    def turn(self, writer, review=CLEAN, until=None):
        """One iteration; `until` stops it after that node (its output kept), as a stop would."""
        it = {}
        it["pick"], err = self.step("pick", PREV_ASK=self.prev_ask, PREV_DECIDE=self.prev_decide)
        if it["pick"] is None or until == "pick":
            return {**it, "err": err}
        got = writer(it["pick"]) if it["pick"]["writer"] != "none" else None
        reply = json.dumps({**REPLY0, **(got if isinstance(got, dict) else {})})
        w = {"THIS_WRITE": reply, "THIS_APPLY": ""} if it["pick"]["writer"] == "write" else \
            {"THIS_WRITE": "", "THIS_APPLY": reply} if it["pick"]["writer"] == "apply" else {"THIS_WRITE": "", "THIS_APPLY": ""}
        for node, env in (("after", w), ("gate", {}), ("commit", {}), ("decide", {})):
            if node in ("commit", "decide"):
                env = {"THIS_GATE": json.dumps(it["gate"])}
            if node == "decide":
                env["THIS_REVIEW_TESTS"] = json.dumps(review) if it["commit"]["review"] == "tests" else ""
            it[node], err = self.step(node, **env)
            if it[node] is None or until == node:
                return {**it, "err": err}
        self.prev_decide = json.dumps(it["decide"])
        self.prev_ask = ""
        return it


def first_round(d, bare, b, art, way, review=CLEAN):
    r = Rounds(d, bare, b, art)
    it = r.turn(lambda pk: the_writer(d, way), review)
    return r, it


TREES, AMEND_COMMITS = {"1": {}, "2": {}}, {}
WAYS = ("rm", "git rm", "git mv", "rm, git add -A tests")
DONE = {"$INPUTS.repo": "", "$INPUTS.base": "", "$rounds.output.done": "true"}
for way in WAYS:
    # Path 1: no answer. Author turn 1's commit, then `result`.
    d, bare, b, art = tests_product(f"p1-{way.replace(' ', '_').replace(',', '')}")
    r, it = first_round(d, bare, b, art, way)
    c1 = it.get("commit") or {}
    check(it.get("decide", {}).get("done") is True and c1.get("committed") is True and "Round 1: review every test." in c1.get("review_prompt", "")
          and git(d, "log", "-1", "--format=%s") == "tests: round 1" and remote_head(bare) == c1.get("head") and clean(d),
          f"path 1, {way}: author turn 1's tests committed and pushed; the review is told round 1; the checkout equals HEAD", (it, ))
    rc, out, err = run_node(d, "result", art, {**DONE, "$INPUTS.repo": f"file:{bare}", "$INPUTS.base": b})
    check(rc == 0 and json.loads(out).get("outcome") == "committed" and json.loads(out).get("head") == git(d, "rev-parse", "HEAD")
          and git(d, "log", "-1", "--format=%s") == "tests: round 1",
          f"path 1, {way}: result commits nothing and passes (E1)", (rc, out, err))
    TREES["1"][way] = git(d, "ls-tree", "-r", "HEAD", "--", "tests")
    check(clean(d) and remote_head(bare) == git(d, "rev-parse", "HEAD"), f"path 1, {way}: index and tree equal HEAD; the remote holds HEAD")

    # Path 2: an answer. Author turn 1 asks; the answer's own turn (amend) commits the order's file;
    # author turn 2 changes the test; `result`.
    d, bare, b, art = tests_product(f"p2-{way.replace(' ', '_').replace(',', '')}")
    r, it1 = first_round(d, bare, b, art, way, review=EXAMPLE)
    check(it1.get("decide", {}).get("ask") is True and it1["commit"]["committed"], f"path 2, {way}: round 1's tests committed; the owner asked",
          it1)
    r.prev_ask = json.dumps({"text": "T1: in large digits"})
    it2 = r.turn(lambda pk: write(d, "docs/requirements/counter.yaml", REQ.replace("it shows 0", "it shows 0, in large digits")))
    amended = git(d, "show", "--name-only", "--format=", "HEAD").split()
    AMEND_COMMITS[way] = amended
    body = git(d, "log", "-1", "--format=%B")
    check(it2.get("pick", {}).get("kind") == "amend" and it2.get("gate", {}).get("verdict") == "pass" and amended
          and not any(p.startswith("tests/") for p in amended) and "docs/requirements/counter.owner.md" in amended
          and git(d, "log", "-1", "--format=%s").startswith("clarification:") and f"bdd-round-amendment: {it2['pick']['key']}" in body
          and remote_head(bare) == git(d, "rev-parse", "HEAD"),
          f"path 2, {way}: the answer's commit passes, holds the log and the order's files and no path under tests/, carries its key "
          "and is pushed (at rc.18 `git rm` failed here)", (it2.get("err"), amended, body))
    it3 = r.turn(lambda pk: (open(os.path.join(d, "tests/counter.spec.ts"), "a").write("// large digits\n"),
                             write(d, "tests/test-results/last-run.json", "{}\n")))  # what the runner writes: ignored, in no commit
    rv = (it3.get("commit") or {}).get("review_prompt", "")
    rng = rv.split("`git diff ")[-1].split(" -- ")[0].split()
    shown = git(d, "diff", "--name-only", *rng, "--", "tests", "docs/requirements/*.yaml").split() if len(rng) == 2 else []
    check(it3.get("decide", {}).get("done") and git(d, "log", "-1", "--format=%s") == "tests: round 2"
          and rng == [it1["commit"]["head"], it3["commit"]["head"]] and shown == ["docs/requirements/counter.yaml", "tests/counter.spec.ts"],
          f"path 2, {way}: round 2's commit; the review's range runs from round 1's commit, its diff the changed test and the "
          "changed requirement and nothing the runner wrote", (it3.get("err"), shown, rng))
    rc, out, err = run_node(d, "result", art, {**DONE, "$INPUTS.repo": f"file:{bare}", "$INPUTS.base": b})
    check(rc == 0 and json.loads(out).get("head") == git(d, "rev-parse", "HEAD"), f"path 2, {way}: result passes", (rc, out, err))
    TREES["2"][way] = git(d, "ls-tree", "-r", "HEAD", "--", "tests")
    check(clean(d) and remote_head(bare) == git(d, "rev-parse", "HEAD"), f"path 2, {way}: index and tree equal HEAD; the remote holds HEAD",
          git(d, "status", "--porcelain"))
    # A resumed turn: commit again, nothing changed between: no second commit.
    count = git(d, "rev-list", "--count", "HEAD")
    again, err = r.step("commit", THIS_GATE=json.dumps(it3["gate"]))
    check(again is not None and git(d, "rev-list", "--count", "HEAD") == count and again.get("committed") is False
          and "nothing to commit" in err and again.get("head") == it3["commit"]["head"],
          f"path 2, {way}: commit run again with nothing changed commits nothing", (again, err[-300:]))
for p_ in ("1", "2"):
    trees = set(TREES[p_].values())
    check(len(TREES[p_]) == 4 and len(trees) == 1 and "foundation.spec.ts" not in next(iter(trees)) and "counter.spec.ts" in next(iter(trees)),
          f"path {p_}: the four ways of removing the placeholder end in the same tests/ at HEAD", TREES[p_])

# bdd-tests and bdd-deliver in one run of a ship (rc.23 S7: both on the shared round, both includes of
# the ship, so one run id and one artifacts folder): the last path-2 product holds bdd-tests' turns as
# the ship leaves them (`tests: round 1`, the answer's `clarification`, `tests: round 2`). The delivery
# that follows takes none of them for its own: its first author turn gets its code writer, and an answer
# in the delivery its writer, logged once beside bdd-tests' answer (rc.22 kept them apart by the keys of
# amend-record.ts, `<run>:tests:round-<n>` and `<run>:round-<n>`).
DELIVER_IN = {"place": "deliver", "upstream": "order", "review": "code", "policy": "deliver", "whom": "ids", "bound": "6",
              "order": "docs/order.yaml", "repo": f"file:{bare}", "pull_request": "5", "base": b, "since": "", "mutate": "Sprint #6"}
DENV = {**{k: v for k, v in r.env.items() if not k.startswith("INPUTS_")}, **{f"INPUTS_{k.upper()}": v for k, v in DELIVER_IN.items()}}


def deliver_pick(art_, **env):
    p = subprocess.run([sys.executable, "-B", os.path.join(STAND_A, ".shared", "gates", "round.py"), "pick"], cwd=d, capture_output=True,
                       text=True, env={**DENV, "ARTIFACTS_DIR": art_, "PREV_ASK": "", "PREV_DECIDE": "", **env}, timeout=120)
    return (json.loads(p.stdout) if p.returncode == 0 else None), p.stderr


markers_ = [m for m in git(d, "log", "--format=%B").splitlines() if m.startswith("turn: run-ship-1 ")]
pk, err = deliver_pick(art)
check(pk is not None and pk["kind"] == "author" and pk["writer"] == "code" and pk["order_kind"] == "coding",
      "one run of a ship: after bdd-tests' turns are committed (their markers: " + ", ".join(markers_) + "), the delivery's first "
      "author turn is its own, and its code writer runs (not taken for bdd-tests' author turn 1)",
      (pk and {k: pk[k] for k in ("kind", "writer", "n", "k", "order_kind")}, err[-400:]))
DART = os.path.join(ROOT, "tw", "deliver-answer.art")
os.makedirs(os.path.join(DART, "round", "deliver"))
json.dump({"author_n": 1, "kinds": {"author": 1}, "questions": "**Q1** (for the owner; counter/R1): large digits or small?",
           "asks": [{"role": "owner", "ids": ["counter/R1"], "question": "large digits or small?"}], "answers": 1, "asked": True},
          open(os.path.join(DART, "round", "deliver", "carry.json"), "w"))
log_before = open(os.path.join(d, "docs/requirements/counter.owner.md")).read()
pk, err = deliver_pick(DART, PREV_ASK=json.dumps({"text": "Q1: small, as the example says"}))
log_after = open(os.path.join(d, "docs/requirements/counter.owner.md")).read()
check(pk is not None and pk["kind"] == "amend" and pk["writer"] == "apply" and log_after.count("Q1: small, as the example says") == 1
      and log_after.count("T1: in large digits") == log_before.count("T1: in large digits") == 1,
      "one run of a ship: an answer in the delivery is its own amend turn and its writer runs (not taken for bdd-tests' "
      "answer, committed with the same run's marker); the log holds each answer once", (pk and {k: pk[k] for k in ("kind", "writer", "k")},
                                                                                       err[-400:]))
git(d, "checkout", "-q", "--", ".")

# A commit made and not pushed (the push failed): the next turn's commit pushes it and makes no new one.
d, bare, b, art = tests_product("unpushed")
r, it1 = first_round(d, bare, b, art, "rm", review={"reviewed": False, "not_reviewed_reason": "x", "findings": []})


def own_commit(pk):
    with open(os.path.join(d, "tests/counter.spec.ts"), "a") as f:
        f.write("// round 2\n")
    git(d, "add", "-A", "tests")
    git(d, "commit", "-qm", "tests: round 2")


it2 = r.turn(own_commit, review={"reviewed": False, "not_reviewed_reason": "x", "findings": []})
check(it2.get("commit", {}).get("committed") is False and remote_head(bare) == git(d, "rev-parse", "HEAD")
      and git(d, "log", "-1", "--format=%s") == "tests: round 2",
      "a commit made and not pushed (the writer's own): the turn's commit pushes it, and makes no new one", (it2.get("err"),))
it3 = r.turn(lambda pk: {"replies": []}, review=CLEAN, until="commit")
check("Round 3. Nothing changed in tests/ or in the requirements since your last review." in (it3.get("commit") or {}).get("review_prompt", ""),
      "nothing changed since the last round's commit: the review's range says so", it3.get("err"))
# A loop that ends without done carries nothing forward.
rc, out, err = run_node(d, "result", art, {**DONE, "$INPUTS.repo": f"file:{bare}", "$INPUTS.base": b, "$rounds.output.done": "false"})
check(rc == 1 and out == "" and "without a done round" in err, "result after rounds without a done one: exit 1, no result", (rc, out, err))

# The writer's contract: contract.py alone (rc.22's; since rc.23 S6 round.py's `after` holds the tests writer to it, and S9 removes it).
CT = os.path.join(GATES, "contract.py")
d, bare, b, art = tests_product("contract")
RV, RP = os.path.join(art, "review.json"), os.path.join(art, "replies.json")


def contract_after(n, findings=(), replies=(), verdict="pass", asked="false", features="counter", since=""):
    json.dump({"reviewed": True, "not_reviewed_reason": "", "findings": list(findings)}, open(RV, "w"))
    json.dump({"replies": list(replies), "summary": "s"}, open(RP, "w"))
    return py(d, CT, "after", "--own", "tests", "--round", str(n), "--asked", asked, "--verdict", verdict, "--features", features,
              "--review", RV, "--replies", RP, "--since", since or git(d, "rev-parse", "HEAD"))


for what, act in [("a modified file", lambda: write(d, "README.md", "changed\n")),
                  ("a staged file", lambda: (write(d, "docs/x.md", "x\n"), git(d, "add", "docs/x.md"))),
                  ("an untracked file", lambda: write(d, "notes.txt", "n\n")),
                  ("a deleted file", lambda: os.remove(os.path.join(d, "README.md")))]:
    act()
    rc, out, err = py(d, CT, "before", "--own", "tests")
    check(rc == 1 and "dirty before the writer" in err and out == "", f"contract before: {what} outside tests/ fails, by name", (rc, err))
    git(d, "reset", "-q", "--hard")
    git(d, "clean", "-qfd")
write(d, ".gitignore", "*.log\n")
git(d, "add", ".gitignore")
git(d, "commit", "-qm", "ignore logs")
write(d, "server.log", "ignored\n")
write(d, "tests/half.spec.ts", "// a resumed round's writer left this\n")
rc, out, err = py(d, CT, "before", "--own", "tests")
check(rc == 0 and json.loads(out)["head"] == git(d, "rev-parse", "HEAD"), "contract before: an ignored file and leftover work under tests/ pass",
      (rc, out, err))
check(contract_after(1)[0] == 0, "contract after: a change under tests/ passes")
os.remove(os.path.join(d, "tests/half.spec.ts"))
T1_ = {"id": "T1", "kind": "test", "example_id": "R1.a", "example": "then", "test": "l", "what": "w"}
T2_ = {"id": "T2", "kind": "test", "example_id": "R1.a", "example": "then", "test": "l", "what": "w"}
EX_ = {"id": "T3", "kind": "example", "example_id": "R1.a", "example": "then", "test": "", "what": "w"}
DEC = lambda i, why="it checks the then": {"id": i, "done": "declined", "why": why}  # noqa: E731
for what, kw, want in [
        ("round 1, nothing changed, the sprint has browser-checked examples", dict(n=1), 1),
        ("round 2, nothing changed and no replies", dict(n=2, findings=[T1_]), 1),
        ("round 2, every open finding declined with a reason after passing gates", dict(n=2, findings=[T1_, T2_, EX_], replies=[DEC("T1"), DEC("T2")]), 0),
        ("round 2, one finding without a reply", dict(n=2, findings=[T1_, T2_], replies=[DEC("T1")]), 1),
        ("round 2, a reply `fixed` with no change", dict(n=2, findings=[T1_], replies=[{"id": "T1", "done": "fixed", "why": "done"}]), 1),
        ("round 2, a decline with an empty `why`", dict(n=2, findings=[T1_], replies=[DEC("T1", " ")]), 1),
        ("round 2, every finding declined but the last round's gates failed", dict(n=2, findings=[T1_], replies=[DEC("T1")], verdict="fail"), 1),
        ("a round after an answer, nothing changed", dict(n=2, findings=[T1_], asked="true", verdict="fail"), 0)]:
    rc, out, err = contract_after(**kw)
    check(rc == want and (out == '{"ok": true}') == (want == 0), f"contract after: {what}: {'passes' if want == 0 else 'fails'}", (rc, out, err))
write(d, "docs/requirements/counter.yaml", "feature: counter\nrules:\n  - id: R1\n    verify: review\n    how: read it\n")
git(d, "commit", "-qam", "every promise checked by review")
rc, out, err = contract_after(1)
check(rc == 0, "contract after: round 1 with no browser-checked example passes", (rc, err))
write(d, "tests/counter.spec.ts", SPEC)
git(d, "add", "-A")
git(d, "commit", "-qm", "the writer committed by itself")
rc, out, err = contract_after(2, findings=[T1_], since=git(d, "rev-parse", "HEAD~1"))
check(rc == 0, "contract after: a change under tests/ since the last round's commit passes (a resumed round, or a writer's own commit)",
      (rc, err))

# The write-set after the writer, on both paths of the first fake: a file changed, deleted or staged
# outside tests/ stops the run at `after` (round.py, plan 2.3, as rc.22's contract did), with and without
# an answer, with the same message, and nothing of the turn is committed.
MSGS = {}
for p_ in ("1", "2"):
    for what in ("changed", "deleted", "staged"):
        d, bare, b, art = tests_product(f"outside-{p_}-{what}")
        r, it1 = first_round(d, bare, b, art, "rm", review=EXAMPLE if p_ == "2" else {"reviewed": False, "not_reviewed_reason": "x",
                                                                                         "findings": []})
        if p_ == "2":
            r.prev_ask = json.dumps({"text": "T1: keep the test"})
            r.turn(lambda pk: None)

        def outside(pk, what=what, d=d):
            with open(os.path.join(d, "tests/counter.spec.ts"), "a") as f:
                f.write("// again\n")
            if what == "changed":
                write(d, "README.md", "the writer changed it\n")
            elif what == "deleted":
                os.remove(os.path.join(d, "README.md"))
            else:
                write(d, "README.md", "staged\n")
                git(d, "add", "README.md")
        head = git(d, "rev-parse", "HEAD")
        it = r.turn(outside)
        MSGS[(p_, what)] = (it.get("after") is None, it.get("err", "").replace(art, "<art>"), git(d, "rev-parse", "HEAD") == head)
for what in ("changed", "deleted", "staged"):
    (s1, e1, h1), (s2, e2, h2) = MSGS[("1", what)], MSGS[("2", what)]
    check(s1 and s2 and h1 and h2 and e1 == e2 and "the author writer changed paths outside its write-set: README.md" in e1,
          f"the writer's set: a file {what} outside tests/ stops the run at after, with and without an answer, with the same "
          "message; nothing committed", (e1[-300:], e2[-300:]))

# ------------------------------------------------------------------ the shape lint holds the delivery's nodes in the block
# rc.23 S7: rc.22's start, brief, writer, commit_round and round are no nodes of the block; the delivery's
# nodes read pick, after, commit and the carry, and only pick reads the last iteration.
LP = os.path.join(ROOT, "lintpack")
shutil.copytree(PACK, LP, ignore=shutil.ignore_patterns(".git", ".archon", "node_modules", "__pycache__"))
round_yaml = os.path.join(LP, "bdd-round", "bdd-round.yaml")
pristine = open(round_yaml).read()
p = subprocess.run([sys.executable, "-B", os.path.join(LP, "fakes", "lint-shape.py")], capture_output=True, text=True)
check(p.returncode == 0, "lint-shape passes the pack's own block", p.stdout[-400:])
for nid, old_ref, new_ref, gone in (
        ("validate", "order=$pick.output.order", "order=$start.output.order", "$start"),
        ("review_foundation", 'reopened: "$pick.output.reopened"', 'reopened: "$brief.output.reopened"', "$brief"),
        ("review_sprint", 'answers: "$after.output.answers"', 'answers: "$writer.output.answers"', "$writer"),
        ("mutate", 'heading: "$INPUTS.mutate"', 'heading: "$commit_round.output.head"', "$commit_round"),
        ("settle-threads", "$pick.output.threads_open > 0", "$LOOP_PREV.round.output.threads_open > 0", "$LOOP_PREV"),
        ("ready", 'validated: "$validate.output.head"', 'validated: "$round.output.head"', "$round")):
    node_at = pristine.index(f"  - id: {nid}\n")
    end = pristine.find("\n  - id: ", node_at + 1)
    part = pristine[node_at:end if end > 0 else len(pristine)]
    if old_ref not in part:
        check(False, f"lint-shape case {nid}: the block's {nid} names {old_ref!r} no more", part[:300])
        continue
    open(round_yaml, "w").write(pristine[:node_at] + part.replace(old_ref, new_ref, 1) + pristine[node_at + len(part):])
    p = subprocess.run([sys.executable, "-B", os.path.join(LP, "fakes", "lint-shape.py")], capture_output=True, text=True)
    # lint-shape names a gone node by its id, and `$LOOP_PREV` as written.
    check(p.returncode == 1 and f"bdd-round: {nid} reads {gone if gone == '$LOOP_PREV' else gone[1:]}:" in p.stdout,
          f"lint-shape refuses the block's {nid} reading {gone} (rc.22's node, not the block's)", p.stdout[-400:])
open(round_yaml, "w").write(pristine)

# ------------------------------------------------------------------ the dry runs
sys.path.insert(0, os.path.join(FAKES, "lib"))
import fake  # noqa: E402
A = fake.pinned_archon()
if not os.access(A, os.X_OK):
    check(False, f"no pinned Archon at {A}")
    print(f"== {fails} failed")
    sys.exit(1)
HOME = os.path.join(ROOT, "archon-home")
os.makedirs(HOME)
NA = os.path.join(ROOT, "pack-no-agents")
subprocess.run([sys.executable, os.path.join(FAKES, "lib", "no-agents.py"), PACK, NA], check=True)
PROJ = os.path.join(ROOT, "project")
os.makedirs(PROJ)
git(PROJ, "init", "-q")
git(PROJ, "commit", "-q", "--allow-empty", "-m", "base")
H40 = {c: c * 40 for c in "1235"}
PR = "https://github.com/acme/shop/pull/5"
TAKE_F = {"number": 4, "url": "u", "repo": "github.com/acme/shop", "title": "Foundation", "product": 1, "features": [],
          "feature_list": "", "kind": "foundation", "base": H40["1"], "order": "docs/order.yaml", "revision": 1, "unseal": [], "mutate": ""}
# bdd-deliver's loop includes the shared round (rc.23 S7), as bdd-tests' does (S6): its nodes are the
# block's, named by the loop's include node (`round__<id>`). A dry run stubs by id, so the two loops share
# each stub: the delivery's fields are empty in bdd-tests' turns in a real run, here both loops get them.
PICK = {"kind": "author", "writer": "code", "n": 1, "k": 1, "key": "", "logged": False, "logs": "", "prompt": "w",
        "order_kind": "foundation", "order": "docs/order.yaml", "dir": "/a/round/deliver/round-1", "task": "/p/t.md", "reopened": "[]",
        "threads_open": 0}
DELIVER = {
    "round__pick": PICK,
    "round__code__implement": {"done": True, "green": True, "red_cause": "", "summary": "built"},
    "round__after": {"ok": True, "changed": ["src/app.ts"], "put_back": [], "note": "", "answers": ""},
    "round__gate": {"verdict": "pass", "output": "pass", "save": False, "record": "", "paths": ""},
    "round__commit": {"head": H40["2"], "committed": True, "review": "none", "review_prompt": "", "subject": "code: round 1"},
    "round__validate": {"head": H40["2"], "output": "/a/round/deliver/round-1/validation.txt", "reason": "", "verdict": "pass",
                        "stage": "", "class": "", "command": ""},
    "round__pr__publish": {"base": "main", "base_revision": H40["1"], "head": "sprint", "head_repo": {"host": "github.com", "path": "acme/shop"},
                           "head_revision": H40["2"], "is_draft": True, "maintainer_can_modify": None, "number": 5,
                           "repo": {"host": "github.com", "path": "acme/shop"}, "schemaVersion": 1, "state": "open", "url": PR},
    "round__threads": {"open": 0, "summary": "none"},
    "round__ready": {"head": H40["2"], "ready": True, "url": PR},
    # bdd-deliver's and bdd-tests' rounds share the block's decide: one stub, done in both.
    "round__decide": {"done": True, "ask": False, "questions": "", "asks": "[]", "whom": "", "n": 1, "kind": "author", "verdict": "ready",
                      "review": "", "conflicts": "[]", "asked": False, "note": "", "turn": "turn: dry author1", "reason": "delivered",
                      "summary": "d", "report": "/a/r.md", "report_json": "/a/r.json", "pr_url": PR, "threads_open": 0},
    "deliver__update-pr-body": {"changed": False, "summary": "accurate"},
    "deliver__report": {"outcome": "delivered", "pr_url": PR, "ready": True, "reason": "delivered", "summary": "done"},
}
REVIEW = {"asks": [], "elsewhere": [], "head": H40["2"], "report": "/a/r.md", "report_json": "/a/r.json", "summary": "s",
          "verdict": "ready", "writer_open": 0}
SNAP = {"snapshot__target": {"head": H40["2"], "base": H40["1"], "base_branch": "main", "pr": 5, "url": "u",
                             "repo": "github.com/acme/shop", "kind": "foundation", "deploy": True},
        "remote": {"verdict": "pass", "attempt": 1, "class": "", "reason": "", "url": "u", "max": 3},
        "snapshot__report": {"passed": True, "head": H40["2"], "base": H40["1"], "deploy": True, "evidence": "{}"}}
TAIL = {"merge": {"outcome": "merged", "number": 4, "pr": 5, "url": "u", "commit": H40["3"]}, "labels": {"open": False, "labels": []}}
F_STUBS = {"take": TAKE_F, "freeze": {"head": H40["1"]}, "open_pr": {"number": 5, "url": "u", "opened": True},
           "tests": {"outcome": "none", "head": H40["5"], "summary": "s"}, **DELIVER,
           "round__review_foundation__publish": REVIEW, "seal": {"sealed": True, "why": "w"}, **SNAP, **TAIL}
C_STUBS = {**F_STUBS,
           "take": {**TAKE_F, "number": 6, "features": ["counter"], "feature_list": "counter", "kind": "coding", "mutate": "Sprint #6"},
           "round__pick": {**PICK, "order_kind": "coding"},
           # bdd-tests on the shared round (rc.23 S6): its writer's reply.
           "round__write": {"replies": [], "unchecked": [], "blocked": [], "upward": [], "rewritten": [], "unmarked": [],
                            "questions": "", "ask": False, "summary": "s"},
           "tests__result": {"outcome": "committed", "head": H40["5"], "summary": "s"},
           "round__review_sprint__publish": REVIEW, "seal": {"sealed": False, "why": "w"},
           "snapshot__target": {**SNAP["snapshot__target"], "kind": "coding"}}
del C_STUBS["tests"], C_STUBS["round__review_foundation__publish"]


def dry(name, wf, stubs):
    path = os.path.join(ROOT, f"{name}.stubs.yaml")
    yaml.safe_dump(stubs, open(path, "w"), sort_keys=False)
    env = dict(os.environ)
    env["ARCHON_HOME"] = HOME
    p = subprocess.run([A, "workflow", "run", wf, "--cwd", PROJ, "--workflow-source", NA, "--dry-run", "--stubs", path,
                        "--default-stubs", "--json"], cwd=PROJ, env=env, capture_output=True, text=True, timeout=600)
    try:
        d = json.JSONDecoder().raw_decode(p.stdout.lstrip())[0]
    except ValueError:
        check(False, f"{name}: a trace", (p.stdout[-600:], p.stderr[-600:]))
        return None, {}, []
    states = {}
    for t in d.get("trace", []):
        states.setdefault(t["nodeId"], []).append(t["state"])
    order_ = [t["nodeId"] for t in d.get("trace", []) if t["state"] in ("stubbed", "completed")]
    return d, states, order_


def ran(s, n):
    return any(x in ("stubbed", "completed") for x in s.get(n, []))


STEPS = ["take", "freeze", "open_pr", "base_check", "tests", "deliver__report", "seal", "snapshot__report", "merge", "labels"]
d, s, o = dry("f-pass", "bdd-foundation-ship", F_STUBS)
if d:
    check(d["outcome"] == "completed" and d.get("completedOutcome") == "merged", "bdd-foundation-ship reaches `merged`",
          (d["outcome"], d.get("completedOutcome"), d.get("nodeFailures")))
    idx = [o.index(n) if n in o else -1 for n in STEPS]
    check(-1 not in idx and idx == sorted(idx), "the foundation's steps in order: take, freeze, draft, base check (none), "
          "tests (none), the delivery, seal, snapshot, merge, labels", list(zip(STEPS, idx)))
    check(ran(s, "round__review_foundation__publish") and not ran(s, "round__review_sprint__publish") and not ran(s, "round__mutate__needed")
          and ran(s, "round__code__implement") and ran(s, "round__validate"),
          "the foundation's delivery: the code writer, the validation, its own reviewer, no mutation",
          {k: s.get(k) for k in ("round__code__implement", "round__validate", "round__review_foundation__publish", "round__mutate__needed")})
d, s, o = dry("c-pass", "bdd-sprint-ship", C_STUBS)
if d:
    check(d["outcome"] == "completed" and d.get("completedOutcome") == "merged", "bdd-sprint-ship reaches `merged`",
          (d["outcome"], d.get("completedOutcome"), d.get("nodeFailures")))
    steps = [n if n != "tests" else "tests__result" for n in STEPS]
    idx = [o.index(n) if n in o else -1 for n in steps]
    check(-1 not in idx and idx == sorted(idx), "the feature sprint's steps in order, the UI tests committed before the delivery",
          list(zip(steps, idx)))
    check(ran(s, "round__review_sprint__publish") and not ran(s, "round__review_foundation__publish") and ran(s, "round__mutate__needed"),
          "the feature sprint's delivery: its own reviewer, the mutation step",
          {k: s.get(k) for k in ("round__review_sprint__publish", "round__mutate__needed")})
# E3: a delivery that does not deliver (a resumed round that runs again and ends without a delivered
# round: report.ts refuses it) fails the ship before the seal, the snapshot and the merge.
d, s, o = dry("f-undelivered", "bdd-foundation-ship", {**F_STUBS, "deliver__report": {"outcome": "not-delivered"}})
if d:
    check(d["outcome"] == "failed" and not ran(s, "seal") and not ran(s, "snapshot__target") and not ran(s, "merge") and ran(s, "labels"),
          "a delivery that does not deliver: no seal, no snapshot, no merge; the labels still run (E3)",
          (d["outcome"], {k: s.get(k) for k in ("deliver__report", "seal", "snapshot__target", "merge", "labels")}))
d, s, o = dry("c-undelivered", "bdd-sprint-ship", {**C_STUBS, "deliver__report": {"outcome": "not-delivered"}})
if d:
    check(d["outcome"] == "failed" and not ran(s, "seal") and not ran(s, "merge"), "the same in a feature sprint (E3)",
          (d["outcome"], {k: s.get(k) for k in ("seal", "merge")}))
# E3 in bdd-tests: rounds that end without a done one fail result; nothing after it runs.
d, s, o = dry("c-tests-undone", "bdd-sprint-ship", {**C_STUBS, "tests__result": {"outcome": "not-done"}})
if d:
    check(d["outcome"] == "failed" and not ran(s, "deliver__report") and not ran(s, "deliver__update-pr-body") and not ran(s, "seal")
          and not ran(s, "merge"), "result failing (no done round): neither the delivery nor a later step runs (E3)",
          (d["outcome"], {k: s.get(k) for k in ("tests__result", "deliver__update-pr-body", "deliver__report", "seal", "merge")}))

# E3, the pieces a dry run does not execute: the rounds end only on a delivered round, and the
# delivery's report refuses rounds that did not deliver.
deliver = yaml.safe_load(open(os.path.join(PACK, "bdd-deliver", "bdd-deliver.yaml")))
until = deliver["nodes"][0]["loop_group"]["until_bash"]
got = {v: subprocess.run(["bash", "-c", until.replace("$round.output.done", v)]).returncode == 0 for v in ("true", "false")}
check(got == {"true": True, "false": False}, "bdd-deliver's rounds end only on a delivered round (a resumed round runs until one is)", got)
rc, out, err = bun(os.path.join(PACK, "bdd-deliver", "scripts", "report.ts"), repo, art,
                   rounds=json.dumps({"done": False, "reason": "another_round"}))
check(rc != 0 and "without a delivered round" in err, "the delivery's report refuses rounds that did not deliver", (rc, err))
rc, out, err = bun(os.path.join(PACK, "bdd-deliver", "scripts", "report.ts"), repo, art,
                   rounds=json.dumps({"done": True, "reason": "delivered", "pr_url": PR}))
check(rc == 0 and out["ready"] is True, "and passes a delivered one", (rc, out, err))
for name in ("bdd-foundation-ship", "bdd-sprint-ship"):
    wf = yaml.safe_load(open(os.path.join(PACK, name, f"{name}.yaml")))
    nodes = {n["id"]: n for n in wf["nodes"]}
    after = all("trigger_rule" not in nodes[n] for n in ("seal", "snapshot", "merge"))
    chain = "deliver" in nodes["seal"]["depends_on"] and "seal" in nodes["snapshot"]["depends_on"] and "snapshot" in nodes["merge"]["depends_on"]
    check(after and chain, f"{name}: seal, snapshot and merge each wait on the step before, with no rule that runs them past a failure",
          {n: nodes[n].get("depends_on") for n in ("seal", "snapshot", "merge")})

# A ship that stops before its merge says why on the sprint ticket (the design: a stop says why on
# the ticket). The last node of both ships, sprint-labels, reads the run's failed steps from the
# engine's node-outcome listing and keeps one comment on the ticket; a refusal's own words (take's way back) travel in it.
sys.path.insert(0, os.path.join(FAKES, "lib"))
import fake  # noqa: E402

LB = os.path.join(ROOT, "labels-host")
os.makedirs(LB)
TAKE_ERR = ("bdd-sprint-ship take: the default branch changed docs/requirements/home.yaml since the order's base; "
            "gather the sprint's requirements again: start bdd-sprint-requirements by hand with redo=architecture or reset=true")
state = {
    "repos": [{"host": "github.com", "path": "acme/shop", "labels": [
        {"name": "bdd-sprint-blocked", "color": "b60205", "description": ""},
        {"name": "bdd-sprint-active", "color": "0e8a16", "description": ""}],
        "issues": [
            {"number": 12, "title": "Sprint: home", "labels": ["bdd-sprint", "bdd-sprint-active"],
             "body": "<!-- bdd:sprint 3 home -->\nThe home page."},
            {"number": 11, "title": "Foundation", "labels": ["bdd-sprint", "bdd-foundation", "bdd-sprint-active"],
             "body": "<!-- bdd:sprint 3 @foundation -->\nThe skeleton."},
            {"number": 13, "title": "Sprint: cases", "state": "closed", "labels": ["bdd-sprint", "bdd-sprint-active"],
             "body": "<!-- bdd:sprint 3 cases -->\nMerged."},
            {"number": 14, "title": "Sprint: about", "state": "closed", "labels": ["bdd-sprint", "bdd-sprint-blocked"],
             "body": "<!-- bdd:sprint 3 about -->\nMerged on a later run.",
             "comments": [{"id": 9001, "author": "bot", "body": "<!-- bdd:ship-stopped -->\n\n**bdd-sprint-ship stopped before its merge** (run `old`)."}]}]}],
    "items": [{"key": "issue-12", "projectKey": "acme/shop", "runs": ["ship-take", "ship-deliver"]},
              {"key": "issue-11", "projectKey": "acme/shop", "runs": ["ship-cancel", "ship-noengine", "ship-long"]},
              {"key": "issue-13", "projectKey": "acme/shop", "runs": ["ship-merged"]},
              {"key": "issue-14", "projectKey": "acme/shop", "runs": ["ship-later"]}],
    "runs": {
        "ship-take": {"status": "running", "nodes": [
            {"nodeId": "take", "state": "failed", "error": TAKE_ERR},
            {"nodeId": "freeze", "state": "skipped"}, {"nodeId": "labels", "state": "running"}]},
        "ship-deliver": {"status": "running", "nodes": [
            {"nodeId": "take", "state": "completed"},
            {"nodeId": "deliver__rounds", "state": "failed", "error": "loop exhausted after 6 iterations"},
            {"nodeId": "deliver__round", "state": "failed", "error": "bdd-deliver round: technical stop: machine: docker daemon not reachable"}]},
        "ship-cancel": {"status": "running", "nodes": [{"nodeId": "take", "state": "completed"}]},
        "ship-noengine": {"missing": True},
        "ship-long": {"status": "running", "nodes": [
            {"nodeId": "labels", "state": "failed", "error": "an earlier attempt of this very node"},
            {"nodeId": "deliver__rounds.validate", "state": "failed",
             "error": "\n".join([f"npm noise line {i}" for i in range(40)] + ["== a gate fails: launch local: the web service never answered"])}]},
        "ship-later": {"status": "completed", "nodes": [{"nodeId": "merge", "state": "completed"}]},
    },
}
SPATH = os.path.join(LB, "state.json")
json.dump(state, open(SPATH, "w"))


def labels(run, kind):
    # The engine's node-outcome listing ($NODE_OUTCOMES_FILE) for this run, as Archon writes it;
    # a run marked "missing" has none, so the script cannot read its steps.
    listing = os.path.join(LB, f"{run}.outcomes.json")
    spec = state["runs"].get(run) or {}
    if not spec.get("missing"):
        json.dump({"run_id": run, "nodes": [
            {"node_id": n["nodeId"], "state": n["state"], **({"error": n["error"]} if "error" in n else {})}
            for n in spec.get("nodes", [])]}, open(listing, "w"))
    r = fake.host(".shared/scripts/sprint-labels.ts", state=SPATH, cwd=LB, inputs={"kind": kind, "repo_host": "github.com", "repo_path": "acme/shop"},
                  engine={"WORKFLOW_ID": run, "NODE_OUTCOMES_FILE": listing}, log=os.path.join(LB, f"{run}.log"))
    return r


def comment(number):
    st = json.load(open(SPATH))
    issue = next(i for i in st["repos"][0]["issues"] if i["number"] == number)
    found = [c["body"] for c in issue.get("comments", []) if c["body"].startswith("<!-- bdd:ship-stopped -->")]
    return found, issue["labels"]


r = labels("ship-take", "coding")
found, labs = comment(12)
check(r.rc == 0 and len(found) == 1 and "`take`" in found[0] and "redo=architecture" in found[0] and "reset=true" in found[0]
      and "bdd-sprint-blocked" in labs, "a refused order: the ticket says why, with take's way back (redo or reset), and is labelled blocked",
      (r.rc, r.err, found, labs))
r = labels("ship-deliver", "coding")
found, labs = comment(12)
check(r.rc == 0 and len(found) == 1 and "technical stop: machine" in found[0] and "loop exhausted" in found[0] and "TAKE" not in found[0]
      and "redo=architecture" not in found[0],
      "bdd-deliver's technical stop and its bound: the same one comment, now with this run's reasons", (r.rc, r.err, found))
r = labels("ship-cancel", "foundation")
found, labs = comment(11)
check(r.rc == 0 and len(found) == 1 and "bdd-foundation-ship stopped before its merge" in found[0] and "cancelled or interrupted" in found[0],
      "a run with no failed step (cancelled): the foundation's ticket says so", (r.rc, r.err, found))
r = labels("ship-noengine", "foundation")
found, labs = comment(11)
check(r.rc == 0 and len(found) == 1 and "could not be read" in found[0] and "archon workflow get ship-noengine" in found[0],
      "the engine cannot be read: the labels still end, and the ticket names the command that shows why", (r.rc, r.err, found))
r = labels("ship-merged", "coding")
found, labs = comment(13)
check(r.rc == 0 and not found and "bdd-sprint-blocked" not in labs, "a merged sprint: no stop comment, not blocked", (r.rc, r.err, found, labs))
r = labels("ship-long", "foundation")
found, labs = comment(11)
check(r.rc == 0 and len(found) == 1 and "launch local: the web service never answered" in found[0]
      and "npm noise line 0" not in found[0] and "earlier attempt of this very node" not in found[0],
      "a long error: the comment keeps its last lines (where a bash step's reason is), and this node itself is left out",
      (r.rc, r.err, found))
r = labels("ship-later", "coding")
found, labs = comment(14)
check(r.rc == 0 and len(found) == 1 and "went on and the sprint is closed" in found[0] and "stopped before its merge" not in found[0]
      and "bdd-sprint-blocked" not in labs,
      "a sprint closed by a later run: the old stop comment is overwritten with one line, and it is not blocked",
      (r.rc, r.err, found, labs))
for name in ("bdd-foundation-ship", "bdd-sprint-ship"):
    wf = yaml.safe_load(open(os.path.join(PACK, name, f"{name}.yaml")))
    last = wf["nodes"][-1]
    check(last["id"] == "labels" and last.get("script") == "sprint-labels" and last.get("trigger_rule") == "all_done",
          f"{name}: the same last step, sprint-labels, runs however the run ended", last)

# rc2-review 1: a sprint whose rules are all held by review has no browser-checked example and no
# test; the final gate has nothing to run, which is not a failure.
allrev = os.path.join(ROOT, "all-review")
os.makedirs(allrev)
write(allrev, "docs/requirements/counter.yaml",
      "feature: counter\nrules:\n  - id: R1\n    verify: review\n    examples:\n      - id: R1.a\n")
rc_, out_, err_ = py(allrev, os.path.join(GATES, "tests.py"), "final")
check(rc_ == 0 and "nothing to run" in out_, "tests.py final: no test and no browser-checked example is not a failure",
      (rc_, out_[-300:], err_[-300:]))
# rc2-review 2: the mutation step's `ready` says skip, with its reason, before a model writes a mutant.
rc_, out_, err_ = py(allrev, os.path.join(GATES, "mutate.py"), "ready")
try:
    got_ = json.loads(out_.splitlines()[-1])
except (ValueError, IndexError):
    got_ = {}
check(rc_ == 0 and got_.get("run") is False and "no browser-checked example" in got_.get("why", ""),
      "mutate.py ready: a sprint with no browser-checked example is a skip with its reason", (rc_, out_[-300:], err_[-300:]))

print(f"== {fails} failed")
sys.exit(1 if fails else 0)
