#!/usr/bin/env python3
"""The plumbing of bdd-review-foundation and bdd-review-sprint, model-free: the four scripts
(.shared/scripts/review-{pin,collect,settle,publish}.ts) run through Bun with the real script API,
on a scratch repository, with the agents' replies written by hand.

What must hold (design 1.1, plan R2, E2, "who is asked"):
- pin copies exactly what the reviewer is given; the diff leaves out the lock files, the pack's
  records and the order's frozen files; a reviewer of the other kind, or a head that does not
  descend from the head judged last, is refused;
- the verdict comes from the findings alone: writer, correct; else person, ask; else ready;
- a `not met` with no finding, or an id of the order's `review` list with no line, is refused;
  a broken machine (`stopped`) ends the run;
- the verify step drops a finding it could not repeat or found outside the task; no vote keeps it;
- who is asked follows from the ids: a decision, the architect; only rules, the owner;
- a finding the writer answered and the reviewer kept two rounds goes to a person;
- the sprint reviewer's two reports are joined, their ids kept apart;
- publish keeps the report as the next round's memory; a round on the same head with nothing
  reopened and no answer runs no agent and carries the last report.
"""
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.environ["FAKE_ROOT"]
PACK = os.environ["PACK"]
FAKES = os.environ["FAKES"]
BUN = os.environ.get("BDD_BUN", "bun")
if os.path.isdir(BUN):
    BUN = os.path.join(BUN, "bin", "bun") if os.path.isfile(os.path.join(BUN, "bin", "bun")) else os.path.join(BUN, "bun")
SCRIPTS = os.path.join(PACK, ".shared", "scripts")
PRELOAD = os.path.join(FAKES, "lib", "archon-script.preload.ts")
fails = 0


def ok(msg):
    print(f"ok   {msg}")


def bad(msg):
    global fails
    fails += 1
    print(f"FAIL {msg}")


GITCFG = os.path.join(ROOT, "gitconfig")
open(GITCFG, "w").write("[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True,
                          env=dict(os.environ, GIT_CONFIG_GLOBAL=GITCFG)).stdout.strip()


def write(repo, path, text):
    p = os.path.join(repo, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)


def script(name, repo, at, artifacts, once="", **inputs):
    return _twice(name, lambda: _script(name, repo, at, artifacts, **inputs), repo, artifacts, once)


def _script(name, repo, at, artifacts, **inputs):
    env = {k: v for k, v in os.environ.items() if not k.startswith("INPUTS_")}
    env.update({f"INPUTS_{k.upper()}": v for k, v in inputs.items()})
    env["ARTIFACTS_DIR"] = artifacts
    env["ARCHON_NODE_EXECUTION"] = json.dumps({"attempt": {"checkoutStart": {"kind": "git", "commit": at}}})
    p = subprocess.run([BUN, "--preload", PRELOAD, os.path.join(SCRIPTS, f"{name}.ts")], cwd=repo, env=env,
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


def finding(fid, who="writer", ids=None, where="ops/reset.sh:3"):
    return {"id": fid, "where": where, "shows": f"{fid}: ran it, it failed.", "expected": "the task says it works.",
            "for": who, "ids": ids or [], "smaller": ""}


def reply(findings=(), review_ids=(), answers=(), stopped=""):
    return json.dumps({"findings": list(findings), "answers": list(answers), "review_ids": list(review_ids),
                       "elsewhere": [{"check": "the database's version", "who": "operator", "when": "after deployment"}],
                       "notes": ["seen"], "stopped": stopped})


def line(i, state="met", f=""):
    return {"id": i, "state": state, "saw": "looked", "finding": f}


# ---------------------------------------------------------------- a product with a frozen order
repo = os.path.join(ROOT, "repo")
os.makedirs(repo)
git(repo, "init", "-q")
write(repo, "README.md", "product\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "base")
base = git(repo, "rev-parse", "HEAD")
arch = "version: 2\napp: {}\n"
write(repo, "docs/architecture/app.yaml", arch)


def order_text(kind, features, review):
    files = [{"path": "docs/architecture/app.yaml", "sha256": hashlib.sha256(arch.encode()).hexdigest()},
             {"path": "ops/reset.sh", "unseal": "A3"}]
    return json.dumps({"order": 1, "revision": 1, "sprint": 2, "product": 1, "kind": kind, "features": features,
                       "base": base, "files": files, "done": "foundation" if kind == "foundation" else "all",
                       "review": review, "operator": []})  # JSON is YAML


write(repo, "docs/order.yaml", order_text("foundation", [], ["A1", "A2"]))
git(repo, "add", "-A")
git(repo, "commit", "-qm", "the order, frozen")
frozen = git(repo, "rev-parse", "HEAD")
write(repo, "ops/reset.sh", "#!/usr/bin/env bash\necho reset\n")
write(repo, "package-lock.json", "{}\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "the writer's first round")
head1 = git(repo, "rev-parse", "HEAD")
validation = os.path.join(ROOT, "validation.txt")
open(validation, "w").write("validate.sh foundation: pass\n")
A = os.path.join(ROOT, "artifacts")
os.makedirs(A)
common = dict(order="docs/order.yaml", since=frozen, validation=validation, answers="", reopened="[]")


def round_of(kind, head, review_reply=None, use="", brk="", verify="", artifacts=A, **pin_inputs):
    """pin -> collect -> settle -> publish; returns (pin, collect, settle, publish) outputs or the refusal."""
    rc, pin, err = script("review-pin", repo, head, artifacts, kind=kind, **{**common, **pin_inputs})
    if rc:
        return ("pin", err)
    rc, col, err = script("review-collect", repo, head, artifacts, kind=kind, dir=pin["dir"],
                          rerun="true" if pin["rerun"] else "false", review_ids=json.dumps(pin["review_ids"]),
                          review=(review_reply or "") if pin["rerun"] else "", use=use if pin["rerun"] else "",
                          **{"break": brk if pin["rerun"] else ""})
    if rc:
        return ("collect", err)
    rc, st, err = script("review-settle", repo, head, artifacts, kind=kind, dir=pin["dir"], round=str(pin["round"]),
                         head=head, joined=col["joined"], verify=verify if col["writer_open"] else "")
    if rc:
        return ("settle", err)
    rc, pub, err = script("review-publish", repo, head, artifacts, pr="", head=head, verdict=st["verdict"],
                          summary=st["summary"], report_json=st["report_json"], report_md=st["report_md"],
                          writer_open=str(st["writer_open"]), asks=json.dumps(st["asks"]),
                          elsewhere=json.dumps(st["elsewhere"]))
    if rc:
        return ("publish", err)
    return pin, col, st, pub


# 1. Round 1 of a foundation: what pin gives, and a writer finding with a person finding.
r = round_of("foundation", head1, reply([finding("F1"), finding("F2", "person", ["A2"])], [line("A1"), line("A2")]),
             verify=json.dumps({"votes": [{"id": "F1", "repeated": True, "in_task": True, "saw": "same"}]}))
if isinstance(r[0], str):
    bad(f"round 1 refused at {r[0]}: {r[1]}")
    sys.exit(1)
pin, col, st, pub = r
d = pin["dir"]
patch = open(os.path.join(d, "diff.patch")).read()
given = sorted(os.listdir(d))
if (pin["round"] == 1 and pin["rerun"] and not pin["continuation"] and "ops/reset.sh" in patch
        and "package-lock.json" not in patch and "docs/architecture/app.yaml" not in patch and "docs/order.yaml" not in patch
        and open(os.path.join(d, "task.md")).read() == open(os.path.join(PACK, ".shared/tasks/foundation.md")).read()
        and sorted(os.listdir(os.path.join(d, "docs"))) == ["architecture-format.md", "tests-format.md"]
        and pin["principles"] == open(os.path.join(PACK, ".shared/principles/foundation.md")).read()):
    ok("pin: the task text, the formats (app.yaml, the tests), the order, the validation and a diff without locks, records or frozen files")
else:
    bad(f"pin round 1: {pin} given {given} patch {patch[:400]}")
if st["verdict"] == "correct" and st["writer_open"] == 1 and st["asks"] == [{"finding": "F2", "role": "architect", "question": st["asks"][0]["question"]}]:
    ok("a writer finding and a person finding: correct; the decision's finding asks the architect")
else:
    bad(f"verdict round 1: {st}")
pubdir = os.path.join(A, "bdd-review", "published")
if open(os.path.join(pubdir, "reviewed-head")).read().strip() == head1 and pub["verdict"] == "correct" and os.path.isfile(os.path.join(pubdir, "report.md")):
    ok("publish: the report kept, with the head it judged, as the next round's memory")
else:
    bad(f"publish: {pub} {os.listdir(pubdir)}")

# 2. Round 2 on a new head: the writer declined F1, the reviewer kept it (dispute 1); F2 answered.
write(repo, "ops/start.sh", "echo start\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "round 2")
head2 = git(repo, "rev-parse", "HEAD")
ans = os.path.join(ROOT, "answers.md")
open(ans, "w").write("F1: declined, the reset is right as it is.\n")
stands = {"finding": "F1", "writer": "declined, the reset is right as it is", "state": "stands", "why": "it still fails"}
r = round_of("foundation", head2, reply([finding("F1")], [line("A1"), line("A2")], [stands]), answers=ans,
             verify=json.dumps({"votes": [{"id": "F1", "repeated": True, "in_task": True, "saw": "same"}]}))
pin, col, st, pub = r
patch = open(os.path.join(pin["dir"], "diff.patch")).read()
rep = json.load(open(st["report_json"]))
if (pin["round"] == 2 and pin["continuation"] and "ops/start.sh" in patch and "ops/reset.sh" not in patch
        and os.path.isfile(os.path.join(pin["dir"], "previous-report.json")) and os.path.isfile(os.path.join(pin["dir"], "writer-answers.md"))
        and st["verdict"] == "correct" and rep["disputes"] == {"F1": 1}):
    ok("round 2: only the commits since the head judged last; the last report and the writer's answers given; F1 disputed once")
else:
    bad(f"round 2: pin {pin['round']} {pin['continuation']} patch {patch[:200]} st {st} disputes {rep.get('disputes')}")

# 3. Round 3: kept again after a second answer: a disagreement, to a person (the ids decide who).
write(repo, "ops/stop.sh", "echo stop\n")
git(repo, "add", "-A")
git(repo, "commit", "-qm", "round 3")
head3 = git(repo, "rev-parse", "HEAD")
f1 = finding("F1", ids=["counter/R2"])
r = round_of("foundation", head3, reply([f1], [line("A1"), line("A2")], [stands]), answers=ans,
             verify=json.dumps({"votes": [{"id": "F1", "repeated": True, "in_task": True, "saw": "same"}]}))
pin, col, st, pub = r
if st["verdict"] == "ask" and len(st["asks"]) == 1 and st["asks"][0]["role"] == "owner" and "disagree" in st["asks"][0]["question"] \
        and "declined, the reset is right" in st["asks"][0]["question"]:
    ok("a finding the writer answered and the reviewer kept two rounds goes to a person, both sides quoted; a rule's id asks the owner")
else:
    bad(f"dispute: {st}")

# 4. The same head again, nothing reopened, no answer: no agent runs; the last report is carried.
r = round_of("foundation", head3, None)
pin, col, st, pub = r
if pin["unchanged"] and not pin["rerun"] and st["verdict"] == "ask" and pin["round"] == 4:
    ok("the same head, nothing reopened, no answer: no agent runs, the last verdict stands (plan E2)")
else:
    bad(f"unchanged head: {pin} {st}")

# 5. The same head with an id reopened: the agents run again.
rc, pin, err = script("review-pin", repo, head3, A, kind="foundation", **{**common, "reopened": '["A2"]'})
ok("the same head with an id reopened: the agents run again") if rc == 0 and pin["rerun"] and "A2" in pin["given"] else bad(f"reopened: {rc} {pin} {err}")

# 6. Refusals: the other kind; a head that does not descend from the head judged last.
rc, _, err = script("review-pin", repo, head3, A, kind="coding", **common)
ok("the feature reviewer refuses a foundation's order") if rc == 1 and "the order is a foundation sprint" in err else bad(f"kind: {rc} {err}")
rc, _, err = script("review-pin", repo, head1, A, kind="foundation", **common)
ok("a head that does not descend from the head judged last is refused") if rc == 1 and "does not descend" in err else bad(f"descent: {rc} {err}")

# 7. A `not met` with no finding is refused; a broken machine ends the run with its reason.
B = os.path.join(ROOT, "artifacts-b")
os.makedirs(B)
r = round_of("foundation", head1, reply([], [line("A1", "not met"), line("A2")]), artifacts=B)
ok("a `not met` that names no finding is refused") if r[0] == "collect" and "not met and names no finding" in r[1] else bad(f"not met: {r}")
r = round_of("foundation", head1, reply([finding("F1")], [line("A1", "not met", "F1, F9"), line("A2")]), artifacts=B)
ok("a `not met` naming a finding the report does not hold is refused") if r[0] == "collect" and "not met and names no finding" in r[1] else bad(f"not met F9: {r}")
# 7b. Stage 3a, run 87d91077: the reviewer named two findings for one line ("F1, F2"). That is a
# backed `not met`; when the verify step drops one of the two, the line stands on the other.
G = os.path.join(ROOT, "artifacts-twofindings")
os.makedirs(G)
r = round_of("foundation", head1, reply([finding("F1"), finding("F2")], [line("A1", "not met", "F1, F2"), line("A2")]),
             artifacts=G, verify=json.dumps({"votes": [{"id": "F1", "repeated": False, "in_task": True, "saw": "it worked"},
                                                       {"id": "F2", "repeated": True, "in_task": True, "saw": "same"}]}))
if isinstance(r[0], str):
    bad(f"two findings for one line: refused at {r[0]}: {r[1]}")
else:
    rep = json.load(open(r[2]["report_json"]))
    l1 = {l["id"]: l for l in rep["review_ids"]}["A1"]
    ok("a `not met` naming two findings is backed; verify dropping one leaves it not met on the other") \
        if r[2]["verdict"] == "correct" and l1["state"] == "not met" and l1["finding"] == "F2" else bad(f"two findings: {r[2]['verdict']} {l1}")
# 7c. The ids are read by pattern: "F1 and F2" names both (3a-analysis, change 3).
H = os.path.join(ROOT, "artifacts-prose")
os.makedirs(H)
r = round_of("foundation", head1, reply([finding("F1"), finding("F2")], [line("A1", "not met", "F1 and F2"), line("A2")]), artifacts=H)
if isinstance(r[0], str):
    bad(f"F1 and F2: refused at {r[0]}: {r[1]}")
else:
    l1 = {l["id"]: l for l in json.load(open(r[2]["report_json"]))["review_ids"]}["A1"]
    ok("a `not met` naming \"F1 and F2\" is backed by both") if l1["state"] == "not met" and l1["finding"] in ("F1, F2", "F1 and F2") \
        else bad(f"F1 and F2: {l1}")
r = round_of("foundation", head1, reply([], [line("A1")]), artifacts=B)
ok("a report that leaves an id of the order's review list out is refused") if r[0] == "collect" and "no line for A2" in r[1] else bad(f"missing id: {r}")
r = round_of("foundation", head1, reply([], [], stopped="docker: no daemon"), artifacts=B)
ok("a broken machine ends the run with its reason") if r[0] == "collect" and "machine is broken" in r[1] else bad(f"stopped: {r}")

# 8. The verify step: a finding it could not repeat becomes a note; one without a vote stands.
r = round_of("foundation", head1, reply([finding("F1"), finding("F3"), finding("F4", "person")], [line("A1"), line("A2")]),
             artifacts=B, verify=json.dumps({"votes": [{"id": "F1", "repeated": False, "in_task": True, "saw": "it worked"},
                                                       {"id": "F3", "repeated": True, "in_task": False, "saw": "not asked"}]}))
pin, col, st, pub = r
rep = json.load(open(st["report_json"]))
if st["verdict"] == "ask" and [d["id"] for d in rep["dropped"]] == ["F1", "F3"] and any("F1 was not repeated" in n for n in rep["notes"]) \
        and st["asks"][0]["role"] == "architect":
    ok("verify: a finding not repeated, or outside the task, becomes a note; the rest decides the verdict (ask)")
else:
    bad(f"verify: {st} {rep.get('dropped')}")
# 8b. A `not met` line cannot outlive its finding: when the verify step drops the finding the line
# names, the line follows it, and the published report never shows `not met` beside a ready verdict.
E = os.path.join(ROOT, "artifacts-notmet")
os.makedirs(E)
r = round_of("foundation", head1, reply([finding("F1"), finding("F3")], [line("A1", "not met", "F1"), line("A2", "not met", "F3")]),
             artifacts=E, verify=json.dumps({"votes": [{"id": "F1", "repeated": False, "in_task": True, "saw": "it worked"},
                                                       {"id": "F3", "repeated": True, "in_task": False, "saw": "a log, not asked"}]}))
if isinstance(r[0], str):
    bad(f"not met after verify: refused at {r[0]}: {r[1]}")
else:
    pin, col, st, pub = r
    rep = json.load(open(st["report_json"]))
    lines = {l["id"]: l for l in rep["review_ids"]}
    md = open(st["report_md"]).read() if os.path.isfile(st["report_md"]) else st["report_md"]
    if (st["verdict"] == "ready" and lines["A1"]["state"] == "met" and lines["A1"]["finding"] == ""
            and "could not repeat F1" in lines["A1"]["saw"] and lines["A2"]["state"] == "not checked here"
            and "outside the task" in lines["A2"]["saw"] and lines["A2"]["finding"] == ""
            and not any(l["state"] == "not met" for l in rep["review_ids"]) and "not met" not in md):
        ok("verify drops a `not met` line's finding: the line becomes met (not repeated) or not checked here (outside the task); "
           "the ready report shows no `not met`")
    else:
        bad(f"not met after verify: {st['verdict']} {rep['review_ids']} {md[:300]}")
F2 = os.path.join(ROOT, "artifacts-keptnotmet")
os.makedirs(F2)
r = round_of("foundation", head1, reply([finding("F1")], [line("A1", "not met", "F1"), line("A2")]), artifacts=F2,
             verify=json.dumps({"votes": [{"id": "F1", "repeated": True, "in_task": True, "saw": "same"}]}))
rep = json.load(open(r[2]["report_json"])) if not isinstance(r[0], str) else {}
ok("a `not met` whose finding the verify step repeats stays not met, and the verdict is correct") \
    if not isinstance(r[0], str) and r[2]["verdict"] == "correct" and rep["review_ids"][0]["state"] == "not met" else bad(f"kept not met: {r}")
C = os.path.join(ROOT, "artifacts-c")
os.makedirs(C)
r = round_of("foundation", head1, reply([finding("F1")], [line("A1"), line("A2")]), artifacts=C,
             verify=json.dumps({"votes": []}))
ok("a finding the verify step gave no vote stands") if r[2]["verdict"] == "correct" else bad(f"no vote: {r[2]}")
D = os.path.join(ROOT, "artifacts-d")
os.makedirs(D)
r = round_of("foundation", head1, reply([], [line("A1"), line("A2", "not due")]), artifacts=D)
ok("no finding: ready") if r[2]["verdict"] == "ready" and r[3]["verdict"] == "ready" else bad(f"ready: {r[2]}")

# 9. The feature reviewer: use and break joined, ids kept apart, `not met` from either part wins.
write(repo, "docs/order.yaml", order_text("coding", ["counter"], ["counter/R1"]))
git(repo, "add", "-A")
git(repo, "commit", "-qm", "a coding order")
headc = git(repo, "rev-parse", "HEAD")
E = os.path.join(ROOT, "artifacts-e")
os.makedirs(E)
use = reply([finding("F1", where="/counter")], [line("counter/R1")])
brk = reply([finding("F1", where="app/api.ts:9"), finding("F2", "person", ["counter/R1", "counter/R4"])],
            [line("counter/R1", "not met", "F1")])
r = round_of("coding", headc, use=use, brk=brk, artifacts=E,
             verify=json.dumps({"votes": [{"id": "U-F1", "repeated": True, "in_task": True, "saw": "same"}]}))
if isinstance(r[0], str):
    bad(f"sprint round refused at {r[0]}: {r[1]}")
else:
    pin, col, st, pub = r
    rep = json.load(open(st["report_json"]))
    ids = sorted(f["id"] for f in rep["findings"])
    r1 = [l for l in rep["review_ids"] if l["id"] == "counter/R1"]
    if (ids == ["B-F1", "B-F2", "U-F1"] and r1 and r1[0]["state"] == "not met" and r1[0]["finding"] == "B-F1"
            and st["verdict"] == "correct" and st["asks"][0]["role"] == "owner"
            and sorted(os.listdir(os.path.join(pin["dir"], "docs"))) == ["architecture-format.md", "requirements-format.md", "tests-format.md"]):
        ok("the sprint reviewer: use and break joined with their ids apart; a part's `not met` wins; rules ask the owner")
    else:
        bad(f"sprint join: {ids} {r1} {st}")

print(f"== {fails} failed")
sys.exit(1 if fails else 0)
