#!/usr/bin/env python3
"""bdd-deliver's plumbing, model-free: its scripts (bdd-deliver/scripts/*.ts) run through Bun with
the real script API, and the amendment gate (.shared/gates/amend.py), on a scratch repository.

What must hold (plan step 6, R2, R3, R6, R7, R9, E1):
- the round script: findings for the writer and a question give another round and no ask
  (fixable work outranks a question); only questions give one ask, every question at once, who is
  asked by the ids; a failing validation gives another round with no review, and carries the last
  report and the failing output; a ready review with no thread open and a pull request marked
  ready is done; a writer that changed nothing and answered nothing, after no amendment, is a
  technical stop, unless it names a conflict, which is asked; a machine failure, a validation
  that cannot run, a conflict with the task text or the pack's format: technical stops;
- the answer is logged once in the right logs, and a round run again logs nothing twice; once the
  amendment is committed, the steps after the log are skipped;
- the amendment refuses a change outside the order's files; written twice before its commit, the
  order is the same (revision one above the committed one) and the `requirements:` line is
  written once; after its commit, nothing is amended;
- the writer's file: absent reads as nothing; a wrong shape refuses; a moved head is a change;
- the start of a round: its number from the last round; an amendment only after a question;
- the writer's input: the first text on round 1, the second after, every placeholder filled;
- the round's validation: a feature sprint with a deploy target rehearses after its gates pass,
  as a foundation does (rc.17 L1): failing gates are a repair with no rehearsal, a failed deploy
  script a repair with the whole of what it printed in the output file, its exit 2 a stop; with
  no deploy target, validate.sh alone;
- the workflow: at most 6 rounds and a failure when they run out; mutation only for a feature
  sprint; the ask is the body's last step;
- the pack commits the writer's work (rc.19, commit_round's own bash): everything it left
  (changed, new, deleted, staged or not) in one commit, pushed; run again, nothing; a writer that
  committed by itself is pushed, nothing more is committed; `writer` reads the pack's commit as a
  change; after the same leftover, the next round's amendment sees only the answer's paths, and a
  round without an answer starts from a clean tree; a mutant a stopped run left is put back by
  the round's restore before the writer, so commit_round never commits it.
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.environ["FAKE_ROOT"]
PACK = os.environ["PACK"]
FAKES = os.environ["FAKES"]
BUN = os.environ.get("BDD_BUN", "bun")
if os.path.isdir(BUN):
    BUN = os.path.join(BUN, "bin", "bun") if os.path.isfile(os.path.join(BUN, "bin", "bun")) else os.path.join(BUN, "bun")
SCRIPTS = os.path.join(PACK, "bdd-deliver", "scripts")
GATES = os.path.join(PACK, ".shared", "gates")
PRELOAD = os.path.join(FAKES, "lib", "archon-script.preload.ts")
fails = 0


def ok(msg):
    print(f"ok   {msg}")


def bad(msg):
    global fails
    fails += 1
    print(f"FAIL {msg}")


def check(cond, msg, detail=""):
    if cond:
        ok(msg)
    else:
        bad(f"{msg}{': ' + str(detail)[:600] if detail else ''}")


GITCFG = os.path.join(ROOT, "gitconfig")
open(GITCFG, "w").write("[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")
GITENV = dict(os.environ, GIT_CONFIG_GLOBAL=GITCFG)


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True, env=GITENV).stdout.strip()


def write(repo, path, text):
    p = os.path.join(repo, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)


def script(name, cwd, artifacts, at=None, once="", **inputs):
    return _twice(name, lambda: _script(name, cwd, artifacts, at, **inputs), cwd, artifacts, once)


def _script(name, cwd, artifacts, at=None, **inputs):
    env = {k: v for k, v in GITENV.items() if not k.startswith("INPUTS_")}
    env.update({f"INPUTS_{k.upper()}": v for k, v in inputs.items()})
    env["ARTIFACTS_DIR"] = artifacts
    env["WORKFLOW_ID"] = "run-fake-1"
    env["PACK_DIR"] = PACK
    commit = at or git(cwd, "rev-parse", "HEAD")
    env["ARCHON_NODE_EXECUTION"] = json.dumps({"attempt": {"checkoutStart": {"kind": "git", "commit": commit}}})
    # The amendment's scripts are shared with bdd-tests (.shared/scripts/amend-<name>.ts).
    path = os.path.join(SCRIPTS, f"{name}.ts")
    if not os.path.isfile(path):
        path = os.path.join(PACK, ".shared", "scripts", f"amend-{name}.ts")
    p = subprocess.run([BUN, "--preload", PRELOAD, path], cwd=cwd, env=env,
                       capture_output=True, text=True, timeout=120)
    try:
        out = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else None
    except (ValueError, IndexError):
        out = None
    return p.returncode, out, p.stderr.strip()


def _fingerprint(cwd, artifacts):
    """What a run of a script left: the checkout's head and status, and every artifact's content."""
    import hashlib
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True).stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=cwd, capture_output=True, text=True).stdout
    files = {}
    for root, _, names in os.walk(artifacts):
        for n in names:
            f = os.path.join(root, n)
            try:
                files[os.path.relpath(f, artifacts)] = hashlib.sha256(open(f, "rb").read()).hexdigest()
            except OSError:
                pass
    return head, status, files


def _twice(name, run_once, cwd, artifacts, once):
    """E1, the twice rule (3a-analysis, change 4): a loop-body script run again with the same
    inputs gives the same result and leaves the checkout and the artifacts as the first run did.
    `once` names why a call is exempt (a second run is meant to differ); it is printed."""
    rc, out, err = run_once()
    if once:
        print(f"once {name}: {once}")
        return rc, out, err
    before = _fingerprint(cwd, artifacts)
    rc2, out2, err2 = run_once()
    after = _fingerprint(cwd, artifacts)
    if (rc2, out2) != (rc, out) or before != after:
        changed = sorted(k for k in set(before[2]) | set(after[2]) if before[2].get(k) != after[2].get(k))
        bad(f"twice {name}: a second run differs: exit {rc}->{rc2}; result same: {out == out2}; "
            f"head/status same: {before[:2] == after[:2]}; artifacts changed: {changed[:6]} {err2[-200:]}")
    return rc, out, err


def gate(repo, *args):
    p = subprocess.run([sys.executable, "-B", os.path.join(GATES, "amend.py"), *args], cwd=repo, capture_output=True,
                       text=True, env=GITENV, timeout=120)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


A = os.path.join(ROOT, "artifacts")
os.makedirs(A)
repo = os.path.join(ROOT, "repo")
os.makedirs(repo)
git(repo, "init", "-q")
write(repo, "README.md", "product\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "base")
base = git(repo, "rev-parse", "HEAD")

# ------------------------------------------------------------------ the round script
DIR = os.path.join(A, "bdd-deliver", "round-1")
os.makedirs(DIR)
report_json = os.path.join(DIR, "report.json")
json.dump({"findings": [{"id": "F1", "ids": ["A12"]}, {"id": "F2", "ids": ["counter/R3"]}]}, open(report_json, "w"))
ROUND = dict(round="1", kind="foundation", machine="[]", conflicts="[]", changed="true", answered="false",
             recorded="null", given="[]", validation_verdict="pass", validation_reason="", validation_output=os.path.join(DIR, "validation.txt"),
             foundation_verdict="null", foundation_report="null", foundation_report_json="null", foundation_asks="null",
             sprint_verdict="null", sprint_report="null", sprint_report_json="null", sprint_asks="null",
             threads_open="null", settle_ask="null", settle_summary="null", ready="null", pr_url="null",
             prev_report="", prev_report_json="", prev_pr_url="", prev_threads_open="", prev_conflicts="")


def decide(**over):
    return script("round", repo, A, **{**ROUND, **over})


ASK_F1 = json.dumps([{"finding": "F1", "role": "architect", "question": "A12 and A14 cannot both hold."}])
rc, out, err = decide(foundation_verdict="correct", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks=ASK_F1, threads_open="0", conflicts=json.dumps([{"ids": ["A3", "A4"], "why": "x"}]))
check(rc == 0 and out["ask"] is False and out["done"] is False and out["reason"] == "another_round",
      "findings for the writer and a question: another round, nobody is asked (R6)", (rc, out, err))

# Stage 3b, run 00dac1c9: a conflict the writer named in a round where fixes outranked the ask was
# never asked. It is carried; the next round with nothing fixable asks it; once asked it is not carried.
carried = out.get("conflicts", "") if out else ""
check(json.loads(carried or "[]") == [{"ids": ["A3", "A4"], "why": "x"}],
      "a writer's conflict not asked in its round is carried to the next", (carried,))
rc, out, err = decide(foundation_verdict="ready", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks="[]", threads_open="0", ready="true", round="2", prev_conflicts=carried)
asks = json.loads(out["asks"]) if out else []
check(rc == 0 and out["ask"] is True and out["done"] is False and len(asks) == 1 and asks[0]["ids"] == ["A3", "A4"]
      and "cannot meet both: x" in asks[0]["question"] and json.loads(out["conflicts"]) == [],
      "the carried conflict is asked once nothing fixable is left, and is not carried past its ask", (rc, out, err))
rc, out, err = decide(foundation_verdict="correct", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks="[]", threads_open="0", round="3", prev_conflicts=carried,
                      conflicts=json.dumps([{"ids": ["A4", "A3"], "why": "x again"}]))
check(rc == 0 and len(json.loads(out["conflicts"])) == 1,
      "the writer naming the carried conflict again (the same ids) is the same conflict", (rc, out, err))

rc, out, err = decide(foundation_verdict="ask", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks=ASK_F1, threads_open="0", conflicts=json.dumps([{"ids": ["counter/R3"], "why": "y"}]),
                      kind="coding")
asks = json.loads(out["asks"]) if out else []
check(rc == 0 and out["ask"] is True and len(asks) == 2 and asks[0]["role"] == "architect" and asks[0]["ids"] == ["A12"]
      and asks[1]["role"] == "owner" and "**Q1**" in out["questions"] and "**Q2**" in out["questions"],
      "only questions: one ask, every question at once, who is asked by the ids", (rc, out, err))

rc, out, err = decide(validation_verdict="repair", prev_report="/r/prev.md", prev_report_json="/r/prev.json", round="2")
check(rc == 0 and out["ask"] is False and out["done"] is False and out["validation_red"].endswith("validation.txt")
      and out["report"] == "/r/prev.md" and out["verdict"] == "red",
      "a failing validation: another round, no review, the last report and the failing output carried", (rc, out, err))

rc, out, err = decide(foundation_verdict="ready", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks="[]", threads_open="0", ready="true", pr_url="https://x/pull/3")
check(rc == 0 and out["done"] is True and out["reason"] == "delivered" and out["pr_url"] == "https://x/pull/3",
      "a ready review, no open thread, the pull request marked ready: done", (rc, out, err))

rc, out, err = decide(foundation_verdict="ready", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks="[]", threads_open="2", prev_threads_open="0")
check(rc == 0 and out["done"] is False and out["ask"] is False, "an open review thread: another round", (rc, out, err))

rc, out, err = decide(foundation_verdict="correct", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks="[]", threads_open="0", changed="false", answered="false", round="3")
check(rc != 0 and "changed nothing and answered nothing" in err, "no change, no answer, no amendment: a technical stop", (rc, err))

rc, out, err = decide(validation_verdict="repair", changed="false", answered="false",
                      conflicts=json.dumps([{"ids": ["A7"], "why": "A7 asks for X, A9 forbids it"}]))
check(rc == 0 and out["ask"] is True and json.loads(out["asks"])[0]["role"] == "architect",
      "no change but a conflict named: the conflict is asked", (rc, out, err))

rc, out, err = decide(foundation_verdict="correct", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks="[]", threads_open="0", changed="false", answered="false", recorded="run-fake-1:round-2", round="3")
check(rc == 0 and out["reason"] == "another_round",
      "no change in a round whose answer was recorded (also one resumed after its commit): another round, not a stop", (rc, out, err))

# The ids an answer changed wait in one file until a review has read them (fault 1).
PENDING = os.path.join(A, "bdd-deliver", "reopened.json")
json.dump(["A1", "counter/R3"], open(PENDING, "w"))
rc, out, err = decide(validation_verdict="repair", given='["A1", "counter/R3"]')
check(rc == 0 and json.load(open(PENDING)) == ["A1", "counter/R3"],
      "a round with no review (a failing validation) keeps the reopened ids for the next review", (rc, err))
json.dump(["A1", "counter/R3", "A9"], open(PENDING, "w"))
rc, out, err = decide(foundation_verdict="correct", foundation_report="r.md", foundation_report_json=report_json,
                      foundation_asks="[]", threads_open="0", given='["A1", "counter/R3"]')
check(rc == 0 and json.load(open(PENDING)) == ["A9"],
      "a round whose review read the reopened ids takes out those, and only those", (rc, err, open(PENDING).read()))
os.remove(PENDING)

rc, out, err = decide(machine=json.dumps(["Docker is not running"]))
check(rc != 0 and "machine failed" in err, "a machine failure: a technical stop", err)
rc, out, err = decide(validation_verdict="stop", validation_reason="the provider refused the credential")
check(rc != 0 and "could not run" in err, "a validation that cannot run: a technical stop", err)
rc, out, err = decide(conflicts=json.dumps([{"ids": ["task", "A3"], "why": "the task text forbids what A3 needs"}]))
check(rc != 0 and "pack's own text" in err, "a conflict with the task text: a technical stop (R9)", err)

rc, out, err = decide(sprint_verdict="ask", sprint_report="s.md", sprint_report_json=report_json, kind="coding",
                      sprint_asks=json.dumps([{"finding": "F2", "role": "owner", "question": "R3 or R4?"}]), threads_open="0")
check(rc == 0 and out["ask"] is True and json.loads(out["asks"])[0]["ids"] == ["counter/R3"] and out["report"] == "s.md",
      "the sprint reviewer's result is read when the foundation's was skipped", (rc, out, err))

# ------------------------------------------------------------------ the order and the amendment
arch = "area: system\ndecisions:\n  - id: A1\n    decision: one\n    verify: {review: read it}\n"
write(repo, "docs/architecture/system.yaml", arch)
write(repo, "docs/architecture/architecture.owner.md", "# The answers\n")
sha = lambda p: __import__("hashlib").sha256(open(os.path.join(repo, p), "rb").read()).hexdigest()  # noqa: E731
order = {"order": 1, "revision": 1, "sprint": 2, "product": 1, "kind": "foundation", "features": [], "base": base,
         "files": [{"path": "docs/architecture/system.yaml", "sha256": sha("docs/architecture/system.yaml")},
                   {"path": "docs/architecture/architecture.owner.md", "sha256": sha("docs/architecture/architecture.owner.md")}],
         "done": "foundation", "review": ["A1"], "operator": []}
write(repo, "docs/order.yaml", json.dumps(order))
git(repo, "add", "-A")
git(repo, "commit", "-qm", "the order, frozen")

rc, out, err = script("start", repo, A, order="docs/order.yaml", previous="", asked="")
check(rc == 0 and out["round"] == 1 and out["kind"] == "foundation" and out["amend"] is False and out["task"].endswith("foundation.md"),
      "start: round 1 of a foundation, no amendment", (rc, out, err))
rc, out, err = script("start", repo, A, order="docs/order.yaml", previous="2", asked="true")
check(rc == 0 and out["round"] == 3 and out["amend"] is True and out["dir"].endswith("round-3"),
      "start: a round after a question begins with the amendment", (rc, out, err))

rec = dict(answer="Q1: keep A1, but say one or two.", questions="**Q1** (for the architect; A1): one?",
           asks=json.dumps([{"role": "architect", "ids": ["A1"], "question": "one?"}]), kind="foundation", features="", round="3", stage="deliver")
rc, out1, err = script("record", repo, A, **rec)
rc2, out2, err2 = script("record", repo, A, **rec)
log = open(os.path.join(repo, "docs/architecture/architecture.owner.md")).read()
check(rc == 0 and rc2 == 0 and out1["committed"] is False and log.count("Q1: keep A1") == 1 and log.count("## Round") == 1
      and out1["logged"] == ["docs/architecture/architecture.owner.md"],
      "the answer is logged once in the architect's log; a round run again logs nothing twice (E1)", (rc, out1, err, err2))

rc, out, err = script("record", repo, A, **{**rec, "kind": "coding", "features": "counter,hist",
                                             "asks": json.dumps([{"role": "owner", "ids": ["hist/R2"], "question": "q"}])})
check(rc == 0 and out["logged"] == ["docs/requirements/hist.owner.md"], "an owner's answer goes to the log of the feature its ids name", (rc, out, err))
os.remove(os.path.join(repo, "docs/requirements/hist.owner.md"))
os.rmdir(os.path.join(repo, "docs/requirements"))

# The answer applied: A1 changed.
write(repo, "docs/architecture/system.yaml", arch.replace("decision: one", "decision: one or two"))
write(repo, "src/app.py", "print(1)\n")
rc, so, se = gate(repo, "check", "--kind", "foundation", "--round", "3")
check(rc == 1 and "outside the order's files: src/app.py" in se, "the amendment refuses a change outside the order's files", (rc, se))
os.remove(os.path.join(repo, "src/app.py"))
os.rmdir(os.path.join(repo, "src"))
uorder = json.loads(open(os.path.join(repo, "docs/order.yaml")).read())
git(repo, "stash", "-q")
uorder["files"].append({"path": "ops/reset.sh", "unseal": "A1"})
write(repo, "docs/order.yaml", json.dumps(uorder))
write(repo, "ops/reset.sh", "echo reset\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "an order with an unseal entry")
write(repo, "ops/reset.sh", "echo reset; echo the answer\n")
rc, so, se = gate(repo, "check", "--kind", "foundation", "--round", "3")
check(rc == 1 and "ops/reset.sh" in se and "unseal" in se,
      "the amendment refuses an answer applied to an `unseal` file: the writer's code, not the answer's text", (rc, se))
git(repo, "checkout", "-q", "--", "ops/reset.sh")
git(repo, "stash", "pop", "-q")
rc, so, se = gate(repo, "check", "--kind", "foundation", "--round", "3")
check(rc == 1 and "architecture.py" in se, "the amendment runs the kind's gates (here they fail: no complete architecture)", (rc, se[-300:]))

rc, o1, e1 = gate(repo, "order", "--round", "3")
first = open(os.path.join(repo, "docs/order.yaml")).read()
rc2, o2, e2 = gate(repo, "order", "--round", "3")
second = open(os.path.join(repo, "docs/order.yaml")).read()
j1 = json.loads(o1) if rc == 0 else {}
check(rc == 0 and rc2 == 0 and first == second and j1.get("revision") == 2 and j1.get("reopened") == ["A1"]
      and "docs/architecture/architecture.owner.md" in j1.get("paths", []) and "docs/order.yaml" in j1.get("paths", []),
      "the order written twice before its commit is the same: revision 2, A1 reopened (E1)", (rc, o1, e1, rc2, e2))
import yaml  # noqa: E402  (the gates' own dependency)
new = yaml.safe_load(second)
check(new["files"][0]["sha256"] == sha("docs/architecture/system.yaml") and new["review"] == ["A1"],
      "the order's hashes are the files' as amended, its review list read again", new)

git(repo, "add", "-A")
git(repo, "commit", "-qm", "clarification", "-m", "bdd-deliver-amendment: run-fake-1:round-2")
rc, o3, e3 = gate(repo, "order", "--round", "3")
check(rc == 0 and json.loads(o3)["amended"] is False, "after the amendment's commit, nothing is amended again", (rc, o3, e3))
rc, out, err = script("record", repo, A, **rec)
check(rc == 0 and out["committed"] is True, "once its commit is made, the amendment is known as done (its key)", (rc, out, err))

# A feature sprint: the `requirements:` line, once, before the gates.
corder = dict(order, kind="coding", features=["counter"], done="all")
write(repo, "docs/order.yaml", json.dumps(corder))
write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules: []\n")
corder["files"] = corder["files"] + [{"path": "docs/requirements/counter.yaml", "sha256": sha("docs/requirements/counter.yaml")}]
write(repo, "docs/order.yaml", json.dumps(corder))
git(repo, "add", "-A")
git(repo, "commit", "-qm", "a feature sprint's order")
write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules: []\nnote: changed\n")
gate(repo, "check", "--kind", "coding", "--round", "4")
gate(repo, "check", "--kind", "coding", "--round", "4")
lines = [ln for ln in open(os.path.join(repo, "tests/changes.md")).read().splitlines() if ln.startswith("requirements:")]
check(len(lines) == 1 and "docs/requirements/counter.yaml" in lines[0],
      "a feature sprint's amendment writes its `requirements:` line once, run twice (E1)", lines)
git(repo, "checkout", "-q", "--", ".")
subprocess.run(["git", "clean", "-qfd", "--", "tests"], cwd=repo, env=GITENV)
# An answer that changes no text (rc.18, B): only its log changed, which the amendment commits with
# the order; the history calls both requirements, so the line is written for it too.
write(repo, "docs/requirements/counter.owner.md", "# The answers\n\n## Round 5\n\nQ1: none, keep it as it is.\n")
gate(repo, "check", "--kind", "coding", "--round", "5")
lines = [ln for ln in open(os.path.join(repo, "tests/changes.md")).read().splitlines()
         if ln.startswith("requirements:")] if os.path.isfile(os.path.join(repo, "tests/changes.md")) else []
check(lines == ["requirements: the answer in round 5 of this delivery changed docs/requirements/counter.owner.md"],
      "an answer that changes only its log writes its `requirements:` line (the history calls the log requirements)", lines)
os.remove(os.path.join(repo, "docs/requirements/counter.owner.md"))
subprocess.run(["git", "clean", "-qfd", "--", "tests"], cwd=repo, env=GITENV)
# The same `requirements:` line an earlier sprint committed (rc.18): the amendment adds it again, so
# the history sees a line gained after the code started. In a clone, the rest of this file untouched.
NOTE = "requirements: the answer in round 6 of this delivery changed docs/requirements/counter.owner.md"
notes = os.path.join(ROOT, "repo-notes")
subprocess.run(["git", "clone", "-q", repo, notes], check=True, env=GITENV, capture_output=True)
noted_base = git(notes, "rev-parse", "HEAD")
write(notes, "tests/changes.md", NOTE + "\n")
git(notes, "add", "-A")
git(notes, "commit", "-qm", "an earlier sprint's line")
write(notes, "src/app.py", "print(1)\n")
git(notes, "add", "-A")
git(notes, "commit", "-qm", "code")
write(notes, "docs/requirements/counter.owner.md", "# The answers\n\n## Round 6\n\nQ1: none, keep it as it is.\n")
gate(notes, "check", "--kind", "coding", "--round", "6")
count = open(os.path.join(notes, "tests/changes.md")).read().splitlines().count(NOTE)
git(notes, "add", "-A")
git(notes, "commit", "-qm", "clarification")
HP = os.path.join(ROOT, "pack-history")
shutil.copytree(PACK, HP, ignore=shutil.ignore_patterns(".git", ".archon", "fakes", "node_modules", "__pycache__"))
open(os.path.join(HP, ".shared", "gates", "requirements.py"), "w").write('print("requirements: stand-in, pass")\n')
h = subprocess.run([sys.executable, "-B", os.path.join(HP, ".shared", "gates", "tests.py"), "history"], cwd=notes,
                   capture_output=True, text=True, env=dict(GITENV, BASE=noted_base), timeout=300)
check(count == 2 and h.returncode == 0 and "history: requirements and tests before code at" in h.stdout,
      "the line an earlier sprint committed is written again by this amendment, and the history passes", (count, h.stdout, h.stderr[-300:]))

# ------------------------------------------------------------------ the amendment's save (fault 3)
FH = os.path.join(ROOT, "forge")
os.makedirs(FH)
manifest = json.dumps({"version": 1, "complete": True, "progress": ["requirements"], "entries": []}, indent=1)
state = {"repos": [{"host": "github.com", "path": "acme/shop", "default_branch": "main", "branches": {"main": base},
                    "issues": [{"number": 7, "title": "Sprint 2", "state": "open", "labels": [], "author": "owner", "comments": [],
                                "body": "<!-- bdd:sprint -->\n\n<!-- bdd:manifest -->\n## bdd: what this ticket carries\n\n~~~~json\n"
                                        + manifest + "\n~~~~\n"}]}],
         "items": [{"key": "issue-7", "projectKey": "acme/shop", "runs": ["fake-run"]}]}
json.dump(state, open(os.path.join(FH, "state.json"), "w"))
sys.path.insert(0, os.path.join(FAKES, "lib"))
from fake import host  # noqa: E402  (fakes/lib/fake.py: a pack script against the fake host)
p = host(".shared/scripts/amend-save.ts", state=os.path.join(FH, "state.json"), cwd=repo,
         inputs={"paths": "docs/order.yaml", "repo_host": "github.com", "repo_path": "acme/shop"},
         env_extra={"GIT_CONFIG_GLOBAL": GITENV["GIT_CONFIG_GLOBAL"]})
after = json.load(open(os.path.join(FH, "state.json")))["repos"][0]["issues"][0]["body"]
saved = json.loads(after.split("~~~~json\n", 1)[1].split("\n~~~~", 1)[0]) if "~~~~json" in after else {}
check(p.rc == 0 and saved.get("complete") is True and saved.get("progress") == ["requirements"]
      and [e["path"] for e in saved.get("entries", [])] == ["docs/order.yaml"],
      "the amendment's save keeps the sprint ticket complete, its progress as it was (a new run can take the order)",
      (p.rc, p.err[-800:], saved))

# ------------------------------------------------------------------ the writer's file
D2 = os.path.join(A, "w")
os.makedirs(D2)
before = json.dumps({"kind": "git", "commit": git(repo, "rev-parse", "HEAD")})
rc, out, err = script("writer", repo, A, writer=os.path.join(D2, "writer.json"), dir=D2, before=before)
check(rc == 0 and out["changed"] is False and out["answered"] is False and out["conflicts"] == "[]",
      "no writer's file and no commit: nothing answered, nothing changed", (rc, out, err))
json.dump({"answers": [{"finding": "F1", "answer": "declined", "evidence": "ops/reset.sh:3 already drops it"}],
           "conflicts": [], "machine": []}, open(os.path.join(D2, "writer.json"), "w"))
write(repo, "src/x.py", "x = 1\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "the writer's fix")
rc, out, err = script("writer", repo, A, writer=os.path.join(D2, "writer.json"), dir=D2, before=before)
check(rc == 0 and out["changed"] is True and out["answered"] is True and "F1" in open(out["answers"]).read(),
      "a moved head is a change; the answers are written for the reviewer (R2)", (rc, out, err))
json.dump({"answers": [{"finding": "F1", "answer": "maybe"}]}, open(os.path.join(D2, "writer.json"), "w"))
rc, out, err = script("writer", repo, A, writer=os.path.join(D2, "writer.json"), dir=D2, before=before)
check(rc != 0 and "an answer is" in err, "a writer's file of the wrong shape refuses", err)
last = os.path.join(D2, "last-report.json")
json.dump({"findings": [{"id": "F1", "for": "writer"}, {"id": "F3", "for": "writer"}, {"id": "F4", "for": "person"}]}, open(last, "w"))
json.dump({"answers": [{"finding": "F1", "answer": "fixed", "evidence": "ops/reset.sh now drops the table"}],
           "conflicts": [], "machine": []}, open(os.path.join(D2, "writer.json"), "w"))
rc, out, err = script("writer", repo, A, writer=os.path.join(D2, "writer.json"), dir=D2, before=before, report_json=last)
text = open(out["answers"]).read() if out else ""
check(rc == 0 and out["answered"] is True and out["unanswered"] == "F3" and "**F3**: declined. No evidence given" in text
      and "F4" not in text,
      "a finding for the writer it did not answer goes to the reviewer as declined with no evidence (the R2 count runs)", (rc, out, err))

# ------------------------------------------------------------------ the writer's input
rc, out, err = script("brief", repo, A, round="1", kind="foundation", dir=D2, order="docs/order.yaml",
                      repo="github.com/acme/counter", report="", validation="", logged="[]")
check(rc == 0 and "You deliver one task" in out["work"] and "{{" not in out["work"]
      and open(os.path.join(PACK, ".shared/tasks/foundation.md")).read().strip() in out["work"]
      and "/.shared/docs/architecture-format.md`, `" in out["work"] and "/.shared/docs/tests-format.md`" in out["work"],
      "round 1: the first text, the task text word for word, every placeholder filled; a foundation's writer is "
      "given the formats of app.yaml and of the tests", (rc, err))
json.dump(["counter/R3"], open(os.path.join(A, "bdd-deliver", "reopened.json"), "w"))
rc, out, err = script("brief", repo, A, round="2", kind="coding", dir=D2, order="docs/order.yaml",
                      repo="github.com/acme/counter", report="/a/report.md", validation="/a/validation.txt",
                      logged='["docs/requirements/counter.owner.md"]')
check(rc == 0 and "You continue one task" in out["work"] and "/a/report.md" in out["work"] and "/a/validation.txt" in out["work"]
      and "counter/R3" in out["work"] and "{{" not in out["work"],
      "a later round: the second text, with the last report, the failing validation and the reopened ids", (rc, err))
json.dump(["counter/R3"], open(os.path.join(A, "bdd-deliver", "reopened.json"), "w"))
rc, out, err = script("brief", repo, A, round="3", kind="coding", dir=D2, order="docs/order.yaml",
                      repo="github.com/acme/counter", report="/a/report.md", validation="/a/validation.txt", logged="[]")
check(rc == 0 and json.loads(out["reopened"]) == ["counter/R3"] and "counter/R3, and no review has read them since" in out["work"],
      "a round after a red one (or resumed after its amendment's commit) still names the reopened ids, and hands them to the reviewer",
      (rc, err, out and out["reopened"]))
os.remove(os.path.join(A, "bdd-deliver", "reopened.json"))

# ------------------------------------------------------------------ the validation of a round
def deliver_check(order_doc, *extra):
    write(repo, "docs/order.yaml", json.dumps(order_doc))
    out = os.path.join(ROOT, "validation.txt")
    p = subprocess.run([sys.executable, "-B", os.path.join(GATES, "deliver_check.py"), "--order", "docs/order.yaml", "--out", out, *extra],
                       cwd=repo, capture_output=True, text=True, env=GITENV, timeout=600)
    try:
        return p.returncode, json.loads(p.stdout.strip().splitlines()[-1]), open(out).read()
    except (ValueError, IndexError, OSError):
        return p.returncode, {}, p.stderr


rc, res, text = deliver_check(dict(order, done="bogus"))
check(rc == 0 and res.get("verdict") == "stop", "a validation the order cannot name: stop, not a writer's repair", (rc, res))
rc, res, text = deliver_check(dict(order, kind="coding", features=["counter"], done="all"))
check(rc == 0 and res.get("verdict") == "repair" and "a gate fails" in text and res.get("head") == git(repo, "rev-parse", "HEAD"),
      "a failing full validation: repair, its output written for the writer and the reviewer, at this head", (rc, res, text[-300:]))
write(repo, "docs/architecture/app.yaml", "version: 2\napp:\n  start: [bash, s.sh]\ndeploy:\n  deploy: [bash, ops/deploy/deploy.sh]\n"
      "  files: [host.json]\n")
rc, res, text = deliver_check(order)
check(rc == 0 and res.get("verdict") == "stop" and "needs" in res.get("reason", ""),
      "a foundation with a deploy target and no pull request: the rehearsal cannot run, a stop", (rc, res))

# A feature sprint's round with a deploy target (rc.17 L1): the rehearsal follows its gates, as a
# foundation's does. The real deliver_check, author_check and frozen.py; a stand-in validate.sh and
# a stand-in rehearsal (snapshot.py), each logging how it was called.
import shutil  # noqa: E402

STAND = os.path.join(ROOT, "standin")
shutil.copytree(os.path.join(PACK, ".shared"), os.path.join(STAND, ".shared"),
                ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
SLOG, SEXIT, SREH, SOUT = (os.path.join(ROOT, n) for n in ("standin.log", "standin.exit", "rehearse.json", "standin.out"))
open(os.path.join(STAND, ".shared", "gates", "validate.sh"), "w").write(
    f'#!/usr/bin/env bash\necho "validate.sh $*" >> {SLOG}\necho "== stand-in gates: $*"\n'
    f'if [ -f {SOUT} ]; then cat {SOUT}; fi\nexit "$(cat {SEXIT})"\n')
open(os.path.join(STAND, ".shared", "deploy", "snapshot.py"), "w").write(
    f'import sys\nopen({SLOG!r}, "a").write("snapshot.py " + " ".join(sys.argv[1:]) + "\\n")\n'
    f'print(open({SREH!r}).read())\n')
feature = dict(order, kind="coding", features=["counter"], done="all",
               files=order["files"] + [{"path": "ops/reset.sh", "sha256": "0" * 64, "unseal": "the sprint's data"}])


def standin(gates, rehearsal, order_doc=feature):
    open(SLOG, "w").close()
    open(SEXIT, "w").write(f"{gates}\n")
    open(SREH, "w").write(json.dumps(rehearsal))
    write(repo, "docs/order.yaml", json.dumps(order_doc))
    out = os.path.join(ROOT, "validation.txt")
    p = subprocess.run([sys.executable, "-B", os.path.join(STAND, ".shared", "gates", "deliver_check.py"), "--order", "docs/order.yaml",
                        "--out", out, "--base", base, "--repo", "github.com/acme/counter", "--pr", "7"],
                       cwd=repo, capture_output=True, text=True, env=GITENV, timeout=600)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), open(out).read(), open(SLOG).read().splitlines()
    except (ValueError, IndexError, OSError):
        return {}, p.stderr, []


res, text, calls = standin(1, {"verdict": "pass"})
check(res.get("verdict") == "repair" and calls == [f"validate.sh all --base {base} --allow ops/reset.sh"] and "== stand-in gates" in text,
      "a feature sprint with a deploy target, its gates failing: repair, no rehearsal", (res, calls))
check((res.get("stage"), res.get("class"), res.get("command")) == ("gates", "gates", ""),
      "its gates failing: stage and class `gates`, no command", res)
log = "deploy.deploy exited 1\n" + "".join(f"build line {i:05d}\n" for i in range(700)) + "Error: Module not found: Can't resolve './x'"
res, text, calls = standin(0, {"verdict": "repair", "class": "script", "reason": log, "command": "deploy"})
check((res.get("stage"), res.get("class"), res.get("command")) == ("rehearsal", "script", "deploy"),
      "a failed rehearsal's stage, class and command reach the round's result (rc.23 E56: the decision reads them)", res)
check(res.get("verdict") == "repair"
      and calls[-1] == 'snapshot.py rehearse --repo github.com/acme/counter --pr 7 --mode all --unsealed ["ops/reset.sh"]'
      and calls[0] == f"validate.sh all --base {base} --allow ops/reset.sh",
      "its gates passing: the rehearsal on the test environment runs, of this pull request", (res, calls))
check(log in text and "== rehearsal (rehearsal): repair script" in text and len(res.get("reason", "")) <= 1500,
      "a failed deploy script: repair, all it printed in the round's output file, the JSON reason short",
      (len(text), res.get("reason", "")[:100]))
res, text, calls = standin(0, {"verdict": "stop", "class": "provider", "reason": "deploy.deploy exited 2: the credential refused (401)"})
check(res.get("verdict") == "stop" and "401" in res.get("reason", ""), "a script's exit 2 in the rehearsal: stop, with the reason", res)
res, text, calls = standin(0, {"verdict": "pass", "class": "", "reason": ""})
check(res.get("verdict") == "pass" and len(calls) == 2, "the gates and the rehearsal passing: pass", (res, calls))
# rc.23 A2: one gate prints 30,000 characters; the output is cut per gate, so every gate's line and
# the "== gates" block reach the round's output file (a cut at the end kept the last 12,000 alone).
GATE_LINES = ["== python3 frozen.py check --allow ops/reset.sh", "== python3 requirements.py", "== python3 tests.py history",
              "== python3 tests.py final", "== gates", "== all gates pass"]
loud = "".join(f"history: test {i:05d} has no line in tests/changes.md\n" for i in range(600))
open(SOUT, "w").write(f"{GATE_LINES[0]}\nfrozen: 12 files as recorded\n{GATE_LINES[1]}\nrequirements: pass\n{GATE_LINES[2]}\n{loud}"
                      f"{GATE_LINES[3]}\ntests final: pass\n{GATE_LINES[4]}\npass  python3 frozen.py check --allow ops/reset.sh\n"
                      f"pass  python3 requirements.py\npass  python3 tests.py history\npass  python3 tests.py final\n{GATE_LINES[5]}\n")
res, text, calls = standin(0, {"verdict": "pass", "class": "", "reason": ""})
os.remove(SOUT)
check(len(loud) > 30000 and res.get("verdict") == "pass" and all(line in text.split("\n") for line in GATE_LINES)
      and "characters of this gate's output left out" in text and "pass  python3 tests.py final" in text
      and "has no line" in text and len(text) < 12000,
      "a gate that prints 30,000 characters: every gate's line and the `== gates` block stay in the round's output, "
      "the long gate keeps its head and its end", (len(text), text[:300]))
os.remove(os.path.join(repo, "docs/architecture/app.yaml"))
res, text, calls = standin(0, {"verdict": "stop", "class": "provider", "reason": "never read"})
check(res.get("verdict") == "pass" and calls == [f"validate.sh all --base {base} --allow ops/reset.sh"],
      "a feature sprint with no deploy target: validate.sh alone, no rehearsal", (res, calls))
git(repo, "checkout", "-q", "--", ".")

# ------------------------------------------------------------------ the workflow's shape
wf = yaml.safe_load(open(os.path.join(PACK, "bdd-deliver", "bdd-deliver.yaml")))
loop = wf["nodes"][0]["loop_group"]
body = {n["id"]: n for n in loop["nodes"]}
check(loop["max_iterations"] == 6 and loop["on_exhausted"] == "fail", "at most 6 rounds; running out fails the run", loop)
check("kind == 'coding'" in body["mutate"]["when"], "the mutation step runs only in a feature sprint", body["mutate"]["when"])
needed = {d for n in loop["nodes"] for d in n.get("depends_on", [])}
sinks = [i for i in body if i not in needed]
check(sinks == ["ask"] and "wait" in body["ask"], "the ask is the body's only last step (asked last)", sinks)
check("validate.output.verdict == 'pass'" in body["review_foundation"]["when"] and
      "validate.output.verdict == 'pass'" in body["review_sprint"]["when"], "no review of a red tree", "")

# ------------------------------------------------------------------ the pack commits the writer's work (rc.19)
# commit_round's own bash, taken from bdd-deliver.yaml, on a scratch product with a bare remote as
# GitHub; a script stands for the writer. Archon single-quotes a node output it substitutes into bash.
import shlex  # noqa: E402


def deliver_node(node_id, cwd, values):
    node = next(n for n in loop["nodes"] if n["id"] == node_id)
    body = node["bash"].replace("$PACK_DIR", PACK)
    for ref in sorted(values, key=len, reverse=True):
        body = body.replace(ref, shlex.quote(values[ref]))
    p = subprocess.run(["bash", "-c", body], cwd=cwd, capture_output=True, text=True, env=GITENV, timeout=120)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def product(name):
    d = os.path.join(ROOT, "cr", name)
    bare = d + ".git"
    os.makedirs(d)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True, env=GITENV)
    git(d, "init", "-q")
    write(d, "README.md", "product\n")
    write(d, "ops/old.sh", "echo old\n")
    write(d, "docs/requirements/counter.yaml", "feature: counter\nrules: []\n")
    git(d, "add", "-A")
    git(d, "commit", "-qm", "the foundation")
    b = git(d, "rev-parse", "HEAD")
    write(d, "docs/order.yaml", json.dumps({"order": 1, "revision": 1, "sprint": 2, "product": 1, "kind": "coding", "features": ["counter"],
                                            "base": b, "done": "all", "review": [], "operator": [],
                                            "files": [{"path": "docs/requirements/counter.yaml", "sha256": sha_of(d, "docs/requirements/counter.yaml")}]}))
    git(d, "add", "-A")
    git(d, "commit", "-qm", "requirements: the order, frozen")
    git(d, "remote", "add", "origin", bare)
    git(d, "switch", "-q", "-c", "sprint")
    git(d, "push", "-q", "origin", "HEAD:refs/heads/sprint")
    return d, bare


def sha_of(d, rel):
    import hashlib
    return hashlib.sha256(open(os.path.join(d, rel), "rb").read()).hexdigest()


def leftover(d):
    """What a writer may leave: a change, a new file, a deletion, a staged new file."""
    write(d, "README.md", "product, changed\n")
    write(d, "src/a.py", "a = 1\n")
    os.remove(os.path.join(d, "ops/old.sh"))
    write(d, "src/b.py", "b = 2\n")
    git(d, "add", "src/b.py")


def pushed(d, bare):
    there = subprocess.run(["git", "--git-dir", bare, "rev-parse", "refs/heads/sprint"], capture_output=True, text=True).stdout.strip()
    return there == git(d, "rev-parse", "HEAD")


CR = {"$start.output.round": "1", "$implement.output.summary": "built the counter; it's done"}
d, bare = product("leftover")
start_ = git(d, "rev-parse", "HEAD")
leftover(d)
count = int(git(d, "rev-list", "--count", "HEAD"))
rc, out, err = deliver_node("commit_round", d, {**CR, "$INPUTS.repo": f"file:{bare}"})
got = json.loads(out) if rc == 0 else {}
files = sorted(git(d, "show", "--name-only", "--format=", "HEAD").split())
check(rc == 0 and got.get("committed") is True and got.get("head") == git(d, "rev-parse", "HEAD")
      and int(git(d, "rev-list", "--count", "HEAD")) == count + 1 and files == ["README.md", "ops/old.sh", "src/a.py", "src/b.py"]
      and git(d, "log", "-1", "--format=%s%n%b").strip() == "code: round 1\nbuilt the counter; it's done"
      and git(d, "status", "--porcelain", "--untracked-files=all") == "" and pushed(d, bare),
      "commit_round commits everything the writer left (changed, new, deleted, staged or not) in one commit, and pushes it",
      (rc, out, err[-300:], files))
rc, out, err = deliver_node("commit_round", d, {**CR, "$INPUTS.repo": f"file:{bare}"})
check(rc == 0 and json.loads(out).get("committed") is False and int(git(d, "rev-list", "--count", "HEAD")) == count + 1,
      "commit_round run again commits nothing", (rc, out, err[-300:]))
D3 = os.path.join(A, "w3")
os.makedirs(D3)
rc, out, err = script("writer", d, A, writer=os.path.join(D3, "writer.json"), dir=D3, before=json.dumps({"kind": "git", "commit": start_}))
check(rc == 0 and out["changed"] is True, "writer, after commit_round: the pack committed, so the writer changed something", (rc, out, err))
head_ = git(d, "rev-parse", "HEAD")
rc, out, err = deliver_node("commit_round", d, {**CR, "$INPUTS.repo": f"file:{bare}"})
rc2, out2, err2 = script("writer", d, A, writer=os.path.join(D3, "writer.json"), dir=D3, before=json.dumps({"kind": "git", "commit": head_}))
check(rc == 0 and rc2 == 0 and out2["changed"] is False, "writer, after a commit_round with nothing to commit: nothing changed", (rc2, out2, err2))

d, bare = product("self")
write(d, "src/c.py", "c = 3\n")
git(d, "add", "src/c.py")
git(d, "commit", "-qm", "the writer committed by itself")
count = git(d, "rev-list", "--count", "HEAD")
rc, out, err = deliver_node("commit_round", d, {**CR, "$INPUTS.repo": f"file:{bare}"})
check(rc == 0 and json.loads(out).get("committed") is False and git(d, "rev-list", "--count", "HEAD") == count and pushed(d, bare),
      "a writer that committed by itself: commit_round commits nothing, and the remote holds HEAD", (rc, out, err[-300:]))

# A run stopped by force while a mutant was in the code (5b): the mutant is in a tracked file and
# the journal in the git folder. The round's restore puts the code back before the writer and
# commit_round; without it, commit_round would commit and push the mutant.
d, bare = product("mutant")
held = git(d, "rev-parse", "HEAD")
write(d, "ops/old.sh", "echo mutant\n")
journal = os.path.join(d, git(d, "rev-parse", "--git-dir"), "bdd-mutation.json")
json.dump({"paths": ["ops/old.sh"], "created": [], "dirty": []}, open(journal, "w"))
ids = [n["id"] for n in loop["nodes"]]
brief_deps = next(n for n in loop["nodes"] if n["id"] == "brief")["depends_on"]
r0 = deliver_node("restore", d, {}) if "restore" in ids else (None, "", "no restore node")
rc, out, err = deliver_node("commit_round", d, {**CR, "$INPUTS.repo": f"file:{bare}"})
remote = subprocess.run(["git", "--git-dir", bare, "rev-parse", "refs/heads/sprint"], capture_output=True, text=True).stdout.strip()
check(r0[0] == 0 and "restore" in brief_deps and open(os.path.join(d, "ops/old.sh")).read() == "echo old\n"
      and not os.path.exists(journal) and rc == 0 and json.loads(out).get("committed") is False and git(d, "rev-parse", "HEAD") == held
      and remote == held,
      "a mutant a stopped run left: restore puts the code back before the writer, and commit_round commits nothing of it",
      (r0, brief_deps, rc, out, err[-300:]))
rc, out, err = deliver_node("restore", d, {}) if "restore" in ids else (None, "", "")
check(rc == 0 and git(d, "status", "--porcelain", "--untracked-files=all") == "", "restore with no journal changes nothing", (rc, err))

# The same leftover, with and without an answer: after commit_round the next round's amendment sees
# only the answer's paths, and the round without an answer starts from the same clean tree.
PROBE = "import sys; sys.path.insert(0, sys.argv[1]); import amend; print(' '.join(amend.answer_paths('deliver')))"
for asked in (False, True):
    d, bare = product(f"next-{asked}")
    leftover(d)
    rc, out, err = deliver_node("commit_round", d, {**CR, "$INPUTS.repo": f"file:{bare}"})
    clean_after = git(d, "status", "--porcelain", "--untracked-files=all") == ""
    if not asked:
        check(rc == 0 and clean_after, "without an answer, the next round starts from a clean tree", (rc, err[-300:]))
        continue
    write(d, "docs/requirements/counter.yaml", "feature: counter\nrules: []\nnote: the answer\n")
    write(d, "docs/requirements/counter.owner.md", "# The answers\n\n## Round 1\n\nQ1: say so.\n")
    seen = subprocess.run([sys.executable, "-B", "-c", PROBE, GATES], cwd=d, capture_output=True, text=True, env=GITENV).stdout.split()
    rc2, so, se = gate(d, "check", "--kind", "coding", "--round", "2")
    check(rc == 0 and clean_after and seen == ["docs/requirements/counter.owner.md", "docs/requirements/counter.yaml"]
          and "outside the order" not in se,
          "with an answer, after the same leftover and commit_round, the amendment's check sees only the answer's paths",
          (rc, seen, se[-300:]))

print(f"== {fails} failed")
sys.exit(1 if fails else 0)
