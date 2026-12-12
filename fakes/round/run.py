"""The shared round's script (.shared/gates/round.py, rc.23 S2) at node level: its five steps run as
bdd-round/bdd-round.yaml runs them, in a scratch checkout with a bare remote, a function standing for
each writer and reviewer, stand-in gates (fakes/round/gates.py) beside a copy of the script, and no
Archon. The cases are the round stand's rows for the places switched so far (the architecture
interview, column A of tasks/v4-impl/round-edge-cases.md: H, E3, E4, E9, E11, E12, E14, E15, E17,
E18, E19, E21, E23 as rc.22 has it, E29c, E29w, E32, E44, E45), what the pack adds beyond the stand
(a checker's finding marked `owner` is the architect's, an unused field of the reply, an unfilled
placeholder, the answer saved at once), and the proof that the prompts moved: the rendered prompts of
round 1 against rc.22's YAML text (fakes/round/rc22/) with its values filled in differ only by
text 23."""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["GIT_CONFIG_GLOBAL"] = f"{FAKE_ROOT}/gitconfig"
write(os.environ["GIT_CONFIG_GLOBAL"], "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")

# The pack as the round sees it: round.py and its texts as they are, the gates stand-ins.
P = f"{FAKE_ROOT}/pack"
os.makedirs(f"{P}/.shared/gates")
shutil.copy(f"{G}/round.py", f"{P}/.shared/gates/round.py")
shutil.copytree(f"{PACK}/bdd-round/texts", f"{P}/bdd-round/texts")
for g in ("architecture.py", "launch.py", "order.py"):
    shutil.copy(f"{HERE}/gates.py", f"{P}/.shared/gates/{g}")

SUBJECT = "This sprint builds the features below on an architecture already decided (the base)."
CONTEXT = "home: the home page\nabout: the about page"
INPUTS = {"place": "architecture", "own": "docs/architecture/ .alint.yml", "gate": "architecture", "review": "checker",
          "policy": "interview", "whom": "architect", "kind": "coding", "subject": SUBJECT, "context": CONTEXT, "number": "7"}
LOG = "docs/architecture/architecture.owner.md"
CAT = "docs/architecture/interview/questions.yaml"
LOG0 = ("# The architect's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n\n"
        "## Round 1\n\n### Asked\n\n**Q1** Which store?\n\n### Answered\n\nQ1: standard\n")
BASE = {
    "docs/architecture/data.yaml": "area: data\ndecisions:\n- id: A1\n  decision: one store\n",
    "docs/architecture/code.yaml": "area: code\nlint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\ndecisions: []\n",
    CAT: "- id: Q1\n  sprint: '6'\n  ask: Which store?\n- id: Q5\n  sprint: '7'\n  ask: Pause on hover?\n",
    LOG: LOG0,
    ".alint.yml": "version: 1\n",
    ".lintrc": "rules: recommended\n",
    "ops/reset.sh": "#!/usr/bin/env bash\ntrue\n",
    "docs/requirements/product.brief.md": "The brief.\n",
}
REPLY0 = {"replies": [], "unchecked": [], "blocked": [], "upward": [], "rewritten": [], "unmarked": [], "questions": "",
          "ask": False, "summary": ""}
TEXT23 = ("\nYour reply has more fields than this task uses. Leave every field not named above empty (`[]`,\n"
          "`\"\"`, `false`): a script reads each of them.\n")


def compact(v):
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def new_repo(name):
    d = f"{FAKE_ROOT}/{name}"
    must(["git", "init", "-q", "--bare", f"{d}.git"])
    os.makedirs(d)
    for p, t in BASE.items():
        write(f"{d}/{p}", t)
    git("init", "-q", cwd=d)
    git("remote", "add", "origin", f"file://{d}.git", cwd=d)
    git("add", "-A", cwd=d)
    git("commit", "-qm", "base", cwd=d)
    git("push", "-q", "origin", "main", cwd=d)
    # The interview's own work before the loop, not committed (as the lenses' catalogue is).
    write(f"{d}/docs/architecture/interview/lens-questions.yaml", "- id: L1\n")
    return d


class Interview:
    """One run of the architecture interview's loop: its artifacts, its run id, its checkout."""

    def __init__(self, name, repo=None, rid=None):
        self.name, self.rid = name, rid or f"run-{name}"
        self.art = f"{FAKE_ROOT}/art-{name}-{self.rid}"
        os.makedirs(self.art)
        self.repo = repo or new_repo(name)
        # The host's `baseline` and `asks`: the run's copies of the log and the catalogue.
        for p, c in ((LOG, "owner.md"), (CAT, "questions.yaml")):
            if os.path.isfile(f"{self.repo}/{p}"):
                shutil.copy(f"{self.repo}/{p}", f"{self.art}/{c}")
        self.prev_ask = ""
        self.prev_decide = ""  # the last decision the engine recorded

    def step(self, step, **env):
        e = {"ARTIFACTS_DIR": self.art, "ARCHON_NODE_EXECUTION": compact({"runId": self.rid}), "PACK_DIR": P,
             **{f"INPUTS_{k.upper()}": v for k, v in INPUTS.items()}, **env}
        r = run(["python3", "-B", f"{P}/.shared/gates/round.py", step], cwd=self.repo, extra_env=e)
        if r.rc:
            return None, r.err
        return json.loads(r.out), r.err

    def iterate(self, writer, reviewer, kill=None):
        """One iteration, node by node as the block runs it. kill: the node at whose end the iteration
        dies (its output lost: a resume runs the iteration again, with the same answer)."""
        it = {}
        for node in ("pick", "write", "after", "gate", "commit", "review", "decide"):
            if node == "write":
                r = writer(it["pick"], it["pick"]["prompt"]) if it["pick"]["writer"] == "write" else ""
                it["reply"] = r if isinstance(r, str) else compact(r)  # a string: the output as the engine gives it
            elif node == "review":
                r = reviewer(it["pick"]["n"], it["commit"]["review_prompt"]) if it["commit"]["review"] == "checker" else ""
                it["review"] = r if isinstance(r, str) else compact(r)
            else:
                env = {"pick": {"PREV_ASK": self.prev_ask, "PREV_DECIDE": self.prev_decide}, "after": {"THIS_WRITE": it.get("reply", ""), "THIS_APPLY": ""},
                       "decide": {"THIS_REVIEW": it.get("review", ""), "THIS_REVIEW_SOURCE": "", "THIS_REVIEW_TESTS": ""}
                       }.get(node, {})
                out, err = self.step(node, **env)
                if out is None:
                    it["stop"] = (node, err)
                    return it
                it[node] = out
            if kill == node:
                it["killed"] = node
                return it
        self.prev_decide = compact(it["decide"])
        return it

    def loop(self, writer=None, reviewer=None, answers=(), kills=None, most=20):
        """The loop_group: iterations until done, a stop, or an ask with no answer left. kills:
        {author turn: node}: that turn's iteration dies at the end of the node and runs again."""
        writer = writer or good
        reviewer = reviewer or clean
        answers, kills, its = list(answers), dict(kills or {}), []
        while len(its) < most:
            it = self.iterate(writer, reviewer, kills.get(self.next_n()))
            its.append(it)
            if "stop" in it:
                break
            if "killed" in it:
                kills.pop(self.next_n(it), None)
                continue
            d = it["decide"]
            if d["done"]:
                break
            if d["ask"]:
                if not answers:
                    break
                self.prev_ask = compact({"text": answers.pop(0)})
            else:
                self.prev_ask = ""
        return its

    def next_n(self, it=None):
        if it is not None:
            return it["pick"]["n"]
        return jload(f"{self.art}/round/architecture/carry.json")["author_n"] + 1 \
            if os.path.isfile(f"{self.art}/round/architecture/carry.json") else 1

    def file(self, path):
        return read(f"{self.repo}/{path}", "")


def good(pk, prompt, **reply):
    p = "docs/architecture/data.yaml"
    with open(p, "a") as f:
        f.write(f"# turn {pk['n']}\n")
    return {**REPLY0, **reply}


def clean(n, prompt):
    return {"findings": [], "notes": []}


def by_turn(table, default=good):
    """A writer whose turn n does table[n](pk, prompt), else the default."""
    return lambda pk, prompt: table.get(pk["n"], default)(pk, prompt)


def reviews(table):
    return lambda n, prompt: table.get(n, {"findings": [], "notes": []})


def asks(its):
    return [it["decide"]["questions"] for it in its if "decide" in it and it["decide"]["ask"]]


def done(its):
    return bool(its) and "decide" in its[-1] and its[-1]["decide"]["done"]


def turns(its):
    return [it["pick"]["n"] for it in its if "pick" in it]


def stopped(its):
    return its[-1].get("stop") if its else None


def in_repo(fn):
    """A writer stand-in runs in the checkout (as the agent does)."""
    def w(pk, prompt):
        here = os.getcwd()
        os.chdir(CUR.repo)
        try:
            return fn(pk, prompt)
        finally:
            os.chdir(here)
    return w


def run_case(name, **kw):
    global CUR
    CUR = Interview(name, repo=kw.pop("repo", None), rid=kw.pop("rid", None))
    w = kw.pop("writer", None)
    its = CUR.loop(writer=in_repo(w or good), **kw)
    return CUR, its


CUR = None

# ---------------------------------------------------------------------------------------------
# The proof that the prompts moved (S2): round 1's prompts as rendered, against rc.22's YAML text
# with its values filled in as Archon filled them (the last check and review empty in round 1).
iv, its = run_case("proof")
rc22 = {k: read(f"{HERE}/rc22/architecture.{k}.txt") for k in ("write", "review", "ask")}


def filled(text, gate, decisions=None):
    for a, b in (("$subject.output.text", SUBJECT), ("$subject.output.context", CONTEXT), ("$subject.output.kind", "coding"),
                 ("$LOOP_PREV.check.output", ""), ("$LOOP_PREV.review.output", ""), ("$check.output", gate),
                 ("$ids.output.decisions", compact(decisions or [])), ("$INPUTS.number", "7"), ("$PACK_DIR", P)):
        text = text.replace(a, b)
    return text


wrote = its[0]["pick"]["prompt"]
check(wrote.endswith(TEXT23) and wrote[:-len(TEXT23)] == filled(rc22["write"], ""),
      "the prompt move: round 1's writer prompt is rc.22's text with its values, and text 23 after it, nothing else",
      f"{len(wrote)} vs {len(filled(rc22['write'], '')) + len(TEXT23)}")
check(its[0]["commit"]["review_prompt"] == filled(rc22["review"], "pass", ["A1", "A2"]),
      "the prompt move: round 1's review prompt is rc.22's text with its values, word for word")
check("{{" not in wrote and P in wrote and SUBJECT in wrote and CONTEXT in wrote,
      "every placeholder of the writer's text is filled (the pack's path, the subject, the context)")

# ---------------------------------------------------------------------------------------------
# H: one turn, the gates pass, the review finds nothing: done, nothing asked, nothing committed.
iv, its = run_case("h")
check(done(its) and turns(its) == [1] and not asks(its), "H: one author turn, the check passes and nothing is found: done")
check(git("log", "--format=%s", cwd=iv.repo).out.split("\n")[0] == "base",
      "H: an interview commits nothing (its turn is marked in the run's artifacts)")
check(jload(f"{iv.art}/round/architecture/turns.json") == ["turn: run-h author1"], "H: the turn's marker is in turns.json")
check(json.loads(read(f"{iv.art}/last-review.json")) == {"findings": [], "notes": []},
      "H: the last review is where the nodes after the loop read it ($ARTIFACTS_DIR/last-review.json)")
check(its[0]["gate"]["save"] and its[0]["gate"]["record"] == "checkpoint" and its[0]["gate"]["paths"] == "",
      "H: the round is saved into the ticket every turn (a checkpoint of every changed file, as rc.22's save_round)")

# E3, E32: the writer asks; the answer goes into the log word for word, once, and the next turn applies it.
ASKQ = "**Q5** Should the slider pause on hover? — default: no pause"
asker = by_turn({1: lambda pk, pr: good(pk, pr, ask=True, questions=ASKQ)})
iv, its = run_case("e3", writer=asker, answers=["Q5: standard\nrest: standard"])
log = iv.file(LOG)
check(done(its) and turns(its) == [1, 2] and len(asks(its)) == 1, "E3, E32: asked at author turn 1, done at author turn 2")
check(log.startswith(LOG0) and "## Round 2\n\n<!-- answer " in log and f"### Asked\n\n{ASKQ}\n\n### Answered\n\nQ5: standard\nrest: standard\n" in log,
      "E3: the answer is in the architect's log word for word, after the log's earlier rounds, with what was asked", log[-400:])
check(log == read(f"{iv.art}/owner.md"), "E3: the log and the run's copy agree (result compares them)")
check(its[1]["pick"]["logged"] and its[1]["pick"]["logs"] == LOG and not its[0]["pick"]["logged"],
      "E34: the turn after an answer saves the log into the ticket at once (save_answer)")
check(asks(its)[0].startswith("Questions for the architect about this product's architecture. Answer one\n")
      and asks(its)[0].endswith(f"\n\n{ASKQ}\n"), "text 25: the wait shows the architecture's first paragraph, then the questions")

# E4: a second ask in the next turn, with its own questions.
iv, its = run_case("e4", writer=by_turn({1: lambda pk, pr: good(pk, pr, ask=True, questions="**Q5** pause on hover?"),
                                         2: lambda pk, pr: good(pk, pr, ask=True, questions="**X1** Split home-editing out? — default: none")}),
                   answers=["all: standard", "X1: Split it"])
check(done(its) and len(asks(its)) == 2 and "X1" in asks(its)[1] and "Q5" not in asks(its)[1],
      "E4: a second turn's question is asked in its own wait")
check(iv.file(LOG).count("<!-- answer ") == 2, "E4: both answers logged, once each")

# E9, E44: a broken draft fails the check; the next turn is given the check's head and output.
def breaks(pk, pr):
    with open("docs/architecture/data.yaml", "a") as f:
        f.write("# BROKEN\n")
    return good(pk, pr)


def repairs(pk, pr):
    write("docs/architecture/data.yaml", BASE["docs/architecture/data.yaml"])
    return good(pk, pr)


broke = by_turn({1: breaks, 2: repairs})
iv, its = run_case("e9", writer=broke)
g1 = its[0]["gate"]
check(g1["verdict"] == "fail" and g1["output"].startswith("== architecture.py --interview: FAIL: docs/architecture/data.yaml: A999")
      and "== launch.py form --kind coding: pass" in g1["output"] and "== order.py unsealed: pass" in g1["output"],
      "E13: the gate's output starts with one line per gate, the failing one with its own last line", g1["output"][:300])
check(its[0]["commit"]["review"] == "checker", "E9: a turn whose check fails is still reviewed (as rc.22)")
check(f"passed):\n\n{g1['output']}\n\nWhat the last review" in its[1]["pick"]["prompt"],
      "E9: author turn 2's prompt holds what the check said of turn 1")
check(done(its) and turns(its) == [1, 2], "E9, E44: the repaired turn 2 passes: done")

# E11: a step that cannot run stops the run, naming why; nothing is asked.
write(f"{FAKE_ROOT}/ids-fail", "1")
iv, its = run_case("e11")
os.remove(f"{FAKE_ROOT}/ids-fail")
st = stopped(its)
check(st and st[0] == "commit" and "round commit: STOP: order.py ids: order.py: the base cannot be read" in st[1] and not asks(its),
      "E11: a gate step that cannot run is a technical stop with its reason, no question", str(st))
check(not os.path.exists(f"{iv.art}/round/architecture/turns.json"),
      "E11, Fable's F1: a stop in commit leaves the turn unmarked")
again = iv.iterate(in_repo(good), clean)
check(again.get("pick", {}).get("writer") == "write" and again.get("decide", {}).get("done"),
      "E11, Fable's F1: the resume writes the turn again and goes on", str(again.get("stop")))

# Fable's F2: an empty writer's reply stops at after, and the resume writes the turn again; an
# empty review stops at decide, and the resume reviews and decides it again without a writer.
iv, its = run_case("f2-write", writer=by_turn({1: lambda pk, pr: ""}))
st = stopped(its)
check(st and st[0] == "after" and "the writer's reply lacks questions, ask" in st[1]
      and not os.path.exists(f"{iv.art}/round/architecture/turns.json"), "F2: a writer's reply that lacks a used field stops at after", str(st))
again = iv.iterate(in_repo(good), clean)
check(again.get("pick", {}).get("writer") == "write" and again.get("decide", {}).get("done"),
      "F2: the resume writes the turn again", str(again.get("stop")))
iv, its = run_case("f2-review", reviewer=lambda n, pr: "")
st = stopped(its)
check(st and st[0] == "decide" and "the review's reply has no list of findings" in st[1] and not asks(its),
      "F2: a review with no list of findings stops at decide, not done", str(st))
again = iv.iterate(in_repo(good), clean)
check(again.get("pick", {}).get("writer") == "none" and again.get("decide", {}).get("done"),
      "F2: the resume reviews and decides the turn again, with no writer", str(again.get("stop")))

# E12, E18: the log and the catalogue are put back; a lint configuration file is left for the gate,
# whose refusal the next turn reads and acts on.
def e18_1(pk, pr):
    with open(LOG, "a") as f:
        f.write("\nQ99: the writer's own answer\n")
    with open(CAT, "a") as f:
        f.write("- id: Q6\n")
    write(".lintrc", "rules: none\n")
    return good(pk, pr)


iv, its = run_case("e18", writer=by_turn({1: e18_1, 2: lambda pk, pr: (write(".lintrc", BASE[".lintrc"]), good(pk, pr))[1]}))
check(sorted(its[0]["after"]["put_back"]) == sorted([LOG, CAT]) and iv.file(LOG) == LOG0 and iv.file(CAT) == BASE[CAT],
      "E18, E43: the log and the catalogue a writer changed are put back as the run's copies hold them")
check(its[0]["gate"]["verdict"] == "fail" and ".lintrc is written or changed here" in its[0]["gate"]["output"],
      "E12: a lint configuration file the writer wrote is not stopped by after: the gate refuses it, with what to do")
check(done(its) and turns(its) == [1, 2], "E12: the next turn puts it back and the round is done")

# E14: a check that keeps failing ends the loop after five rounds that asked nothing (the node
# after the loop fails the run).
iv, its = run_case("e14", writer=breaks)
d = its[-1]["decide"]
check(done(its) and turns(its) == [1, 2, 3, 4, 5] and d["verdict"] == "fail" and "five rounds" in d["note"] and not asks(its),
      "E14: five quiet rounds with a failing check end the loop, and say so", str(turns(its)))

# E15: a path outside the write-set stops the run at after, with nothing of the turn recorded; a
# resume with the path still there stops at pick; once it is put back, the turn is written again.
iv, its = run_case("e15", writer=lambda pk, pr: (write("docs/x.md", "outside\n"), good(pk, pr))[1])
st = stopped(its)
check(st and st[0] == "after" and "changed paths outside its write-set: docs/x.md" in st[1]
      and not os.path.exists(f"{iv.art}/round/architecture/turns.json") and not os.path.exists(f"{iv.art}/round/architecture/carry.json"),
      "E15: a path outside docs/architecture/ and .alint.yml stops the run at after, nothing of the turn recorded", str(st))
again = iv.iterate(in_repo(good), clean)
check(again.get("stop", ("",))[0] == "pick" and "differs from what the pack recorded at docs/x.md" in again["stop"][1],
      "E15: a resume with the path still there stops at pick, naming it", str(again.get("stop")))
os.remove(f"{iv.repo}/docs/x.md")
again = iv.iterate(in_repo(good), clean)
check(again.get("pick", {}).get("writer") == "write" and again.get("decide", {}).get("done"),
      "E15: put back by the operator, the resume writes the turn again and goes on", str(again.get("stop")))

# A sealed file outside the write-set (D1): stopped at after by its path, before any gate reads it.
iv, its = run_case("sealed", writer=lambda pk, pr: (open("ops/reset.sh", "a").write("# changed\n"), good(pk, pr))[1])
st = stopped(its)
check(st and st[0] == "after" and "ops/reset.sh" in st[1], "D1: a sealed path outside the interview's files stops at after")

# E17: a writer that commits by itself: its commit counts as the turn's change, and the round goes on.
def selfc(pk, pr):
    r = good(pk, pr)
    git("add", "docs/architecture/data.yaml", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = run_case("e17", writer=selfc)
check(done(its) and its[0]["after"]["changed"] == ["docs/architecture/data.yaml"],
      "E17: a self-made commit inside the write-set is the turn's change; done")

# E19: an unseal entry the gate refuses: the next turn reads the refusal and removes it.
iv, its = run_case("e19", writer=by_turn({
    1: lambda pk, pr: (write("docs/architecture/interview/unseal.yaml", "- {path: ops/reset.sh, decision: A30, why: x}\n"), good(pk, pr))[1],
    2: lambda pk, pr: (os.remove("docs/architecture/interview/unseal.yaml"), good(pk, pr))[1]}))
check(its[0]["gate"]["verdict"] == "fail" and "== order.py unsealed: FAIL: docs/architecture/interview/unseal.yaml" in its[0]["gate"]["output"]
      and done(its) and turns(its) == [1, 2], "E19: a feature sprint's gate table runs order.py unsealed, and its refusal reaches the writer")

# E21, and a finding marked `owner` in the architecture interview: both are the architect's.
for fix_by in ("architect", "owner"):
    rv = reviews({1: {"findings": [{"where": "A1", "what": "A1 settles Q1 twice", "fix_by": "writer"},
                                   {"where": "A10", "what": "A10's lint command reads tests/: keep?", "fix_by": fix_by}],
                      "notes": []}})
    iv, its = run_case(f"e21-{fix_by}", reviewer=rv, answers=["F1: keep it"])
    a = asks(its)
    check(len(a) == 1 and turns(its)[0] == 1 and "From the review, for the architect (answer `F1: <your answer>`):\n**F1** A10: A10's lint command reads tests/: keep?" in a[0]
          and "settles Q1 twice" not in a[0] and its[0]["decide"]["whom"] == "architect" and done(its),
          f"E21: a review's finding marked `{fix_by}` is asked of the architect at once; the writer's own is not asked", a[0] if a else "")

# E23, as rc.22 has it (open point 9): a finding the writer leaves stands; after three rounds that
# asked nothing, with the check passing, the loop is done and the finding is kept as notes.
f7 = {"where": "R3", "what": "R3's rule names no boundary", "fix_by": "writer"}
iv, its = run_case("e23", reviewer=reviews({n: {"findings": [f7], "notes": []} for n in (1, 2, 3, 4)}))
check(done(its) and turns(its) == [1, 2, 3] and not asks(its)
      and json.loads(read(f"{iv.art}/last-review.json"))["findings"] == [f7],
      "E23 (rc.22's policy): done after three quiet rounds, nobody asked, the finding in last-review.json", str(turns(its)))

# E29w: the iteration dies after the writer (before after): a resume writes the turn again.
iv, its = run_case("e29w", kills={1: "write"})
check(done(its) and [it["pick"]["writer"] for it in its] == ["write", "write"] and turns(its) == [1, 1],
      "E29w: a turn that died before it was recorded is written again on resume")

# E29c: the turn after an answer dies at its end (decide's output lost): the resume finds the turn
# recorded and writes nothing; the answer is logged once; the quiet count counts the turn once.
iv, its = run_case("e29c", writer=asker, answers=["Q5: standard"], kills={2: "decide"})
log = iv.file(LOG)
check(done(its) and turns(its) == [1, 2, 2] and its[2]["pick"]["writer"] == "none" and its[2]["pick"]["prompt"] == ""
      and its[2]["after"]["note"].startswith("resumed"), "E29c: the recorded turn is not written again on resume")
check(log.count("<!-- answer ") == 1 and log.count("### Answered\n\nQ5: standard") == 1,
      "E29c: the answer is in the log once after the resume")
carry = jload(f"{iv.art}/round/architecture/carry.json")
check(carry["kinds"] == {"author": 2} and carry["author_n"] == 2 and carry["quiet"] == 1,
      "E29c: decide run twice for one turn counts it once (the carry before it is kept)", str(carry))

# E45: a new run after a failed one: the catalogue as the lenses made it, whatever the writers did.
def cat_writer(pk, pr):
    with open(CAT, "a") as f:
        f.write(f"- id: Q{90 + pk['n']}\n")
    return good(pk, pr, ask=pk["n"] == 1, questions="**Q5** pause?" if pk["n"] == 1 else "")


iv, its = run_case("e45", writer=cat_writer, answers=[], most=1)
iv.prev_ask = compact({"text": "Q5: standard"})
died = iv.iterate(in_repo(cat_writer), clean, kill="commit")
check(asks(its) and died.get("killed") == "commit" and iv.file(CAT) == BASE[CAT],
      "E45: the first run asks, then dies in its next turn; the catalogue is put back every turn")
iv2 = Interview("e45", repo=iv.repo, rid="run-e45-new")
CUR = iv2
its2 = iv2.loop(writer=in_repo(cat_writer), answers=["Q5: standard"])
check(done(its2) and iv2.file(CAT) == BASE[CAT] and turns(its2) == [1, 2],
      "E45: a new run replacing the failed one starts its own count and keeps the catalogue")

# What the pack adds beyond the stand.
iv, its = run_case("unused", writer=lambda pk, pr: good(pk, pr, summary="what I did", replies=[{"id": "F1", "done": "fixed", "why": "x"}]))
kept = jload(f"{iv.art}/round/architecture/reply.json")
check(done(its) and its[0]["after"]["note"] == "the reply filled fields this turn does not use, left out: replies, summary"
      and kept == {"questions": "", "ask": False}, "text 23, open point 18: a filled unused field is left out and named in the note; nothing stops")

iv = Interview("someone")
CUR = iv
iv.loop(writer=in_repo(lambda pk, pr: good(pk, pr, ask=True, questions=ASKQ)), answers=[])
with open(f"{iv.repo}/{LOG}", "a") as f:
    f.write("\nQ5: by hand\n")
iv.prev_ask = compact({"text": "Q5: standard"})
it = iv.iterate(in_repo(good), clean)
check("Q5: by hand" not in iv.file(LOG) and iv.file(LOG) == read(f"{iv.art}/owner.md") and it.get("decide"),
      "rc.22's record: a log changed by someone else than the workflow is put back before the answer is added")
iv.prev_ask = compact({"text": "  "})
it = iv.iterate(in_repo(good), clean)
check(it.get("stop", ("",))[0] == "pick" and "the answer given to the wait is empty" in it["stop"][1] and "--supersedes" in it["stop"][1],
      "E6b: an empty answer stops at pick, saying a fresh run is the way on")
iv.prev_ask = "just words"
it = iv.iterate(in_repo(good), clean)
check(it.get("stop", ("",))[0] == "pick" and "the wait's answer is not as Archon gives it: just words" in it["stop"][1],
      "F3: an answer not in Archon's form is told apart from an empty one")

shutil.copy(f"{P}/bdd-round/texts/architecture.write.md", f"{FAKE_ROOT}/write.md")
with open(f"{P}/bdd-round/texts/architecture.write.md", "a") as f:
    f.write("{{nope}}\n")
iv, its = run_case("placeholder")
shutil.copy(f"{FAKE_ROOT}/write.md", f"{P}/bdd-round/texts/architecture.write.md")
st = stopped(its)
check(st and st[0] == "pick" and "architecture.write.md: no value for {{nope}}" in st[1], "risk 2: a placeholder left unfilled stops pick by name")

# The round's ticket save (bdd-round/scripts/round-save.ts) against the fake forge host, as Archon
# runs a script node: a checkpoint saves every changed file and the brief, keeping the ticket open
# for this run; an amend saves only the named paths and keeps `complete` and `progress`.
from fake import host  # noqa: E402

def forge(name, complete):
    d = f"{FAKE_ROOT}/forge-{name}"
    os.makedirs(d)
    manifest = json.dumps({"version": 1, "complete": complete, "progress": ["requirements"], "entries": []}, indent=1)
    jdump(f"{d}/state.json", {"repos": [{"host": "github.com", "path": "acme/shop", "default_branch": "main", "branches": {},
                                         "issues": [{"number": 7, "title": "Sprint 2", "state": "open", "labels": [], "author": "owner",
                                                     "comments": [], "body": "<!-- bdd:sprint -->\n\n<!-- bdd:manifest -->\n"
                                                     "## bdd: what this ticket carries\n\n~~~~json\n" + manifest + "\n~~~~\n"}]}],
                              "items": [{"key": "issue-7", "projectKey": "acme/shop", "runs": ["fake-run"]}]})
    return f"{d}/state.json"


def manifest_of(state):
    body = jload(state)["repos"][0]["issues"][0]["body"]
    return json.loads(body.split("~~~~json\n", 1)[1].split("\n~~~~", 1)[0])


repo = new_repo("save")
with open(f"{repo}/docs/architecture/data.yaml", "a") as f:
    f.write("# a turn\n")
REPO = {"repo_host": "github.com", "repo_path": "acme/shop", "number": "7"}
st = forge("checkpoint", True)
r = host("bdd-round/scripts/round-save.ts", state=st, cwd=repo, inputs={**REPO, "mode": "checkpoint", "paths": ""})
m = manifest_of(st)
check(r.rc == 0 and json.loads(r.out.strip().splitlines()[-1])["saved"] == 3 and m["complete"] is False
      and sorted(e["path"] for e in m["entries"]) == sorted(["docs/architecture/data.yaml", "docs/architecture/interview/lens-questions.yaml",
                                                             "docs/requirements/product.brief.md"]),
      "round-save checkpoint: every changed file and the brief into the ticket, which reads open while the run saves", (r.rc, r.err[-500:], m))
st = forge("amend", True)
r = host("bdd-round/scripts/round-save.ts", state=st, cwd=repo, inputs={**REPO, "mode": "amend", "paths": "docs/architecture/data.yaml"})
m = manifest_of(st)
check(r.rc == 0 and m["complete"] is True and m["progress"] == ["requirements"] and [e["path"] for e in m["entries"]] == ["docs/architecture/data.yaml"],
      "round-save amend: only the named paths, the ticket's complete and progress kept", (r.rc, r.err[-500:], m))
r = host("bdd-round/scripts/round-save.ts", state=forge("bad", True), cwd=repo, inputs={**REPO, "mode": "nope", "paths": ""})
check(r.rc != 0 and "mode is checkpoint or amend" in r.both, "round-save refuses a mode it does not know")

finish()
