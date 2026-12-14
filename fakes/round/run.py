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
31, 16, 17 and 23 (writer), 18 (review) and 30 (the wait). Column T, the tests rounds (rc.23 S6: H, E1, E2,
E6, E7, E9, E10, E10b, E11, E12, E13, E15, E15a, E15s, E16, E17, E17b, E20, E20b, E20c, E21, E22, E24, E25,
E27, E29c, E29w, E30, E30b, E31, E32, E34, E35, E36, E39, E41, E51), runs with the pack's real amend.py,
order.py, frozen.py, mutate.py and publish.py and a stand-in validate.sh, on a checkout that commits to a
bare remote; with it the `blocked` rules (text 41), an unchecked example already answered (rule 6), an
`unchecked` entry that names no example, Fable's S4 condition (a writer's own commit of a log), and the
proof that its four texts moved (texts 2a, 27, 2, 4, 5, 23; 3; 32, 33, 23; 7). Column D, the delivery rounds (rc.23 S7:
H, E1, E2, E6, E7, E9, E10, E11b, E15, E15a, E17, E17b, E19, E20, E20b, E21, E26, E29c, E29w, E30, E31, E34, E36, E37,
E39, E41, E51, E52, E53, E54b, E56, E57, E57b, E58, E59), runs the block's nine delivery nodes as stand-ins with their
outputs and the pack's real amend.py, frozen.py, mutate.py, publish.py and tests.py (static, and history on the tests
turn's commit, E52, against a fake test runner on an older product's blank page); with it B1's cases (texts 8, 9), E59's
second ask and its third (text 36), E56's decision (text 39: a stop once, the resume with no writer, then the writer's
repair), the code writer's write-set, open threads, and the proof that the code writer's texts (first.md, again.md),
the answer's text and the wait moved (texts 9; 34, 32, 33, 23) and that the tests turn is given text 35. A1 of the
triage of Codex's review (tasks/v4-impl/rc23-codex-triage.md in the workshop): a writer's own commits are taken back
into the checkout before any check reads the turn, in every column and after a writer that died (E17k), and not where
a merge, a pushed commit, a head that no longer descends from the turn's start or a remote that cannot be read stands
in the way (E17m, E17p, E17n, E17u)."""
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
                it.setdefault("err", {})[node] = err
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


def own_gone(iv, place):
    """A1 (rc23-codex-triage.md 2): the writer's own commits were taken back, HEAD is the head the last turn
    began at, and no commit of the writer's is in the checkout's history."""
    return (git("rev-parse", "HEAD", cwd=iv.repo).out.strip() == jload(f"{iv.art}/round/{place}/turn.json")["head"]
            and "writer's own commit" not in git("log", "--format=%s", cwd=iv.repo).out)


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
# rc.24's changes of the writer's text, each in place of exactly one passage of rc.22's: S1's part
# of text 34 (where the product is deployed, its declared address, no credential); S2's (a
# lifecycle command names a script in the repository, not one under ops/).
RC24_WRITE = [("""   naming a script under `ops/` (build, start, stop, reset, dirty, fingerprint: the""",
               """   naming a script in the repository (build, start, stop, reset, dirty, fingerprint: the"""),
              ("""   when the brief names a hosting target (the three commands, each a script under
   `ops/` the foundation's delivery writes, the credential's variable names, the
   seed endpoint, the probes; never an id, an address or a value). Keep an existing""",
               """   when the brief or the architect says where the product is deployed (the three
   commands, each a script under `ops/` the foundation's delivery writes; `address`,
   the scheme and the host; the credential's variable names, none when it needs
   none; the seed endpoint when the deployment loads test content; the probes; never
   an id or a value). Keep an existing"""),
              # S4's part of text 34: the commands, `promote` only with a permanent address apart.
              ("""   when the brief or the architect says where the product is deployed (the three
   commands, each a script under `ops/` the foundation's delivery writes; `address`,
   the scheme and the host; the credential's variable names, none when it needs
   none; the seed endpoint when the deployment loads test content; the probes; never
   an id or a value). Keep an existing""",
               """   when the brief or the architect says where the product is deployed (its
   commands, `promote` only when the environment has a permanent address apart
   from each deployment's; `address`, the scheme and the host; the credential's
   variable names, none when it needs none; the seed endpoint when the deployment
   loads test content; the probes; never an id or a value). Keep an existing""")]
# S3's (texts 34 and 35, the base questions): a base question settled like any other, no `by: standard`
# decision that settles no question, `lint: none`, `standard_checks`, the decision on names, and a base
# question marked in its line.
RC24_WRITE += [("""   practice named in `standard` (`by: standard`). The default is the lens's:""",
                """   practice named in `standard` (`by: standard`). The default is the question's:"""),
               ("""   `alint check -c .alint.yml` runs them on the files there are now. What the
   pack's standards give (`$PACK_DIR/.shared/docs/architecture-standards.md`) and
   this sprint's subject needs, write without asking, each as one short decision
   `by: standard` naming its item (`bdd pack: .shared/docs/architecture-standards.md, T1`)
   in the area it names, with no `settles`; the brief or the architect saying
   otherwise wins. A question""",
                """   `alint check -c .alint.yml` runs them on the files there are now. A base
   question (it has `base` in the catalogue) is a question like any other: settle
   it as step 1 says, in the area file its `lenses` name. When the architect left
   it to its default, the decision holds the default's words; add only what they
   mean for the stack chosen (which linter, which lock file: the runtime's own
   package manager, not one a framework's scaffold prefers). Write no
   `by: standard` decision that settles no question: nothing enters the
   architecture that the brief or the architect did not say or leave to a named
   default. A base question never goes to `no-decision.yaml` as beyond the
   subject: only the architect's `Qn: none` takes it there. The pack's contract
   (`$PACK_DIR/.shared/docs/architecture-standards.md`, "The pack's contract") is
   not written as decisions: `app.yaml` and `tests.yaml` hold what it asks, as the
   format gives it. A question"""),
               ("""   their flags written out. Write none of those files, and change none that is
   there: the foundation's delivery writes them with the code they check and runs
   the command until it passes (in a feature sprint they are sealed: step 5). What
   they must hold is your decision under standard C1, in words their writer and
   their reviewer are held to: which linter and which formatter, which rule sets,
   that a warning fails, what is excluded. `tests.yaml` holds the environment,
   the budget and the costs, and, when a decision has the tests write a store""",
                """   their flags written out. When the decision on C1 is that the product has no
   linter, write `lint: none` and name no file. Write none of those files, and
   change none that is there: the foundation's delivery writes them with the code
   they check and runs the command until it passes (in a feature sprint they are
   sealed: step 5). What they must hold is the decision that settles base
   question C1, in words their writer and their reviewer are held to: which
   linter and which formatter, which rule sets, that a warning fails, what is
   excluded. `tests.yaml` holds the environment,
   the budget and the costs, `standard_checks` as the decision on T9 says (its
   sizes, or `none`), and, when a decision has the tests write a store"""),
               ("""   convention (standard C2) and write""", """   convention (the decision on names) and write"""),
               ("""\"none\">`, and `ask: true`; or an empty `questions` and `ask: false` when nothing is
left to ask.""", """\"none\">` (a base question: `**Qn** (base <item>) <question> — …`). A base
question's line gives its `ask`, its `why` and its `default` word for word, as the
catalogue has them. Then `ask: true`; or an empty `questions` and `ask: false`
when nothing is left to ask."""),
               ("""   Never ask what the brief, the architect, the pack's standards or a decision""",
                """   Never ask what the brief, the architect, the pack's contract or a decision""")]
for old, new in RC24_WRITE:
    assert rc22["write"].count(old) == 1, old
    rc22["write"] = rc22["write"].replace(old, new)
# S3's changes of the review's text (the base questions and the contract, `standard_checks` and `lint`)
# and of the ask's (text 35), each in place of one passage of rc.22's.
RC24_REVIEW = [("""   architect answered it.
2.""", """   architect answered it. A decision that settles a base question (`base` in the
   catalogue) is the foundation's to make, whatever it is about: it is no finding
   under this principle.
2."""),
               ("""   quote, the architect's words, the named practice or standard item.""",
                """   quote, the architect's words, the named practice or the question's default."""),
               ("""   and `tests.yaml` fits the brief; when a decision of yours has the tests write a""",
                """   and `tests.yaml` fits the brief; `standard_checks` and the `lint` block say
   what the decisions say; when a decision of yours has the tests write a"""),
               ("""   about what the brief, the log, the pack's standards or a settled decision
   answers.""", """   about what the brief, the log, the base questions and the contract or a
   settled decision answers.""")]
RC24_ASK = [("""`rest: standard` for every question left (`all: standard` for later
questions too).""", """`rest: standard` for every question left (`all: standard` for later
questions too). The questions marked `base` are the same for every product,
each with the pack's default; `all: standard` takes every default, and one line
changes one of them.""")]
for key, changes in (("review", RC24_REVIEW), ("ask", RC24_ASK)):
    for old, new in changes:
        assert rc22[key].count(old) == 1, old
        rc22[key] = rc22[key].replace(old, new)


def filled(text, gate, decisions=None):
    for a, b in (("$subject.output.text", SUBJECT), ("$subject.output.context", CONTEXT), ("$subject.output.kind", "coding"),
                 ("$LOOP_PREV.check.output", ""), ("$LOOP_PREV.review.output", ""), ("$check.output", gate),
                 ("$ids.output.decisions", compact(decisions or [])), ("$INPUTS.number", "7"), ("$PACK_DIR", P)):
        text = text.replace(a, b)
    return text


wrote = its[0]["pick"]["prompt"]
check(wrote.endswith(TEXT23) and wrote[:-len(TEXT23)] == filled(rc22["write"], ""),
      "the prompt move: round 1's writer prompt is rc.22's text with its values and rc.24's changes, and text 23 after "
      "it, nothing else",
      f"{len(wrote)} vs {len(filled(rc22['write'], '')) + len(TEXT23)}")
check(its[0]["commit"]["review_prompt"] == filled(rc22["review"], "pass", ["A1", "A2"]),
      "the prompt move: round 1's review prompt is rc.22's text with its values and rc.24's S3 changes (the base "
      "questions and the contract; `standard_checks` and `lint`), nothing else")
check("{{" not in wrote and P in wrote and SUBJECT in wrote and CONTEXT in wrote,
      "every placeholder of the writer's text is filled (the pack's path, the subject, the context)")

# ---------------------------------------------------------------------------------------------
# H: one turn, the gates pass, the review finds nothing: done, nothing asked, nothing committed.
iv, its = run_case("h")
check(done(its) and turns(its) == [1] and not asks(its), "H: one author turn, the check passes and nothing is found: done")
check(git("log", "--format=%s", cwd=iv.repo).out.split("\n")[0] == "base",
      "H: an interview commits nothing (its turn is marked in the run's artifacts)")
check(jload(f"{iv.art}/round/architecture/turns.json") == ["turn: run-h architecture author1"], "H: the turn's marker is in turns.json")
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
check(asks(its)[0] == rc22["ask"].replace("$tally.output.questions", ASKQ),
      "the prompt move: the wait is rc.22's text with rc.24's sentence on the base questions (text 35), and the questions")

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
check(done(its) and its[0]["after"]["changed"] == ["docs/architecture/data.yaml"] and own_gone(iv, "architecture")
      and "taken back into the checkout" in its[0]["after"]["note"],
      "E17, A1: a self-made commit inside the write-set is taken back; the change is the turn's; done", str(its[0].get("after")))


def selfc_all_a(pk, pr):
    r = good(pk, pr)
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = run_case("e17-all", writer=selfc_all_a)
check(done(its) and its[0]["after"]["changed"] == ["docs/architecture/data.yaml"] and own_gone(iv, "architecture"),
      "E17, Fable's S4 F1, A1: a self-made commit of everything is taken back: a file not committed when the turn began, outside "
      "the write-set, is unchanged in content and is no change; done", str(its[0].get("after") or its[-1].get("stop")))

# A1, the guards (rc23-codex-triage.md 2): a commit whose head no longer descends from the turn's start, or
# one made where the remote cannot be read, is not taken back; the turn is judged as before (8a5e7bf).
def amend_base(pk, pr):
    r = good(pk, pr)
    git("add", "docs/architecture/data.yaml", cwd=".")
    git("commit", "-q", "--amend", "--no-edit", cwd=".")
    return r


iv, its = run_case("e17n", writer=amend_base)
check(done(its) and its[0]["after"]["changed"] == ["docs/architecture/data.yaml"]
      and "not taken back: the head no longer descends from the turn's start" in its[0]["after"]["note"]
      and git("rev-parse", "HEAD", cwd=iv.repo).out.strip() != jload(f"{iv.art}/round/architecture/turn.json")["head"],
      "E17n, A1: a writer that rewrote the turn's start: not taken back, judged as before; done", str(its[0].get("after") or stopped(its)))
d = new_repo("e17u")
git("remote", "set-url", "origin", f"file://{FAKE_ROOT}/no-such-remote.git", cwd=d)
iv, its = run_case("e17u", repo=d, writer=selfc)
check(done(its) and its[0]["after"]["changed"] == ["docs/architecture/data.yaml"]
      and "not taken back: the remote cannot be read" in its[0]["after"]["note"]
      and "writer's own commit" in git("log", "--format=%s", cwd=iv.repo).out,
      "E17u, A1: a writer's commit where the remote cannot be read: not taken back, judged as before; done",
      str(its[0].get("after") or stopped(its)))

# A1, Codex Q1a: the writer commits and the iteration dies at its end; the iteration runs again from pick,
# which takes the dead writer's commit back; the writer writes again; done, the head the first one.
iv, its = run_case("e17k", writer=selfc, kills={1: "write"})
check(done(its) and "killed" in its[0] and "round pick: the writer committed by itself" in its[1]["err"]["pick"]
      and "taken back" in its[1]["err"]["pick"] and its[1]["pick"]["writer"] == "write" and own_gone(iv, "architecture")
      and git("rev-parse", "HEAD", cwd=iv.repo).out.strip() == run(["git", "--git-dir", f"{iv.repo}.git", "rev-parse", "main"]).out.strip(),
      "E17k, A1: a dead writer's commit is taken back by the next pick; the writer again; done at the first head",
      str([(it.get("killed"), it.get("err", {}).get("pick", "")[-200:]) for it in its[:2]]))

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
      and jload(fstate(iv, "turns.json")) == ["turn: run-f-h feature author1"],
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
check(done(its) and its[0]["after"]["changed"] == [FREQ] and own_gone(iv, "feature"),
      "E17:F, A1: a self-made commit inside the write-set is taken back; the change is the turn's; done")


def selfc_all_f(pk, pr):
    r = good_f(pk, pr)
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = fcase("f-e17-all", writer=selfc_all_f)
check(done(its) and its[0]["after"]["changed"] == [FREQ] and own_gone(iv, "feature"),
      "E17:F, Fable's S4 F1, A1: a self-made commit of everything, taken back (the brief, the log and the catalogue, none committed when the turn "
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
      and jload(sstate(iv, "turns.json")) == ["turn: run-s-proof source none1", "turn: run-s-proof source author1"],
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
      and jload(sstate(iv, "turns.json")) == ["turn: run-s-e15 source none1"], "E15:S: a path outside home.yaml stops the correction at after", str(st))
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
check(st and st[0] == "after" and "docs/x.md" in st[1] and "git reset --soft" not in st[1] and own_gone(iv, "source"),
      "E17b:S, Fable's S4 F1, A1: an outside path in the writer's own commit stops at after; the commit was taken back, so "
      "no reset is asked of the operator", str(st))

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
check(done(its) and its[1]["after"]["changed"] == [FREQ] and own_gone(iv, "source"),
      "E17:S, A1: a self-made commit inside the write-set is taken back; the change is the correction's; done")

def selfc_all(pk, pr):
    r = then_to("R4.d", "Software that lasts")(pk, pr)
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's own commit", cwd=".")
    return r


iv, its = scase("s-e17-all", writer=by_turn({1: selfc_all}, same_s))
check(done(its) and its[1]["after"]["changed"] == [FREQ] and own_gone(iv, "source")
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
      and jload(sstate(iv, "turns.json")) == ["turn: run-s-e29w source none1", "turn: run-s-e29w source author1"],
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
check(done(its) and its[0]["after"]["changed"] == [PFEAT, PRULES] and kinds(its) == ["author1", "none1"] and own_gone(iv, "product"),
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

# ---------------------------------------------------------------------------------------------
# Column T: the tests rounds of a feature sprint (rc.23 S6), the first place that commits and the first
# with an amend turn. The pack's real gates (amend.py, order.py, frozen.py, mutate.py restore,
# publish.py) in a copy of their own, with validate.sh a stand-in: its tests mode passes, or fails a
# gate, as the case's plan says for the author turn, and prints the `== gates` block as validate.sh
# does; its requirements mode (amend.py check's) fails a requirements file that holds BROKEN.
PT = f"{FAKE_ROOT}/pack-t"
shutil.copytree(G, f"{PT}/.shared/gates", ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(f"{PACK}/bdd-round/texts", f"{PT}/bdd-round/texts")
write(f"{PT}/.shared/gates/validate.sh", "#!/usr/bin/env bash\nexec python3 -B \"$(dirname \"$0\")/validate-standin.py\" \"$@\"\n")
write(f"{PT}/.shared/gates/validate-standin.py", r'''import glob, json, os, sys
args = sys.argv[1:]
art = os.environ.get("ARTIFACTS_DIR", "")
with open(os.path.join(art, "validate-args.txt"), "a") as f:
    f.write(" ".join(args) + "\n")
if args[:1] == ["requirements"]:
    bad = [p for p in sorted(glob.glob("docs/requirements/*.yaml")) if "BROKEN" in open(p).read()]
    print("\n".join(f"{p}: R999: the rule is not EARS" for p in bad) or "requirements: pass")
    sys.exit(1 if bad else 0)
turn = json.load(open(os.path.join(art, "round", "tests", "turn.json")))
plan = json.load(open(os.path.join(art, "gate-plan.json"))) if os.path.isfile(os.path.join(art, "gate-plan.json")) else {}
spec = plan.get(str(turn["n"]), {})
gates = [("python3 tests.py static", "static"), ('python3 run.py --cmd-json ["npm", "run", "lint"]', "lint"),
         ("python3 tests.py reference", "reference"), ("python3 tests.py red", "red")]
lines = []
for name, key in gates:
    print(f"== {name}")
    print(spec.get(f"{key}_output", f"{key}: pass"))
    lines.append(("FAIL" if spec.get(key) == "fail" else "pass") + "  " + name)
print("== gates")
print("\n".join(lines))
failed = any(l.startswith("FAIL") for l in lines)
print("== a gate fails" if failed else "== all gates pass")
sys.exit(1 if failed else 0)
''')

TLOG = "docs/requirements/home.owner.md"
ALOG = "docs/requirements/about.owner.md"
TREQ = "docs/requirements/home.yaml"
TSPEC = "tests/home.spec.ts"
TLOG0 = ("# The product owner's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n\n"
                        "## Round 1\n\n### Asked\n\n**Q1** Keep the slider? — default: yes\n\n### Answered\n\nQ1: standard\n")
TREQ0 = """feature: home
rules:
  - id: R1
    rule: "The home page shall show its title."
    examples:
      - id: R1.a
        given: "a visitor"
        when: "they open the home page"
        then: "the title reads Home"
  - id: R5
    rule: "While nobody touches the slider, the slider shall move on."
    examples:
      - id: R5.a
        given: "the slider"
        when: "nobody touches it for 5 s"
        then: "the next slide shows"
  - id: R7
    rule: "The home page shall show 8 testimonial photos."
    examples:
      - id: R7.a
        given: "the home page"
        when: "it loads"
        then: "each of the 8 testimonial photos has a text alternative"
  - id: R9
    rule: "The home page shall be quick."
    verify: review
    how: "read the code"
"""
AREQ0 = """feature: about
rules:
  - id: R20
    rule: "The about page shall name the team."
    examples:
      - id: R20.a
        given: "a visitor"
        when: "they open the about page"
        then: "the team's names show"
"""
R7_OLD = "each of the 8 testimonial photos has a text alternative\""
R7_NEW = "each of the 8 testimonial photos has a text alternative, read from its alt attribute\""


def t_repo(name):
    """A feature sprint's checkout as bdd-tests starts on it: the foundation (its tests/ setup and
    placeholder test), then the order committed and frozen; the remote holds both."""
    d = f"{FAKE_ROOT}/{name}"
    must(["git", "init", "-q", "--bare", "-b", "main", f"{d}.git"])
    os.makedirs(d)
    for p, t in {"README.md": "A small site.\n", "tests/run.sh": "#!/bin/bash\nexit 0\n",
                 "tests/placeholder.spec.ts": "// the foundation's placeholder test\n"}.items():
        write(f"{d}/{p}", t)
    git("init", "-q", "-b", "main", cwd=d)
    git("remote", "add", "origin", f"file://{d}.git", cwd=d)
    git("add", "-A", cwd=d)
    git("commit", "-qm", "seal: the foundation", cwd=d)
    base = git("rev-parse", "HEAD", cwd=d).out.strip()
    write(f"{d}/{TREQ}", TREQ0)
    write(f"{d}/docs/requirements/about.yaml", AREQ0)
    write(f"{d}/{TLOG}", TLOG0)
    import hashlib
    files = [{"path": p, "sha256": hashlib.sha256(open(f"{d}/{p}", "rb").read()).hexdigest()}
             for p in (TREQ, "docs/requirements/about.yaml", TLOG)]
    write(f"{d}/docs/order.yaml", f"order: 1\nrevision: 2\nsprint: 6\nproduct: 1\nkind: coding\nfeatures: [home, about]\nbase: {base}\n"
          "files:\n" + "".join(f"- path: {f['path']}\n  sha256: {f['sha256']}\n" for f in files)
          + "done: all\nreview: []\noperator: []\n")
    git("add", "-A", cwd=d)
    git("commit", "-qm", "requirements: home and about (sprint of #1)", cwd=d)
    git("push", "-q", "-u", "origin", "main", cwd=d)
    return d, base


class TestsRun(Interview):
    """One run of bdd-tests' loop on the block: as Interview, with the tests' parameters and the
    nodes a committing place adds: `commit` and `decide` given the gate's output, `review_tests`."""

    def __init__(self, name, repo=None, rid=None):
        if repo is None:
            repo, base = t_repo(name)
        else:
            base = git("rev-list", "--max-parents=0", "HEAD", cwd=repo).out.split()[0]
        self.base = base
        pl = {"key": "tests", "log": TLOG, "cat": "none", "own_file": TSPEC,
              "inputs": {"place": "tests", "own": "tests/", "upstream": "order", "gate": "tests", "review": "tests",
                         "policy": "tests", "whom": "owner", "bound": "3", "features": "home,about", "base": base,
                         "repo": f"file:{repo}.git"}}
        super().__init__(name, repo=repo, rid=rid, pl=pl)

    def step(self, step, **env):
        e = {"ARTIFACTS_DIR": self.art, "ARCHON_NODE_EXECUTION": compact({"runId": self.rid}), "PACK_DIR": PT,
             **{f"INPUTS_{k.upper()}": v for k, v in self.pl["inputs"].items()}, **env}
        r = run(["python3", "-B", f"{PT}/.shared/gates/round.py", step], cwd=self.repo, extra_env=e)
        if r.rc:
            return None, r.err
        return json.loads(r.out), r.err

    def iterate(self, writer, reviewer, kill=None):
        it = {}
        for node in ("pick", "write", "after", "gate", "commit", "review", "decide"):
            if node == "write":
                r = writer(it["pick"], it["pick"]["prompt"]) if it["pick"]["writer"] in ("write", "apply") else ""
                it["reply"] = r if isinstance(r, str) else compact(r)
            elif node == "review":
                r = reviewer(it["pick"]["n"], it["commit"]["review_prompt"]) if it["commit"]["review"] == "tests" else ""
                it["review"] = r if isinstance(r, str) else compact(r)
            else:
                wrote = it.get("pick", {}).get("writer")
                g = compact(it["gate"]) if "gate" in it else ""
                env = {"pick": {"PREV_ASK": self.prev_ask, "PREV_DECIDE": self.prev_decide},
                       "after": {"THIS_WRITE": it.get("reply", "") if wrote == "write" else "",
                                 "THIS_APPLY": it.get("reply", "") if wrote == "apply" else ""},
                       "commit": {"THIS_GATE": g},
                       "decide": {"THIS_GATE": g, "THIS_REVIEW": "", "THIS_REVIEW_SOURCE": "",
                                  "THIS_REVIEW_TESTS": it.get("review", "")}}.get(node, {})
                out, err = self.step(node, **env)
                if out is None:
                    it["stop"] = (node, err)
                    return it
                it[node] = out
                it.setdefault("err", {})[node] = err
            label = f"{it['pick']['kind']}{it['pick']['k']}"
            if kill and kill.get(label) == node:
                kill.pop(label)
                it["killed"] = node
                return it
        self.prev_decide = compact(it["decide"])
        return it

    def loop(self, writer=None, reviewer=None, answers=(), kills=None, most=20):
        """kills: {"<kind><k>": node}: that turn's iteration dies at the end of the node, once, and
        runs again (a resume: the same answer, the same last decision)."""
        writer = writer or good_t
        reviewer = reviewer or clean_t
        answers, kills, its = list(answers), dict(kills or {}), []
        while len(its) < most:
            it = self.iterate(writer, reviewer, kills)
            its.append(it)
            if "stop" in it:
                break
            if "killed" in it:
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

    def plan(self, plan):
        jdump(f"{self.art}/gate-plan.json", plan)


def good_t(pk, prompt, **reply):
    """The tests writer adds to the sprint's test; the answer's writer applies an answer about R7 to
    R7.a and leaves every other answer's text as it is."""
    if pk["kind"] == "amend":
        if "R7" in prompt.split("Their answer:")[0] + prompt.split("Their answer:")[-1][:400]:
            text = read(TREQ)
            write(TREQ, text.replace(R7_OLD, R7_NEW, 1))
    else:
        with open(TSPEC, "a") as f:
            f.write(f"// turn {pk['n']}\n")
    return {**REPLY0, "summary": f"{pk['kind']} {pk['n']}", **reply}


def in_place(act):
    """A writer that does `act` in the checkout and replies with nothing filled."""
    return lambda pk, prompt: (act(), {**REPLY0, "summary": f"{pk['kind']} {pk['n']}"})[1]


def clean_t(n, prompt):
    return {"reviewed": True, "not_reviewed_reason": "", "findings": []}


def review_t(table):
    return lambda n, prompt: table.get(n, {"reviewed": True, "not_reviewed_reason": "", "findings": []})


def by_kind(table, default=good_t):
    """A writer whose turn `<kind><k>` (or author turn n) does table[...](pk, prompt), else the default."""
    return lambda pk, prompt: table.get(f"{pk['kind']}{pk['k']}", table.get(pk["n"] if pk["kind"] == "author" else None,
                                                                         default))(pk, prompt)


def tcase(name, writer=None, reviewer=None, plan=None, pre=None, repo=None, rid=None, **kw):
    global CUR
    CUR = TestsRun(name, repo=repo, rid=rid)
    if plan:
        CUR.plan(plan)
    if pre:
        pre(CUR.repo)
    its = CUR.loop(writer=in_repo(writer or good_t), reviewer=reviewer, **kw)
    return CUR, its


def tstate(iv, f):
    return f"{iv.art}/round/tests/{f}"


def revision(iv):
    m = re.search(r"^revision: (\d+)", git("show", "HEAD:docs/order.yaml", cwd=iv.repo).out, re.M)
    return int(m.group(1)) if m else None


def subjects(iv):
    return git("log", "--format=%s", cwd=iv.repo).out.split("\n")


def remote_subjects(iv):
    return run(["git", "--git-dir", f"{iv.repo}.git", "log", "--format=%s", "main"]).out.split("\n")


def clean_tree(iv):
    return git("status", "--porcelain", "--untracked-files=all", cwd=iv.repo).out.strip() == ""


TEX = lambda i, kind, eid, what: {"id": i, "kind": kind, "example_id": eid, "example": "then", "test": "line", "what": what}  # noqa: E731
F_R7 = TEX("T2", "example", "R7.a", "R7.a counts photos on slides not shown: what should the test read?")
F_R1 = TEX("T1", "test", "R1.a", "the test checks less than R1.a's then")
ANS_R7 = "T2: R7.a reads each photo's text alternative from its alt attribute; the count stays 8."

# The proof that the prompts moved (S6): round 1's writer, review, the answer's and the wait's texts
# as rendered, against rc.22's YAML text with its values filled in, differ only by the plan's texts
# 2a, 27, 2, 4, 5 and 23 (writer), 3 (review), 32, 33 and 23 (the answer's), and 7 (the wait).
iv, its = tcase("t-proof", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}),
                answers=[ANS_R7])
rct = {k: read(f"{HERE}/rc22/tests.{k}.txt") for k in ("write", "review", "amend", "ask")}
ART_T = iv.art


def tfilled(text, **v):
    for a, b in (("$INPUTS.features", "home,about"), ("$PACK_DIR", PT), ("$LOOP_PREV.validate.output.output", ""),
                 ("$LOOP_PREV.review.output", v.get("review", "")), ("$validate.output.output", v.get("gate", "")),
                 ("$commit_round.output.note", v.get("range", "")), ("$write.output", v.get("replies", "")),
                 ("$record.output.logged", v.get("logged", "")), ("$LOOP_PREV.round.output.questions", v.get("questions", "")),
                 ("$LOOP_PREV.ask.output.text", v.get("answer", "")), ("$round.output.questions", v.get("questions", ""))):
        text = text.replace(a, b)
    return text


T2 = (f"On a later round, what the gates said of the last round (one line per gate first, then the end of what each printed; "
      f"the whole is `{ART_T}/round/tests/gate.txt`):")
T27 = (f"While you work, `bash {PT}/.shared/gates/validate.sh tests --only tests/<file>` (one or more files) runs the forms, "
       "the static check and the lint as always, and the reference and the red checks for those files alone: it is shorter "
       "than the whole. The pack runs the whole after you: run the whole yourself once at most, at the end.")
T4 = ("An example a test cannot check as written (it states nothing a check could hold, or a test cannot set up its `given` "
      "from what `docs/` records, take its `when` or observe its `then`) is never bent to fit. Write its test as far as the "
      "example can be checked, and list the example in `unchecked`, saying in `why` what is missing and where it would have "
      "to be recorded: the owner is asked about it before any code is written. An example the owner has answered (the owner's "
      "log) is not listed again: its test follows the answer.")
T5 = ("Reply with `replies`, one per open finding of kind `test`: its `id`, `done` (fixed or declined) and `why`; `unchecked`, "
      "one per example no test can check as written: its `example_id` (as the requirements write it, `R3.a`) and `why` (an empty "
      "list when there is none); and "
      "`summary`: what you wrote or changed.")
TWRITE_EDITS = [("Read only this checkout's `docs/`, the pack's `.shared/docs/` and `tests/` (a context7 lookup apart).",
                 "Read only this checkout's `docs/`, the pack's `.shared/docs/` and `tests/`, and the gates' output named below "
                 "(a context7 lookup apart)."),
                (f"`bash {PT}/.shared/gates/validate.sh tests` and read what it prints. Change nothing outside `tests/`, and work only in this",
                 f"`bash {PT}/.shared/gates/validate.sh tests` and read what it prints. {T27} Change nothing outside `tests/`, and "
                 "work only in this"),
                ("On a later round, what the gates said of the last round:", T2),
                ("An example a test cannot check as written is never bent to fit: name it in your summary. Do not stage, commit, "
                 "stash or push: the pack does that after you. Delete a",
                 f"{T4} Do not stage, commit, stash or push: the pack does that after you. Delete a"),
                ("Reply with `replies`, one per open finding of kind `test`: its `id`, `done` (fixed or declined) and `why`; and "
                 "`summary`: what you wrote or changed.", f"{T5} {T23}")]
why = only_plan_edits(tfilled(rct["write"]), its[0]["pick"]["prompt"], TWRITE_EDITS)
check(not why, "the prompt move (T): round 1's writer prompt is rc.22's text with its values, and only texts 2a, 27, 2, 4, 5 and 23",
      "; ".join(why))
kept1 = compact({"replies": [], "unchecked": [], "summary": "author 1"})
why = only_plan_edits(tfilled(rct["review"], gate="pass", range="Round 1: review every test.", replies=kept1),
                      its[0]["commit"]["review_prompt"],
                      [("What the gates (`validate.sh tests`) said:",
                        f"What the gates (`validate.sh tests`) said (one line per gate first, then the end of what each printed; "
                        f"the whole is `{ART_T}/round/tests/gate.txt`):")])
check(not why, "the prompt move (T): round 1's review prompt is rc.22's text with its values, and only text 3", "; ".join(why))
QS = its[0]["decide"]["questions"].split("The next round follows your answer.\n\n", 1)[-1]
why = only_plan_edits(tfilled(rct["ask"], questions=QS), asks(its)[0] if asks(its) else "",
                      [("On an example (`example`): how a test should check it, `T4: by review` (the promise is checked by review, "
                        "not by a test), or what the example should say.",
                        "On an example (`example`, a reviewer's `T4` or the writer's `U1`): how a test should check it, `T4: by "
                        "review` (the promise is checked by review, not by a test), or what the example should say. On an answer "
                        "(`answer`, `A1` or `B1`): the answer you gave could not be applied, for the reason shown, and nothing was "
                        "changed. Give it again in words that can be applied, or say that the texts stay as they are.")])
check(not why, "the prompt move (T), text 7: the wait is rc.22's with the questions, and the writer's `U1` named", "; ".join(why))
T32 = ("When the answer cannot be applied as given (it contradicts another rule or decision of these files, or it names nothing "
       "these files hold), change nothing and say so in `blocked`: the ids, each as `<feature>/<id>` (`home/R7`, `home/R7.a`), and why. "
       "The person who answered is asked again, with "
       "your reason.")
T33 = ("When this is a second attempt, the check refused the first; what it said: nothing: the check refused no attempt before "
       "this one. An id it names as changed and not asked about goes back to its text at HEAD. Where the answer cannot be applied "
       "without changing such an id, change nothing and say so in `blocked`, naming that id.")
amend_it = next((it for it in its if it.get("pick", {}).get("kind") == "amend"), {})
why = only_plan_edits(tfilled(rct["amend"], logged=compact([TLOG]), questions=QS, answer=ANS_R7), amend_it.get("pick", {}).get("prompt", ""),
                      [("This step may be running again after an interruption",
                        f"{T32} {T33} This step may be running again after an interruption"),
                       ("`summary`: what you changed, by file and id, or that the answer changes no text.",
                        "`summary`: what you changed, by file and id, or that the answer changes no text; and `blocked`, as above "
                        f"(an empty list when the answer could be applied). {T23}")])
check(not why, "the prompt move (T): the answer's prompt is rc.22's `apply` with its values, and only texts 32, 33 (its first "
      "attempt's line) and 23", "; ".join(why))
check("{{" not in "".join(it["pick"]["prompt"] + it.get("commit", {}).get("review_prompt", "") for it in its if "pick" in it)
      + "".join(asks(its)), "T: every placeholder is filled")

# H:T, E1, E51: author turn 1 asks about an example; the answer is its own turn (amend1, on `apply`):
# logged word for word in home's log once, the order written again (revision 3), committed and pushed
# as `clarification: …` with its key and the turn's marker, before the next tests' commit; done.
check(done(its) and kinds(its) == ["author1", "amend1", "author2"] and [it["pick"]["writer"] for it in its] == ["write", "apply", "write"],
      "E1:T, E51: author turn 1, the answer's own turn on `apply`, author turn 2; done", str(kinds(its)))
log = iv.file(TLOG)
key = its[1]["pick"]["key"]
check(log.count(ANS_R7) == 1 and f"<!-- bdd-round {key} ids: home/R7.a -->" in log and "## Round 2\n" in log
      and log == read(f"{iv.art}/round/tests/logs/{TLOG}"),
      "E1:T: the answer logged once, word for word, as round 2 of home's log, its marker naming the ids asked about (5.1)", log[-400:])
sub = subjects(iv)
body = git("log", "-1", "--format=%B", "--grep=clarification:", cwd=iv.repo).out
check(sub[:3] == ["tests: round 2", "clarification: the owner's answer on the tests, applied to the sprint order", "tests: round 1"]
      and f"bdd-round-amendment: {key}" in body and "turn: run-t-proof tests amend1" in body and remote_subjects(iv)[:3] == sub[:3],
      "E1:T, E51: the answer's commit comes before the next round's tests, with its key and the turn's marker; all pushed", str(sub[:4]))
check(revision(iv) == 3 and R7_NEW in git("show", f"HEAD:{TREQ}", cwd=iv.repo).out and its[1]["gate"]["record"] == "amend"
      and sorted(its[1]["gate"]["paths"].split()) == sorted(["docs/order.yaml", "docs/pack/frozen.json", TLOG, TREQ])
      and its[1]["gate"]["save"], "E1:T: the order written again (revision 3); the amend turn's paths saved into the ticket (amend mode)",
      str(its[1]["gate"]))
check("turn: run-t-proof tests author1" in git("log", "--format=%B", "--grep=^tests: round 1", cwd=iv.repo).out
      and jload(tstate(iv, "turns.json")) == ["turn: run-t-proof tests author1", "turn: run-t-proof tests amend1", "turn: run-t-proof tests author2"],
      "T: every commit carries its turn's marker (rule 2)")
check(not os.path.isfile(f"{iv.repo}/tests/changes.md") and clean_tree(iv), "E39:T: an answer before the code writes no `requirements:` line")
r2 = its[2]["commit"]["review_prompt"]
rng = f"`git diff {its[0]['commit']['head']} {its[2]['commit']['head']} -- tests 'docs/requirements/*.yaml'`"
check(rng in r2 and "Round 2. What changed in tests/ and in the requirements since your last review" in r2,
      "E51: the next review's range runs from the last round's commit, the answer's commit inside it", r2[:300])
args = read(f"{iv.art}/validate-args.txt")
check(args.splitlines()[0] == f"tests --base {iv.base}" and "requirements" in args,
      "T: the author turn's gate is `validate.sh tests --base <base>`; the answer's is amend.py check's", args)
check(its[0]["pick"]["logged"] is False and its[1]["pick"]["logged"] is False,
      "T: no checkpoint of the answer: it reaches the ticket with the amendment's own save, which keeps the ticket complete")

# H:T: one author turn; the gates pass, nothing is found: done; the tests committed and pushed.
iv, its = tcase("t-h")
check(done(its) and kinds(its) == ["author1"] and subjects(iv)[0] == "tests: round 1" and remote_subjects(iv)[0] == "tests: round 1"
      and "home,about; the gates: pass" in git("log", "-1", "--format=%B", cwd=iv.repo).out and clean_tree(iv),
      "H:T: one author turn, committed and pushed as `tests: round 1`; done", str(kinds(its)))

# E2:T: an answer that changes no text: the amend turn commits the log and the order; the author turn
# after it changes nothing and passes, since it follows an answer.
iv, its = tcase("t-e2", writer=by_kind({"amend1": lambda pk, pr: {**REPLY0, "summary": "the answer changes no text"},
                                        2: lambda pk, pr: {**REPLY0, "summary": "nothing to change"}}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}),
                answers=["T2: keep the test"])
check(done(its) and kinds(its) == ["author1", "amend1", "author2"] and subjects(iv)[0].startswith("clarification:")
      and revision(iv) == 3
      and jload(tstate(iv, "carry.json"))["asked"] is False and its[2]["after"]["ok"],
      "E2:T: an empty amendment is committed with the log (revision 3); the turn after it may keep every test", str(subjects(iv)[:3]))

# E6:T, the `blocked` rules: an answer the writer cannot apply is said in `blocked`; the person is asked
# again with the reason (text: B1), the blocked ids joining the asked ones; the second answer may change
# them and passes the ids check; a `blocked` reply to that answer is a technical stop (text 41).
BLK = {"ids": ["home/R5"], "why": "it contradicts R5, which moves the slider on"}
iv, its = tcase("t-e6", writer=by_kind({"amend1": lambda pk, pr: {**REPLY0, "blocked": [BLK], "summary": "blocked"},
                                        "amend2": in_place(lambda: write(TREQ, read(TREQ).replace("the next slide shows",
                                                                                                    "the next slide shows, unless a photo is shown")))}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}),
                answers=[ANS_R7, "B1: then R5 waits while a photo is shown"])
a = asks(its)
check(len(a) == 2 and "- **B1** (answer) home/R5, home/R7.a: your answer cannot be applied as given: it contradicts R5, which moves "
      "the slider on" in a[1] and json.loads(its[1]["decide"]["asks"])[0]["ids"] == ["home/R5", "home/R7.a"]
      and its[1]["decide"]["whom"] == "owner",
      "E6:T: a blocked answer is asked again of the owner, with the writer's reason; the blocked id joins the ids asked", a[1] if len(a) > 1 else "")
check(done(its) and kinds(its) == ["author1", "amend1", "amend2", "author2"] and its[2]["gate"]["verdict"] == "pass"
      and "home/R5" in its[2]["gate"]["output"] + read(tstate(iv, "gate-amend.txt"))
      and [s for s in subjects(iv) if s.startswith("clarification:")].__len__() == 2,
      "E6:T: the second answer changes the blocked id (R5) and passes the ids check; both answers committed", str(kinds(its)))
iv, its = tcase("t-e6-twice", writer=by_kind({"amend1": lambda pk, pr: {**REPLY0, "blocked": [BLK]},
                                              "amend2": lambda pk, pr: {**REPLY0, "blocked": [{"ids": ["home/R5"], "why": "still"}]}}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}),
                answers=[ANS_R7, "B1: as you see fit"])
st = stopped(its)
check(st and st[0] == "decide" and "The answer on home/R5, home/R7.a could not be applied (home/R5: it contradicts R5" in st[1]
      and "the new answer could not be applied either (home/R5: still). Both answers are in docs/requirements/home.owner.md, word "
          "for word. No further answer is asked for, and a resume decides this turn again and stops here again. What the two "
          "answers ask for is settled where its text is written" in st[1] and len(asks(its)) == 2,
      "text 41: a `blocked` reply to the answer of a question asked for a `blocked` one stops the run", str(st))

# E7:T: the answer's turn changes an id nobody asked about: the check refuses it (nothing recorded),
# the same turn runs again with what the check said and puts the id back; then it passes.
iv, its = tcase("t-e7", writer=by_kind({"amend1": in_place(lambda: (write(TREQ, read(TREQ).replace("nobody touches it", "nobody at all touches it")),
                                                                    write(TREQ, read(TREQ).replace(R7_OLD, R7_NEW)))),
                                        "amend2": in_place(lambda: write(TREQ, read(TREQ).replace("nobody at all touches it", "nobody touches it")))}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
g1 = its[1]["gate"]
check(g1["verdict"] == "fail" and "== only the ids asked about: FAIL: the answer's turn changed ids nobody asked about: home/R5 "
      "(asked about: home/R7)" in g1["output"] and not g1["save"] and kinds(its) == ["author1", "amend1", "amend2", "author2"]
      and "changed ids nobody asked about: home/R5" in its[2]["pick"]["prompt"] and done(its)
      and len([s for s in subjects(iv) if s.startswith("clarification:")]) == 1,
      "E7:T: an id nobody asked about fails the check; nothing recorded; the repair is given the check's words, puts it back, passes",
      str((kinds(its), g1["output"][:300])))

# E9, E41, E12, E13:T: a red gate (here the lint): the round is reviewed and committed anyway; turn 2
# is given the gate's head: one line per gate of validate.sh's own block first, the lint's FAIL in it.
iv, its = tcase("t-e9", plan={"1": {"lint": "fail", "lint_output": "tests/home.spec.ts:7 Line exceeds 100 characters (prettier)\n"
                                    + "\n".join(f"history: line {n} " + "x" * 120 for n in range(80))}})
g = its[0]["gate"]["output"]
check(its[0]["gate"]["verdict"] == "fail" and its[0]["commit"]["review"] == "tests" and subjects(iv)[1] == "tests: round 1"
      and "the gates: fail" in git("log", "-1", "--format=%B", "HEAD~1", cwd=iv.repo).out and done(its) and kinds(its) == ["author1", "author2"],
      "E9, E41:T: a red round is reviewed, committed and pushed; another author turn follows; done", str(subjects(iv)[:3]))
head = g.split("\n\n")[0]
check(head.startswith(f"== validate.sh tests --base {iv.base}: FAIL\n   pass  python3 tests.py static\n   FAIL  python3 run.py --cmd-json")
      and "lint" in g[:300] and f"the whole is `{iv.art}/round/tests/gate.txt`):\n\n{g}\n\nand what the review found" in its[1]["pick"]["prompt"]
      and "history: line 79" in g and "== validate.sh tests" in read(tstate(iv, "gate.txt")),
      "E12, E13:T: the gate's head is validate.sh's own `== gates` lines, the lint's FAIL first in it; turn 2 is given it; the whole kept",
      head[:400])

# E11:T: a review that cannot be read stops the run at decide; the resume reviews it again, no writer.
iv, its = tcase("t-e11", reviewer=lambda n, pr: "")
st = stopped(its)
check(st and st[0] == "decide" and "the review of the tests has no list of findings" in st[1] and not asks(its),
      "E11:T: a review that cannot be read is a technical stop at decide", str(st))
again = iv.iterate(in_repo(good_t), clean_t)
check(again.get("pick", {}).get("writer") == "none" and again.get("decide", {}).get("done") and subjects(iv).count("tests: round 1") == 1,
      "E11:T: the resume finds the turn committed: no writer, no second commit; reviewed and decided", str(again.get("stop")))

# E10, E10b:T: a failing amendment is the same turn again with the check's words, once; a second failure
# puts the files back and asks the owner again ("could not be applied").
broken = in_place(lambda: write(TREQ, read(TREQ) + "  - id: R999\n    rule: \"BROKEN\"\n"))
iv, its = tcase("t-e10", writer=by_kind({"amend1": broken, "amend2": in_place(lambda: write(TREQ, TREQ0))}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
check(kinds(its) == ["author1", "amend1", "amend2", "author2"] and its[1]["gate"]["verdict"] == "fail" and done(its)
      and "R999: the rule is not EARS" in its[2]["pick"]["prompt"] and len([s for s in subjects(iv) if s.startswith("clarification")]) == 1,
      "E10:T: a failing amendment is repaired by the same turn again, given the check's words; one commit", str(kinds(its)))
iv, its = tcase("t-e10b", writer=by_kind({"amend1": broken, "amend2": lambda pk, pr: {**REPLY0}}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
a = asks(its)
check(len(a) == 2 and "- **A1** (answer) home/R7.a: your answer could not be applied: the check refused it twice" in a[1]
      and "R999" not in iv.file(TREQ) and ANS_R7 in iv.file(TLOG) and not [s for s in subjects(iv) if s.startswith("clarification")]
      and git("status", "--porcelain", cwd=iv.repo).out.split() == ["M", TLOG],
      "E10b:T: a second failure goes to the owner; the files are back as before the answer; the log keeps the answer",
      a[1] if len(a) > 1 else str(stopped(its)))

# E15, E15s, E15a:T: a path outside the turn's write-set stops the run at after; nothing of the turn
# committed; a resume with the path still there stops at pick.
iv, its = tcase("t-e15", writer=lambda pk, pr: (write("src/app.py", "x\n"), good_t(pk, pr))[1])
st = stopped(its)
check(st and st[0] == "after" and "changed paths outside its write-set: src/app.py" in st[1] and subjects(iv)[0].startswith("requirements")
      and not os.path.exists(tstate(iv, "turns.json")), "E15:T: src/app.py stops the run at after, nothing committed", str(st))
again = iv.iterate(in_repo(good_t), clean_t)
check(again.get("stop", ("",))[0] == "pick" and "src/app.py" in again["stop"][1], "E15:T: a resume with the path still there stops at pick")
iv, its = tcase("t-e15s", writer=lambda pk, pr: (os.remove("README.md"), write("docs/y.md", "y\n"), git("add", "docs/y.md", cwd="."),
                                                  good_t(pk, pr))[-1])
st = stopped(its)
check(st and st[0] == "after" and "README.md, docs/y.md" in st[1] and subjects(iv)[0].startswith("requirements"),
      "E15s:T: a deleted and a staged path outside tests/ stop the run at after", str(st))
iv, its = tcase("t-e15a", writer=by_kind({"amend1": lambda pk, pr: (write("src/app.py", "x\n"), good_t(pk, pr))[1]}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
st = stopped(its)
check(st and st[0] == "after" and "the amend writer changed paths outside its write-set: src/app.py" in st[1]
      and not [s for s in subjects(iv) if s.startswith("clarification")], "E15a:T: the answer's writer outside its set stops; nothing committed", str(st))
iv, its = tcase("t-e15t", writer=by_kind({"amend1": lambda pk, pr: (write(TSPEC, "// the answer's writer\n"), good_t(pk, pr))[1]}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
st = stopped(its)
check(st and st[0] == "after" and TSPEC in st[1], "T: the answer's writer never writes tests/ (plan 2.3)", str(st))

# E16:T: the placeholder removed in four ways; each round's commit holds it, the tree equals HEAD.
WAYS = {"rm": lambda: os.remove("tests/placeholder.spec.ts"),
        "git rm": lambda: git("rm", "-q", "tests/placeholder.spec.ts", cwd="."),
        "git mv": lambda: (git("mv", "tests/placeholder.spec.ts", "tests/placeholder.old", cwd="."),
                           git("rm", "-q", "--cached", "tests/placeholder.old", cwd="."), os.remove("tests/placeholder.old")),
        "rm, git add -A tests": lambda: (os.remove("tests/placeholder.spec.ts"), write(TSPEC, "// the sprint's test\n"),
                                         git("add", "-A", "tests", cwd="."))}
trees = {}
for wi, (way, act) in enumerate(WAYS.items()):
    iv, its = tcase(f"t-e16-{wi}", writer=by_kind({1: lambda pk, pr, a=act: (a(), good_t(pk, pr))[1]}),
                    reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
    trees[way] = git("ls-tree", "-r", "--name-only", "HEAD", "--", "tests", cwd=iv.repo).out
    check(done(its) and clean_tree(iv) and "amend1" in kinds(its), f"E16:T ({way}): done through an answer; the tree equals HEAD",
          str(stopped(its)))
check(len(set(trees.values())) == 1 and "placeholder.spec.ts" not in next(iter(trees.values())),
      "E16:T: the four ways end in the same tests/ at HEAD", str(trees))

# E17, E17b:T: a writer that commits by itself: its commit is the turn's change and is pushed; one that
# commits a path outside tests/ stops, told to reset its commit softly first.
iv, its = tcase("t-e17", writer=lambda pk, pr: (good_t(pk, pr), git("add", "-A", cwd="."), git("commit", "-qm", "writer's own commit", cwd="."))[0])
check(done(its) and "writer's own commit" not in remote_subjects(iv) and its[0]["after"]["changed"] == [TSPEC]
      and TSPEC in git("show", "--name-only", "--format=", ":/^tests: round 1", cwd=iv.repo).out,
      "E17:T, A1: the writer's own commit is taken back; `tests: round 1` holds its tests; no commit of the writer's is pushed",
      str(remote_subjects(iv)[:3]))
iv, its = tcase("t-e17b", writer=lambda pk, pr: (good_t(pk, pr), write("docs/z.md", "z\n"), git("add", "-A", cwd="."),
                                                  git("commit", "-qm", "writer's own commit", cwd="."))[0])
st = stopped(its)
check(st and st[0] == "after" and "docs/z.md" in st[1] and "git reset --soft" not in st[1] and remote_subjects(iv)[0].startswith("requirements")
      and git("rev-parse", "HEAD", cwd=iv.repo).out.strip() == jload(tstate(iv, "turn.json"))["head"],
      "E17b:T, A1: an outside path in the writer's own commit stops the run; the commit taken back; nothing pushed", str(st))

# A1, Codex Q4a: a writer that commits a path outside tests/ and then removes it from the files: taken back,
# the path is in no history the pack pushes.
iv, its = tcase("t-e17r", writer=lambda pk, pr: (good_t(pk, pr), write("docs/z.md", "z\n"), git("add", "-A", cwd="."),
                                                  git("commit", "-qm", "writer's own commit", cwd="."), os.remove("docs/z.md"))[0])
check(done(its) and run(["git", "--git-dir", f"{iv.repo}.git", "log", "--format=%H", "main", "--", "docs/z.md"]).out.strip() == ""
      and "writer's own commit" not in remote_subjects(iv),
      "E17r:T, A1, Codex Q4a: an outside path committed and removed again never reaches the remote", str(stopped(its)))

# A1, Codex Q1a: the writer commits and the iteration dies at its end; the iteration runs again from pick, which
# takes the dead writer's commit back; one `tests: round 1` on the remote and no commit of the writer's.
iv, its = tcase("t-e17k", writer=lambda pk, pr: (good_t(pk, pr), git("add", "-A", cwd="."), git("commit", "-qm", "writer's own commit", cwd="."))[0],
                kills={"author1": "write"})
check(done(its) and "killed" in its[0] and "taken back" in its[1]["err"]["pick"] and its[1]["pick"]["writer"] == "write"
      and remote_subjects(iv).count("tests: round 1") == 1 and "writer's own commit" not in remote_subjects(iv),
      "E17k:T, A1, Codex Q1a: a dead writer's commit is taken back by the next pick; one `tests: round 1` is pushed",
      str((kinds(its), remote_subjects(iv)[:4], stopped(its))))

# A2 of the re-review's triage: as t-e17k, with the turn's marker inside the writer's own commit subject. A message
# that only contains the marker is no record: the next pick takes the commit back and the turn is written again.
iv, its = tcase("t-e17s", writer=lambda pk, pr: (good_t(pk, pr), git("add", "-A", cwd="."),
                                                  git("commit", "-qm", "writer's own commit (turn: run-t-e17s tests author1 done)", cwd="."))[0],
                kills={"author1": "write"})
check(done(its) and "killed" in its[0] and "taken back" in its[1]["err"]["pick"] and its[1]["pick"]["writer"] == "write"
      and remote_subjects(iv).count("tests: round 1") == 1 and not any(x.startswith("writer's own commit") for x in remote_subjects(iv)),
      "E17s:T, A2: a writer's commit whose subject contains the turn's marker is no record; taken back by the next pick",
      str((kinds(its), remote_subjects(iv)[:4], stopped(its))))

# A1, the guard: a writer that pushed its own commit is not undone (nothing is forced); the turn as at 8a5e7bf.
iv, its = tcase("t-e17p", writer=lambda pk, pr: (good_t(pk, pr), git("add", "-A", cwd="."), git("commit", "-qm", "writer's own commit", cwd="."),
                                                  git("push", "-q", "origin", "main", cwd="."))[0])
check(done(its) and "writer's own commit" in remote_subjects(iv) and its[0]["after"]["changed"] == [TSPEC]
      and "not taken back: the remote already holds a commit made since the turn began" in its[0]["after"]["note"],
      "E17p:T, A1: a writer's commit the remote already holds is not taken back; the turn as before", str(its[0].get("after") or stopped(its)))

# A1, Codex Q2, Q11c: an answer's turn that changes a rule nobody asked about and commits it, twice: the check
# refuses both, the files go back as before the answer, A1 is asked, and no commit of the writer's is anywhere.
def amend_commits(path, right=False):
    def act():
        if not right:
            write(path, read(path).replace("nobody touches it", "nobody at all touches it"))
        write(path, read(path).replace(R7_OLD, R7_NEW))
        git("add", "-A", cwd=".")
        git("commit", "-qm", "writer's own commit", cwd=".")
    return in_place(act)


iv, its = tcase("t-amend-c", writer=by_kind({"amend1": amend_commits(TREQ), "amend2": amend_commits(TREQ)}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
a = asks(its)
fails = [it["gate"] for it in its if it.get("pick", {}).get("kind") == "amend" and "gate" in it]
check(len(fails) == 2 and all(g["verdict"] == "fail" and "changed ids nobody asked about: home/R5" in g["output"] for g in fails)
      and len(a) == 2 and "- **A1** (answer) home/R7.a: your answer could not be applied: the check refused it twice" in a[1]
      and git("status", "--porcelain", cwd=iv.repo).out.split() == ["M", TLOG]
      and git("rev-parse", "HEAD", cwd=iv.repo).out.strip() == its[0]["commit"]["head"]
      and "writer's own commit" not in remote_subjects(iv) + subjects(iv),
      "Amend-c:T, A1, Codex Q2: an answer's turn that commits an unasked change fails twice; the files as before the answer; "
      "A1 asked; no commit of the writer's", str((kinds(its), [g["output"][:200] for g in fails], stopped(its))))
iv, its = tcase("t-amend-ok-c", writer=by_kind({"amend1": amend_commits(TREQ, right=True)}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
cl = [s for s in subjects(iv) if s.startswith("clarification:")]
check(done(its) and len(cl) == 1 and "bdd-round-amendment:" in git("log", "-1", "--format=%B", ":/^clarification:", cwd=iv.repo).out
      and revision(iv) == 3 and "writer's own commit" not in remote_subjects(iv),
      "Amend-ok-c:T, A1: an answer's turn applied rightly and committed by the writer: one `clarification:` commit, the order's "
      "revision raised, no commit of the writer's pushed", str((kinds(its), subjects(iv)[:5], stopped(its))))

# Fable's S4 condition: a turn that commits stages the logs `after` put back. A writer that changes the
# owner's log and commits it itself: the log is put back, and the round's commit makes HEAD's log the
# run's copy again, so the push never carries the writer's version.
iv, its = tcase("t-s4", writer=by_kind({2: lambda pk, pr: (good_t(pk, pr), open(TLOG, "a").write("\nT2: the writer's own answer\n"),
                                                           git("add", "-A", cwd="."), git("commit", "-qm", "writer's own commit", cwd="."))[0]}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
copy = read(f"{iv.art}/round/tests/logs/{TLOG}")
remote_log = run(["git", "--git-dir", f"{iv.repo}.git", "show", f"main:{TLOG}"]).out
check(done(its) and its[2]["after"]["put_back"] == [TLOG] and git("show", f"HEAD:{TLOG}", cwd=iv.repo).out == copy == remote_log
      and "the writer's own answer" not in remote_log and remote_subjects(iv)[0] == "tests: round 2"
      and "writer's own commit" not in remote_subjects(iv),
      "Fable's S4 condition: the log a writer committed is put back, and the round's commit holds the run's copy; the push carries it",
      str((its[2].get("after"), remote_subjects(iv)[:3])))

# E20, E20b, E20c:T: before the first writer the checkout is HEAD's outside tests/ (rc.22's contract
# before): a staged order stops at pick; a mutant left by a stopped mutation step is put back; the
# writer's own unfinished work under tests/ is allowed.
iv, its = tcase("t-e20", pre=lambda d: (open(f"{d}/docs/order.yaml", "a").write("# by hand\n"), git("add", "docs/order.yaml", cwd=d)))
st = stopped(its)
check(st and st[0] == "pick" and "the checkout differs from HEAD outside tests/ before the first writer, at docs/order.yaml" in st[1]
      and "the pack's fault" in st[1] and "An answer log among them holds an answer" in st[1] and "writer" not in its[0], "E20:T: the order staged before the first writer stops at pick", str(st))
iv, its = tcase("t-e20b", pre=lambda d: (open(f"{d}/tests/run.sh", "a").write("# MUTANT\n"),
                                         write(f"{d}/.git/bdd-mutation.json", json.dumps({"paths": ["tests/run.sh"], "created": [], "dirty": []}))))
check(done(its) and jload(tstate(iv, "turn.json")) and "MUTANT" not in git("log", "-p", "--all", cwd=iv.repo).out
      and not os.path.exists(f"{iv.repo}/.git/bdd-mutation.json"),
      "E20b:T: a mutant a stopped mutation step left is put back before the writer (mutate.py restore); never committed", str(stopped(its)))
iv, its = tcase("t-e20c", pre=lambda d: write(f"{d}/tests/half.spec.ts", "// a resumed round's writer left this\n"))
check(done(its) and "tests/half.spec.ts" in git("show", "--name-only", "--format=", "HEAD", cwd=iv.repo).out,
      "E20c:T: the writer's own unfinished work under tests/ is allowed, and committed with the round", str(stopped(its)))

# E21, E22, E32:T: a finding on an example is asked at once; one on a test from the third author turn on,
# with the writer's word on it; asks at author turns 1 and 3, whatever the iterations.
DEC = {"replies": [{"id": "T1", "done": "declined", "why": "the test already checks what R1.a's then says"}]}
iv, its = tcase("t-e22", writer=by_kind({2: lambda pk, pr: {**REPLY0, **DEC}, 3: lambda pk, pr: {**REPLY0, **DEC}}),
                reviewer=review_t({n: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R1]} for n in (1, 2, 3)}),
                answers=["T1: keep the test"])
a = asks(its)
check([it["decide"]["n"] for it in its if it["decide"].get("ask")] == [3] and "the writer declined it: the test already checks" in a[0]
      and done(its) and kinds(its) == ["author1", "author2", "author3", "amend1", "author4"],
      "E22:T: a test finding the writer declines is asked from the third author turn on, with the writer's word", str(kinds(its)))
T5_ = TEX("T5", "test", "R5.a", "the test reads the slides in any order")
iv, its = tcase("t-e32", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7, F_R1]},
                                            2: {"reviewed": True, "not_reviewed_reason": "", "findings": [T5_]},
                                            3: {"reviewed": True, "not_reviewed_reason": "", "findings": [T5_]}}),
                answers=[ANS_R7, "T5: change"])
check([it["decide"]["n"] for it in its if it.get("decide", {}).get("ask")] == [1, 3] and "T1" not in asks(its)[0] and done(its),
      "E21, E32:T: the example's finding asked at author turn 1 (the test's not), the test's at turn 3", str(kinds(its)))

# E24:T: the author turn after an answer's iteration is given the last author turn's review and gate.
iv, its = tcase("t-e24", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
p2 = its[2]["pick"]["prompt"]
check('"id":"T2"' in p2 and its[2]["pick"]["kind"] == "author" and its[1]["pick"]["kind"] == "amend",
      "E24:T: the turn after the answer's iteration is given the last author turn's review (from the carry)", p2[:200])

# E25:T: a review not done is not a clean one: another author turn.
iv, its = tcase("t-e25", reviewer=review_t({1: {"reviewed": False, "not_reviewed_reason": "no time", "findings": []}}))
check(done(its) and kinds(its) == ["author1", "author2"], "E25:T: a review not done: another author turn", str(kinds(its)))

# E27, A4 (texts 4-7): an example the writer cannot check is asked at once (U1, with its `then`); one the
# owner already answered is not asked again (rule 6): named in the note, keeping nothing open; an entry
# that names no browser-checked example of the sprint stops at after.
UNC = {"example_id": "R20.a", "why": "the team's names are not recorded in docs/"}
iv, its = tcase("t-e27", writer=by_kind({1: lambda pk, pr: good_t(pk, pr, unchecked=[UNC]), 2: lambda pk, pr: good_t(pk, pr, unchecked=[UNC])}),
                answers=["U1: R20.a checks that a list of names shows"])
a = asks(its)
check(a and "- **U1** (example) R20.a: the tests' writer cannot check it as written: the team's names are not recorded in docs/\n"
      "  - the example: the team's names show" in a[0] and json.loads(its[0]["decide"]["asks"]) == [
          {"role": "owner", "ids": ["about/R20.a"], "question": its[0]["decide"]["questions"].split("follows your answer.\n\n")[-1].rstrip("\n")}],
      "E27:T, text 6: an unchecked example is asked of the owner at once, with its `then`; its id names its feature", a[0][-300:] if a else "")
check(kinds(its) == ["author1", "amend1", "author2"] and done(its) and len(a) == 1
      and "not asked again, the owner answered on it already: about/R20.a" in its[2]["decide"]["note"]
      and "<!-- bdd-round " in iv.file(ALOG) and "ids: about/R20.a -->" in iv.file(ALOG),
      "rule 6 (5.1): an unchecked example already answered is not asked again; named in the note; the round is done",
      str((kinds(its), its[-1].get("decide", {}).get("note"))))
iv, its = tcase("t-e27x", writer=lambda pk, pr: good_t(pk, pr, unchecked=[{"example_id": "R9.a", "why": "x"}]))
st = stopped(its)
check(st and st[0] == "after" and "names R9.a, which is no browser-checked example of this sprint's features (home, about)" in st[1],
      "A4: an `unchecked` entry that names no browser-checked example of the sprint stops at after", str(st))

# Fable's S6 check, F3: ids a writer names are read in the script's form. A `blocked` id without its
# feature (`R5`) gets it and is made answerable; one of a feature outside the order is not joined (it
# stays in the reason); an `unchecked` id with a feature prefix is the example's id and is asked.
iv, its = tcase("t-f3-blocked", writer=by_kind({"amend1": lambda pk, pr: {**REPLY0, "blocked": [{"ids": ["R5", "shop/R1"], "why": "it contradicts R5"}]},
                                                "amend2": in_place(lambda: write(TREQ, read(TREQ).replace("the next slide shows",
                                                                                                            "the next slide shows, unless a photo is shown")))}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}),
                answers=[ANS_R7, "B1: then R5 waits while a photo is shown"])
a = asks(its)
check(len(a) == 2 and json.loads(its[1]["decide"]["asks"])[0]["ids"] == ["home/R5", "home/R7.a"] and "it contradicts R5" in a[1]
      and done(its) and its[2]["gate"]["verdict"] == "pass",
      "F3: a bare blocked id gets its feature and the second answer may change it; a feature outside the order is not joined",
      str((its[1].get("decide", {}).get("asks"), kinds(its))))
iv, its = tcase("t-f3-unchecked", writer=by_kind({1: lambda pk, pr: good_t(pk, pr, unchecked=[dict(UNC, example_id="about/R20.a")])}),
                answers=["U1: R20.a checks that a list of names shows"])
a = asks(its)
check(a and "- **U1** (example) R20.a: the tests' writer cannot check it as written" in a[0]
      and json.loads(its[0]["decide"]["asks"])[0]["ids"] == ["about/R20.a"], "F3: an `unchecked` id with its feature's prefix is asked",
      str(stopped(its)))

# Fable's S6 check, F5 (as rc.22): a run that dies in the answer's turn, before its commit, is replaced by
# a new run: the first turn stops at pick on the log, which holds an answer no commit carries.
iv, its = tcase("t-f5", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7],
                kills={"amend1": "write"}, most=2)
iv2 = TestsRun("t-f5", repo=iv.repo, rid="run-t-f5-2")
its2 = iv2.loop(writer=in_repo(good_t), reviewer=clean_t)
st = stopped(its2)
check(st and st[0] == "pick" and TLOG in st[1] and "before the first writer" in st[1] and "copy it aside first" in st[1],
      "F5: a new run after a death before the answer's commit stops at pick, naming the log", str(st))

# E29w, E29c, E30:T: a turn that died before its record is written again; one recorded (in git or in
# turns.json) is not: the answer logged once, one clarification, the order's revision moved once.
iv, its = tcase("t-e29w", kills={"author1": "write"})
check(done(its) and [it["pick"]["writer"] for it in its] == ["write", "write"] and subjects(iv).count("tests: round 1") == 1,
      "E29w:T: written again on resume; one commit")
iv, its = tcase("t-e29c", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7],
                kills={"amend1": "decide"})
check(done(its) and kinds(its) == ["author1", "amend1", "amend1", "author2"] and its[2]["pick"]["writer"] == "none"
      and iv.file(TLOG).count(ANS_R7) == 1 and len([s for s in subjects(iv) if s.startswith("clarification")]) == 1
      and revision(iv) == 3,
      "E29c:T: the answer's turn recorded before a stop is not written again; logged once, committed once, revision 3", str(kinds(its)))
iv, its = tcase("t-e29k", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7],
                kills={"amend1": "commit"})
check(done(its) and its[2]["pick"]["writer"] == "none" and len([s for s in subjects(iv) if s.startswith("clarification")]) == 1,
      "E29c:T: a stop right after the answer's commit: the marker in turns.json and git, not written or committed again", str(kinds(its)))
iv, its = tcase("t-e30", kills={"author1": "decide"})
check(done(its) and kinds(its) == ["author1", "author1"] and its[1]["pick"]["writer"] == "none" and subjects(iv).count("tests: round 1") == 1,
      "E30:T: resumed after the pack's own commit of the turn: not written or committed again")
# The marker is in git as well as in turns.json: a turn whose commit is made and whose turns.json was not
# written (a stop between the two) is still found.
iv, its = tcase("t-e30g", most=1)
os.remove(tstate(iv, "turns.json"))
c0 = jload(tstate(iv, "carry.json"))
write(tstate(iv, "carry.json"), json.dumps({**c0, "decided": "", "before": None, "kinds": {}, "author_n": 0}))
iv.prev_decide = ""
again = iv.iterate(in_repo(good_t), clean_t)
check(again.get("pick", {}).get("writer") == "none", "rule 2: a turn whose commit carries its marker is found in git", str(again.get("stop")))

# E30b, E31:T: the bound is the script's, in author turns: 3, one more per answer.
iv, its = tcase("t-e30b", plan={str(n): {"red": "fail"} for n in range(1, 6)})
st = stopped(its)
check(st and st[0] == "decide" and "the tests are not done after 3 author turns, the bound (3, and one more for each answer of the owner): "
      "the gates fail" in st[1] and "A resume runs this turn's gates and review again, with no writer, and stops here again unless "
      "they now pass." in st[1] and kinds(its) == ["author1", "author2", "author3"] and subjects(iv)[0] == "tests: round 3",
      "E30b:T: at the bound with the gates failing: a technical stop at decide, the round's tests committed", str(st))
iv, its = tcase("t-e31", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [TEX("F10", "test", "R1.a", "a")]},
                                            2: {"reviewed": True, "not_reviewed_reason": "", "findings": [TEX("F20", "test", "R1.a", "b")]},
                                            3: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}),
                answers=[ANS_R7])
check(done(its) and kinds(its) == ["author1", "author2", "author3", "amend1", "author4"],
      "E31:T: an answer at the bound permits one more author turn, which runs and is reviewed", str(kinds(its)))

# E34:T: the run dies in the answer's turn; a new run replaces it: the answer is in the log.
iv, its = tcase("t-e34", reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7],
                kills={"amend1": "decide"}, most=2)
iv2 = TestsRun("t-e34", repo=iv.repo, rid="run-t-e34-2")
its2 = iv2.loop(writer=in_repo(good_t), reviewer=clean_t)
check(ANS_R7 in git("show", f"HEAD:{TLOG}", cwd=iv.repo).out and done(its2) and kinds(its2) == ["author1"],
      "E34:T: the answer survives in the log; a new run goes on from the checkout", str((kinds(its2), stopped(its2))))

# E35:T: what the gates saw on the reference goes with the finding to the owner.
iv, its = tcase("t-e35", plan={"1": {"reference_output": "reference: [R7.a] the test fails on the reference: 7 photos with alt, 1 without"}},
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R7]}}), answers=[ANS_R7])
check("  - on the source: reference: [R7.a] the test fails on the reference: 7 photos with alt, 1 without" in asks(its)[0],
      "E35:T: the ask shows what the gates saw of the example on the reference")

# E36:T: an author turn that changes nothing, answers nothing and declines nothing stops at after.
iv, its = tcase("t-e36", writer=by_kind({2: lambda pk, pr: {**REPLY0}}),
                reviewer=review_t({1: {"reviewed": True, "not_reviewed_reason": "", "findings": [F_R1]}}))
st = stopped(its)
check(st and st[0] == "after" and "the writer changed nothing under tests/ and did not decline, with a reason, the findings T1" in st[1],
      "E36:T: a turn that did not do its work stops at after (rc.22's contract)", str(st))
iv, its = tcase("t-e36a", writer=lambda pk, pr: {**REPLY0})
st = stopped(its)
check(st and st[0] == "after" and "round 1 and the writer changed nothing under tests/" in st[1], "T: turn 1 that writes no test stops", str(st))

# Text 23, open point 18: a reply that fills a field the tests do not use: left out, named, nothing stops.
iv, its = tcase("t-unused", writer=lambda pk, pr: good_t(pk, pr, questions="anything?", ask=True))
check(done(its) and its[0]["after"]["note"] == "the reply filled fields this turn does not use, left out: ask, questions",
      "text 23:T: filled unused fields are left out and named; nothing stops")
check(revision(iv) == 2, "T: an author turn writes no order")

# ---------------------------------------------------------------------------------------------
# Column D: the delivery rounds (rc.23 S7), the second place that commits and the only one with nodes
# of its own in the block. Its author turn is the code writer (`code`, bdd-implement: here a function
# that changes the checkout and writes the turn's writer.json); after its commit come the block's
# mutate (a no-op here), validate (deliver_check.py: its verdict from the case's plan), the pull
# request, the reviewer of the order's kind (bdd-review-sprint's publish: verdict, report, report_json,
# asks), the threads and `ready`, each a stand-in with the node's output; `decide` is given them all as
# the block gives them. The pack's real amend.py, order.py, frozen.py, mutate.py, publish.py and
# tests.py (static and history, on a tests turn) run; validate.sh is T's stand-in (its requirements
# mode fails a requirements file that holds BROKEN). The product is an older one (app.yaml v1 whose
# app folder is not there: a blank page), and its tests/run.sh a fake runner that lists the tests of
# tests/*.spec.ts and reports each failing on a check, so tests.py history runs for real.
PD = f"{FAKE_ROOT}/pack-d"
shutil.copytree(PT, PD)
shutil.copytree(f"{PACK}/.shared/tasks", f"{PD}/.shared/tasks")
# tests.py history runs the requirements gate on the tree before the code (as fakes/deliver does, a
# stand-in that passes: this column's requirements are the round's, not the format's).
write(f"{PD}/.shared/gates/requirements.py", 'print("requirements: stand-in, pass")\n')
DREQ, DLOG, DARCH, DSPEC = TREQ, TLOG, "docs/architecture/data.yaml", "tests/home.spec.ts"
DARCH0 = """area: data
decisions:
  - id: A22
    decision: "TypeScript 7."
    verify: {review: read package.json}
  - id: A25
    decision: "The linter pinned at 8."
    verify: {review: read package.json}
"""
DAPP = "version: 1\napp:\n  cwd: app\n  start: [bash, app/start.sh]\n  ready: {path: /}\n"
DRUNNER = r'''import json, os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
out = os.environ["PLAYWRIGHT_JSON_OUTPUT_FILE"]
listing = "--list" in sys.argv
specs = []
for f in sorted(os.listdir(here)):
    if f.endswith(".spec.ts"):
        text = open(os.path.join(here, f)).read()
        for m in re.finditer(r'^test\("([^"]+)"', text, re.M):
            err = None if listing else ("Error: expect(locator).toContainText(expected)\nExpected substring: \"x\"\n"
                                        "Received string: \"\"")
            specs.append({"title": m.group(1), "file": f, "line": text[:m.start()].count("\n") + 1, "tags": [],
                          "tests": [{"status": "expected" if listing else "unexpected",
                                     "results": [] if listing else [{"duration": 5, "errors": [{"message": err}]}]}]})
json.dump({"suites": [{"title": "tests", "file": "tests", "specs": specs, "suites": []}], "errors": []}, open(out, "w"))
sys.exit(0 if listing else 1)
'''
DTESTS = {"tests/home.spec.ts": 'import { test, expect } from "@playwright/test";\n\n'
          'test("@R1.a the title reads Home", async ({ page }) => {\n  await page.goto(process.env.BASE_URL + "/");\n'
          '  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Home");\n});\n\n'
          'test("@R5.a the next slide shows", async ({ page }) => {\n  await page.goto(process.env.BASE_URL + "/");\n'
          '  await expect(page.getByText("Slide 2")).toBeVisible();\n});\n\n'
          'test("@R7.a each of the 8 testimonial photos has a text alternative", async ({ page }) => {\n'
          '  await page.goto(process.env.BASE_URL + "/");\n  await expect(page.getByRole("img")).toHaveCount(8);\n});\n',
          "tests/about.spec.ts": 'import { test, expect } from "@playwright/test";\n\n'
          'test("@R20.a the team\'s names show", async ({ page }) => {\n  await page.goto(process.env.BASE_URL + "/about");\n'
          '  await expect(page.getByText("Ada")).toBeVisible();\n});\n'}
R7_TITLE = "@R7.a each of the 8 testimonial photos has a text alternative"


def d_repo(name, kind="coding"):
    """A sprint's checkout as bdd-deliver starts on it: the foundation (a sealed ops/reset.sh, the fake
    runner), the order committed and frozen (the record holds ops/reset.sh as sealed), and in a feature
    sprint the tests of bdd-tests (`tests: round 4`); the remote holds all of it."""
    import hashlib
    d = f"{FAKE_ROOT}/{name}"
    must(["git", "init", "-q", "--bare", "-b", "main", f"{d}.git"])
    os.makedirs(d)
    for p, t in {"README.md": "A small site.\n", "ops/reset.sh": "#!/bin/bash\ntrue\n", "src/app.py": "print('site')\n",
                 "docs/architecture/app.yaml": DAPP, "tests/run.sh": '#!/usr/bin/env bash\npython3 "$(dirname "$0")/report.py" "$@"\n',
                 "tests/report.py": DRUNNER}.items():
        write(f"{d}/{p}", t)
    git("init", "-q", "-b", "main", cwd=d)
    git("remote", "add", "origin", f"file://{d}.git", cwd=d)
    git("add", "-A", cwd=d)
    git("commit", "-qm", "seal: the foundation", cwd=d)
    base = git("rev-parse", "HEAD", cwd=d).out.strip()
    files = [DARCH, DLOG] if kind == "foundation" else [DREQ, "docs/requirements/about.yaml", DLOG, DARCH]
    for p, t in {DREQ: TREQ0, "docs/requirements/about.yaml": AREQ0, DLOG: TLOG0, DARCH: DARCH0}.items():
        if p in files:
            write(f"{d}/{p}", t)
    sha = lambda p: hashlib.sha256(open(f"{d}/{p}", "rb").read()).hexdigest()  # noqa: E731
    feats = "[]" if kind == "foundation" else "[home, about]"
    write(f"{d}/docs/order.yaml", f"order: 1\nrevision: 2\nsprint: 6\nproduct: 1\nkind: {kind}\nfeatures: {feats}\nbase: {base}\n"
          "files:\n" + "".join(f"- path: {p}\n  sha256: {sha(p)}\n" for p in files)
          + f"done: {'foundation' if kind == 'foundation' else 'all'}\nreview: []\noperator: []\n")
    rec = {p: sha(p) for p in files + ["docs/architecture/app.yaml", "ops/reset.sh"]}
    write(f"{d}/docs/pack/frozen.json", json.dumps(rec, indent=1, sort_keys=True) + "\n")
    git("add", "-A", cwd=d)
    git("commit", "-qm", "requirements: home and about (sprint of #1)", cwd=d)
    if kind == "coding":
        for p, t in DTESTS.items():
            write(f"{d}/{p}", t)
        git("add", "-A", cwd=d)
        git("commit", "-qm", "tests: round 4", cwd=d)
    git("push", "-q", "-u", "origin", "main", cwd=d)
    return d, base


class DeliverRun(TestsRun):
    """One run of bdd-deliver's loop on the block: the delivery's parameters, and its nine nodes after
    the commit as stand-ins with their outputs (the case's `plan`: per author turn n, the validation's
    {verdict, stage, class, command, reason}; `reviewer(n)`: the review's {verdict, findings, asks})."""

    def __init__(self, name, repo=None, rid=None, kind="coding"):
        if repo is None:
            repo, base = d_repo(name, kind)
        else:
            base = git("rev-list", "--max-parents=0", "HEAD", cwd=repo).out.split()[0]
        self.base = base
        pl = {"key": "deliver", "log": DLOG, "cat": "none", "own_file": "src/app.py",
              "inputs": {"place": "deliver", "upstream": "order", "review": "code", "policy": "deliver", "whom": "ids", "bound": "6",
                         "order": "docs/order.yaml", "repo": f"file:{repo}.git", "pull_request": "3", "base": base, "since": "",
                         "mutate": "Sprint #6"}}
        Interview.__init__(self, name, repo=repo, rid=rid, pl=pl)
        self.vplan, self.threads = {}, {}

    def step(self, step, **env):
        e = {"ARTIFACTS_DIR": self.art, "ARCHON_NODE_EXECUTION": compact({"runId": self.rid}), "PACK_DIR": PD,
             **{f"INPUTS_{k.upper()}": v for k, v in self.pl["inputs"].items()}, **env}
        r = run(["python3", "-B", f"{PD}/.shared/gates/round.py", step], cwd=self.repo, extra_env=e)
        if r.rc:
            return None, r.err
        return json.loads(r.out), r.err

    def review_out(self, pk, rv):
        """bdd-review-sprint's (or -foundation's) publish: the report and its JSON written where the
        reviewer writes them, the asks as a JSON string."""
        folder = pk["dir"]
        rj, rm = f"{folder}/report.json", f"{folder}/report.md"
        jdump(rj, {"findings": [{"id": f["id"], "for": f.get("for", "writer"), "ids": f.get("ids", [])} for f in rv.get("findings", [])]})
        write(rm, "# The review\n")
        return {"verdict": rv.get("verdict", "ready"), "report": rm, "report_json": rj, "summary": "s",
                "asks": compact(rv.get("asks", []))}

    def iterate(self, writer, reviewer, kill=None):
        it, outs = {}, {}
        for node in ("pick", "write", "after", "gate", "commit", "mutate", "validate", "pr", "review", "settle", "threads", "ready",
                     "decide"):
            pk = it.get("pick", {})
            deliver = bool(pk.get("order_kind"))
            if node == "write":
                r = writer(pk, pk["prompt"]) if pk["writer"] in ("code", "apply") else ""
                it["reply"] = r if isinstance(r, str) else compact(r)
            elif node == "mutate":
                continue
            elif node == "validate":
                if deliver:
                    v = {"verdict": "pass", "stage": "gates", "class": "", "command": "", "reason": "", **self.vplan.get(str(pk["n"]), {})}
                    write(f"{pk['dir']}/validation.txt", f"== the validation: {v['verdict']}\n{v['reason']}\n")
                    outs["validate"] = {**v, "head": it["commit"]["head"], "output": f"{pk['dir']}/validation.txt"}
            elif node == "pr":
                if outs.get("validate", {}).get("verdict") == "pass":
                    outs["pr"] = {"url": "https://example.invalid/pull/3", "number": 3}
            elif node == "review":
                if "pr" in outs:
                    rv = reviewer(pk["n"], "")
                    outs["review"] = self.review_out(pk, rv)
                    it["review"] = outs["review"]
            elif node == "settle":
                if "pr" in outs and pk.get("threads_open", 0) > 0:
                    outs["settle"] = {"answers": [], "ask": False, "summary": "settled"}
            elif node == "threads":
                if "pr" in outs:
                    outs["threads"] = {"open": int(self.threads.get(str(pk["n"]), 0)), "summary": "s"}
            elif node == "ready":
                if "pr" in outs:
                    ok = outs["review"]["verdict"] == "ready" and outs["threads"]["open"] == 0
                    outs["ready"] = {"ready": ok, "head": it["commit"]["head"], "url": outs["pr"]["url"]}
            else:
                wrote = pk.get("writer")
                g = compact(it["gate"]) if "gate" in it else ""
                rv = "THIS_REVIEW_SPRINT" if CUR_KIND[0] == "coding" else "THIS_REVIEW_FOUNDATION"
                env = {"pick": {"PREV_ASK": self.prev_ask, "PREV_DECIDE": self.prev_decide},
                       "after": {"THIS_WRITE": "", "THIS_APPLY": it.get("reply", "") if wrote == "apply" else "",
                                 "THIS_CODE": it.get("reply", "") if wrote == "code" else ""},
                       "commit": {"THIS_GATE": g},
                       "decide": {"THIS_GATE": g, "THIS_REVIEW": "", "THIS_REVIEW_SOURCE": "", "THIS_REVIEW_TESTS": "",
                                  "THIS_AFTER": compact(it["after"]) if "after" in it else "",
                                  "THIS_VALIDATE": compact(outs["validate"]) if "validate" in outs else "",
                                  "THIS_PR": compact(outs["pr"]) if "pr" in outs else "",
                                  "THIS_REVIEW_FOUNDATION": "", "THIS_REVIEW_SPRINT": "",
                                  rv: compact(outs["review"]) if "review" in outs else "",
                                  "THIS_SETTLE": compact(outs["settle"]) if "settle" in outs else "",
                                  "THIS_THREADS": compact(outs["threads"]) if "threads" in outs else "",
                                  "THIS_READY": compact(outs["ready"]) if "ready" in outs else ""}}.get(node, {})
                out, err = self.step(node, **env)
                if out is None:
                    it["stop"] = (node, err)
                    return it
                it[node] = out
                it.setdefault("err", {})[node] = err
            label = f"{it['pick']['kind']}{it['pick']['k']}"
            if kill and kill.get(label) == node:
                kill.pop(label)
                it["killed"] = node
                return it
        it["outs"] = outs
        self.prev_decide = compact(it["decide"])
        return it


CUR_KIND = ["coding"]


def writer_json(pk, **doc):
    """The code writer's file, where its text told it (`writer.json` in the turn's folder)."""
    jdump(f"{pk['dir']}/writer.json", {"answers": [], "conflicts": [], "machine": [], **doc})


def code_good(pk, prompt, **doc):
    """The code writer: a change of code, its file; the answer's writer applies an answer about R7 to
    R7.a; the tests' writer rewrites the R7.a test with its line in tests/changes.md."""
    if pk["kind"] == "amend":
        if "R7" in prompt.split("The answer:")[-1][:400]:
            write(DREQ, read(DREQ).replace(R7_OLD, R7_NEW, 1))
        return {**REPLY0, "summary": "applied"}
    if pk["kind"] == "tests":
        write(DSPEC, read(DSPEC).replace('toHaveCount(8);', 'toHaveCount(8);\n  await expect(page.getByRole("img", { name: /.+/ })).toHaveCount(8);'))
        with open("tests/changes.md", "a") as f:
            f.write(f"- `{R7_TITLE}`: the answer changed R7.a; the text alternative is read from the alt attribute.\n")
        return {**REPLY0, "summary": R7_TITLE}
    with open("src/app.py", "a") as f:
        f.write(f"# code turn {pk['n']}\n")
    writer_json(pk, **doc)
    return {"done": True, "green": True, "red_cause": "", "summary": f"code turn {pk['n']}"}


def ready_r(n, prompt):
    return {"verdict": "ready", "findings": [], "asks": []}


def review_d(table):
    return lambda n, prompt: table.get(n, {"verdict": "ready", "findings": [], "asks": []})


def dcase(name, writer=None, reviewer=None, plan=None, threads=None, pre=None, repo=None, rid=None, kind="coding", **kw):
    global CUR
    CUR_KIND[0] = kind
    CUR = DeliverRun(name, repo=repo, rid=rid, kind=kind)
    CUR.vplan, CUR.threads = plan or {}, threads or {}
    if pre:
        pre(CUR.repo)
    its = CUR.loop(writer=in_repo(writer or code_good), reviewer=reviewer or ready_r, **kw)
    return CUR, its


def dstate(iv, f):
    return f"{iv.art}/round/deliver/{f}"


ASK_R7 = {"verdict": "ask", "findings": [{"id": "F2", "for": "owner", "ids": ["home/R7"]}],
          "asks": [{"finding": "F2", "role": "owner", "question": "R7.a counts photos on slides not shown: what should it read?"}]}
ANS_D = "Q1: R7.a reads each photo's text alternative from its alt attribute; the count stays 8."
CONFLICT = lambda ids, why="the content step's record does not exist": {"conflicts": [{"ids": ids, "why": why}]}  # noqa: E731

# The proof that the prompts moved (S7): the code writer's two texts (first.md, again.md), the answer's
# text and the wait, as rendered, against rc.22's (bdd-deliver/texts/, bdd-deliver.yaml's `apply` and
# `ask`) with its values filled in, differ only by texts 9 (first.md); 34, 32, 33 and 23 (the answer's).
# H:D, E1:D, E52: author turn 1's review asks the owner about R7 (verdict ask): the answer is its own
# turn (amend1, on `apply`), then a tests turn (tests1, on `apply`) rewrites the test of R7.a, since the
# answer changed a rule a committed test checks; then author turn 2, reviewed ready: done.
iv, its = dcase("d-proof", reviewer=review_d({1: ASK_R7}), answers=[ANS_D])
rcd = {k: read(f"{HERE}/rc22/deliver.{k}.txt") for k in ("first", "again", "amend", "ask")}
check(done(its) and kinds(its) == ["author1", "amend1", "tests1", "author2"]
      and [it["pick"]["writer"] for it in its] == ["code", "apply", "apply", "code"],
      "E1:D, E52: the code turn, the answer's turn, the tests turn, the code turn; done", str((kinds(its), stopped(its))))
tasktext = read(f"{PD}/.shared/tasks/coding.md").strip()
DOCS = ", ".join(f"`{PD}/.shared/docs/{x}`" for x in ("requirements-format.md", "architecture-format.md", "tests-format.md"))


def dfill(text, pk, n, left=""):
    for a, b in (("{{task}}", tasktext), ("{{order}}", "docs/order.yaml"), ("{{pack}}", PD), ("{{docs}}", DOCS),
                 ("{{engineering}}", f"{PD}/.shared/docs/engineering.md"), ("{{writer}}", f"{pk['dir']}/writer.json"),
                 ("{{threads}}", f"{iv.art}/threads.json"), ("{{round}}", str(n)), ("{{left}}", left)):
        text = text.replace(a, b)
    return text


T9 = ("A conflict goes to the person who owns those ids (one that names only `task` or `format` has no such person and stops the "
      "run); a machine failure stops the run.")
why = only_plan_edits(dfill(rcd["first"], its[0]["pick"], 1), its[0]["pick"]["prompt"],
                      [("A conflict goes to the person who owns those ids; a machine failure stops the run. Neither is a way "
                        "to leave work undone that you can do.", f"{T9} Neither is a way to leave work undone that you can do.")])
check(not why and "{{" not in its[0]["pick"]["prompt"],
      "the prompt move (D): round 1's code writer is given rc.22's first text, word for word with brief.ts's values, but text 9",
      "; ".join(why))
LEFT2 = (f"- The last review's report is `{its[0]['outs']['review']['report']}`: its open findings for the writer are yours to fix or "
         "decline. Its notes and its list of what is checked elsewhere are not work for you.\n"
         f"- A person answered a question this delivery asked; the answer is in `{DLOG}`, word for word, and has been applied to "
         "the order's files. It changed home/R7: build to their text as it now stands.")
why = only_plan_edits(dfill(rcd["again"], its[3]["pick"], 2, LEFT2), its[3]["pick"]["prompt"], [])
check(not why, "the prompt move (D): round 2's code writer is given rc.22's second text, with what round 1 left (brief.ts's words)",
      "; ".join(why))
QD = its[0]["decide"]["questions"].split("say that the texts stay\nas they are.\n\n", 1)[-1]
F3A = ("(Q1: ...). Your answer is logged word for word and applied to the sprint's files.")
why = only_plan_edits(rcd["ask"].replace("$round.output.questions", QD), asks(its)[0] if asks(its) else "",
                      [(F3A, F3A + " Where an item is `A1` or `B1`, the answer you gave could not be applied, for the reason shown, "
                        "and nothing was changed: give it again in words that can be applied, or say that the texts stay as they are.")])
check(not why and QD.startswith("**Q1** (for the owner; home/R7): R7.a counts photos on slides not shown: what should it read? "
                                 "(the review's F2)"),
      "the prompt move (D): the wait is rc.22's with Fable's F3 line, the questions as round.ts rendered them", "; ".join(why) or QD[:200])
T34A = ("For a feature sprint (`kind: coding` in the order), a test whose example the answer changed is rewritten to check the "
        "changed example, and each test you change gets its line in `tests/changes.md` as "
        f"`{PD}/.shared/docs/tests-format.md` (\"After the code\") says.")
T34B = "The tests are not yours: where the answer changes an example a test checks, the next step rewrites that test."
amend_d = its[1]["pick"]["prompt"]
why = only_plan_edits(rcd["amend"].replace("$record.output.logged", compact([DLOG])).replace("$LOOP_PREV.round.output.questions", QD)
                      .replace("$LOOP_PREV.ask.output.text", ANS_D).replace("$start.output.order", "docs/order.yaml")
                      .replace("$PACK_DIR", PD), amend_d,
                      [("in their formats (bdd pack: `.shared/docs/`, at " + PD + " in this run only). When the",
                        "in their formats (bdd pack: `.shared/docs/`, at " + PD + " in this run only). Of those, this turn may change "
                        "only the files of what was asked about: the requirements of the features the questions' ids name (of every "
                        "feature of the order when they name none), and the architecture's files when the architect was asked or an id "
                        "is a decision (`A3`). Where the answer needs a change in another file of the order, change nothing and say so "
                        "in `blocked`, naming the id there. When the"),
                       ("not yours. " + T34A, "not yours. " + T34B),
                       ("This step may be running again after an interruption", f"{T32} {T33} This step may be running again after an interruption"),
                       ("Never touch the answer logs, `docs/order.yaml`, `docs/pack/frozen.json`, the code, or any",
                        "Never touch the answer logs, `docs/order.yaml`, `docs/pack/frozen.json`, the code, `tests/`, or any"),
                       ("`summary`: what you changed, by file and id, or that the answer changes no text.",
                        "`summary`: what you changed, by file and id, or that the answer changes no text; and `blocked`, as above "
                        f"(an empty list when the answer could be applied). {T23}")])
check(not why, "the prompt move (D): the answer's prompt is rc.22's `apply` with its values, and only texts 34, 32, 33, 23 and F4's sentence",
      "; ".join(why))
t35 = its[2]["pick"]["prompt"]
check(t35.startswith("An answer during this sprint's delivery changed these rules: home/R7. The requirements\nalready say so; the "
                     f"answer is in {compact([DLOG])}, word for word.") and "nothing: the checks refused no attempt before this one."
      in t35 and t35.endswith(TEXT23) and "{{" not in t35,
      "text 35: the tests turn is told the rules a committed test checks that the answer changed, and the log", t35[:300])
log = iv.file(DLOG)
key = its[1]["pick"]["key"]
check(log.count(ANS_D) == 1 and f"<!-- bdd-round {key} ids: home/R7 -->" in log and not os.path.isfile(f"{iv.repo}/{ALOG}"),
      "E1:D: the answer logged once, word for word, in home's log, its marker naming the ids asked about", log[-300:])
sub = subjects(iv)
check(sub[:5] == ["code: round 2", "tests: the answer's tests, round 1", "clarification: a person's answer, applied to the sprint order",
                  "code: round 1", "tests: round 4"] and remote_subjects(iv)[:5] == sub[:5] and revision(iv) == 3,
      "E1:D, E52: the answer's commit, then the tests' own commit, before the next code round; all pushed; revision 3", str(sub[:6]))
ch = git("show", "HEAD~1:tests/changes.md", cwd=iv.repo).out
check(its[2]["gate"]["verdict"] == "pass" and "== tests.py history: pass" in read(dstate(iv, "gate-tests.txt"))
      and "history: requirements and tests before code at" in read(dstate(iv, "gate-tests.txt")),
      "E52: the tests turn's gate (tests.py static and the pack's real tests.py history) passes", its[2]["gate"]["output"][:600])
check("requirements: the answer in round 1 of this delivery changed" in ch and f"- `{R7_TITLE}`:" in ch,
      "E39:D, E52: the `requirements:` line (amend.py check) and the test's own line by its title in tests/changes.md", ch)
rv2 = its[3]
check(its[3]["pick"]["reopened"] == '["home/R7"]' and json.loads(rv2["pick"]["reopened"]) == ["home/R7"]
      and jload(dstate(iv, "reopened.json")) == [],
      "E51:D: the next review is given the reopened ids (pick's `reopened`), which leave once a review has read them",
      str((its[3]["pick"]["reopened"], read(dstate(iv, "reopened.json")))))
check(its[3]["decide"]["pr_url"] == "https://example.invalid/pull/3" and its[3]["decide"]["reason"] == "delivered"
      and its[3]["decide"]["report"].endswith("report.md"),
      "D: the decision gives update-pr-body and report what round.ts gave (pr_url, report_json, reason)", str(its[3]["decide"]))
check(all("turn: run-d-proof deliver " + k in git("log", "--format=%B", cwd=iv.repo).out for k in ("author1", "amend1", "tests1", "author2"))
      and clean_tree(iv), "D: every commit carries its turn's marker (rule 2); the tree equals HEAD")
check(its[0]["pick"]["order_kind"] == "coding" and its[1]["pick"]["order_kind"] == "" and its[2]["pick"]["order_kind"] == ""
      and "validate" not in its[1]["outs"] and "validate" not in its[2]["outs"],
      "D: the delivery's nodes run on the author turn only (pick's order_kind empty on the amend and tests turns)")

# H:D in a foundation: one code turn, validated, reviewed ready, the pull request ready: done.
iv, its = dcase("d-h", kind="foundation")
check(done(its) and kinds(its) == ["author1"] and subjects(iv)[0] == "code: round 1" and remote_subjects(iv)[0] == "code: round 1"
      and its[0]["pick"]["order_kind"] == "foundation" and "/.shared/tasks/foundation.md" in its[0]["pick"]["task"]
      and "code turn 1" in git("log", "-1", "--format=%B", cwd=iv.repo).out,
      "H:D: a foundation's code turn committed and pushed as `code: round 1` with the writer's summary; done", str(kinds(its)))

# E9, E41:D: a failing validation: no review, the round's code committed anyway; turn 2 is given the
# validation's output; the second validation passes: done.
iv, its = dcase("d-e9", plan={"1": {"verdict": "repair", "reason": "the validation fails"}})
check(done(its) and kinds(its) == ["author1", "author2"] and "review" not in its[0]["outs"] and subjects(iv)[1] == "code: round 1"
      and "validation failed at the last head; its output is" in its[1]["pick"]["prompt"] and its[0]["decide"]["verdict"] == "red",
      "E9, E41:D: a red validation: no review, the code committed, turn 2 given its output", str(kinds(its)))

# E11:D, E54b: a validation that cannot run stops at decide; E11b:D: a machine failure the writer names.
iv, its = dcase("d-e54b", plan={"1": {"verdict": "stop", "reason": "deploy.provision exited 2: the credential refused"}})
st = stopped(its)
check(st and st[0] == "decide" and "the validation could not run: deploy.provision exited 2" in st[1], "E54b:D: a stop", str(st))
iv, its = dcase("d-e11b", writer=lambda pk, pr: code_good(pk, pr, machine=["the browser did not start: ENOSPC"]))
st = stopped(its)
check(st and st[0] == "decide" and "the machine failed it: the browser did not start" in st[1], "E11b:D: a machine failure stops", str(st))

# E15, E17b, E19:D: the code writer's write-set (2.3): a path under docs/ or a sealed file the order does
# not unseal stops at after, nothing of the turn committed; a resume with the path still there stops at
# pick; one that committed it itself is told to reset its commit softly first.
iv, its = dcase("d-e15", writer=lambda pk, pr: (write("docs/x.md", "x\n"), code_good(pk, pr))[1])
st = stopped(its)
check(st and st[0] == "after" and "the code writer changed paths outside its write-set: docs/x.md" in st[1]
      and remote_subjects(iv)[0] == "tests: round 4", "E15:D: a path under docs/ stops the code turn; nothing committed", str(st))
again = iv.iterate(in_repo(code_good), ready_r)
check(again.get("stop", ("",))[0] == "pick" and "docs/x.md" in again["stop"][1], "E15:D: a resume with the path still there stops at pick")
iv, its = dcase("d-e19", writer=lambda pk, pr: (write("ops/reset.sh", "#!/bin/bash\necho changed\n"), code_good(pk, pr))[1])
st = stopped(its)
check(st and st[0] == "after" and "ops/reset.sh" in st[1], "E19:D: a sealed file the order does not unseal stops the code turn", str(st))
iv, its = dcase("d-e17b", writer=lambda pk, pr: (code_good(pk, pr), write(DLOG, read(DLOG) + "\nQ9: mine\n"), git("add", "-A", cwd="."),
                                                  git("commit", "-qm", "writer's own commit", cwd="."))[0])
st = stopped(its)
check(st and st[0] == "after" and DLOG in st[1] and "git reset --soft" not in st[1] and remote_subjects(iv)[0] == "tests: round 4"
      and git("rev-parse", "HEAD", cwd=iv.repo).out.strip() == jload(dstate(iv, "turn.json"))["head"],
      "E17b:D, A1: a writer that commits an answer log itself stops; its commit taken back, no reset asked", str(st))
iv, its = dcase("d-e17", writer=lambda pk, pr: (code_good(pk, pr), git("add", "-A", cwd="."), git("commit", "-qm", "writer's own commit", cwd="."))[0])
r1 = [ln for ln in run(["git", "--git-dir", f"{iv.repo}.git", "log", "--format=%s%x1f%B%x1e", "main"]).out.split("\x1e")
      if ln.strip().startswith("code: round 1")]
check(done(its) and "code: round 1" in subjects(iv) and len(r1) == 1 and "turn: run-d-e17 deliver author1" in r1[0]
      and "writer's own commit" not in remote_subjects(iv) + subjects(iv),
      "E17:D, A1: a writer that commits its code itself: taken back; `code: round 1` with the turn's marker is pushed", str(subjects(iv)[:3]))

# A1, Codex Q5a: a sealed file deleted in the writer's own commit and written back with its bytes: taken back,
# no commit after the order's base touches it on the remote.
iv, its = dcase("d-e19c", writer=lambda pk, pr: (code_good(pk, pr), git("rm", "-q", "ops/reset.sh", cwd="."), git("add", "-A", cwd="."),
                                                  git("commit", "-qm", "writer's own commit", cwd="."),
                                                  write("ops/reset.sh", "#!/bin/bash\ntrue\n"))[0])
check(done(its) and run(["git", "--git-dir", f"{iv.repo}.git", "log", "--format=%H", f"{iv.base}..main", "--", "ops/reset.sh"]).out.strip() == ""
      and "writer's own commit" not in remote_subjects(iv),
      "E19c:D, A1, Codex Q5a: a sealed file deleted in the writer's commit and put back in the files never reaches the remote", str(stopped(its)))

# A1, the guard: a merge among the writer's commits is not taken back; the turn as at 8a5e7bf.
def merges(pk, pr):
    r = code_good(pk, pr)
    git("checkout", "-qb", "side", cwd=".")
    git("add", "-A", cwd=".")
    git("commit", "-qm", "writer's side commit", cwd=".")
    git("checkout", "-q", "main", cwd=".")
    git("merge", "-q", "--no-ff", "-m", "writer's merge", "side", cwd=".")
    return r


iv, its = dcase("d-e17m", writer=merges)
check(done(its) and "writer's merge" in remote_subjects(iv) and "code: round 1" not in subjects(iv)
      and "not taken back: a merge is among them or in progress" in its[0]["after"]["note"],
      "E17m:D, A1: a merge among the writer's commits is not taken back; the turn as before", str((its[0].get("after"), stopped(its))))

# A1, Codex Q2: the delivery's answer's turn that commits an unasked change, twice: as in the tests.
iv, its = dcase("d-amend-c", writer=by_kind({"amend1": amend_commits(DREQ), "amend2": amend_commits(DREQ)}, default=code_good),
                reviewer=review_d({1: ASK_R7}), answers=[ANS_D])
a = asks(its)
fails = [it["gate"] for it in its if it.get("pick", {}).get("kind") == "amend" and "gate" in it]
check(len(fails) == 2 and all(g["verdict"] == "fail" and "changed ids nobody asked about: home/R5" in g["output"] for g in fails)
      and len(a) == 2 and "your answer could not be applied: the check refused it twice" in a[1]
      and git("status", "--porcelain", cwd=iv.repo).out.split() == ["M", DLOG]
      and git("rev-parse", "HEAD", cwd=iv.repo).out.strip() == its[0]["commit"]["head"]
      and "writer's own commit" not in remote_subjects(iv) + subjects(iv),
      "Amend-c:D, A1, Codex Q2, Q11c: an answer's turn that commits an unasked change fails twice; the files as before the answer; "
      "A1 asked; no commit of the writer's", str((kinds(its), [g["output"][:200] for g in fails], a[-1][:300] if a else "", stopped(its))))

# E20, E20b:D: before the first writer, a path that differs from HEAD stops at pick; a mutant a stopped
# mutation step left is put back (its journal in the git folder) and never committed.
iv, its = dcase("d-e20", pre=lambda d: (open(f"{d}/docs/order.yaml", "a").write("# by hand\n"), git("add", "docs/order.yaml", cwd=d)))
st = stopped(its)
check(st and st[0] == "pick" and "pack's fault" in st[1] and "docs/order.yaml" in st[1], "E20:D: a staged order stops at pick", str(st))
iv, its = dcase("d-e20b", pre=lambda d: (open(f"{d}/src/app.py", "a").write("# MUTANT\n"),
                                         write(f"{d}/.git/bdd-mutation.json", '{"paths": ["src/app.py"], "created": [], "dirty": []}')))
check(done(its) and "MUTANT" not in git("log", "-p", "--all", cwd=iv.repo).out, "E20b:D: a stopped mutant put back, never committed")

# E21, E26:D: fixable work outranks a question: a conflict named in a red round is carried and asked once
# nothing is fixable; the answer is its own turn.
iv, its = dcase("d-e26", writer=lambda pk, pr: code_good(pk, pr, **(CONFLICT(["home/R7", "home/R34"], "R34 hides the photos R7.a counts")
                                                                   if pk["n"] == 1 else {})),
                plan={"1": {"verdict": "repair"}}, answers=["Q1: R7: read the alt attribute"])
at = [it["decide"]["n"] for it in its if it.get("decide", {}).get("ask")]
check(at == [2] and "home/R7, home/R34" in asks(its)[0] and done(its) and "amend" in [it["pick"]["kind"] for it in its],
      "E21, E26:D: a conflict named in a red round is carried and asked at turn 2, when nothing is fixable", str((at, kinds(its))))

# B1 (texts 8, 9): a conflict that names only `task` or `format` stops; one that names a rule or a
# decision besides is a question of its owner, `task` and `format` left out of the ids shown, text 8 last.
iv, its = dcase("d-b1-owner", writer=lambda pk, pr: code_good(pk, pr, **(CONFLICT(["task", "home/R26"], "the task asks to copy the content")
                                                                       if pk["n"] == 1 else {})), answers=["Q1: R26: the operator enters it"])
a = asks(its)
check(a and "**Q1** (for the owner; home/R26): The writer cannot meet both: the task asks to copy the content One side of this is the "
      "pack's own text, which no answer changes: an answer can change, drop or move only the rule or decision named here." in a[0]
      and json.loads(its[0]["decide"]["asks"])[0]["ids"] == ["home/R26"] and its[0]["decide"]["whom"] == "owner",
      "B1, E57:D: [task, home/R26] is asked of the owner with ids [home/R26] and text 8", a[0] if a else str(stopped(its)))
iv, its = dcase("d-b1-arch", writer=lambda pk, pr: code_good(pk, pr, **(CONFLICT(["task", "A22"], "the task text forbids what A22 needs")
                                                                      if pk["n"] == 1 else {})), answers=["Q1: A22: keep"])
check(its[0]["decide"]["ask"] and json.loads(its[0]["decide"]["asks"])[0] == {
    "role": "architect", "ids": ["A22"], "question": "The writer cannot meet both: the task text forbids what A22 needs One side of this "
    "is the pack's own text, which no answer changes: an answer can change, drop or move only the rule or decision named here."}
    and its[0]["decide"]["whom"] == "architect" and "architecture.owner.md" in its[1]["pick"]["prompt"],
      "B1:D: [task, A22] is asked of the architect with ids [A22]; the answer goes to the architect's log", its[0]["decide"]["asks"])
for ids in (["task"], ["task", "format"]):
    iv, its = dcase(f"d-b1-{'-'.join(ids)}", writer=lambda pk, pr, ids=ids: code_good(pk, pr, **CONFLICT(ids, "the task contradicts itself")))
    st = stopped(its)
    check(st and st[0] == "decide" and "the writer finds the pack's own text in conflict" in st[1] and not asks(its),
          f"B1, E57b:D: a conflict that names only {ids} is a technical stop", str(st))

# E58:D: a conflict of two decisions is the architect's.
iv, its = dcase("d-e58", writer=lambda pk, pr: code_good(pk, pr, **(CONFLICT(["A22", "A25"], "TypeScript 7 against the pinned linter")
                                                                  if pk["n"] == 1 else {})), answers=["Q1: A22: keep TypeScript 5.9"])
check(its[0]["decide"]["whom"] == "architect" and done(its) and "## Round" in iv.file("docs/architecture/architecture.owner.md"),
      "E58:D: a conflict of decisions is asked of the architect and logged in the architect's log", str(kinds(its)))

# E59 (5.1, text 36): the same conflict, asked and answered, and the answer changed none of its ids: the
# writer names it again: a technical stop at decide, not a second ask.
R26 = lambda pk, pr: code_good(pk, pr, **CONFLICT(["home/R26"]))  # noqa: E731
iv, its = dcase("d-e59", writer=R26, answers=["Q1: R26: as written", "Q1: R26: as written", "Q1: R26: as written"])
st = stopped(its)
check(st and st[0] == "decide" and len(asks(its)) == 1 and "The conflict on home/R26 was asked and answered (docs/requirements/home.owner.md, "
      "round 2), and the answer changed none of them; the writer still cannot meet both: the content step's record does not exist. "
      "No answer in this delivery reaches it. It is settled where its text is written: the requirements of home, the architecture, "
      "or the pack's task text." in st[1],
      "E59:D: the same conflict after an answer that changed none of its ids: text 36's stop, asked once", str((st, len(asks(its)))))
# The second ask: the answer changed the rule, so the text is new: asked once more; a third time stops.
R26_RULE = "  - id: R26\n    rule: \"The home page shall show the content step's record.\"\n    verify: review\n    how: \"read it\"\n"


def r26_amend(pk, pr):
    if pk["kind"] == "amend":
        write(DREQ, read(DREQ).replace("step's record", "step's record, as entered" if pk["k"] == 1 else "step's record, by hand", 1))
        return {**REPLY0, "summary": "R26"}
    return R26(pk, pr)


iv, its = dcase("d-e59b", writer=r26_amend, answers=["Q1: R26: add it", "Q1: R26: by hand", "Q1: R26: still"],
                pre=lambda d: (write(f"{d}/{DREQ}", read(f"{d}/{DREQ}") + R26_RULE), git("add", "-A", cwd=d),
                               git("commit", "-qm", "requirements: R26", cwd=d), git("push", "-q", cwd=d)))
st = stopped(its)
check(len(asks(its)) == 2 and st and st[0] == "decide" and "was asked and answered twice" in st[1],
      "E59:D: an answer that changed the conflict's rule: asked once more; a third time is the stop", str((len(asks(its)), st)))

# E56 (5.3, text 39): the rehearsal's deploy.provision fails with class `script` in two author turns
# running, the code changed between them: a technical stop, once; the resume runs the rehearsal again with
# no writer; failing the same way it is the writer's repair, and the stop is not taken again.
REH = {"verdict": "repair", "stage": "rehearsal", "class": "script", "command": "provision", "reason": "deploy.provision exited 1"}
iv, its = dcase("d-e56", plan={"1": REH, "2": REH, "3": REH}, kind="foundation")
st = stopped(its)
check(st and st[0] == "decide" and kinds(its) == ["author1", "author2"] and "The rehearsal's deploy.provision failed in two rounds "
      "running, with the code changed between them. When the provider is down or refusing, this is not the writer's: resume the run "
      "when it answers. A resume runs the rehearsal again without a writer; if it fails the same way, the writer gets its next turn."
      in st[1], "E56:D: the same rehearsal failure in two author turns: text 39's stop", str(st))
again = iv.iterate(in_repo(code_good), ready_r)
check(again.get("pick", {}).get("writer") == "none" and again.get("decide", {}).get("done") is False and not again.get("stop"),
      "E56:D: the resume runs the rehearsal again with no writer; failing the same way, the writer's repair", str(again.get("stop")))
iv.prev_ask = ""
nxt = iv.iterate(in_repo(code_good), ready_r)
check(nxt.get("pick", {}).get("writer") == "code" and not nxt.get("stop"),
      "E56:D: the next author turn is the writer's, and the same failure stops nothing again", str(nxt.get("stop")))
iv, its = dcase("d-e56b", plan={"1": REH, "2": {**REH, "command": "deploy"}, "3": {**REH, "verdict": "repair", "stage": "gates",
                                                                                  "class": "gates", "command": ""}}, kind="foundation")
check(done(its) and not stopped(its), "E56:D: a different command, or a gates-stage failure, never stops", str((kinds(its), stopped(its))))

# E36:D: a code turn that changes nothing and answers nothing, with work left, stops; one after an
# answer does not.
iv, its = dcase("d-e36", writer=lambda pk, pr: (writer_json(pk), {"done": True, "green": True, "red_cause": "", "summary": ""})[1]
                if pk["n"] == 2 else code_good(pk, pr),
                reviewer=review_d({n: {"verdict": "correct", "findings": [{"id": "F1", "for": "writer"}], "asks": []} for n in (1, 2)}))
st = stopped(its)
check(st and st[0] == "decide" and "round 2: the writer changed nothing and answered nothing" in st[1],
      "E36:D: a turn that changed nothing and answered nothing, with findings left: a technical stop", str(st))
check("**F1**: declined. No evidence given: the writer did not answer this finding." in read(f"{its[1]['pick']['dir']}/answers.md")
      if os.path.isfile(f"{its[1]['pick']['dir']}/answers.md") else False,
      "D: an open finding the writer did not answer goes to the reviewer as declined with no evidence (writer.ts)")
iv, its = dcase("d-e2", writer=lambda pk, pr: (writer_json(pk), {"done": True, "green": True, "red_cause": "", "summary": ""})[1]
                if pk["kind"] == "author" and pk["n"] == 2 else code_good(pk, pr),
                reviewer=review_d({1: {"verdict": "ask", "findings": [{"id": "F2", "for": "owner", "ids": ["home/R1"]}],
                                       "asks": [{"finding": "F2", "role": "owner", "question": "keep R1?"}]}}),
                answers=["Q1: keep R1 as it is"])
check(done(its) and kinds(its) == ["author1", "amend1", "author2"] and revision(iv) == 3,
      "E2:D: an answer that changes no text is committed with its log; the code turn after it may change nothing", str(kinds(its)))

# E6, E7, E10, E10b:D: the answer's turn as in the tests (S6): `blocked`, the ids check, a repair once.
iv, its = dcase("d-e6", writer=by_kind({"amend1": lambda pk, pr: {**REPLY0, "blocked": [{"ids": ["home/R5"], "why": "it contradicts R5"}]}},
                                       default=code_good), reviewer=review_d({1: ASK_R7}),
                answers=[ANS_D, "B1: then R5 waits"])
a = asks(its)
check(len(a) >= 2 and "**B1** (answer) home/R5, home/R7: your answer cannot be applied as given: it contradicts R5" in a[1],
      "E6:D: a blocked answer is asked again, the blocked id joining the ids asked", a[1][:300] if len(a) > 1 else str(stopped(its)))
iv, its = dcase("d-e7", writer=by_kind({"amend1": in_place(lambda: (write(DREQ, read(DREQ).replace("nobody touches it", "nobody at all touches it")),
                                                                    write(DREQ, read(DREQ).replace(R7_OLD, R7_NEW)))),
                                        "amend2": in_place(lambda: write(DREQ, read(DREQ).replace("nobody at all touches it", "nobody touches it")))},
                                       default=code_good), reviewer=review_d({1: ASK_R7}), answers=[ANS_D])
check(its[1]["gate"]["verdict"] == "fail" and "changed ids nobody asked about: home/R5" in its[1]["gate"]["output"]
      and kinds(its)[:3] == ["author1", "amend1", "amend2"] and done(its),
      "E7, E10:D: an id nobody asked about fails the check; the repair is the same turn with the check's words", str(kinds(its)))
iv, its = dcase("d-e15a", writer=by_kind({"amend1": lambda pk, pr: (write("src/app.py", "x\n"), code_good(pk, pr))[1]}, default=code_good),
                reviewer=review_d({1: ASK_R7}), answers=[ANS_D])
st = stopped(its)
check(st and st[0] == "after" and "the amend writer changed paths outside its write-set: src/app.py" in st[1],
      "E15a:D: the answer's turn writes outside its set (here the code): a stop", str(st))
iv, its = dcase("d-e15t", writer=by_kind({"amend1": lambda pk, pr: (write(DSPEC, read(DSPEC) + "// the answer's writer\n"),
                                                                    code_good(pk, pr))[1]}, default=code_good),
                reviewer=review_d({1: ASK_R7}), answers=[ANS_D])
st = stopped(its)
check(st and st[0] == "after" and DSPEC in st[1], "S7, text 34: the answer's writer never writes tests/ in the delivery", str(st))
iv, its = dcase("d-e52x", writer=by_kind({"tests1": lambda pk, pr: (write("src/app.py", "x\n"), code_good(pk, pr))[1]}, default=code_good),
                reviewer=review_d({1: ASK_R7}), answers=[ANS_D])
st = stopped(its)
check(st and st[0] == "after" and "the tests writer changed paths outside its write-set: src/app.py" in st[1],
      "E52:D: the tests turn writes only tests/", str(st))

# E29c, E29w, E30:D: a turn recorded before a stop is not written again; one that died before is.
iv, its = dcase("d-e29w", kills={"author1": "write"})
check(done(its) and [it["pick"]["writer"] for it in its] == ["code", "code"] and subjects(iv).count("code: round 1") == 1,
      "E29w:D: written again on resume; one commit")
iv, its = dcase("d-e30", kills={"author1": "decide"})
check(done(its) and kinds(its) == ["author1", "author1"] and its[1]["pick"]["writer"] == "none" and subjects(iv).count("code: round 1") == 1
      and "validate" in its[1]["outs"],
      "E30:D: resumed after the pack's commit of the turn: no writer, its validation, review and decision again; counts as changed")
iv, its = dcase("d-e29c", reviewer=review_d({1: ASK_R7}), answers=[ANS_D], kills={"tests1": "decide"})
check(done(its) and kinds(its) == ["author1", "amend1", "tests1", "tests1", "author2"] and its[3]["pick"]["writer"] == "none"
      and subjects(iv).count("tests: the answer's tests, round 1") == 1,
      "E29c:D: a tests turn recorded before a stop is that turn again (read from git), not written again", str(kinds(its)))

# E31, E37:D: the bound is the script's, in author turns: 6, one more per answer.
iv, its = dcase("d-e37", reviewer=lambda n, pr: {"verdict": "correct", "findings": [{"id": f"N{n}", "for": "writer"}], "asks": []})
st = stopped(its)
check(st and st[0] == "decide" and "the delivery is not done after 6 author turns, the bound (6, and one more for each answer)" in st[1]
      and len([k for k in kinds(its) if k.startswith("author")]) == 6,
      "E37:D: at the bound with work left: a technical stop at decide", str(st))
iv, its = dcase("d-e31", reviewer=lambda n, pr: ASK_R7 if n == 6 else {"verdict": "correct", "findings": [{"id": f"N{n}", "for": "writer"}],
                                                                        "asks": []} if n < 6 else {"verdict": "ready", "findings": [], "asks": []},
                answers=["Q1: R7 stays"])
check(done(its) and [k for k in kinds(its) if k.startswith("author")][-1] == "author7",
      "E31:D: an answer at the bound permits one more author turn", str(kinds(its)))

# E34:D: the run dies in the answer's turn after its commit; a new run goes on from the checkout.
iv, its = dcase("d-e34", reviewer=review_d({1: ASK_R7}), answers=[ANS_D], kills={"amend1": "decide"}, most=2)
iv2 = DeliverRun("d-e34", repo=iv.repo, rid="run-d-e34-2")
its2 = iv2.loop(writer=in_repo(code_good), reviewer=ready_r)
check(ANS_D in git("show", f"HEAD:{DLOG}", cwd=iv.repo).out and done(its2), "E34:D: the answer survives; a new run goes on",
      str((kinds(its2), stopped(its2))))

# Open threads (round.ts): a thread left open is another round; settle-threads runs when the last
# round left one.
iv, its = dcase("d-threads", threads={"1": 1})
check(done(its) and kinds(its) == ["author1", "author2"] and its[1]["pick"]["threads_open"] == 1 and "settle" in its[1]["outs"],
      "D: an open review thread: another round, whose settle-threads runs (pick's threads_open, from the carry)", str(kinds(its)))

# The write-set check never fires on a turn that only changes code and tests (the code writer may
# correct a test with its line, E53a).
iv, its = dcase("d-e53", writer=lambda pk, pr: (write(DSPEC, read(DSPEC) + "// corrected\n"), code_good(pk, pr))[1])
check(done(its) and not asks(its), "E53:D: the code writer corrects a test; nobody asked; committed with the code")


# Fable's S7 check, F1: an answer that changes a rule's words and no example a test checks: the tests turn
# rightly changes nothing and passes; it makes no commit, and the next turn is the code's, not the same
# tests turn again to the fuse.
R7_RULE_OLD, R7_RULE_NEW = "shall show 8 testimonial photos.", "shall show 8 testimonial photos, each with its caption."
iv, its = dcase("d-f1", writer=by_kind({"amend1": in_place(lambda: write(DREQ, read(DREQ).replace(R7_RULE_OLD, R7_RULE_NEW))),
                                        "tests1": lambda pk, pr: {**REPLY0, "summary": "no test checks an example whose words changed"}},
                                       default=code_good), reviewer=review_d({1: ASK_R7}), answers=[ANS_D])
check(done(its) and kinds(its) == ["author1", "amend1", "tests1", "author2"] and its[2]["gate"]["verdict"] == "pass"
      and not any(x.startswith("tests: the answer's tests") for x in subjects(iv)),
      "F1:D: a tests turn that passes and changes no test is not chosen again; the code turn follows", str(kinds(its)))

# F2: a machine failure the writer reported stops the run; mended, a resume writes the turn again.
calls = []


def machine_once(pk, pr):
    calls.append(pk["kind"])
    return code_good(pk, pr, **({"machine": ["Docker is not running"]} if len(calls) == 1 else {}))


iv, its = dcase("d-f2", writer=machine_once)
st = stopped(its)
again = iv.iterate(in_repo(machine_once), ready_r)
check(st and st[0] == "decide" and "machine failed it" in st[1] and again.get("pick", {}).get("writer") == "code"
      and again.get("decide", {}).get("done") and len(calls) == 2
      and run(["git", "--git-dir", f"{iv.repo}.git", "merge-base", "--is-ancestor", its[0]["commit"]["head"], "main"]).rc == 0,
      "F2, E11b:D: the machine's stop; resumed, the code writer writes the turn again", str((st, again.get("stop"))))

# A1 of the re-review's triage: the machine's stop; the retry's writer commits by itself and dies at the end of
# its node; the next resume takes its commit back (the retry has a marker of its own, `author1 again1`, not
# recorded until its commit) and writes the turn again. No commit of the writer's reaches the remote.
calls = []
iv, its = dcase("d-f2k", writer=machine_once)
st = stopped(its)
dead = iv.iterate(in_repo(lambda pk, pr: (code_good(pk, pr), git("add", "-A", cwd="."), git("commit", "-qm", "writer's own commit", cwd="."))[0]),
                  ready_r, {"author1": "write"})
again = iv.iterate(in_repo(code_good), ready_r)
check(st and st[0] == "decide" and "machine failed it" in st[1] and dead.get("killed") == "write"
      and "taken back" in again.get("err", {}).get("pick", "") and again.get("pick", {}).get("writer") == "code"
      and again.get("decide", {}).get("done") and "writer's own commit" not in remote_subjects(iv) + subjects(iv)
      and run(["git", "--git-dir", f"{iv.repo}.git", "merge-base", "--is-ancestor", its[0]["commit"]["head"], "main"]).rc == 0
      and "turn: run-d-f2k deliver author1 again1" in git("log", "-1", "--format=%B", cwd=iv.repo).out,
      "F2k, A1:D: a machine failure's retry whose writer commits and dies is taken back by the next resume; written again",
      str((st, dead.get("killed"), again.get("err", {}).get("pick"), again.get("stop"), subjects(iv)[:4])))

# F4: an owner's answer the writer cannot apply without a decision: `blocked` names A22, which joins the ids
# asked; the second answer's turn may change the architecture.
iv, its = dcase("d-f4", writer=by_kind({"amend1": lambda pk, pr: {**REPLY0, "blocked": [{"ids": ["A22"], "why": "it needs A22 changed"}]},
                                        "amend2": in_place(lambda: write(DARCH, read(DARCH).replace("TypeScript 7.", "TypeScript 5.9.")))},
                                       default=code_good), reviewer=review_d({1: ASK_R7}),
                answers=[ANS_D, "B1: A22: keep TypeScript 5.9"])
check(len(asks(its)) == 2 and json.loads(its[1]["decide"]["asks"])[0]["ids"] == ["A22", "home/R7"] and done(its)
      and kinds(its)[:3] == ["author1", "amend1", "amend2"] and "TypeScript 5.9" in git("show", f"HEAD:{DARCH}", cwd=iv.repo).out,
      "F4:D: a decision named in `blocked` joins the ids asked; the second answer changes the architecture", str((kinds(its), stopped(its))))

# F7: a stop in the decision after a review read the reopened ids leaves them for the resumed review.
iv, its = dcase("d-f7", reviewer=review_d({1: ASK_R7, 2: {"verdict": "unknown", "findings": [], "asks": []}}), answers=[ANS_D])
st = stopped(its)
check(st and st[0] == "decide" and "nothing to fix, nothing to ask" in st[1] and jload(dstate(iv, "reopened.json")) == ["home/R7"],
      "F7:D: a stop at the decision keeps the reopened ids for the resumed review", str((st, read(dstate(iv, "reopened.json")))))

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
