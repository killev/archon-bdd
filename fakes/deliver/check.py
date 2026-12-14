#!/usr/bin/env python3
"""bdd-deliver's plumbing, model-free: since rc.23 S7 its rounds are the shared round's (bdd-round), so
the cases drive `.shared/gates/round.py`'s steps (pick, after, gate, commit, decide; place deliver) with
the state and the node outputs the block gives them, and the amendment gate (.shared/gates/amend.py)
and the round's validation (deliver_check.py), on scratch repositories.

What must hold (plan step 6, R2, R3, R6, R7, R9, E1; rc.23 S7, B1):
- the decision (round.py decide, policy deliver): findings for the writer and a question give another
  turn and no ask (fixable work outranks a question); only questions give one ask, every question at
  once, who is asked by the ids; a failing validation gives another turn with no review, and carries
  the last report and the failing output; a ready review with no thread open and a pull request
  marked ready is done; a writer that changed nothing and answered nothing, after no amendment, is
  a technical stop, unless it names a conflict, which is asked; a machine failure, a validation that
  cannot run: technical stops; B1: a conflict that names nothing but `task` or `format` is a
  technical stop, any other is asked, `task` and `format` left out of the ids that choose who is
  asked and of the ids shown, with text 8 at the question's end;
- the answer is logged once in the right logs by pick, and an iteration run again logs nothing
  twice; once the amendment is committed, its turn is found and gets no writer;
- the amendment refuses a change outside the order's files (since S7 also a test: the tests are a
  `tests` turn's); written twice before its commit, the order is the same (revision one above the
  committed one) and the `requirements:` line is written once; after its commit, nothing is amended;
  its ticket save (round-save.ts, mode amend) keeps the ticket complete;
- the writer's file (round.py after): absent reads as nothing; a wrong shape stops; a finding it did
  not answer goes to the reviewer declined; a moved head is a change; a path under docs/ or a sealed
  file stops before anything is committed;
- the turn (round.py pick): the order's kind, the turn's folder and the task text for the nine nodes;
  an amend turn after a question, with no order kind (the nine nodes skipped);
- the writer's input (pick's prompt): first.md in author turn 1, again.md after, every placeholder
  filled; a turn after a red one still names the reopened ids and hands them to the reviewer;
- the round's validation: a feature sprint with a deploy target rehearses after its gates pass,
  as a foundation does (rc.17 L1): failing gates are a repair with no rehearsal, a failed deploy
  script a repair with the whole of what it printed in the output file, its exit 2 a stop; with
  no deploy target, validate.sh alone; a deploy block whose files are [] is a deploy target (rc.24 A1);
- the workflow: bdd-deliver's loop is one include of the block, a fuse of 30 iterations that fails
  when it runs out; the bound is round.py's: 6 author turns, one more per answer; mutation only for
  a feature sprint, the validation only on the delivery's author turn, no review of a red tree; the
  ask is the block's only last step;
- the pack commits the writer's work (round.py commit of an author turn): everything it left
  (changed, new, deleted, staged or not) in one commit `code: round <n>`, pushed; run again,
  nothing; a writer that committed by itself has its commit taken back, and the pack's commit holds
  its work (A1, rc23-codex-triage.md); the pack's commit
  counts as the turn's change, and a turn with nothing to commit that answered nothing stops; after
  the same leftover, the next turn's amendment sees only the answer's paths, and a turn without an
  answer starts from a clean tree; a mutant a stopped run left is put back by pick before the
  writer, so the commit never holds it.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import yaml  # the gates' own dependency

ROOT = os.environ["FAKE_ROOT"]
PACK = os.environ["PACK"]
FAKES = os.environ["FAKES"]
GATES = os.path.join(PACK, ".shared", "gates")
ROUND_PY = os.path.join(GATES, "round.py")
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


def sha_of(d, rel):
    return hashlib.sha256(open(os.path.join(d, rel), "rb").read()).hexdigest()


def jload(path, default=None):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return default


def _fingerprint(cwd, artifacts):
    """What a run of a step left: the checkout's head and status, and every artifact's content."""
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
    """E1, the twice rule (3a-analysis, change 4): a loop-body step run again with the same inputs
    gives the same result and leaves the checkout and the artifacts as the first run did. `once`
    names why a call is exempt (a second run is meant to differ); it is printed."""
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


# The block's `with:` from bdd-deliver.yaml, as the round's steps read them (INPUTS_*).
RID = "run-fake-1"
INPUTS0 = {"place": "deliver", "upstream": "order", "review": "code", "policy": "deliver", "whom": "ids", "bound": "6",
           "order": "docs/order.yaml", "repo": "github.com/acme/counter", "pull_request": "", "base": "", "since": "", "mutate": ""}
NODE_ENV = ("PREV_ASK", "PREV_DECIDE", "THIS_WRITE", "THIS_APPLY", "THIS_CODE", "THIS_GATE", "THIS_REVIEW", "THIS_REVIEW_SOURCE",
            "THIS_REVIEW_TESTS", "THIS_AFTER", "THIS_VALIDATE", "THIS_PR", "THIS_REVIEW_FOUNDATION", "THIS_REVIEW_SPRINT",
            "THIS_SETTLE", "THIS_THREADS", "THIS_READY")


def step(name, cwd, art, inputs=None, rid=RID, once="", **outputs):
    """round.py <name> in the checkout, as the block's node runs it: the place's inputs, the run's id and
    artifacts, and the node outputs it reads (a skipped node's: empty; a value not a string: its JSON,
    as Archon substitutes a node's output). Run twice unless `once` says why not (E1)."""
    def go():
        env = {k: v for k, v in GITENV.items() if not k.startswith("INPUTS_") and k not in NODE_ENV}
        env.update({f"INPUTS_{k.upper()}": v for k, v in {**INPUTS0, **(inputs or {})}.items()})
        env.update(ARTIFACTS_DIR=art, ARCHON_NODE_EXECUTION=json.dumps({"runId": rid}), PACK_DIR=PACK)
        env.update({k: "" if v is None else v if isinstance(v, str) else json.dumps(v) for k, v in outputs.items()})
        p = subprocess.run([sys.executable, "-B", ROUND_PY, name], cwd=cwd, env=env, capture_output=True, text=True, timeout=300)
        try:
            out = json.loads(p.stdout) if p.returncode == 0 else None
        except ValueError:
            out = None
        return p.returncode, out, p.stderr.strip()
    return _twice(f"round.py {name}", go, cwd, art, once)


class Turns:
    """One run of bdd-deliver's loop in a checkout: its artifacts, its run id, the inputs it gives."""
    n = 0

    def __init__(self, d, bare=None, rid=RID):
        Turns.n += 1
        self.d, self.rid = d, rid
        self.art = os.path.join(ROOT, "art", str(Turns.n))
        os.makedirs(self.art)
        self.inputs = {"repo": f"file:{bare}"} if bare else {}
        self.prev_ask, self.prev_decide = "", ""

    def step(self, name, once="", **outputs):
        return step(name, self.d, self.art, self.inputs, self.rid, once, **outputs)

    def st(self, *f):
        return os.path.join(self.art, "round", "deliver", *f)

    def pick(self, once="", **outputs):
        return self.step("pick", once, PREV_ASK=self.prev_ask, PREV_DECIDE=self.prev_decide, **outputs)

    def author(self, writer=None, summary="built the counter; it's done", pick_once=""):
        """An author turn up to its commit (pick, the code writer, after, gate, commit), as the block
        runs it. Returns {node: output} and, on a stop, `stop`: (node, err)."""
        it = {}
        rc, it["pick"], err = self.pick(pick_once)
        if rc:
            return {**it, "stop": ("pick", err)}
        if writer:
            writer()
        for node, outs in (("after", {"THIS_CODE": {"done": True, "green": True, "red_cause": "", "summary": summary},
                                      "THIS_WRITE": "", "THIS_APPLY": ""}),
                           ("gate", {}), ("commit", None)):
            if node == "commit":
                rc, it[node], err = self.step("commit", once="run again it commits nothing (a case of its own)",
                                              THIS_GATE=it["gate"])
            else:
                rc, it[node], err = self.step(node, **outs)
            if rc:
                return {**it, "stop": (node, err)}
        return it

    def decide(self, it, validate, **outputs):
        """decide after an author turn whose validation said `validate` (no review: red, or a stop)."""
        v = {"verdict": validate, "stage": "gates" if validate == "repair" else "", "class": "gates" if validate == "repair" else "",
             "command": "", "head": it["commit"]["head"], "reason": "", "output": self.st(f"round-{it['pick']['n']}", "validation.txt")}
        rc, out, err = self.step("decide", THIS_GATE=it["gate"], THIS_AFTER=it["after"], THIS_VALIDATE=v, **outputs)
        if rc == 0:
            self.prev_decide = json.dumps(out)
        return rc, out, err


def gate(repo, *args):
    p = subprocess.run([sys.executable, "-B", os.path.join(GATES, "amend.py"), *args], cwd=repo, capture_output=True,
                       text=True, env=GITENV, timeout=120)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


# ------------------------------------------------------------------ the decision (round.py decide, policy deliver)
# Each case is one author turn's decide on its own state: turn.json as pick wrote it, reply.json as
# after kept the writer's file, commit.json as commit left it, carry.json as the last decide left it;
# the nine nodes' outputs as the block passes them (a skipped node's is empty).
DREPO = os.path.join(ROOT, "decide-repo")
os.makedirs(DREPO)
git(DREPO, "init", "-q")
write(DREPO, "README.md", "product\n")
git(DREPO, "add", "-A")
git(DREPO, "commit", "-qm", "base")
DBASE = git(DREPO, "rev-parse", "HEAD")
H0, H1 = "0" * 40, "1" * 40
DDIR = os.path.join(ROOT, "decide-reports")
os.makedirs(DDIR)
report_json = os.path.join(DDIR, "report.json")
json.dump({"findings": [{"id": "F1", "ids": ["A12"]}, {"id": "F2", "ids": ["counter/R3"]}]}, open(report_json, "w"))
ARCH_LOG = "docs/architecture/architecture.owner.md"
TEXT8 = ("One side of this is the pack's own text, which no answer changes: an answer can change, drop or move only the rule "
         "or decision named here.")
DCASE = [0]


def review(verdict, report="r.md", asks=(), rj=None):
    """A reviewer include's output (bdd-review-*'s publish): its `asks` an array, as its schema has it."""
    return {"verdict": verdict, "summary": "s", "report": report, "report_json": rj or report_json, "head": H1, "writer_open": 0,
            "asks": list(asks), "elsewhere": []}


THREADS0 = {"open": 0, "summary": "none open"}


def decide(kind="foundation", n=1, changed=True, resumed=False, machine=(), conflicts=(), answered=False, reopened=(),
           pending=None, carry=None, validate="pass", reason="", rv=None, threads=None, ready=None, settle=None, pr=None, inputs=None):
    """round.py decide for one author turn n. Returns (exit, output, stderr, the state folder)."""
    DCASE[0] += 1
    art = os.path.join(ROOT, "decide", str(DCASE[0]))
    st = os.path.join(art, "round", "deliver")
    os.makedirs(st)
    write(DREPO, "docs/order.yaml", json.dumps({
        "order": 1, "revision": 1, "sprint": 2, "product": 1, "kind": kind, "features": ["counter"] if kind == "coding" else [],
        "base": DBASE, "files": [], "done": "foundation" if kind == "foundation" else "all", "review": [], "operator": []}))
    folder = os.path.join(st, f"round-{n}")
    json.dump({"kind": "author", "writer": "code", "n": n, "k": n, "key": "", "marker": f"turn: {RID} deliver author{n}", "resumed": resumed,
               "answer": "", "questions": "", "asks": [], "logs": [], "fails": 0, "reask": None, "head": H0, "given": {}, "verdict": "",
               "restored": [], "dir": folder, "writer_json": os.path.join(folder, "writer.json"), "reopened": list(reopened), "due": []},
              open(os.path.join(st, "turn.json"), "w"))
    json.dump({"head": H1 if changed else H0}, open(os.path.join(st, "commit.json"), "w"))
    answers = [{"finding": "F1", "answer": "declined", "evidence": "a.py:3"}] if answered else []
    json.dump({"answers": answers, "conflicts": list(conflicts), "machine": list(machine), "summary": "", "answered": answered,
               "unanswered": [], "answers_path": ""}, open(os.path.join(st, "reply.json"), "w"))
    json.dump({"author_n": n - 1, "kinds": {"author": n - 1} if n > 1 else {}, **(carry or {})}, open(os.path.join(st, "carry.json"), "w"))
    if pending is not None:
        json.dump(pending, open(os.path.join(st, "reopened.json"), "w"))
    v = {"verdict": validate, "stage": "gates" if validate == "repair" else "", "class": "gates" if validate == "repair" else "",
         "command": "", "head": H1, "reason": reason, "output": os.path.join(folder, "validation.txt")}
    rc, out, err = step("decide", DREPO, art, inputs,
                        THIS_GATE={"verdict": "pass", "output": "pass", "save": False, "record": "", "paths": ""},
                        THIS_AFTER={"ok": True, "changed": [], "put_back": [], "note": "", "answers": ""}, THIS_VALIDATE=v,
                        THIS_REVIEW="", THIS_REVIEW_SOURCE="", THIS_REVIEW_TESTS="",
                        THIS_REVIEW_FOUNDATION=rv if kind == "foundation" else None, THIS_REVIEW_SPRINT=rv if kind == "coding" else None,
                        THIS_PR=pr, THIS_SETTLE=settle, THIS_THREADS=threads, THIS_READY=ready)
    return rc, out, err, st


def asks_of(out):
    return json.loads(out["asks"]) if out else []


ASK_F1 = [{"finding": "F1", "role": "architect", "question": "A12 and A14 cannot both hold."}]
rc, out, err, st = decide(rv=review("correct", asks=ASK_F1), threads=THREADS0, conflicts=[{"ids": ["A3", "A4"], "why": "x"}])
check(rc == 0 and out["ask"] is False and out["done"] is False and out["reason"] == "another_round",
      "findings for the writer and a question: another turn, nobody is asked (R6)", (rc, out, err))

# Stage 3b, run 00dac1c9: a conflict the writer named in a round where fixes outranked the ask was
# never asked. It is carried; the next turn with nothing fixable asks it; once asked it is not carried.
carried = json.loads(out.get("conflicts") or "[]") if out else []
check(carried == [{"ids": ["A3", "A4"], "why": "x"}] and jload(os.path.join(st, "carry.json"), {}).get("conflicts") == carried,
      "a writer's conflict not asked in its turn is carried to the next", (carried,))
rc, out, err, st = decide(n=2, rv=review("ready"), threads=THREADS0, ready={"ready": True, "head": H1, "url": "u"}, carry={"conflicts": carried})
asks = asks_of(out)
check(rc == 0 and out["ask"] is True and out["done"] is False and len(asks) == 1 and asks[0]["ids"] == ["A3", "A4"]
      and "cannot meet both: x" in asks[0]["question"] and json.loads(out["conflicts"]) == [],
      "the carried conflict is asked once nothing fixable is left, and is not carried past its ask", (rc, out, err))
rc, out, err, st = decide(n=3, rv=review("correct"), threads=THREADS0, carry={"conflicts": carried},
                          conflicts=[{"ids": ["A4", "A3"], "why": "x again"}])
check(rc == 0 and len(json.loads(out["conflicts"])) == 1,
      "the writer naming the carried conflict again (the same ids) is the same conflict", (rc, out, err))

rc, out, err, ST_ASKED = decide(kind="coding", rv=review("ask", asks=ASK_F1), threads=THREADS0,
                                conflicts=[{"ids": ["counter/R3"], "why": "y"}])
asks = asks_of(out)
check(rc == 0 and out["ask"] is True and len(asks) == 2 and asks[0]["role"] == "architect" and asks[0]["ids"] == ["A12"]
      and asks[1]["role"] == "owner" and "**Q1**" in out["questions"] and "**Q2**" in out["questions"] and out["whom"] == "architect owner",
      "only questions: one ask, every question at once (the reviewer's and the writer's), who is asked by the ids", (rc, out, err))

rc, out, err, st = decide(n=2, validate="repair", carry={"report": "/r/prev.md", "report_json": "/r/prev.json"})
c = jload(os.path.join(st, "carry.json"), {})
check(rc == 0 and out["ask"] is False and out["done"] is False and c.get("validation_red", "").endswith("validation.txt")
      and out["report"] == "/r/prev.md" and out["report_json"] == "/r/prev.json" and out["verdict"] == "red",
      "a failing validation: another turn, no review, the last report and the failing output carried", (rc, out, err))

rc, out, err, st = decide(rv=review("ready"), threads=THREADS0, ready={"ready": True, "head": H1, "url": "https://x/pull/3"},
                          pr={"url": "https://x/pull/3", "number": 3})
check(rc == 0 and out["done"] is True and out["reason"] == "delivered" and out["pr_url"] == "https://x/pull/3",
      "a ready review, no open thread, the pull request marked ready: done", (rc, out, err))

rc, out, err, st = decide(rv=review("ready"), threads={"open": 2, "summary": "two open"}, ready={"ready": False, "head": H1, "url": ""})
check(rc == 0 and out["done"] is False and out["ask"] is False and out["threads_open"] == 2,
      "an open review thread: another turn", (rc, out, err))

rc, out, err, st = decide(n=3, rv=review("correct"), threads=THREADS0, changed=False)
check(rc != 0 and "changed nothing and answered nothing" in err, "no change, no answer, no amendment: a technical stop", (rc, err))

rc, out, err, st = decide(validate="repair", changed=False, conflicts=[{"ids": ["A7"], "why": "A7 asks for X, A9 forbids it"}])
check(rc == 0 and out["ask"] is True and asks_of(out)[0]["role"] == "architect" and out["reason"] == "writer_conflict",
      "no change but a conflict named: the conflict is asked", (rc, out, err))

rc, out, err, st = decide(n=3, rv=review("correct"), threads=THREADS0, changed=False, carry={"last_logged": [ARCH_LOG]})
check(rc == 0 and out["reason"] == "another_round",
      "no change in a turn after an answer was applied: another turn, not a stop", (rc, out, err))
rc, out, err, st = decide(n=3, rv=review("correct"), threads=THREADS0, changed=False, resumed=True)
check(rc == 0 and out["reason"] == "another_round",
      "a turn resumed after its commit (found by its marker) counts as changed: another turn, not a stop (rule 2)", (rc, out, err))

# The ids an answer changed wait in one file until a review has read them (fault 1).
rc, out, err, st = decide(validate="repair", reopened=["A1", "counter/R3"], pending=["A1", "counter/R3"])
check(rc == 0 and jload(os.path.join(st, "reopened.json")) == ["A1", "counter/R3"],
      "a turn with no review (a failing validation) keeps the reopened ids for the next review", (rc, err))
rc, out, err, st = decide(rv=review("correct"), threads=THREADS0, reopened=["A1", "counter/R3"], pending=["A1", "counter/R3", "A9"])
check(rc == 0 and jload(os.path.join(st, "reopened.json")) == ["A9"],
      "a turn whose review read the reopened ids takes out those, and only those", (rc, err, jload(os.path.join(st, "reopened.json"))))

rc, out, err, st = decide(machine=["Docker is not running"])
check(rc != 0 and "machine failed" in err, "a machine failure: a technical stop", err)
rc, out, err, st = decide(validate="stop", reason="the provider refused the credential")
check(rc != 0 and "could not run" in err and "refused the credential" in err, "a validation that cannot run: a technical stop", err)

# B1 (rc.23 S7, the owner's answer): only a conflict that names nothing but the pack's own text stops.
READY = {"ready": False, "head": H1, "url": ""}
for ids in (["task"], ["task", "format"]):
    rc, out, err, st = decide(rv=review("ready"), threads=THREADS0, ready=READY, conflicts=[{"ids": ids, "why": "the task text forbids it"}])
    check(rc != 0 and "pack's own text" in err and "the task text forbids it" in err,
          f"B1: a conflict that names only {' and '.join(ids)}: a technical stop (R9)", (rc, out, err))
rc, out, err, st = decide(rv=review("ready"), threads=THREADS0, ready=READY,
                          conflicts=[{"ids": ["task", "A3"], "why": "the task text forbids what A3 needs"}])
asks = asks_of(out)
check(rc == 0 and out["ask"] is True and len(asks) == 1 and asks[0]["role"] == "architect" and asks[0]["ids"] == ["A3"]
      and asks[0]["question"].endswith(TEXT8) and "(for the architect; A3)" in out["questions"],
      "B1: a conflict of the task text and A3 is asked of the architect, its ids [A3], with text 8 at its end", (rc, out, err))
rc, out, err, st = decide(kind="coding", rv=review("ready"), threads=THREADS0, ready=READY,
                          conflicts=[{"ids": ["task", "home/R26"], "why": "the task text forbids what R26 asks"}])
asks = asks_of(out)
check(rc == 0 and out["ask"] is True and len(asks) == 1 and asks[0]["role"] == "owner" and asks[0]["ids"] == ["home/R26"]
      and asks[0]["question"].endswith(TEXT8) and "(for the owner; home/R26)" in out["questions"],
      "B1: a conflict of the task text and home/R26 is asked of the owner, its ids [home/R26], with text 8 at its end", (rc, out, err))
rc, out, err, st = decide(rv=review("ready"), threads=THREADS0, ready=READY, conflicts=[{"ids": ["A3", "A4"], "why": "both"}])
check(rc == 0 and TEXT8 not in out["questions"], "a conflict that names no pack text has no text 8", (rc, out, err))

rc, out, err, st = decide(kind="coding", rv=review("ask", report="s.md", asks=[{"finding": "F2", "role": "owner", "question": "R3 or R4?"}]),
                          threads=THREADS0)
check(rc == 0 and out["ask"] is True and asks_of(out) and asks_of(out)[0]["ids"] == ["counter/R3"] and out["report"] == "s.md",
      "the sprint reviewer's result is read when the foundation's was skipped", (rc, out, err))


# ------------------------------------------------------------------ the order and the amendment's repository
repo = os.path.join(ROOT, "repo")
os.makedirs(repo)
git(repo, "init", "-q")
write(repo, "README.md", "product\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "base")
base = git(repo, "rev-parse", "HEAD")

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

# The turn and the answer's record (rc.22's start and record are round.py pick's): a turn after a question
# is the answer's own turn, its answer logged word for word, once by its key, in the log of whom it asked.
AM = Turns(repo)
rc, pk, err = AM.pick()
check(rc == 0 and pk["kind"] == "author" and pk["writer"] == "code" and pk["n"] == 1 and pk["order_kind"] == "foundation"
      and pk["task"].endswith("/.shared/tasks/foundation.md") and pk["dir"] == AM.st("round-1") and pk["order"] == "docs/order.yaml",
      "pick: author turn 1 of a foundation, for the code writer, with the order's kind, the turn's folder and the task text "
      "for the nine nodes", (rc, pk and {k: pk[k] for k in ("kind", "writer", "n", "order_kind", "task", "dir")}, err))
QA = {"questions": "**Q1** (for the architect; A1): one?", "asks": [{"role": "architect", "ids": ["A1"], "question": "one?"}],
      "answers": 1, "asked": True, "author_n": 2, "kinds": {"author": 2}}
json.dump(QA, open(AM.st("carry.json"), "w"))
AM.prev_ask = json.dumps({"text": "Q1: keep A1, but say one or two."})
rc, pk, err = AM.pick()  # run twice (E1): the answer is logged once
log = open(os.path.join(repo, ARCH_LOG)).read()
turn = jload(AM.st("turn.json"), {})
check(rc == 0 and pk["kind"] == "amend" and pk["writer"] == "apply" and pk["order_kind"] == "" and pk["n"] == 2
      and pk["prompt"].count("Q1: keep A1, but say one or two.") >= 1,
      "pick: a turn after a question is the answer's own turn (on `apply`), with no order kind, so the nine nodes are skipped",
      (rc, pk and {k: pk[k] for k in ("kind", "writer", "n", "order_kind")}, err))
check(rc == 0 and log.count("Q1: keep A1") == 1 and log.count("## Round") == 1 and turn.get("logs") == [ARCH_LOG]
      and f"<!-- bdd-round {turn.get('key')} ids: A1 -->" in log,
      "the answer is logged once in the architect's log, with the ids asked about; an iteration run again logs nothing twice (E1)",
      (rc, err, log[-300:], turn.get("logs")))

HIST = os.path.join(ROOT, "repo-hist")
subprocess.run(["git", "clone", "-q", repo, HIST], check=True, env=GITENV, capture_output=True)
write(HIST, "docs/order.yaml", json.dumps(dict(order, kind="coding", features=["counter", "hist"], done="all")))
git(HIST, "add", "-A")
git(HIST, "commit", "-qm", "a feature sprint's order")
HT = Turns(HIST)
os.makedirs(HT.st())
json.dump({**QA, "asks": [{"role": "owner", "ids": ["hist/R2"], "question": "q"}]}, open(HT.st("carry.json"), "w"))
HT.prev_ask = json.dumps({"text": "Q1: two."})
rc, pk, err = HT.pick()
check(rc == 0 and jload(HT.st("turn.json"), {}).get("logs") == ["docs/requirements/hist.owner.md"]
      and "Q1: two." in open(os.path.join(HIST, "docs/requirements/hist.owner.md")).read(),
      "an owner's answer goes to the log of the feature its ids name", (rc, err, jload(HT.st("turn.json"), {}).get("logs")))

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

# The amendment's commit as round.py commit makes it (its key, the turn's marker); here by hand, with no remote.
git(repo, "add", "-A")
git(repo, "commit", "-qm", "clarification: a person's answer, applied to the sprint order",
    "-m", f"bdd-round-amendment: {turn['key']}\n{turn['marker']}")
rc, o3, e3 = gate(repo, "order", "--round", "3")
check(rc == 0 and json.loads(o3)["amended"] is False, "after the amendment's commit, nothing is amended again", (rc, o3, e3))
rc, pk, err = AM.pick(once="the resumed turn's check: the twice rule ran on the first pick")
log = open(os.path.join(repo, ARCH_LOG)).read()
check(rc == 0 and pk["kind"] == "amend" and pk["writer"] == "none" and jload(AM.st("turn.json"), {}).get("resumed") is True
      and log.count("## Round") == 1,
      "once its commit is made, the answer's turn is known as done (its marker): run again it gets no writer, and logs nothing again",
      (rc, pk and {k: pk[k] for k in ("kind", "writer")}, err))
rc, af, err = AM.step("after", THIS_WRITE="", THIS_APPLY="", THIS_CODE="")
check(rc == 0 and "resumed" in af.get("note", ""), "and the step after the writer records nothing of it again", (rc, af, err))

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
# rc.23 S7: the tests are not the answer's (a `tests` turn rewrites them after it): a test the answer's
# writer changed is outside the order's files; tests/changes.md, for the `requirements:` line, is not.
write(repo, "docs/requirements/counter.yaml", "feature: counter\nrules: []\nnote: changed\n")
write(repo, "tests/counter.spec.ts", "// the answer's writer changed a test\n")
rc, so, se = gate(repo, "check", "--kind", "coding", "--round", "4")
check(rc == 1 and "outside the order's files: tests/counter.spec.ts" in se and "tests/changes.md" not in se.split("outside the order's files:")[-1],
      "the delivery's amendment refuses a test (the tests are the `tests` turn's), not tests/changes.md (rc.23 S7)", (rc, se[-400:]))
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
# rc.23 S7: the block's `save` node, round-save.ts in mode `amend` (amend-save.ts's body).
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
p = host("bdd-round/scripts/round-save.ts", state=os.path.join(FH, "state.json"), cwd=repo,
         inputs={"mode": "amend", "paths": "docs/order.yaml", "repo_host": "github.com", "repo_path": "acme/shop"},
         env_extra={"GIT_CONFIG_GLOBAL": GITENV["GIT_CONFIG_GLOBAL"]})
after_ = json.load(open(os.path.join(FH, "state.json")))["repos"][0]["issues"][0]["body"]
saved = json.loads(after_.split("~~~~json\n", 1)[1].split("\n~~~~", 1)[0]) if "~~~~json" in after_ else {}
check(p.rc == 0 and saved.get("complete") is True and saved.get("progress") == ["requirements"]
      and [e["path"] for e in saved.get("entries", [])] == ["docs/order.yaml"],
      "the amendment's save (round-save.ts, mode amend) keeps the sprint ticket complete, its progress as it was (a new run can "
      "take the order)", (p.rc, p.err[-800:], saved))


# ------------------------------------------------------------------ a product with a remote (the turns that commit)
def product(name, kind="coding", frozen=None):
    """A sprint's checkout as bdd-deliver starts on it: the foundation, then the order committed and frozen,
    on the branch `sprint`, which a bare remote (GitHub here) holds."""
    d = os.path.join(ROOT, "cr", name)
    bare = d + ".git"
    os.makedirs(d)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True, env=GITENV)
    git(d, "init", "-q")
    write(d, "README.md", "product\n")
    write(d, "ops/old.sh", "echo old\n")
    req = "docs/requirements/counter.yaml" if kind == "coding" else "docs/architecture/system.yaml"
    write(d, req, "feature: counter\nrules: []\n" if kind == "coding" else "area: system\ndecisions: []\n")
    if frozen:
        write(d, "docs/pack/frozen.json", json.dumps(frozen))
    git(d, "add", "-A")
    git(d, "commit", "-qm", "the foundation")
    b = git(d, "rev-parse", "HEAD")
    write(d, "docs/order.yaml", json.dumps({"order": 1, "revision": 1, "sprint": 2, "product": 1, "kind": kind,
                                            "features": ["counter"] if kind == "coding" else [], "base": b,
                                            "done": "all" if kind == "coding" else "foundation", "review": [], "operator": [],
                                            "files": [{"path": req, "sha256": sha_of(d, req)}]}))
    git(d, "add", "-A")
    git(d, "commit", "-qm", "requirements: the order, frozen")
    git(d, "remote", "add", "origin", bare)
    git(d, "switch", "-q", "-c", "sprint")
    git(d, "push", "-q", "origin", "HEAD:refs/heads/sprint")
    return d, bare


def pushed(d, bare):
    there = subprocess.run(["git", "--git-dir", bare, "rev-parse", "refs/heads/sprint"], capture_output=True, text=True).stdout.strip()
    return there == git(d, "rev-parse", "HEAD")


def clean(d):
    return git(d, "status", "--porcelain", "--untracked-files=all") == ""


CODE = {"done": True, "green": True, "red_cause": "", "summary": "built"}

# ------------------------------------------------------------------ the writer's file (round.py after, rc.22's writer.ts)
d, bare = product("writer")
W = Turns(d, bare)
rc, pk, err = W.pick()
wj = jload(W.st("turn.json"), {}).get("writer_json", "")
rc, af, err = W.step("after", THIS_CODE=CODE, THIS_WRITE="", THIS_APPLY="")
reply = jload(W.st("reply.json"), {})
check(rc == 0 and af["changed"] == [] and af["answers"] == "" and reply.get("answered") is False and reply.get("conflicts") == []
      and reply.get("machine") == [] and wj == W.st("round-1", "writer.json"),
      "no writer's file and no change: nothing answered, nothing changed", (rc, af, reply, err))
json.dump({"answers": [{"finding": "F1", "answer": "declined", "evidence": "ops/reset.sh:3 already drops it"}],
           "conflicts": [], "machine": []}, open(wj, "w"))
write(d, "src/x.py", "x = 1\n")
git(d, "add", "-A")
git(d, "commit", "-qm", "the writer's fix")
rc, af, err = W.step("after", THIS_CODE=CODE, THIS_WRITE="", THIS_APPLY="")
reply = jload(W.st("reply.json"), {})
check(rc == 0 and af["changed"] == ["src/x.py"] and reply.get("answered") is True and "F1" in open(af["answers"]).read(),
      "a moved head is a change; the answers are written for the reviewer (R2)", (rc, af, err))
json.dump({"answers": [{"finding": "F1", "answer": "maybe"}]}, open(wj, "w"))
rc, af, err = W.step("after", THIS_CODE=CODE, THIS_WRITE="", THIS_APPLY="")
check(rc != 0 and "an answer is" in err, "a writer's file of the wrong shape stops the run", err)
last = os.path.join(ROOT, "last-report.json")
json.dump({"findings": [{"id": "F1", "for": "writer"}, {"id": "F3", "for": "writer"}, {"id": "F4", "for": "person"}]}, open(last, "w"))
json.dump({"report_json": last}, open(W.st("carry.json"), "w"))
json.dump({"answers": [{"finding": "F1", "answer": "fixed", "evidence": "ops/reset.sh now drops the table"}],
           "conflicts": [], "machine": []}, open(wj, "w"))
rc, af, err = W.step("after", THIS_CODE=CODE, THIS_WRITE="", THIS_APPLY="")
reply = jload(W.st("reply.json"), {})
text = open(af["answers"]).read() if af and af.get("answers") else ""
check(rc == 0 and reply.get("answered") is True and reply.get("unanswered") == ["F3"] and "**F3**: declined. No evidence given" in text
      and "F4" not in text,
      "a finding for the writer it did not answer goes to the reviewer as declined with no evidence (the R2 count runs)", (rc, reply, err))
# The write-set (plan 2.3, S7): the code writer changes nothing under docs/ and no sealed file the order does
# not unseal; after stops, naming the paths, before anything is committed.
d, bare = product("held", frozen={"ops/old.sh": "0" * 64})
H = Turns(d, bare)
rc, pk, err = H.pick()
head = git(d, "rev-parse", "HEAD")
write(d, "docs/requirements/counter.yaml", "feature: counter\nrules: []\nnote: the writer's\n")
write(d, "src/y.py", "y = 1\n")
rc, af, err = H.step("after", THIS_CODE=CODE, THIS_WRITE="", THIS_APPLY="")
check(rc != 0 and "changed paths outside its write-set: docs/requirements/counter.yaml;" in err and git(d, "rev-parse", "HEAD") == head,
      "the code writer that changes a file under docs/ stops at after, naming it, nothing committed (S7, 2.3)", (rc, err))
git(d, "checkout", "-q", "--", ".")
write(d, "ops/old.sh", "echo changed\n")
rc, af, err = H.step("after", THIS_CODE=CODE, THIS_WRITE="", THIS_APPLY="")
check(rc != 0 and "changed paths outside its write-set: ops/old.sh;" in err,
      "the code writer that changes a sealed file the order does not unseal stops at after (S7, 2.3)", (rc, err))

# ------------------------------------------------------------------ the writer's input (pick's prompt, rc.22's brief.ts)
d, bare = product("first", kind="foundation")
F = Turns(d, bare)
rc, pk, err = F.pick()
work = pk["prompt"] if pk else ""
check(rc == 0 and "You deliver one task" in work and "{{" not in work
      and open(os.path.join(PACK, ".shared/tasks/foundation.md")).read().strip() in work
      and "/.shared/docs/architecture-format.md`, `" in work and "/.shared/docs/tests-format.md`" in work
      and F.st("round-1", "writer.json") in work and open(F.st("round-1", "work.md")).read() == work,
      "author turn 1: the first text, the task text word for word, every placeholder filled; a foundation's writer is "
      "given the formats of app.yaml and of the tests", (rc, err, work[-300:]))
check("A conflict goes to the person who owns those ids (one that names only `task` or `format` has no such person and stops "
      "the run)" in " ".join(work.split()), "the first text says a conflict of the pack's text alone stops the run (text 9)", work[-500:])
d, bare = product("again")
G = Turns(d, bare)
os.makedirs(G.st())
json.dump({"author_n": 1, "kinds": {"author": 1}, "report": "/a/report.md", "validation_red": "/a/validation.txt",
           "last_logged": ["docs/requirements/counter.owner.md"]}, open(G.st("carry.json"), "w"))
json.dump(["counter/R3"], open(G.st("reopened.json"), "w"))
rc, pk, err = G.pick()
work = pk["prompt"] if pk else ""
check(rc == 0 and pk["n"] == 2 and "You continue one task" in work and "This is round 2" in work and "/a/report.md" in work
      and "/a/validation.txt" in work and "counter/R3" in work and "`docs/requirements/counter.owner.md`" in work and "{{" not in work,
      "a later author turn: the second text, with the last report, the failing validation, the answer and the reopened ids", (rc, err, work[:600]))
d, bare = product("after-red")
R = Turns(d, bare)
os.makedirs(R.st())
json.dump({"author_n": 2, "kinds": {"author": 2}, "report": "/a/report.md", "validation_red": "/a/validation.txt"},
          open(R.st("carry.json"), "w"))
json.dump(["counter/R3"], open(R.st("reopened.json"), "w"))
rc, pk, err = R.pick()
check(rc == 0 and json.loads(pk["reopened"]) == ["counter/R3"] and "counter/R3, and no review has read them since" in pk["prompt"]
      and jload(R.st("turn.json"), {}).get("reopened") == ["counter/R3"],
      "a turn after a red one (or resumed after its amendment's commit) still names the reopened ids, and hands them to the reviewer",
      (rc, err, pk and pk["reopened"]))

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
# rc.24 A1: a deploy block whose files are [] is still a deploy target: the round rehearses.
write(repo, "docs/architecture/app.yaml", "version: 2\napp:\n  start: [bash, s.sh]\ndeploy:\n  deploy: [bash, ops/deploy/deploy.sh]\n"
      "  files: []\n")
res, text, calls = standin(0, {"verdict": "pass", "class": "", "reason": ""})
check(res.get("verdict") == "pass" and res.get("stage") == "rehearsal" and len(calls) == 2
      and calls[-1].startswith("snapshot.py rehearse "),
      "a feature sprint whose deploy block names no files ([]): its gates, then the rehearsal", (res, calls))
os.remove(os.path.join(repo, "docs/architecture/app.yaml"))
res, text, calls = standin(0, {"verdict": "stop", "class": "provider", "reason": "never read"})
check(res.get("verdict") == "pass" and calls == [f"validate.sh all --base {base} --allow ops/reset.sh"],
      "a feature sprint with no deploy target: validate.sh alone, no rehearsal", (res, calls))
git(repo, "checkout", "-q", "--", ".")

# ------------------------------------------------------------------ the workflow's shape
wf = yaml.safe_load(open(os.path.join(PACK, "bdd-deliver", "bdd-deliver.yaml")))
loop = wf["nodes"][0]["loop_group"]
body = loop["nodes"]
inc = body[0] if len(body) == 1 else {}
check(loop["max_iterations"] == 30 and loop["on_exhausted"] == "fail" and inc.get("id") == "round" and inc.get("include") == "bdd-round"
      and {k: inc.get("with", {}).get(k) for k in ("place", "upstream", "review", "policy", "whom", "bound")}
      == {"place": "deliver", "upstream": "order", "review": "code", "policy": "deliver", "whom": "ids", "bound": "6"}
      and "$round.output.done" in loop["until_bash"],
      "the rounds: one include of the shared round, place deliver; a fuse of 30 iterations, running out fails the run; the bound "
      "(6 author turns) is the round script's", {k: loop[k] for k in ("max_iterations", "on_exhausted")})
block = yaml.safe_load(open(os.path.join(PACK, "bdd-round", "bdd-round.yaml")))
bn = {n["id"]: n for n in block["nodes"]}
check(bn["mutate"]["when"] == "$pick.output.order_kind == 'coding'", "the mutation step runs only in a feature sprint's author turn",
      bn["mutate"]["when"])
check(bn["validate"]["when"] == "$pick.output.order_kind != ''" and bn["code"]["when"] == "$pick.output.writer == 'code'"
      and bn["code"]["depends_on"] == ["pick"],
      "the validation runs only on the delivery's author turn (no amend or tests turn, no other place); the code writer after pick",
      (bn["validate"]["when"], bn["code"].get("when")))
needed = {d_ for n in block["nodes"] for d_ in n.get("depends_on", [])}
sinks = [i for i in bn if i not in needed]
check(sinks == ["ask"] and "wait" in bn["ask"], "the ask is the block's only last step (asked last)", sinks)
check(all("$validate.output.verdict == 'pass'" in bn[n]["when"] for n in ("pr", "review_foundation", "review_sprint", "threads", "ready")),
      "no review of a red tree: the pull request, the reviews, the threads and `ready` need validate's pass", "")
# The bound, by script (round.py decide): a 6th author turn not done stops; each answer permits one more.
rc, out, err, st = decide(n=6, validate="repair")
check(rc != 0 and "not done after 6 author turns" in err, "a 6th author turn that is not done: a technical stop (the bound)", (rc, out, err))
rc, out, err, st = decide(n=6, validate="repair", carry={"bonus": 1})
check(rc == 0 and out["reason"] == "another_round", "after one answer, a 6th author turn not done: another turn", (rc, out, err))
rc, out, err, st = decide(n=7, validate="repair", carry={"bonus": 1})
check(rc != 0 and "not done after 7 author turns" in err, "after one answer, a 7th author turn not done: a technical stop", (rc, out, err))
check(jload(os.path.join(ST_ASKED, "carry.json"), {}).get("bonus") == 1, "a turn that asks permits one more author turn (its answer)",
      jload(os.path.join(ST_ASKED, "carry.json"), {}))

# ------------------------------------------------------------------ the pack commits the writer's work (round.py commit)
# rc.22's commit_round is the block's `commit` of an author turn, on a scratch product with a bare remote
# as GitHub; a function stands for the code writer.


def leftover(d):
    """What a writer may leave: a change, a new file, a deletion, a staged new file."""
    write(d, "README.md", "product, changed\n")
    write(d, "src/a.py", "a = 1\n")
    os.remove(os.path.join(d, "ops/old.sh"))
    write(d, "src/b.py", "b = 2\n")
    git(d, "add", "src/b.py")


d, bare = product("leftover")
T = Turns(d, bare)
count = int(git(d, "rev-list", "--count", "HEAD"))
it = T.author(lambda: leftover(d))
got = it.get("commit") or {}
files = sorted(git(d, "show", "--name-only", "--format=", "HEAD").split())
check("stop" not in it and got.get("committed") is True and got.get("head") == git(d, "rev-parse", "HEAD")
      and int(git(d, "rev-list", "--count", "HEAD")) == count + 1 and files == ["README.md", "ops/old.sh", "src/a.py", "src/b.py"]
      and git(d, "log", "-1", "--format=%B").strip() == f"code: round 1\n\nbuilt the counter; it's done\n\nturn: {RID} deliver author1"
      and clean(d) and pushed(d, bare),
      "the pack commits everything the writer left (changed, new, deleted, staged or not) in one commit `code: round 1`, "
      "with the writer's summary and the turn's marker, and pushes it", (it.get("stop"), got, files, git(d, "log", "-1", "--format=%B")))
rc, again, err = T.step("commit", once="the second commit is the case", THIS_GATE=it["gate"])
check(rc == 0 and again.get("committed") is False and int(git(d, "rev-list", "--count", "HEAD")) == count + 1,
      "the commit run again commits nothing", (rc, again, err[-300:]))
rc, out, err = T.decide(it, "repair")
check(rc == 0 and out["reason"] == "another_round",
      "decide, after the pack's commit: the writer changed something (the commit moved the head)", (rc, out, err))
it = T.author()
rc, out, err = T.decide(it, "repair") if "stop" not in it else (1, None, str(it["stop"]))
check(it.get("commit", {}).get("committed") is False and rc != 0 and "changed nothing and answered nothing" in err,
      "a turn with nothing to commit that answered nothing: nothing committed, and decide stops", (it.get("commit"), rc, err))

d, bare = product("self")


def own_commit():
    write(d, "src/c.py", "c = 3\n")
    git(d, "add", "src/c.py")
    git(d, "commit", "-qm", "the writer committed by itself")


it = Turns(d, bare).author(own_commit)
check("stop" not in it and it["commit"]["committed"] is True and it["after"]["changed"] == ["src/c.py"]
      and "taken back" in it["after"]["note"] and git(d, "log", "-1", "--format=%s") == "code: round 1"
      and git(d, "show", "--name-only", "--format=", "HEAD").split() == ["src/c.py"]
      and "the writer committed by itself" not in git(d, "log", "--format=%s") and pushed(d, bare),
      "a writer that committed by itself (A1): its commit is taken back; the pack's `code: round 1` holds its change and is pushed",
      (it.get("stop"), it.get("commit"), it.get("after")))

# A run stopped by force while a mutant was in the code (5b): the mutant is in a tracked file and
# the journal in the git folder. pick puts the code back before the writer (bdd-round's `code` runs
# after pick); without it, the commit would commit and push the mutant.
d, bare = product("mutant")
held = git(d, "rev-parse", "HEAD")
write(d, "ops/old.sh", "echo mutant\n")
journal = os.path.join(d, git(d, "rev-parse", "--git-dir"), "bdd-mutation.json")
json.dump({"paths": ["ops/old.sh"], "created": [], "dirty": []}, open(journal, "w"))
M = Turns(d, bare)
it = M.author(pick_once="the first run puts the mutant back and removes its journal; run again, it finds none (turn.json's "
                        "`restored` is then empty, and nothing reads it)")
remote = subprocess.run(["git", "--git-dir", bare, "rev-parse", "refs/heads/sprint"], capture_output=True, text=True).stdout.strip()
check("stop" not in it and jload(M.st("turn.json"), {}).get("restored") == ["ops/old.sh"]
      and open(os.path.join(d, "ops/old.sh")).read() == "echo old\n" and not os.path.exists(journal)
      and it["commit"]["committed"] is False and git(d, "rev-parse", "HEAD") == held and remote == held,
      "a mutant a stopped run left: pick puts the code back before the writer, and the commit commits nothing of it",
      (it.get("stop"), jload(M.st("turn.json"), {}).get("restored"), it.get("commit")))
rc, pk, err = Turns(d, bare).pick()
check(rc == 0 and clean(d) and "mutant put back" not in err, "pick with no journal changes nothing", (rc, err))

# The same leftover, with and without an answer: after the pack's commit the next turn's amendment sees
# only the answer's paths, and the turn without an answer starts from the same clean tree.
PROBE = "import sys; sys.path.insert(0, sys.argv[1]); import amend; print(' '.join(amend.answer_paths('deliver')))"
for asked in (False, True):
    d, bare = product(f"next-{asked}")
    it = Turns(d, bare).author(lambda: leftover(d))
    clean_after = clean(d)
    if not asked:
        check("stop" not in it and clean_after, "without an answer, the next turn starts from a clean tree", (it.get("stop"),))
        continue
    write(d, "docs/requirements/counter.yaml", "feature: counter\nrules: []\nnote: the answer\n")
    write(d, "docs/requirements/counter.owner.md", "# The answers\n\n## Round 1\n\nQ1: say so.\n")
    seen = subprocess.run([sys.executable, "-B", "-c", PROBE, GATES], cwd=d, capture_output=True, text=True, env=GITENV).stdout.split()
    rc2, so, se = gate(d, "check", "--kind", "coding", "--round", "2")
    check("stop" not in it and clean_after and seen == ["docs/requirements/counter.owner.md", "docs/requirements/counter.yaml"]
          and "outside the order" not in se,
          "with an answer, after the same leftover and the pack's commit, the amendment's check sees only the answer's paths",
          (it.get("stop"), seen, se[-300:]))

print(f"== {fails} failed")
sys.exit(1 if fails else 0)
