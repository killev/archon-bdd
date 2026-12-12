"""The shared round's script (.shared/gates/round.py, rc.23 S2 to S5) at node level: its five steps run
as bdd-round/bdd-round.yaml runs them, in a scratch checkout with a bare remote, a function standing
for each writer and reviewer, stand-in gates (fakes/round/gates.py) beside a copy of the script, and
no Archon. The cases are the round stand's rows for the places switched so far, from
tasks/v4-impl/round-edge-cases.md: the architecture interview (column A: H, E3, E4, E9, E11, E12,
E14, E15, E17, E18, E19, E21, E23 as rc.22 has it, E29c, E29w, E32, E44, E45) and the feature
interview (column F: H, E3, E4, E9, E14, E15, E17, E18, E21, E23 as rc.22 has it, E29c, E29w, E32,
E34, E43, E44, E45, E46); what the pack adds beyond the stand (a checker's finding marked for the
other role is the place's person's, an unused field of the reply, an unfilled placeholder, the
answer saved at once, the `upward` quote held to the owner's answers); and the proof that the
prompts moved: the rendered prompts of round 1 against rc.22's YAML text (fakes/round/rc22/) with
its values filled in differ only by the texts of the plan's section 7 (23 for the architecture
interview; 23, 28, 13 and 20 for the feature interview; 29 and 23 for the source loop's correction).
Column S, the source loop (rc.23 S4: H, E9, E11, E15, E17, E29w, E47, E47b, E47c, E48, E48b, E49,
E50), runs on a two-page local reference with the pack's real look.py record and unmarked. Column P, the
product interview (rc.23 S5: H, E5, E9, E11, E14, E15, E17, E18, E21, E23 as rc.22 has it, E29c, E29w, E32,
and E46's handed-up round), runs with the pack's real plan_shape.py; its prompts differ from rc.22's by texts
31, 16, 17 and 23 (writer), 18 (review) and 30 (the wait)."""
import difflib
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

# The pack as the round sees it: round.py, its texts and the pack's other gates as they are (the
# source loop's look.py record and unmarked, upward.py), the five gates a place's table names
# stand-ins.
P = f"{FAKE_ROOT}/pack"
shutil.copytree(G, f"{P}/.shared/gates", ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(f"{PACK}/bdd-round/texts", f"{P}/bdd-round/texts")
for g in ("architecture.py", "launch.py", "order.py", "requirements.py", "feasibility.py"):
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


# The places: what a run of each interview's loop starts from. `base` is committed; `work` is the
# interview's own work before the loop, not committed (the lenses' catalogue; in the feature
# interview also the draft and the owner's log, restored from the ticket by the parent run).
A = {"key": "architecture", "inputs": INPUTS, "log": LOG, "cat": CAT, "base": BASE, "own_file": "docs/architecture/data.yaml",
     "work": {"docs/architecture/interview/lens-questions.yaml": "- id: L1\n",
              # outside the write-set and not committed, as a sprint's checkout holds many such files
              "docs/requirements/product.brief.md": "The brief, as the product's interview left it.\n"}}
FLOG = "docs/requirements/home.owner.md"
FCAT = "docs/requirements/home.questions.yaml"
FREQ = "docs/requirements/home.yaml"
FUP = "docs/requirements/home.upward.json"
FLOG0 = ("# The product owner's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n\n"
         "## Round 1\n\n### Asked\n\n**Q1** Does the slider keep the source's order? — default: yes\n\n### Answered\n\nQ1: standard\n")
FREQ0 = "feature: home\ncatalogue: home.questions.yaml\nrules: []\n"
FCAT0 = "- id: Q1\n  ask: Keep the source's order?\n- id: Q5\n  ask: Pause on hover?\n- id: Q7\n  ask: How many photos?\n"
F = {"key": "feature", "log": FLOG, "cat": FCAT, "own_file": FREQ,
     "inputs": {"place": "feature", "feature": "home", "own": "docs/requirements/home.yaml docs/requirements/home.design/",
                "gate": "requirements", "review": "checker", "policy": "interview", "whom": "owner", "number": "7"},
     "base": {"docs/requirements/product.brief.md": "The brief.\n", "docs/requirements/plan/rules.md": "Every page loads fast.\n",
              "docs/requirements/home.brief.md": "The brief.\n\n## This feature\n\nthe home page\n",
              "docs/requirements/home.parts.md": "# Parts\n\n- the slider\n"},
     "work": {FREQ: FREQ0, FCAT: FCAT0, FLOG: FLOG0, "docs/requirements/home.brief.md": "The brief, restored from the ticket.\n"}}


def new_repo(name, pl=None):
    pl = pl or A
    d = f"{FAKE_ROOT}/{name}"
    must(["git", "init", "-q", "--bare", f"{d}.git"])
    os.makedirs(d)
    for p, t in pl["base"].items():
        write(f"{d}/{p}", t)
    git("init", "-q", cwd=d)
    git("remote", "add", "origin", f"file://{d}.git", cwd=d)
    git("add", "-A", cwd=d)
    git("commit", "-qm", "base", cwd=d)
    git("push", "-q", "origin", "main", cwd=d)
    for p, t in pl["work"].items():
        write(f"{d}/{p}", t)
    return d


class Interview:
    """One run of an interview's loop: its artifacts, its run id, its checkout, its place."""

    def __init__(self, name, repo=None, rid=None, pl=None):
        self.pl = pl or A
        self.name, self.rid = name, rid or f"run-{name}"
        self.art = f"{FAKE_ROOT}/art-{name}-{self.rid}"
        os.makedirs(self.art)
        self.repo = repo or new_repo(name, self.pl)
        # The host's `baseline` and `asks` (`catalogue_copy` in the feature interview): the run's
        # copies of the log and the catalogue.
        for p, c in ((self.pl["log"], "owner.md"), (self.pl["cat"], "questions.yaml")):
            if os.path.isfile(f"{self.repo}/{p}"):
                shutil.copy(f"{self.repo}/{p}", f"{self.art}/{c}")
        self.prev_ask = ""
        self.prev_decide = ""  # the last decision the engine recorded

    def step(self, step, **env):
        e = {"ARTIFACTS_DIR": self.art, "ARCHON_NODE_EXECUTION": compact({"runId": self.rid}), "PACK_DIR": P,
             **{f"INPUTS_{k.upper()}": v for k, v in self.pl["inputs"].items()}, **env}
        r = run(["python3", "-B", f"{P}/.shared/gates/round.py", step], cwd=self.repo, extra_env=e)
        if r.rc:
            return None, r.err
        return json.loads(r.out), r.err

    def iterate(self, writer, reviewer, kill=None):
        """One iteration, node by node as the block runs it. kill: the node at whose end the iteration
        dies (its output lost: a resume runs the iteration again, with the same answer). `write` stands
        for the writer node pick chose (`write` or `apply`), `review` for the reviewer commit chose
        (`review` or `review_source`): a skipped one's output is empty."""
        it = {}
        for node in ("pick", "write", "after", "gate", "commit", "review", "decide"):
            if node == "write":
                r = writer(it["pick"], it["pick"]["prompt"]) if it["pick"]["writer"] in ("write", "apply") else ""
                it["reply"] = r if isinstance(r, str) else compact(r)  # a string: the output as the engine gives it
            elif node == "review":
                r = reviewer(it["pick"]["n"], it["commit"]["review_prompt"]) if it["commit"]["review"] in ("checker", "source") else ""
                it["review"] = r if isinstance(r, str) else compact(r)
            else:
                wrote, looked = it.get("pick", {}).get("writer"), it.get("commit", {}).get("review")
                env = {"pick": {"PREV_ASK": self.prev_ask, "PREV_DECIDE": self.prev_decide},
                       "after": {"THIS_WRITE": it.get("reply", "") if wrote == "write" else "",
                                 "THIS_APPLY": it.get("reply", "") if wrote == "apply" else ""},
                       "decide": {"THIS_REVIEW": it.get("review", "") if looked == "checker" else "",
                                  "THIS_REVIEW_SOURCE": it.get("review", "") if looked == "source" else "", "THIS_REVIEW_TESTS": ""}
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
        c = f"{self.art}/round/{self.pl['key']}/carry.json"
        return jload(c)["author_n"] + 1 if os.path.isfile(c) else 1

    def file(self, path):
        return read(f"{self.repo}/{path}", "")


def good(pk, prompt, **reply):
    p = CUR.pl["own_file"]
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
    CUR = Interview(name, repo=kw.pop("repo", None), rid=kw.pop("rid", None), pl=kw.pop("pl", None))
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


def selfc_all_a(pk, pr):
    r = good(pk, pr)
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = run_case("e17-all", writer=selfc_all_a)
check(done(its) and its[0]["after"]["changed"] == ["docs/architecture/data.yaml"],
      "E17, Fable's S4 F1: a self-made commit of everything: a file not committed when the turn began, outside the write-set, "
      "is unchanged in content and is no change; done", str(its[0].get("after") or its[-1].get("stop")))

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

# ---------------------------------------------------------------------------------------------
# Column F: the feature interview (rc.23 S3), the same block with the feature's parameters.

def fold(t):
    return " ".join(t.split())


def only_plan_edits(old, new, edits):
    """`new` is `old` with exactly the plan's edits made: (1) with whitespace folded, `old` with each
    edit's old words replaced by its new ones (each found once) is `new`; (2) every line of `old`
    that is not in `new` as it was lies inside an edit's old words, so nothing else moved."""
    t, why = fold(old), []
    for a, b in edits:
        if fold(t).count(fold(a)) != 1:
            why.append(f"edit's old words not found once: {a[:60]!r}")
            continue
        t = t.replace(fold(a), fold(b))
    if t != fold(new):
        i = next((k for k, (x, y) in enumerate(zip(t, fold(new))) if x != y), min(len(t), len(fold(new))))
        why.append(f"differs at {i}: {t[i - 60:i + 60]!r} vs {fold(new)[i - 60:i + 60]!r}")
    sm = difflib.SequenceMatcher(None, old.splitlines(), new.splitlines(), autojunk=False)
    olds = [fold(a) for a, _ in edits]
    for tag, i1, i2, _, _ in sm.get_opcodes():
        for line in old.splitlines()[i1:i2] if tag != "equal" else []:
            if line.strip() and not any(fold(line) in o for o in olds):
                why.append(f"a line changed outside the plan's edits: {line!r}")
    return why


def good_f(pk, prompt, **reply):
    with open(FREQ, "a") as f:
        f.write(f"# turn {pk['n']}\n")
    return {**REPLY0, **reply}


def breaks_f(pk, pr):
    with open(FREQ, "a") as f:
        f.write("# BROKEN\n")
    return good_f(pk, pr)


def repairs_f(pk, pr):
    write(FREQ, FREQ0)
    return good_f(pk, pr)


def fcase(name, writer=None, **kw):
    return run_case(name, pl=F, writer=writer or good_f, **kw)


def fstate(iv, f):
    return f"{iv.art}/round/feature/{f}"


# The proof that the prompts moved (S3): round 1's writer, review and wait texts as rendered, against
# rc.22's YAML text with its values filled in, differ only by the plan's texts 28 and 23 (writer),
# 13 and 20 (review), and nothing (the wait).
FASK = "**Q5** Should the slider pause on hover? — default: no pause"
iv, its = fcase("f-proof", writer=by_turn({1: lambda pk, pr: good_f(pk, pr, ask=True, questions=FASK)}, good_f),
                answers=["Q5: standard"])
rcf = {k: read(f"{HERE}/rc22/feature.{k}.txt") for k in ("write", "review", "ask")}


def ffilled(text, gate=""):
    for a, b in (("$INPUTS.feature", "home"), ("$LOOP_PREV.check.output", ""), ("$LOOP_PREV.review.output", ""),
                 ("$check.output", gate), ("$PACK_DIR", P)):
        text = text.replace(a, b)
    return text


T28 = ("5. When an answer of the owner decides something about the product and not about this feature (a part of it "
       "becomes a feature of its own, a feature is dropped or joined, a rule of the product changes), write this feature "
       "as the answer leaves it and name the rest in `upward`: `what`, in one sentence, and `quote`, the owner's words "
       "from the log, copied exactly. The product's list is not yours to change: the workflow hands the entry to the "
       "product's owner.")
T23 = ("Your reply has more fields than this task uses. Leave every field not named above empty (`[]`, `\"\"`, `false`): "
       "a script reads each of them.")
STEP5 = f"5. Run `python3 {P}/.shared/gates/requirements.py docs/requirements/home.yaml`"
WRITE_EDITS = [(STEP5, f"{T28} 6{STEP5[1:]}"),
               ("`ask: false` when nothing is left to ask.",
                f"`ask: false` when nothing is left to ask; and `upward`, as step 5 says (an empty list when there is none). {T23}")]
T13 = ("A `given` that names content by pointing at the source (\"the content of its live page\") is such words, wherever "
       "the parts do not hold that content whole and the `then` gives places or sizes that depend on it.")
T20 = ("10. Does a rule, or the `how` of one checked by review, rest on work nobody builds: an act carried out on a "
       "running copy or on the deployment, a record of such an act, or a credential a delivery is not given? Name the "
       "rule and the words. The owner settles it (`fix_by: owner`), unless this log or the product's already says who does "
       "that work: then the writer traces it (`fix_by: writer`).")
FIXBY = "`fix_by` is `owner` only for what the owner alone can settle, as above; otherwise `writer`. No findings is a valid result."
READS = "`docs/requirements/home.owner.md` (absent before the first answer),"
REVIEW_EDITS = [(READS, f"{READS} the product owner's log `docs/requirements/product.owner.md` (when it exists),"),
                ("a state? Name the words the parts do not record.", f"a state? {T13} Name the words the parts do not record."),
                ("do not record. And hold to these:", f"do not record. {T20} And hold to these:"),
                (FIXBY, FIXBY.replace("as above;", "as above and under question 10;"))]
why = only_plan_edits(ffilled(rcf["write"]), its[0]["pick"]["prompt"], WRITE_EDITS)
check(not why, "the prompt move (F): round 1's writer prompt is rc.22's text with its values, and only texts 28 and 23 added", "; ".join(why))
why = only_plan_edits(ffilled(rcf["review"], "pass"), its[0]["commit"]["review_prompt"], REVIEW_EDITS)
check(not why, "the prompt move (F): round 1's review prompt is rc.22's text with its values, and only texts 13 and 20 added", "; ".join(why))
check(asks(its)[0] == ffilled(rcf["ask"]).replace("$tally.output.questions", FASK),
      "the prompt move (F), text 25: the wait is rc.22's, word for word, with the questions", asks(its)[0][:200])
check("{{" not in its[0]["pick"]["prompt"] + its[0]["commit"]["review_prompt"], "F: every placeholder is filled")
check("$" not in its[0]["pick"]["prompt"].replace("$ARTIFACTS_DIR", ""), "F: no node reference is left in the writer's prompt")

# H: one turn, the gates pass, the review finds nothing: done, nothing asked, nothing committed.
iv, its = fcase("f-h")
check(done(its) and turns(its) == [1] and not asks(its) and git("log", "--format=%s", cwd=iv.repo).out.strip() == "base"
      and jload(fstate(iv, "turns.json")) == ["turn: run-f-h author1"],
      "H:F: one author turn, done; nothing committed, the turn marked in the run's artifacts")
check(its[0]["gate"]["output"] == "pass" and its[0]["gate"]["record"] == "checkpoint" and os.path.isfile(f"{iv.art}/last-review.json"),
      "H:F: the check passes; the round is saved into the ticket; the last review where interviewed reads it")
check(not os.path.exists(f"{iv.repo}/{FUP}"), "H:F: no answer went upward: no upward file")

# E3, E32, E34 (save): the owner's answer into the feature's log, once, after its rounds; saved at once.
iv, its = fcase("f-e3", writer=by_turn({1: lambda pk, pr: good_f(pk, pr, ask=True, questions=FASK)}, good_f),
                answers=["Q5: standard\nrest: standard"])
log = iv.file(FLOG)
check(done(its) and turns(its) == [1, 2] and log.startswith(FLOG0) and "## Round 2\n\n<!-- answer " in log
      and f"### Asked\n\n{FASK}\n\n### Answered\n\nQ5: standard\nrest: standard\n" in log and log == read(f"{iv.art}/owner.md"),
      "E3:F, E32:F: asked at author turn 1, the answer logged word for word as round 2, done at author turn 2", log[-300:])
check(its[1]["pick"]["logged"] and its[1]["pick"]["logs"] == FLOG and "Q5: standard" not in its[1]["pick"]["prompt"],
      "E34:F: the turn after the answer saves the feature's log into the ticket at once; the prompt names the log, not the answer")

# E4: a second ask in the next turn, with its own questions.
iv, its = fcase("f-e4", writer=by_turn({1: lambda pk, pr: good_f(pk, pr, ask=True, questions="**Q5** pause on hover?"),
                                        2: lambda pk, pr: good_f(pk, pr, ask=True, questions="**X1** Split home-editing out? — default: none")},
                                       good_f), answers=["all: standard", "X1: keep it here"])
check(done(its) and len(asks(its)) == 2 and "X1" in asks(its)[1] and "Q5" not in asks(its)[1] and iv.file(FLOG).count("<!-- answer ") == 2,
      "E4:F: a second turn's question in its own wait; both answers logged once")

# E9: a broken draft fails the check; the next turn is given the check's head and output.
iv, its = fcase("f-e9", writer=by_turn({1: breaks_f, 2: repairs_f}, good_f))
g1 = its[0]["gate"]
check(g1["verdict"] == "fail" and g1["output"].startswith("== requirements.py: FAIL: docs/requirements/home.yaml: R999")
      and "== feasibility.py: pass" in g1["output"] and its[0]["commit"]["review"] == "checker"
      and f"passed):\n\n{g1['output']}\n\nWhat the last review" in its[1]["pick"]["prompt"] and done(its) and turns(its) == [1, 2],
      "E9:F: the requirements gate fails, one line per gate; the turn is reviewed; turn 2 gets the check's words and repairs", g1["output"][:200])

# E44: a question of the catalogue dropped from the file: the gate's refusal reaches the next turn.
iv, its = fcase("f-e44", writer=by_turn({1: lambda pk, pr: (write(FREQ, FREQ0 + "# Q7-gone\n"), good_f(pk, pr))[1], 2: repairs_f}, good_f))
check(its[0]["gate"]["verdict"] == "fail" and "Q7 was put to the owner" in its[0]["gate"]["output"] and done(its) and turns(its) == [1, 2],
      "E44:F: a dropped question fails the check, and the next turn restores it")

# E14: a check that keeps failing ends the loop after five rounds that asked nothing.
iv, its = fcase("f-e14", writer=breaks_f)
check(done(its) and turns(its) == [1, 2, 3, 4, 5] and its[-1]["decide"]["verdict"] == "fail" and "five rounds" in its[-1]["decide"]["note"],
      "E14:F: five quiet rounds with a failing check end the loop, and say so (interviewed then fails the run)")

# E15: a path outside the feature's own files stops the run at after; the parts too (E15:F).
for out in ("docs/x.md", "docs/requirements/home.parts.md", FUP):
    iv, its = fcase(f"f-e15-{out.replace('/', '-')}", writer=lambda pk, pr, o=out: (open(o, "a").write("outside\n"), good_f(pk, pr))[1])
    st = stopped(its)
    check(st and st[0] == "after" and f"changed paths outside its write-set: {out}" in st[1] and not os.path.exists(fstate(iv, "turns.json")),
          f"E15:F: {out} changed by the writer stops the run at after, nothing of the turn recorded", str(st))
iv, its = fcase("f-design", writer=lambda pk, pr: (write("docs/requirements/home.design/hero.png", "png\n"), good_f(pk, pr))[1])
check(done(its) and "docs/requirements/home.design/hero.png" in its[0]["after"]["changed"], "F: a picture copied into the feature's .design/ is its own")

# E17: a writer that commits by itself inside its own files: the commit is the turn's change.
def selfc_f(pk, pr):
    r = good_f(pk, pr)
    git("add", FREQ, cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = fcase("f-e17", writer=selfc_f)
check(done(its) and its[0]["after"]["changed"] == [FREQ], "E17:F: a self-made commit inside the write-set is the turn's change; done")


def selfc_all_f(pk, pr):
    r = good_f(pk, pr)
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = fcase("f-e17-all", writer=selfc_all_f)
check(done(its) and its[0]["after"]["changed"] == [FREQ],
      "E17:F, Fable's S4 F1: a self-made commit of everything (the brief, the log and the catalogue, none committed when the turn "
      "began) changes nothing but the feature's file; done", str(its[0].get("after") or its[-1].get("stop")))

# E18, E43: the log and the catalogue are put back as the run's copies hold them (no HEAD has them).
def e43(pk, pr):
    with open(FLOG, "a") as f:
        f.write("\nQ99: the writer's own answer\n")
    write(FCAT, FCAT0.replace("- id: Q5\n", "- id: Q5-dropped\n"))
    return good_f(pk, pr)


iv, its = fcase("f-e43", writer=e43)
check(sorted(its[0]["after"]["put_back"]) == sorted([FLOG, FCAT]) and iv.file(FLOG) == FLOG0 and iv.file(FCAT) == FCAT0 and done(its),
      "E18:F, E43: the log and the catalogue the writer changed are put back from the run's copies; done")

# E21: a finding marked `owner` (or for the other role) is asked of the owner at once; the writer's not.
for fix_by in ("owner", "architect"):
    rv = reviews({1: {"findings": [{"where": "R1", "what": "R1 has no boundary", "fix_by": "writer"},
                                   {"where": "R7.a", "what": "R7.a counts hidden photos: what should it read?", "fix_by": fix_by}], "notes": []}})
    iv, its = fcase(f"f-e21-{fix_by}", reviewer=rv, answers=["F1: the shown slide"])
    a = asks(its)
    check(len(a) == 1 and "From the review, for the owner (answer `F1: <your answer>`):\n**F1** R7.a: R7.a counts hidden photos" in a[0]
          and "no boundary" not in a[0] and its[0]["decide"]["whom"] == "owner" and done(its),
          f"E21:F: a finding marked `{fix_by}` is asked of the owner at author turn 1", a[0] if a else "")

# E23, as rc.22 has it: a finding the writer leaves stands; three quiet rounds end the loop.
f7 = {"where": "R3", "what": "R3's rule names no boundary", "fix_by": "writer"}
iv, its = fcase("f-e23", reviewer=reviews({n: {"findings": [f7], "notes": []} for n in (1, 2, 3, 4)}))
check(done(its) and turns(its) == [1, 2, 3] and not asks(its) and json.loads(read(f"{iv.art}/last-review.json"))["findings"] == [f7],
      "E23:F (rc.22's policy): done after three quiet rounds, nobody asked, the finding in last-review.json")

# E29w, E29c: a turn that died before it was recorded is written again; one recorded is not.
iv, its = fcase("f-e29w", kills={1: "write"})
check(done(its) and [it["pick"]["writer"] for it in its] == ["write", "write"], "E29w:F: written again on resume")
iv, its = fcase("f-e29c", writer=by_turn({1: lambda pk, pr: good_f(pk, pr, ask=True, questions=FASK)}, good_f),
                answers=["Q5: standard"], kills={2: "decide"})
check(done(its) and turns(its) == [1, 2, 2] and its[2]["pick"]["writer"] == "none" and iv.file(FLOG).count("<!-- answer ") == 1
      and jload(fstate(iv, "carry.json"))["kinds"] == {"author": 2}, "E29c:F: the recorded turn is not written again; the answer logged once")

# E34: the run dies in the writer's turn after an answer; a new run replaces it: the answer is in the
# log (and was saved into the ticket at once), and the new run goes on from it.
iv, its = fcase("f-e34", writer=by_turn({1: lambda pk, pr: good_f(pk, pr, ask=True, questions=FASK)}, good_f), answers=[], most=1)
iv.prev_ask = compact({"text": "Q5: standard"})
died = iv.iterate(in_repo(good_f), clean, kill="write")
iv2 = Interview("f-e34", repo=iv.repo, rid="run-f-e34-new", pl=F)
CUR = iv2
its2 = iv2.loop(writer=in_repo(good_f))
log = iv2.file(FLOG)
check(died.get("pick", {}).get("logged") and died["pick"]["logs"] == FLOG and log.count("### Answered\n\nQ5: standard") == 1
      and done(its2) and not its2[0]["pick"]["logged"] and log == read(f"{iv2.art}/owner.md"),
      "E34:F: the answer survives a run that died in the writer's turn (saved at once), and the new run continues from it")

# E45: a new run after a failed one keeps the catalogue as the lenses made it, whatever the writers did.
def cat_f(pk, pr):
    with open(FCAT, "a") as f:
        f.write(f"- id: Q{90 + pk['n']}\n")
    return good_f(pk, pr, ask=pk["n"] == 1, questions=FASK if pk["n"] == 1 else "")


iv, its = fcase("f-e45", writer=cat_f, most=1)
iv.prev_ask = compact({"text": "Q5: standard"})
died = iv.iterate(in_repo(cat_f), clean, kill="commit")
iv2 = Interview("f-e45", repo=iv.repo, rid="run-f-e45-new", pl=F)
CUR = iv2
its2 = iv2.loop(writer=in_repo(cat_f), answers=["Q5: standard"])
check(done(its2) and iv2.file(FCAT) == FCAT0, "E45:F: the catalogue is put back every turn and kept across a new run")

# E46 (rc23-plan.md 5.2): the owner's answer splits the feature. The writer writes home as the answer
# leaves it and names the rest in `upward`, quoting the owner; after writes the entry by script. A
# quote one word off, or the writer's own question, is refused: a failing line of the turn's gate,
# read by the next turn, which costs one author turn and stops nothing.
SPLIT = "X1: Split it: \"home-editing\" becomes its own feature with R21, R36, R37 and R38"
XASK = "**X1** Split the edit loop into home-editing? — default: none"
UP = {"what": "home-editing becomes a feature of its own, with the rules R21, R36, R37 and R38",
      "quote": "Split it: \"home-editing\" becomes its own feature with R21, R36, R37 and R38"}
asker_x = lambda pk, pr: good_f(pk, pr, ask=True, questions=XASK)  # noqa: E731
iv, its = fcase("f-e46", writer=by_turn({1: asker_x, 2: lambda pk, pr: good_f(pk, pr, upward=[UP])}, good_f), answers=[SPLIT],
                kills={2: "gate"})
check(done(its) and turns(its) == [1, 2, 2] and its[1]["after"]["note"] == "" and its[-1]["gate"]["verdict"] == "pass",
      "E46:F: the turn after the split names it in `upward`; the field is the turn's own (no note); the gate passes",
      str([it.get("stop") for it in its]))
check(json.loads(iv.file(FUP) or "null") == [UP], "E46:F: the entry is in docs/requirements/home.upward.json, written once, also after a stop "
      "between after and the record (the upward file is the workflow's: pick does not take it for a stray path)", iv.file(FUP))
off = dict(UP, quote="Split it: home-editing becomes a feature of its own")
own_q = dict(UP, quote="Split the edit loop into home-editing")
iv, its = fcase("f-e46-off", writer=by_turn({1: asker_x, 2: lambda pk, pr: good_f(pk, pr, upward=[off, own_q]),
                                             3: lambda pk, pr: good_f(pk, pr, upward=[UP])}, good_f), answers=[SPLIT])
g2 = its[1]["gate"]
check(g2["verdict"] == "fail" and "== upward: FAIL: upward: the quote is not in the owner's log" in g2["output"]
      and f"\"{off['quote']}\", in the entry \"{off['what']}\"" in g2["output"] and f"\"{own_q['quote']}\"" in g2["output"]
      and "== requirements.py: pass" in g2["output"],
      "E46:F: a quote one word off, and one from what was asked (not the owner's answer), are refused: a failing line of the gate", g2["output"][:400])
check(g2["output"] in its[2]["pick"]["prompt"] and done(its) and turns(its) == [1, 2, 3] and json.loads(iv.file(FUP) or "null") == [UP]
      and jload(fstate(iv, "upward.json")) == {"refused": []},
      "E46:F: the next turn reads the refusal in its prompt, quotes the owner exactly, and only that entry is written")
check("Copy a whole line of an answer in docs/requirements/home.owner.md exactly, or leave the entry out if the owner did "
      "not decide it." in g2["output"], "E46:F, Fable's F2: the refusal says what to do", g2["output"][:600])

# Fable's F1: an answer is known by its quote. Every turn reads the whole log, so a later turn names the
# same answer again in other words; it is not a second entry. A part of the quote is the same answer too.
again = dict(UP, what="the editing of home moves to a feature of its own")
part = dict(UP, what="home-editing is split out", quote="becomes its own feature with R21, R36, R37 and R38")
iv, its = fcase("f-e46-again", writer=by_turn({1: asker_x, 2: lambda pk, pr: good_f(pk, pr, upward=[UP]),
                                               3: lambda pk, pr: good_f(pk, pr, upward=[again, part])}, good_f),
                answers=[SPLIT], reviewer=reviews({2: {"findings": [{"where": "R1", "what": "R1 names no boundary", "fix_by": "writer"}],
                                                       "notes": []}}))
check(turns(its) == [1, 2, 3] and done(its) and json.loads(iv.file(FUP) or "null") == [UP] and its[2]["gate"]["verdict"] == "pass",
      "E46:F, Fable's F1: the same answer named again with another `what` (or a part of its quote) is not a second entry",
      iv.file(FUP))

# Fable's F2: an answer taken in one word is quotable as its whole line; an entry with no `what` is refused
# by its own line.
iv, its = fcase("f-e46-short", writer=by_turn({1: asker_x, 2: lambda pk, pr: good_f(pk, pr, upward=[dict(UP, quote="X1: yes"),
                                                                                                    dict(UP, what="", quote="X1: yes")])},
                                              good_f), answers=["X1: yes"])
g2 = its[1]["gate"]
check(json.loads(iv.file(FUP) or "null") == [dict(UP, quote="X1: yes")] and "== upward: FAIL: upward: an entry has no `what`" in g2["output"]
      and "not in the owner's log" not in g2["output"],
      "E46:F, Fable's F2: `X1: yes`, a whole line of an answer, is quoted; an entry with no `what` is refused as such", g2["output"][:400])

# ---------------------------------------------------------------------------------------------
# Column S: the source loop (rc.23 S4), the same block with the source's parameters. Its first turn
# writes nothing and is looked at; each later turn is a correction on `apply`, checked by the stand-in
# requirements and feasibility gates and the pack's real look.py unmarked, then looked at again;
# decide writes every look into the parts with the pack's real look.py record. The source is a
# two-page local reference (reference/index.html, reference/about.html); the look stand-in reads it.

SREQ0 = """feature: home
catalogue: home.questions.yaml
rules:
- id: R4
  rule: When the page opens, the hero shall show the heading.
  examples:
  - id: R4.d
    given: a 1280x800 window
    when: / opens
    then: the heading reads "Software that ships"
    on_reference: true
- id: R12
  rule: When the about page opens, it shall name the team.
  examples:
  - id: R12.b
    given: a 1280x800 window
    when: /about opens
    then: the heading reads "Our team"
    on_reference: true
- id: R13
  rule: While the pointer is over the slider, the slider shall pause.
  examples:
  - id: R13.a
    given: a 1280x800 window
    when: the pointer rests on the slider for 6 s
    then: the slider stays on its first slide
    on_reference: true
"""
SPARTS0 = "# Parts\n\n- the hero: heading \"Software that lasts\", 48 px\n- the about page: heading \"Our team\"\n"
Q4 = "Q4: the slider pauses while the pointer is over it"
SLOG0 = FLOG0 + f"\n## Round 2\n\n### Asked\n\n**Q4** Does the slider pause on hover? — default: no\n\n### Answered\n\n{Q4}\n"
SPARTS = "docs/requirements/home.parts.md"
SPL = {"key": "source", "log": FLOG, "cat": FCAT, "own_file": FREQ,
     "inputs": {"place": "source", "feature": "home", "own": FREQ, "gate": "source", "review": "source", "policy": "source",
                "bound": "2", "reference": "local reference"},
     "base": {"docs/requirements/product.brief.md": "The brief.\n", "docs/requirements/plan/rules.md": "Every page loads fast.\n",
              "docs/requirements/home.brief.md": "The brief.\n\n## This feature\n\nthe home page\n",
              "docs/architecture/app.yaml": "version: 1\nreference:\n  cwd: reference\n  start: [python3, -m, http.server]\n  ready: /\n",
              "reference/index.html": "<h1>Software that lasts</h1>\n<div class=\"slider\">three slides, six seconds each, on hover too</div>\n",
              "reference/about.html": "<h1>Our team</h1>\n"},
     "work": {FREQ: SREQ0, FCAT: FCAT0, FLOG: SLOG0, SPARTS: SPARTS0, "docs/requirements/home.brief.md": "The brief, restored from the ticket.\n"}}


def marked():
    """The examples of home.yaml marked on_reference, as the look stand-in finds them: {id: (when, then)}."""
    out, cur = {}, None
    for line in read(f"{CUR.repo}/{FREQ}", "").splitlines():
        m = re.match(r"\s*- id: (R\d+\.[a-z])$", line)
        if m:
            cur = {"id": m.group(1)}
            continue
        m = re.match(r"\s+(when|then): (.*)$", line)
        if cur and m:
            cur[m.group(1)] = m.group(2)
        if cur and line.strip() == "on_reference: true":
            out[cur["id"]] = (cur.get("when", ""), cur.get("then", ""))
    return out


def page_look(n, prompt, differs=None, not_seen=False):
    """The look at the two-page local reference: each marked example on the page its `when` opens;
    it holds when the words its `then` quotes are on that page. `differs` names ids the look finds
    differing whatever the page says (a scenario's)."""
    ex = []
    for eid, (when, then) in marked().items():
        page = "about.html" if "/about" in when else "index.html"
        html = read(f"{CUR.repo}/reference/{page}")
        h1 = re.search(r"<h1>(.*?)</h1>", html).group(1)
        q = re.search(r'"(.*?)"', then)
        v = "differs" if (differs is not None and eid in differs) or (differs is None and q and q.group(1) not in html) else "holds"
        if not_seen:
            v = "not_seen"
        ex.append({"id": eid, "verdict": v, "seen": "" if not_seen else f"the heading reads \"{h1}\" at 120 px from the top",
                   "at": f"1280x800 /{page.replace('index.html', '').replace('.html', '')}"})
    return {"examples": ex}


def looks(table):
    """A look stand-in whose look number (the turn's corrections so far, plus one) is table[look]:
    a list of ids that differ, "not_seen", or "" (a reply that is no look); else the page look."""
    def look(n, prompt):
        v = table.get(n + 1, None)
        if v is None:
            return page_look(n, prompt)
        if v == "not_seen":
            return page_look(n, prompt, not_seen=True)
        if isinstance(v, str):
            return v
        return page_look(n, prompt, differs=v)
    return look


def then_to(eid, words):
    """A correction: the example's `then` rewritten to the source's words."""
    def w(pk, pr, **reply):
        text = read(FREQ)
        block = text.split(f"- id: {eid}\n", 1)
        head, rest = block[0], block[1]
        rest = re.sub(r"then: .*", f"then: the heading reads \"{words}\"", rest, count=1)
        write(FREQ, f"{head}- id: {eid}\n{rest}")
        return {**REPLY0, "rewritten": [eid], **reply}
    return w


def unmark(eid, quote):
    """A correction: the example keeps its words and loses on_reference, by Q4's answer."""
    def w(pk, pr, **reply):
        head, rest = read(FREQ).split(f"- id: {eid}\n", 1)
        rest = rest.replace("    on_reference: true\n", "", 1)
        write(FREQ, f"{head}- id: {eid}\n{rest}")
        return {**REPLY0, "unmarked": [{"id": eid, "by": "Q4", "quote": quote}], **reply}
    return w


def same_s(pk, pr):
    return {**REPLY0}


def scase(name, writer=None, reviewer=None, **kw):
    return run_case(name, pl=SPL, writer=writer or same_s, reviewer=reviewer or page_look, **kw)


def sstate(iv, f):
    return f"{iv.art}/round/source/{f}"


def kinds(its):
    return [f"{it['pick']['kind']}{it['pick']['k']}" for it in its if "pick" in it]


def counts(iv):
    return jload(f"{iv.art}/source-counts.json")


# The proof that the prompts moved (S4): the first look's prompt and the first correction's, as
# rendered, against rc.22's source_check and source_fix with their values filled in (the reference
# `local reference`, the look's whole reply where rc.22 had $source_check.output): the look's is rc.22's
# word for word (whitespace aside: `{{reference}}` stands on one line); the correction's differs only by
# text 29 (its {{gate}} empty: the checks refused nothing yet) and text 23.
iv, its = scase("s-proof", writer=by_turn({1: then_to("R4.d", "Software that lasts")}, same_s))
rcs = {k: read(f"{HERE}/rc22/source.{k}.txt") for k in ("review", "apply")}


def sfilled(text, look=""):
    for a, b in (("$reference.output.kind", "local"), ("$reference.output.where", "reference"), ("$INPUTS.feature", "home"),
                 ("$source_check.output", look), ("$PACK_DIR", P), ("$ARTIFACTS_DIR", iv.art)):
        text = text.replace(a, b)
    return text


look1 = its[0]["review"]
check(fold(its[0]["commit"]["review_prompt"]) == fold(sfilled(rcs["review"])) and its[0]["commit"]["review"] == "source",
      "the prompt move (S): the first look's prompt is rc.22's source_check with its values, word for word")
check(its[1]["commit"]["review_prompt"] == its[0]["commit"]["review_prompt"], "S: every look is given the same prompt")
T29 = "When this is a second attempt, the checks refused the first; what they said:"
GIT_END = "Reading git (`git diff`, `git status`, `git log`, `git show`) is fine."
NOTHING = "nothing: the checks refused no correction before this one."
why = only_plan_edits(sfilled(rcs["apply"], look1), its[1]["pick"]["prompt"],
                      [("Correct each example that `differs`,", f"{T29} {NOTHING} Correct each example that `differs`,"),
                       (GIT_END, f"{GIT_END} {T23}")])
check(not why, "the prompt move (S): the first correction's prompt is rc.22's source_fix with the look it follows, and only texts 29 and 23 added",
      "; ".join(why))
check(f"and here:\n\n{look1}\n\n{T29}\n\n{NOTHING}\n\nCorrect each" in its[1]["pick"]["prompt"],
      "text 29: its own paragraph after the look; Fable's S4 F5: when the checks refused nothing, it says so")
check("{{" not in its[1]["pick"]["prompt"] + its[0]["commit"]["review_prompt"] and "$" not in its[1]["pick"]["prompt"],
      "S: every placeholder is filled, no node reference is left")

# H:S: the first look finds R4.d differing from the source; one correction rewrites it from what the
# source shows; the second look finds every example holding: done. Nobody asked, nothing committed or saved.
check(done(its) and kinds(its) == ["none1", "author1"] and [it["pick"]["writer"] for it in its] == ["none", "apply"]
      and not asks(its), "H:S: the first turn only looks; the correction runs on apply; the second look ends it", str(kinds(its)))
check(git("log", "--format=%s", cwd=iv.repo).out.strip() == "base" and not any(it["gate"]["save"] for it in its)
      and jload(sstate(iv, "turns.json")) == ["turn: run-s-proof none1", "turn: run-s-proof author1"],
      "H:S: nothing committed and nothing saved into the ticket in the loop (as rc.22); each turn marked in the run's artifacts")
check(its[0]["gate"]["output"] == "pass" and "== requirements.py: pass" not in its[0]["gate"]["output"]
      and its[1]["gate"]["verdict"] == "pass", "H:S: the first look's turn runs no gate; the correction's runs the source table")
parts = iv.file(SPARTS)
check(parts.startswith(SPARTS0) and "## Examples checked on the source" in parts
      and re.search(r"- R4\.d: differs, at 1280x800 /: the heading reads \"Software that lasts\".*check requirements 1\]", parts)
      and re.search(r"- R4\.d: holds, .*check requirements 2\]", parts),
      "H:S: both looks are in the parts by look.py record, each with its check's number; what the parts held stays", parts[-600:])
c = counts(iv)
check(c["holds"] == 3 and c["differs"] == 0 and c["corrected"] == {"R4.d": "holds"} and json.loads(read(f"{iv.art}/source-check.json"))
      == json.loads(its[1]["review"]), "H:S: the last look and its counts where sourced keeps them, with the corrected example "
      "and what the look after it saw", str(c))
iv, its = scase("s-h0", reviewer=looks({1: []}))
check(done(its) and kinds(its) == ["none1"] and counts(iv)["holds"] == 3, "H:S: a first look that finds nothing differing ends the loop with no writer")

# E9:S, E47: the correction breaks the form; its check fails; the look still follows; the next
# correction is given the checks' words (text 29) and repairs; the third look ends it.
def breaks_s(pk, pr):
    with open(FREQ, "a") as f:
        f.write("# BROKEN\n")
    return then_to("R4.d", "Software that lasts")(pk, pr)


def repairs_s(pk, pr):
    write(FREQ, read(FREQ).replace("# BROKEN\n", ""))
    return {**REPLY0}


iv, its = scase("s-e47", writer=by_turn({1: breaks_s, 2: repairs_s}, same_s))
g2 = its[1]["gate"]
check(g2["verdict"] == "fail" and g2["output"].startswith("== requirements.py: FAIL: docs/requirements/home.yaml: R999")
      and "== feasibility.py: pass" in g2["output"] and "== look.py unmarked: pass" in g2["output"] and its[1]["commit"]["review"] == "source",
      "E9:S, E47: a correction that breaks the form fails its check (one line per gate); the source is looked at anyway", g2["output"][:300])
check(f"{T29}\n\n{g2['output']}\n\nCorrect each" in its[2]["pick"]["prompt"] and done(its) and kinds(its) == ["none1", "author1", "author2"],
      "E47: the second correction is given the checks' words and repairs; the third look ends the loop", str(kinds(its)))
iv, its = scase("s-e47b", writer=by_turn({1: lambda pk, pr: (open(FREQ, "a").write("# OVER\n"), then_to("R4.d", "Software that lasts")(pk, pr))[1],
                                          2: lambda pk, pr: (write(FREQ, read(FREQ).replace("# OVER\n", "")), {**REPLY0})[1]}, same_s))
check(its[1]["gate"]["verdict"] == "fail" and "== feasibility.py: FAIL" in its[1]["gate"]["output"] and done(its) and len(its) == 3,
      "E47b: feasibility.py runs after the correction, where its failure has a writer, not first at result")

# The bound with a failing check: both corrections refused; the run stops, naming the checks.
iv, its = scase("s-bound-fail", writer=breaks_s)
st = stopped(its)
check(st and st[0] == "decide" and "still fails its checks after 2 corrections (requirements.py;" in st[1]
      and "A resume looks once more and stops here again. Start a fresh run with --supersedes" in st[1]
      and len(its) == 3, "S: a correction still refused at the bound stops the run, as rc.22's did, saying what to do", str(st))

# E11:S: a look whose reply has no list of examples is a technical stop at decide; the resume looks
# again and decides, with no writer.
iv, its = scase("s-e11", reviewer=looks({1: ""}))
st = stopped(its)
check(st and st[0] == "decide" and "the look at the source has no list of examples" in st[1] and not os.path.exists(f"{iv.art}/source-counts.json"),
      "E11:S: a look with no list of examples stops at decide, nothing recorded of it", str(st))
again = iv.iterate(in_repo(same_s), page_look)
check(again.get("pick", {}).get("writer") == "none" and again.get("decide", {}).get("done") is False and counts(iv)["differs"] == 1,
      "E11:S: the resume looks again and decides; the first look's turn needs no writer", str(again.get("stop")))

# E15:S: a correction that writes outside the requirements file stops at after; a resume with the
# path still there stops at pick; once it is put back, the correction is written again.
iv, its = scase("s-e15", writer=by_turn({1: lambda pk, pr: (write("docs/x.md", "outside\n"), then_to("R4.d", "Software that lasts")(pk, pr))[1]},
                                        same_s))
st = stopped(its)
check(st and st[0] == "after" and "changed paths outside its write-set: docs/x.md" in st[1] and "git reset --soft" not in st[1]
      and jload(sstate(iv, "turns.json")) == ["turn: run-s-e15 none1"], "E15:S: a path outside home.yaml stops the correction at after", str(st))
again = iv.iterate(in_repo(then_to("R4.d", "Software that lasts")), page_look)
check(again.get("stop", ("",))[0] == "pick" and "docs/x.md" in again["stop"][1], "E15:S: the resume stops at pick while the path is there")
os.remove(f"{iv.repo}/docs/x.md")
write(f"{iv.repo}/{FREQ}", SREQ0)  # the operator puts the turn's own file back too (as git would)
again = iv.iterate(in_repo(then_to("R4.d", "Software that lasts")), page_look)
check(again.get("pick", {}).get("writer") == "apply" and again.get("decide", {}).get("done"),
      "E15:S: put back, the resume writes the correction again and the loop ends", str(again.get("stop")))

# Fable's S4 F1: a writer that also committed the outside path is told to undo its commit first.
def outside_commit(pk, pr):
    r = then_to("R4.d", "Software that lasts")(pk, pr)
    write("docs/x.md", "outside\n")
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = scase("s-e17b", writer=by_turn({1: outside_commit}, same_s))
st = stopped(its)
check(st and st[0] == "after" and "docs/x.md" in st[1] and f"The writer also committed: first `git reset --soft {jload(sstate(iv, 'turn.json'))['head']}`" in st[1],
      "E17b:S, Fable's S4 F1: an outside path in the writer's own commit stops at after, saying to reset the commit first", str(st))

# E47c: a correction that edits the parts, the catalogue and the owner's log: each is put back from
# the loop's own copy (the parts as the last look wrote them), and the correction goes on.
def e47c(pk, pr):
    with open(SPARTS, "a") as f:
        f.write("\nR4.d differs, says the writer\n")
    with open(FLOG, "a") as f:
        f.write("\nQ99: the writer's own answer\n")
    write(FCAT, FCAT0.replace("- id: Q5\n", "- id: Q5-dropped\n"))
    return then_to("R4.d", "Software that lasts")(pk, pr)


iv, its = scase("s-e47c", writer=by_turn({1: e47c}, same_s))
pb = its[1]["after"]["put_back"]
check(sorted(pb) == sorted([SPARTS, FLOG, FCAT]) and "says the writer" not in iv.file(SPARTS) and iv.file(FLOG) == SLOG0
      and iv.file(FCAT) == FCAT0 and "check requirements 1]" in iv.file(SPARTS) and done(its),
      "E47c: the parts, the owner's log and the catalogue the correction changed are put back; the first look's lines stay", str(pb))

# E17:S: a correction that commits by itself inside home.yaml: its commit is the turn's change.
def selfc_s(pk, pr):
    r = then_to("R4.d", "Software that lasts")(pk, pr)
    git("add", FREQ, cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = scase("s-e17", writer=by_turn({1: selfc_s}, same_s))
check(done(its) and its[1]["after"]["changed"] == [FREQ], "E17:S: a self-made commit inside the write-set is the correction's change; done")

def selfc_all(pk, pr):
    r = then_to("R4.d", "Software that lasts")(pk, pr)
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = scase("s-e17-all", writer=by_turn({1: selfc_all}, same_s))
check(done(its) and its[1]["after"]["changed"] == [FREQ]
      and "check requirements 2]" in iv.file(SPARTS) and iv.file(FLOG) == SLOG0,
      "E17:S, plan 2.3: a self-made commit of everything, the parts the look wrote included, puts no protected input "
      "outside the write-set: its content is the copy's, and the correction goes on", str(its[-1].get("stop")))

# Fable's S4 F1: a protected input with no copy (the catalogue was absent when the loop began) that a
# correction creates and commits: put back as the turn's start had it (absent), and named.
repo = new_repo("s-nocat", SPL)
os.remove(f"{repo}/{FCAT}")


def cat_commit(pk, pr):
    r = then_to("R4.d", "Software that lasts")(pk, pr)
    write(FCAT, "- id: Q9\n")
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = scase("s-nocat", repo=repo, writer=by_turn({1: cat_commit}, same_s))
check(done(its) and its[1]["after"]["put_back"] == [FCAT] and not os.path.exists(f"{iv.repo}/{FCAT}") and its[1]["after"]["changed"] == [FREQ],
      "Fable's S4 F1: a protected input the correction created and committed is put back as the turn's start had it: removed, and named",
      str(its[1].get("after") if len(its) > 1 else its[-1].get("stop")))

# Fable's S4 F2: a mark is never lost by silence. Correction 1 unmarks R13.a with a quote one word off
# (refused); correction 2 names nothing: the gate's `marks` line fails, and at the bound the run stops.
UNGROUNDED = ("unmarked: R13.a lost `on_reference` and no ground is recorded for it. Name it under `unmarked` with `by` and "
              "`quote` (the words of an answer or a rule, copied exactly), or put `on_reference: true` back.")
iv, its = scase("s-f2", writer=by_turn({1: unmark("R13.a", "the slider stops while the pointer is over it"), 2: same_s}, same_s),
                reviewer=looks({1: ["R13.a"], 2: [], 3: []}))
st = stopped(its)
check(its[2].get("gate", {}).get("verdict") == "fail" and "== marks: FAIL: unmarked: R13.a lost" in its[2]["gate"]["output"]
      and UNGROUNDED in its[2]["gate"]["output"]
      and "== look.py unmarked: pass" in its[2]["gate"]["output"] and st and st[0] == "decide" and "after 2 corrections" in st[1],
      "Fable's S4 F2: a correction that names nothing after a refused unmarking fails the marks line; at the bound the run stops",
      str(its[-1].get("gate", {}).get("output", ""))[:500])
iv, its = scase("s-f2-silent", writer=by_turn({1: lambda pk, pr: {**unmark("R13.a", "")(pk, pr), "unmarked": []},
                                               2: unmark("R13.a", Q4[4:])}, same_s),
                reviewer=looks({1: ["R13.a"], 2: [], 3: []}))
check(its[1]["gate"]["verdict"] == "fail" and "== marks: FAIL: unmarked: R13.a lost" in its[1]["gate"]["output"]
      and UNGROUNDED in its[1]["gate"]["output"] and UNGROUNDED in its[2]["pick"]["prompt"]
      and done(its) and its[2]["gate"]["verdict"] == "pass",
      "Fable's S4 F2: a correction that removes a mark and names nothing fails the marks line; the next one grounds it", its[1]["gate"]["output"][:400])

# Fable's S4 F3: the loop ends on the look's verdicts of marked examples only, as look.py record counts
# them: an id the look names that is not marked starts no correction.
iv, its = scase("s-f3", reviewer=lambda n, pr: {"examples": page_look(n, pr, differs=[])["examples"]
                                                 + [{"id": "R99.z", "verdict": "differs", "seen": "x", "at": "1280x800 /"},
                                                    {"id": "R4.d", "verdict": "differs", "seen": "y", "at": "1280x800 /"}]})
check(done(its) and kinds(its) == ["none1"] and counts(iv)["differs"] == 0,
      "Fable's S4 F3: a look naming an unmarked id, or a marked one twice, differing ends done with no correction (the first verdict counts)",
      str(kinds(its)))

# E29w:S: the iteration dies after the correction's writer: the resume writes it again.
iv, its = scase("s-e29w", writer=by_turn({1: then_to("R4.d", "Software that lasts")}, same_s), most=1)
died = iv.iterate(in_repo(by_turn({1: then_to("R4.d", "Software that lasts")}, same_s)), page_look, kill="write")
again = iv.loop(writer=in_repo(then_to("R4.d", "Software that lasts")), reviewer=page_look)
check(died.get("killed") == "write" and [it["pick"]["writer"] for it in again] == ["apply"] and done(again)
      and jload(sstate(iv, "turns.json")) == ["turn: run-s-e29w none1", "turn: run-s-e29w author1"],
      "E29w:S: a correction that died before it was recorded is written again on resume", str(kinds(again)))

# E48: the first look finds R4.d, the second R12.b (R4.d now holds): each corrected example is looked
# at again, the last correction too; three looks, two corrections.
iv, its = scase("s-e48", writer=by_turn({1: then_to("R4.d", "Software that lasts"), 2: then_to("R12.b", "Our team")}, same_s),
                reviewer=looks({1: ["R4.d"], 2: ["R12.b"], 3: []}))
c = counts(iv)
check(done(its) and kinds(its) == ["none1", "author1", "author2"] and c["corrected"] == {"R4.d": "holds", "R12.b": "holds"}
      and c["note"] == "" and "check requirements 3]" in iv.file(SPARTS),
      "E48: the second correction is looked at once more; the kept counts say each corrected example holds", str(c))

# E48b: still differing at the bound: done, and the record names what differs and was not corrected again.
iv, its = scase("s-e48b", writer=by_turn({1: then_to("R4.d", "Software that lasts"), 2: then_to("R12.b", "Our team")}, same_s),
                reviewer=looks({1: ["R4.d"], 2: ["R12.b"], 3: ["R13.a"]}))
c = counts(iv)
check(done(its) and len(its) == 3 and c["differs"] == 1 and c["corrected"] == {"R4.d": "holds", "R12.b": "holds"}
      and c["note"] == "still differing after 2 corrections, the bound, and not corrected again: R13.a"
      and its[-1]["decide"]["note"] == c["note"], "E48b: at the bound the loop ends and the kept record names what still differs", str(c))

# E49: the source could not be looked at: nothing is corrected, and the counts say the record is not kept.
iv, its = scase("s-e49", reviewer=looks({1: "not_seen"}))
c = counts(iv)
check(done(its) and kinds(its) == ["none1"] and c["holds"] + c["differs"] == 0 and c["not_seen"] == 3
      and "not kept" in its[0]["decide"]["note"], "E49: every example not seen: no correction, and the record is not kept", str(c))

# E50: a correction unmarks R13.a on Q4's answer with a quote one word off: the pack's real look.py
# unmarked refuses it, a failing line of the check; the next correction reads it and quotes exactly.
iv, its = scase("s-e50", writer=by_turn({1: unmark("R13.a", "the slider stops while the pointer is over it"),
                                         2: lambda pk, pr: {**REPLY0, "unmarked": [{"id": "R13.a", "by": "Q4", "quote": Q4[4:]}]}}, same_s),
                reviewer=looks({1: ["R13.a"], 2: [], 3: []}))
g2 = its[1]["gate"]
check(g2["verdict"] == "fail" and "== look.py unmarked: FAIL: R13.a: its quote is not, word for word, in the brief, the answers, an owner's log "
      "or the product's rules: 'the slider stops while the pointer is over it'" in g2["output"] and "== requirements.py: pass" in g2["output"],
      "E50: the real look.py unmarked refuses a quote one word off", g2["output"][:400])
parts = iv.file(SPARTS)
check(g2["output"] in its[2]["pick"]["prompt"] and done(its) and len(its) == 3 and its[2]["gate"]["verdict"] == "pass"
      and parts.count("- R13.a: unmarked, the source's behaviour is not what it promises, by Q4: \"the slider pauses while the pointer is over it\"") == 1,
      "E50: the next correction is given the refusal, quotes Q4 exactly, and look.py unmarked records it in the parts once", parts[-400:])

# Text 23, open point 18: a correction that fills a field it does not use: left out, named, nothing stops.
iv, its = scase("s-unused", writer=by_turn({1: lambda pk, pr: then_to("R4.d", "Software that lasts")(pk, pr, questions="Shall I?")}, same_s))
check(done(its) and its[1]["after"]["note"] == "the reply filled fields this turn does not use, left out: questions"
      and jload(sstate(iv, "reply.json")) == {"rewritten": ["R4.d"], "unmarked": []}, "S: an unused field filled is left out and named")
iv, its = scase("s-lacks", writer=by_turn({1: lambda pk, pr: {"summary": "done"}}, same_s))
st = stopped(its)
check(st and st[0] == "after" and "the writer's reply lacks rewritten, unmarked" in st[1], "S, Fable's S2 F2: a correction's reply without its fields stops at after")

# ---------------------------------------------------------------------------------------------
# Column P: the product interview (rc.23 S5), the same block with the product's parameters and the
# pack's real plan_shape.py as its gate. The owner answers `approve` to a message, where rc.22 had an
# approval form: that answer is a turn of kind `none` (no writer, no review, the shape check on the
# saved list) and the loop ends when it passes; any other answer is what to change.
PLOG = "docs/requirements/product.owner.md"
PFEAT = "docs/requirements/plan/features.yaml"
PRULES = "docs/requirements/plan/rules.md"
PUP = "docs/requirements/plan/upward.yaml"
PLOG_HEADER = "# The product owner's answers on the feature list\n\nWord for word, as given, written by the workflow and never by an agent.\n"
PFEAT0 = ("features:\n  - id: home\n    title: \"The home page\"\n    scope: \"the home page a visitor sees first\"\n"
          "    parts: [\"§1\"]\n    depends_on: []\n    estimate: { examples: 30, seconds: 45 }\n")
TABLE = ("| id | title | scope | depends on | estimate |\n|---|---|---|---|---|\n| home | The home page | the home page a visitor "
         "sees first | | 30 examples, 45 s |\n\nRules:\n- Every page loads fast.")
PP = {"key": "product", "log": PLOG, "cat": "docs/requirements/product.questions.yaml", "own_file": PFEAT,
      "inputs": {"place": "product", "own": "docs/requirements/plan/", "gate": "plan", "review": "checker", "policy": "product",
                 "whom": "owner", "number": "3"},
      "base": {"README.md": "A small site.\n"},
      # bdd-requirements' checkout: the brief and the parts the run wrote, nothing of the product committed.
      "work": {"docs/requirements/product.brief.md": "A small site: a home page and a blog.\n",
               "docs/requirements/product.parts.md": "# Parts\n\n- §1 the home page\n- §2 the blog\n"}}


def good_p(pk, prompt, **reply):
    if os.path.isfile(PFEAT):
        with open(PFEAT, "a") as f:
            f.write(f"# turn {pk['n']}\n")
    else:
        write(PFEAT, PFEAT0)
    if not os.path.isfile(PRULES):
        write(PRULES, "- Every page loads fast.\n")
    return {**REPLY0, "questions": TABLE, **reply}


def breaks_p(pk, pr):
    r = good_p(pk, pr)
    write(PFEAT, "features: []\n")
    return r


def repairs_p(pk, pr):
    write(PFEAT, PFEAT0)
    return good_p(pk, pr)


def pcase(name, writer=None, **kw):
    return run_case(name, **{"pl": PP, **kw}, writer=writer or good_p)


def pstate(iv, f):
    return f"{iv.art}/round/product/{f}"


LEFT0 = "What the review leaves for you to decide:\n\nnothing"

# The proof that the prompts moved (S5): round 1's writer, review and wait texts as rendered, against
# rc.22's YAML text with its values filled in, differ only by the plan's texts 31, 16, 17 and 23
# (writer), 18 (review) and 30 (the wait).
iv, its = pcase("p-proof", answers=["approve"])
rcp = {k: read(f"{HERE}/rc22/product.{k}.txt") for k in ("write", "review", "ask")}


def pfilled(text, gate=""):
    for a, b in (("$LOOP_PREV.ask.output.decision", ""), ("$LOOP_PREV.ask.output.text", ""), ("$LOOP_PREV.check.output", ""),
                 ("$LOOP_PREV.review.output", ""), ("$check.output", gate), ("$PACK_DIR", P),
                 ("$write.output.table", TABLE), ("$tally.output.left", "nothing")):
        text = text.replace(a, b)
    return text


T31 = ("absent before the first answer). The owner's last answer (empty when the owner was not asked in the last round; the one word `approve` ends the "
       "interview, so here it says what to change; when it asks for no change, as \"approved\" or \"ok\" would, change nothing because of it): "
       "What the shape check said")
T16 = ("Work the brief asks someone to carry out on a running copy or on the deployment (content entered, data moved, an "
       "account made) is neither: a sprint delivers code, held by its tests, its review and the gates, and carries out no "
       "such work. Write it in no rule and no scope; list it for the owner, as below.")
T17 = ("Reply with `questions`: the list as a Markdown table (id, title, scope, depends on, estimate) for the owner to approve, "
       "then the rules as a short list, then, when the brief asks for any, \"Work outside the sprints\": each such piece of work "
       "with the brief's words, for the owner to say who carries it out and when. What a feature must offer for that work (a "
       "model for the content, an API, a key's rights) stays in that feature's scope.")
T18 = ("Work to be carried out on a running copy or on the deployment is neither a rule nor a feature: a rule or a scope that holds "
       "it is a finding. The writer lists such work for the owner in its reply, under \"Work outside the sprints\"; that reply is not "
       "among the files you read, so do not look for the list and raise no finding about it.")
PWRITE_EDITS = [("absent before the first answer). The owner's last answer, a decision and its words (empty when the owner was not asked in the last round; an "
                 "approval ends the interview, so here it is a rejection, with what to change): Decision: Text: What the shape check said",
                 T31),
                ("working) is a feature, and then a small one.", f"working) is a feature, and then a small one. {T16}"),
                ("Reply with `table`: the list as a Markdown table (id, title, scope, depends on, estimate) for the owner to approve, "
                 "then the rules as a short list.", f"{T17} {T23}")]
why = only_plan_edits(pfilled(rcp["write"]), its[0]["pick"]["prompt"], PWRITE_EDITS)
check(not why, "the prompt move (P): round 1's writer prompt is rc.22's text with its values, and only texts 31, 16, 17 and 23",
      "; ".join(why))
why = only_plan_edits(pfilled(rcp["review"], "pass"), its[0]["commit"]["review_prompt"],
                      [("visible deliverable is a feature instead.", f"visible deliverable is a feature instead. {T18}")])
check(not why, "the prompt move (P): round 1's review prompt is rc.22's text with its values, and only text 18 added", "; ".join(why))
why = only_plan_edits(pfilled(rcp["ask"]), asks(its)[0] if asks(its) else "",
                      [("The features proposed for this product. Approve the list, or reject it and say what to change (split, "
                        "merge, rename, reorder, change a scope).",
                        "The features proposed for this product. To approve the list, answer with the one word `approve` and nothing "
                        "else. Any other answer, also \"approved\", \"ok\" or an approval with a remark, is read as what to change "
                        "(split, merge, rename, reorder, change a scope): the writer applies it and the list comes back to you.")])
check(not why, "the prompt move (P), text 30: the wait is rc.22's with the list and what the review leaves, and the one word `approve`",
      "; ".join(why))
check("{{" not in its[0]["pick"]["prompt"] + its[0]["commit"]["review_prompt"] + "".join(asks(its))
      and "$" not in its[0]["pick"]["prompt"] + its[0]["commit"]["review_prompt"], "P: every placeholder is filled, no node reference is left")

# H:P, E5: the list passes its check and the review finds nothing: the owner is asked; `approve` is a
# turn with no writer and no review, the shape check on the saved list, and the loop ends.
check(done(its) and kinds(its) == ["author1", "none1"] and [it["pick"]["writer"] for it in its] == ["write", "none"]
      and its[1]["commit"]["review"] == "none" and its[1]["gate"]["verdict"] == "pass" and its[1]["after"]["changed"] == [],
      "H:P, E5: author turn 1 asks; `approve` is turn none1: no writer, no review, the check passes on the saved list, done", str(kinds(its)))
log = iv.file(PLOG)
check(log == PLOG_HEADER + f"\n## Round 1\n\n<!-- answer {its[1]['pick']['key']} -->\n\n### Asked\n\n{TABLE}\n\n{LEFT0}\n\n"
      "### Answered\n\napprove\n" and log == read(f"{iv.art}/owner.md") and its[1]["pick"]["logged"] and its[1]["pick"]["logs"] == PLOG,
      "E5: `approve` is logged word for word with what was asked, no separate decision line; saved into the ticket at once", log)
check(git("log", "--format=%s", cwd=iv.repo).out.strip() == "base" and its[0]["gate"]["record"] == "checkpoint"
      and its[1]["gate"]["save"], "H:P: nothing committed; every turn saved into the ticket")

# E5: a change request is applied by the next author turn, given the owner's words; the owner is asked
# again. `approve` is taken in any case, with a full stop or without, and nothing else.
for word in ("Approve.", "APPROVE", " approve \n"):
    iv, its = pcase(f"p-word-{len(word)}-{word.strip()[:3]}", answers=[word])
    check(done(its) and kinds(its) == ["author1", "none1"], f"E5: {word!r} approves", str(kinds(its)))
CHANGE = "Add a feature 'blog' for the news posts"
iv, its = pcase("p-e5", answers=[CHANGE, "approved", "approve"])
check(done(its) and kinds(its) == ["author1", "author2", "author3", "none1"] and len(asks(its)) == 3
      and its[1]["pick"]["writer"] == "write" and its[2]["pick"]["writer"] == "write",
      "E5: a change request and `approved` (not the word) are each applied by an author turn, and asked again", str(kinds(its)))
check(f"change nothing\nbecause of it):\n\n{CHANGE}\n\nWhat the shape check" in its[1]["pick"]["prompt"]
      and "because of it):\n\napproved\n\nWhat the shape check" in its[2]["pick"]["prompt"]
      and "because of it):\n\n\n\nWhat the shape check" in its[0]["pick"]["prompt"],
      "E5, text 31: each author turn after an answer is given the owner's words; the first is given none", its[1]["pick"]["prompt"][:900])
check(iv.file(PLOG).count("<!-- answer ") == 3 and "## Round 3\n" in iv.file(PLOG), "E5: three answers, three rounds of the log")

# E5: the owner approves, and the saved list no longer passes its check: no writer in that turn; the next
# author turn is given the check's words, and the owner is asked again.
iv, its = pcase("p-approve-fails", answers=[], most=1)
write(f"{iv.repo}/{PFEAT}", "features: []\n")
iv.prev_ask = compact({"text": "approve"})
its += iv.loop(writer=in_repo(by_turn({2: repairs_p}, good_p)), answers=["approve"])
check(kinds(its) == ["author1", "none1", "author2", "none2"] and its[1]["gate"]["verdict"] == "fail" and not its[1]["decide"]["done"]
      and not its[1]["decide"]["ask"] and "shape check fails on the saved list" in its[1]["decide"]["note"]
      and "== plan_shape.py: FAIL: no `features` list" in its[2]["pick"]["prompt"] and done(its),
      "E5: an approved list whose check fails on the saved list is not done; the writer mends it with the check's words; asked again",
      str([(it.get("pick", {}).get("kind"), it.get("decide", {}).get("note")) for it in its]))

# E9: a broken list fails the shape check (the pack's real plan_shape.py); it is reviewed anyway, nobody
# is asked, and the next turn is given the check's words and repairs.
iv, its = pcase("p-e9", writer=by_turn({1: breaks_p, 2: repairs_p}, good_p), answers=["approve"])
g1 = its[0]["gate"]
check(g1["verdict"] == "fail" and g1["output"].startswith("== plan_shape.py: FAIL: no `features` list") and its[0]["commit"]["review"] == "checker"
      and not its[0]["decide"]["ask"] and f"passed):\n\n{g1['output']}\n\nWhat the last review" in its[1]["pick"]["prompt"]
      and done(its) and kinds(its) == ["author1", "author2", "none1"],
      "E9:P: the shape check fails; the turn is reviewed, nobody asked; turn 2 gets the check's words and repairs", g1["output"][:200])

# E11:P: a review with no list of findings stops at decide; the resume reviews it again, with no writer.
iv, its = pcase("p-e11", reviewer=lambda n, pr: "")
st = stopped(its)
check(st and st[0] == "decide" and "the review's reply has no list of findings" in st[1] and not asks(its),
      "E11:P: a review that cannot be read is a technical stop at decide, nobody asked", str(st))
again = iv.iterate(in_repo(good_p), clean)
check(again.get("pick", {}).get("writer") == "none" and again.get("decide", {}).get("ask"),
      "E11:P: the resume reviews and decides the turn again, with no writer, and asks", str(again.get("stop")))

# E14:P: a check that keeps failing ends the loop after five rounds that asked nothing; result fails.
iv, its = pcase("p-e14", writer=breaks_p)
d = its[-1]["decide"]
check(done(its) and turns(its) == [1, 2, 3, 4, 5] and d["verdict"] == "fail" and "five rounds" in d["note"] and not asks(its),
      "E14:P: five quiet rounds with a failing shape check end the loop, and say so (result then fails the run)", str(turns(its)))

# E15:P: a path outside docs/requirements/plan/ stops the run at after, nothing of the turn recorded.
for out in ("docs/x.md", "docs/requirements/product.parts.md"):
    iv, its = pcase(f"p-e15-{out.replace('/', '-')}", writer=lambda pk, pr, o=out: (open(o, "a").write("outside\n"), good_p(pk, pr))[1])
    st = stopped(its)
    check(st and st[0] == "after" and f"changed paths outside its write-set: {out}" in st[1] and not os.path.exists(pstate(iv, "turns.json")),
          f"E15:P: {out} changed by the writer stops the run at after, nothing of the turn recorded", str(st))

# E17:P: a writer that commits by itself (everything): its commit is the turn's change.
def selfc_all_p(pk, pr):
    r = good_p(pk, pr)
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = pcase("p-e17", writer=selfc_all_p, answers=["approve"])
check(done(its) and its[0]["after"]["changed"] == [PFEAT, PRULES] and kinds(its) == ["author1", "none1"],
      "E17:P: a self-made commit of everything changes only the plan's files (the brief and the parts are unchanged); done",
      str(its[0].get("after") or its[-1].get("stop")))

# E18:P, E46: the owner's log holds a round a sprint handed upward (upward.py hand, as the product ticket
# carries it), and plan/upward.yaml its entry. The writer is pointed at the log; a writer that writes an
# answer into the log, or settles the entry itself, is put back; the next answer is the log's next round.
QUOTE = 'Split it: "home-editing" becomes its own feature with R21 and R36'
UPLOG = PLOG_HEADER + ("\n## Round 1\n\n<!-- upward sprint 41 home -->\n\n### Asked\n\nIn the requirements of home, sprint 41: "
                       "home-editing becomes a feature of its own, with R21 and R36\n\n### Answered\n\n" + QUOTE + "\n")
UPYAML = ("- sprint: 41\n  feature: home\n  what: home-editing becomes a feature of its own, with R21 and R36\n  quote: '"
          + QUOTE + "'\n  settled: false\n")
PPU = dict(PP, work={**PP["work"], PLOG: UPLOG, PUP: UPYAML, PFEAT: PFEAT0, PRULES: "- Every page loads fast.\n"})


def e18_p(pk, pr):
    with open(PLOG, "a") as f:
        f.write("\napprove\n")
    write(PUP, UPYAML.replace("settled: false", "settled: true"))
    return good_p(pk, pr)


iv, its = pcase("p-e18", pl=PPU, writer=by_turn({1: e18_p}, good_p), answers=["approve"])
log = iv.file(PLOG)
check(sorted(its[0]["after"]["put_back"]) == sorted([PLOG, PUP]) and iv.file(PUP) == UPYAML and done(its)
      and kinds(its) == ["author1", "none1"],
      "E18:P: the log and plan/upward.yaml the writer changed are put back from the run's copies; done", str(its[0].get("after")))
check(log.startswith(UPLOG) and "\n## Round 2\n\n<!-- answer " in log and log.endswith("### Answered\n\napprove\n") and log.count("## Round ") == 2,
      "E46:P: the handed-up round stays as upward.py wrote it, and the owner's answer is the log's next round", log[-300:])
check("`docs/requirements/product.owner.md` (the workflow writes it; you never do" in fold(its[0]["pick"]["prompt"]),
      "E46:P: the writer is pointed at the owner's log, where the handed-up answer is, word for word")
r = run(["python3", "-B", f"{P}/.shared/gates/upward.py", "settle", f"{iv.repo}/{PUP}"])
check(r.rc == 0 and json.loads(r.out)[0]["quote"] == QUOTE and "settled: true" in iv.file(PUP),
      "E46:P: what the interview leaves, bdd-requirements' publish settles (upward.py settle)", r.both[-300:])

# Fable's S5 F4: the run's copy of plan/upward.yaml is made at the loop's first turn only. A writer that
# creates the file in a first product interview, its iteration dying before after, does not have it taken
# for the workflow's on resume: after removes it (HEAD has none) and names it.
iv, its = pcase("p-f4", writer=by_turn({1: lambda pk, pr: (write(PUP, UPYAML), good_p(pk, pr))[1]}, good_p), answers=["approve"],
                kills={1: "write"})
check(done(its) and [it["pick"]["writer"] for it in its] == ["write", "write", "none"] and PUP in its[1]["after"]["put_back"]
      and not os.path.exists(f"{iv.repo}/{PUP}") and not os.path.exists(pstate(iv, "upward.yaml")),
      "Fable's S5 F4: a plan/upward.yaml the writer created before a stop is not adopted on resume: removed, named", str(its[1].get("after")))

# E21:P: a finding for the owner waits until the writer's own are fixed, then is shown with the list.
f1 = {"where": "home", "what": "home's scope names the blog's list", "fix_by": "writer"}
f2 = {"where": "blog", "what": "the brief does not say whether the blog has comments", "fix_by": "owner"}
iv, its = pcase("p-e21", reviewer=reviews({1: {"findings": [f1, f2], "notes": []}, 2: {"findings": [f2], "notes": []}}),
                answers=["F1: no comments", "approve"])
a = asks(its)
check(its[0]["decide"]["ask"] is False and its[1]["decide"]["ask"] and its[1]["decide"]["whom"] == "owner"
      and f"{TABLE}\n\nWhat the review leaves for you to decide:\n\n- blog: the brief does not say whether the blog has comments\n" in a[0]
      and "home's scope" not in a[0] and done(its) and kinds(its) == ["author1", "author2", "author3", "none1"],
      "E21:P: the owner's finding is asked at author turn 2, once the writer's own is fixed, below the list (rc.22)", a[0] if a else "")
check(its[0]["decide"]["questions"] == "", "E21:P: turn 1 asks nothing while a finding is the writer's")

# E23:P (rc.22's product policy): a finding the writer leaves is shown to the owner after three rounds
# that asked nothing, with the list; the owner settles it.
f7 = {"where": "F7", "what": "R3's rule names no boundary", "fix_by": "writer"}
iv, its = pcase("p-e23", reviewer=reviews({n: {"findings": [f7], "notes": []} for n in (1, 2, 3)}), answers=["F7: as written", "approve"])
a = asks(its)
check(turns(its)[:3] == [1, 2, 3] and [it["decide"]["ask"] for it in its[:3]] == [False, False, True]
      and "What the review leaves for you to decide:\n\n- F7: R3's rule names no boundary\n" in a[0] and done(its),
      "E23:P: after three rounds the writer did not settle, the owner is asked with the finding shown", a[0] if a else "")

# E29w, E29c: a turn that died before it was recorded is written again; one recorded is not.
iv, its = pcase("p-e29w", kills={1: "write"}, answers=["approve"])
check(done(its) and [it["pick"]["writer"] for it in its] == ["write", "write", "none"], "E29w:P: written again on resume")
iv, its = pcase("p-e29c", answers=[CHANGE, "approve"], kills={2: "decide"})
check(done(its) and kinds(its) == ["author1", "author2", "author2", "none1"] and its[2]["pick"]["writer"] == "none"
      and iv.file(PLOG).count("<!-- answer ") == 2 and iv.file(PLOG).count(CHANGE) == 1 and len(asks(its)) == 3
      and TABLE in asks(its)[2] and jload(pstate(iv, "carry.json"))["kinds"] == {"author": 2, "none": 1},
      "E29c:P: the recorded turn is not written again (the lost decision's ask is the engine's to lose); its reply's list is "
      "asked again; each answer logged once",
      str([kinds(its), len(asks(its)), iv.file(PLOG).count("<!-- answer "), iv.file(PLOG).count(CHANGE), jload(pstate(iv, "carry.json"))["kinds"]]))

# E32:P: author turns are numbered by themselves, whatever the iterations.
iv, its = pcase("p-e32", answers=[CHANGE, "approve"])
check(done(its) and [it["decide"]["n"] for it in its if it["pick"]["kind"] == "author"] == [1, 2] and its[-1]["pick"]["n"] == 2,
      "E32:P: author turns 1 and 2; the approval's turn counts none")

# Text 23, open point 18: a list that fills a field the product does not use: left out, named, nothing stops.
iv, its = pcase("p-unused", writer=by_turn({1: lambda pk, pr: good_p(pk, pr, ask=True, summary="the list")}, good_p), answers=["approve"])
check(done(its) and its[0]["after"]["note"] == "the reply filled fields this turn does not use, left out: ask, summary"
      and asks(its)[0].count(TABLE) == 1, "text 23:P: filled unused fields are left out and named; nothing stops; the list is asked")
check(not os.path.exists(f"{iv.art}/last-review.json"), "P: the product keeps no last review (rc.22 kept none)")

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
