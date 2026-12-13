#!/usr/bin/env python3
"""The shared round's steps: `bdd-round/bdd-round.yaml` runs one per node. One iteration of a
place's loop is one writer turn; this script chooses it, holds it to its write-set and its gates,
records it, and decides what comes next.

    round.py pick | after | gate | commit | decide

The place's parameters arrive as INPUTS_* (the block's `with:`); the outputs of the nodes this step
reads as environment variables the block sets from `$node.output` (a skipped node's is empty):
PREV_ASK and PREV_DECIDE (pick: the wait's answer and the decision of the last iteration, as Archon
recorded them), THIS_WRITE and THIS_APPLY (after: the
writers' replies), THIS_REVIEW, THIS_REVIEW_SOURCE and THIS_REVIEW_TESTS (decide). Each step prints
its typed result on stdout, one JSON document; a technical stop prints `round <step>: STOP: <why>`
on stderr and exits 1, so the node and the run fail with the reason.

What survives the iterations is read from state, never from the iteration's number: the answer
logs, git, and the place's folder in the run's artifacts, `$ARTIFACTS_DIR/round/<place>/`:

  carry.json   what the next author turn needs from the last one: the gate's result, the review,
               the count of author turns and of each kind, the quiet rounds, what was asked
  turn.json    the turn pick chose: its kind, its numbers, the answer, what its prompt was given
  turns.json   the marker of every turn this run recorded (`turn: <run> <place> <kind><k>`; a code turn
               written again after a machine failure: `… author<k> again<r>`): a turn found
               there is not written again when the iteration runs again after a stop
  base.json    the checkout as the pack last left it (every path that differs from HEAD, with its
               hash): pick stops when the checkout differs from it outside the place's own files
  start.json   the checkout when the turn began: after compares the writer's work with it
  gate.json, gate.txt, reply.json   this turn's gate result (whole: gate.txt is the last author or
               `none` turn's, an amend turn's is gate-amend.txt, a delivery's tests turn's
               gate-tests.txt), and the writer's reply as kept
  commit.json  the head the turn's commit left (the tests: the next review's range starts there)
  took.json    after's note on the writer's own commits it took back (A1), for a second run of after
  upward.json  the feature interview's `upward` entries this turn's quote check refused (gate reads it)
  parts.md, questions.yaml   the source loop's own copies of the feature's parts and catalogue, which
               its correction may not change: put back from them (the parts are the scripts' to write)
  logs/<path>  the tests' copies of the answer logs (the order's features' and the architect's): the
               workflow writes a log and its copy; any other change is put back from the copy

The places (PLACES) switched to the round so far: the architecture interview (rc.23 S2), the
feature interview (S3), the source loop (S4), the product interview (S5), the tests rounds of a
feature sprint (S6) and the delivery of a sprint order (S7). A place's row names its writers' texts (bdd-round/texts/<place>.<what>.md), its
log and the inputs a writer may not change (put back, as rc.22 did); its gate table is in TABLES and
its policy in POLICIES.

The tests (bdd-tests) are the first place that commits, and the first upstream of an order: an
answer of the owner is a turn of its own (`amend`, on `apply`), held to the requirements of the
features it is about, checked by amend.py and by "only the ids asked about changed, or new ones",
then written into the order again (amend.py order), saved into the sprint ticket and committed as
`clarification: …` with `bdd-round-amendment: <key>`; a failing check is the same turn again, once,
and a second failure goes back to the owner with the files as before the answer. Every author turn's
tests are committed and pushed as `tests: round <n>`, whatever the gates said. Every commit carries
its turn's marker (`turn: <run> <place> <kind><k>`; a code turn written again after a machine failure:
`… author<k> again<r>`), so a turn found in git or in turns.json is not written
again; the answer logs are put back as the workflow wrote them and staged with every commit, so a
writer's own commit of a log never reaches the push (its commits are taken back by `after`; Fable's S4
check).

The feature interview hands upward what the owner decided about the product and not about the
feature (rc23-plan.md 5.2, E46): the writer names it in the reply's `upward` ({what, quote}); `after`
holds each quote to the owner's answers in the log, word for word, and writes the entries that hold
to docs/requirements/<feature>.upward.json, by script (JSON, as the feature's other
records the workflow writes: every docs/requirements/*.yaml but a catalogue is read as a feature); an entry whose quote is not there is not
written and is a failing line of the turn's gate. bdd-sprint-requirements' publish carries the file
to the product ticket.

The delivery (bdd-deliver, rc.23 S7) is the second place that commits, and the only one with nodes of
its own in the block: its author turn is the code writer (`code`, an include of bdd-implement) on the
order's task text and the order (first.md, again.md, as brief.ts rendered them), held to everything
but docs/ and the sealed files the order does not unseal, and committed as `code: round <n>`; then the
block's `mutate` (a feature sprint), `validate` (deliver_check.py at that head), and on a passing
validation the pull request, the reviewer of the order's kind, the review threads and `ready`. An
answer is an amend turn as in the tests; when it changed a rule a committed test checks, a `tests`
turn (`apply`, deliver.tests.md) rewrites those tests before the next code turn and commits them as
`tests: the answer's tests, round <n>`. The policy is round.ts's (`deliver`), with B1 (a conflict
that names only `task` or `format` stops; any other is a question with those two left out), E59 (a
conflict asked and answered is asked at most once more, and only when the answer changed its text)
and E56 (the same rehearsal command failing in two author turns running is one technical stop).
"""
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
G = Path(__file__).resolve().parent
PACK = Path(os.environ.get("PACK_DIR") or G.parent.parent)
TEXTS = PACK / "bdd-round" / "texts"


def inp(name, default=""):
    return os.environ.get("INPUTS_" + name.upper(), default)


PLACE = inp("place")
# The interviews' logs and their run copies: the copy is made before any agent runs (the host's
# `baseline`), the log is written from it by the workflow only, and the nodes after the loop
# compare the two ($ARTIFACTS_DIR/owner.md, as rc.22).
PLACES = {
    "architecture": {
        "log": "docs/architecture/architecture.owner.md",
        "log_copy": "owner.md",
        "log_header": "# The architect's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n",
        # protected inputs: (path, the run's copy under $ARTIFACTS_DIR or None): put back after the writer
        "protected": [("docs/architecture/architecture.owner.md", "owner.md"),
                      ("docs/architecture/interview/questions.yaml", "questions.yaml")],
        "lint_left": True,  # a lint configuration file is the gate's to refuse, with what to do
        "texts": "architecture",
        "writer": {"author": "write"},
        "used": {"author": ["questions", "ask"]},
        "last_review": "last-review.json",
        "commits": False,
        "decisions": True,  # the reviewer's prompt names this sprint's decisions (order.py ids)
    },
    # The product interview (rc.23 S5): the feature list and the rules. Its wait is a message: the
    # owner's one word `approve` is a turn of its own (`none`: no writer, no review; the shape check
    # on the saved list), and any other answer is what to change, applied by the next author turn.
    "product": {
        "log": "docs/requirements/product.owner.md",
        "log_copy": "owner.md",
        "log_header": "# The product owner's answers on the feature list\n\nWord for word, as given, written by the workflow and never by an agent.\n",
        # plan/upward.yaml is inside `own` and is the workflow's (bdd-sprint-requirements hands the
        # entries, bdd-requirements' publish settles them): put back from the run's copy.
        "protected": [("docs/requirements/product.owner.md", "owner.md"),
                      ("docs/requirements/plan/upward.yaml", "round/product/upward.yaml")],
        "lint_left": False,
        "texts": "product",
        "writer": {"author": "write"},
        "used": {"author": ["questions"]},
        "last_review": "",
        "commits": False,
        "approve": True,
    },
}


def feature_place(f):
    """The feature interview of feature `f` (rc.23 S3): its paths depend on the feature."""
    base = f"docs/requirements/{f}"
    return {
        "log": f"{base}.owner.md",
        "log_copy": "owner.md",
        "log_header": "# The product owner's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n",
        "protected": [(f"{base}.owner.md", "owner.md"), (f"{base}.questions.yaml", "questions.yaml")],
        "lint_left": False,
        "texts": "feature",
        "writer": {"author": "write"},
        "used": {"author": ["questions", "ask", "upward"]},
        "last_review": "last-review.json",
        "commits": False,
        "upward": f"{base}.upward.json",  # written by after, from the reply's `upward`
    }
def source_place(f):
    """The source loop of feature `f` (rc.23 S4): nobody is asked and nothing is committed. Its first
    turn writes nothing (`none`): the look at the source is the review of every turn, and `decide`
    records what the look saw into the parts (look.py record). Each later turn is a correction on
    `apply` (`author`), held to the feature's requirements file: the log, the catalogue and the parts
    are put back."""
    base = f"docs/requirements/{f}"
    return {
        "log": f"{base}.owner.md",
        "log_copy": "owner.md",
        "log_header": "# The product owner's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n",
        "protected": [(f"{base}.owner.md", "owner.md"), (f"{base}.questions.yaml", "round/source/questions.yaml"),
                      (f"{base}.parts.md", "round/source/parts.md")],
        "lint_left": False,
        "texts": "source",
        "first": "none",  # the first turn: the first look, with nothing to correct yet
        "writer": {"author": "apply"},
        "used": {"author": ["rewritten", "unmarked"]},
        "last_review": "",
        "commits": False,
        "saves": False,  # as rc.22: the loop saves nothing into the ticket (save_source after it does)
        "parts": f"{base}.parts.md",
    }


ARCH_LOG = "docs/architecture/architecture.owner.md"
ORDER = "docs/order.yaml"
FROZEN = "docs/pack/frozen.json"
OWNER_HEADER = "# The product owner's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n"
ARCH_HEADER = "# The architect's answers\n\nWord for word, as given, written by the workflow and never by an agent.\n"


def features():
    """The order's features, as the host gives them (comma-separated); in the delivery, the order's own."""
    if PLACE == "deliver" and not inp("features").strip():
        return [str(f) for f in order_doc().get("features") or []]
    return [f for f in re.split(r"[\s,\[\]\"']+", inp("features")) if f]


ORDER_DOC = {}


def order_doc():
    """The sprint order the delivery delivers (start.ts's checks): its kind and its `done` agree."""
    if not ORDER_DOC:
        path = inp("order") or ORDER
        try:
            import yaml
            doc = yaml.safe_load(open(path, encoding="utf-8"))
        except OSError:
            stop("place", f"there is no sprint order at {path}; the ship commits it before the delivery")
        except Exception as e:  # noqa: BLE001 - a broken order is the ship's, named
            stop("place", f"{path} does not parse: {e}")
        if not isinstance(doc, dict) or doc.get("kind") not in ("foundation", "coding"):
            stop("place", f"{path} names no kind (foundation or coding)")
        if (doc["kind"] == "foundation") != (doc.get("done") == "foundation"):
            stop("place", f"{path}: a {doc['kind']} sprint whose done is {doc.get('done')}")
        ORDER_DOC.update(doc)
    return ORDER_DOC


def tests_place():
    """The tests rounds of a feature sprint (rc.23 S6, bdd-tests): the author turn writes tests/;
    an answer is an amend turn on the requirements of the features it is about. The answer logs of
    the order's features and the architect's are the workflow's: put back from the run's copies."""
    logs = [f"docs/requirements/{f}.owner.md" for f in features()] + [ARCH_LOG]
    return {
        "logs": logs,
        "protected": [(p, f"round/tests/logs/{p}") for p in logs],
        "lint_left": False,
        "texts": "tests",
        "writer": {"author": "write", "amend": "apply"},
        "used": {"author": ["replies", "unchecked", "summary"], "amend": ["blocked", "summary"]},
        "last_review": "",
        "commits": True,
        "saves": False,
        "upstream": "order",
    }


def deliver_place():
    """The delivery of a sprint order (rc.23 S7, bdd-deliver): the author turn is the code writer
    (`code`), an answer an amend turn on `apply`, the tests an answer invalidated a `tests` turn on
    `apply`. The answer logs of the order's features and the architect's are the workflow's: put back
    from the run's copies on an amend or a tests turn; the code writer that changes one stops (2.3)."""
    if inp("upstream") != "order":
        stop("place", f"the deliver place needs upstream `order`, not {inp('upstream')!r}")
    doc = order_doc()
    logs = [f"docs/requirements/{f}.owner.md" for f in features()] + [ARCH_LOG]
    return {
        "logs": logs,
        "protected": [(p, f"round/deliver/logs/{p}") for p in logs],
        "lint_left": False,
        "texts": "deliver",
        "writer": {"author": "code", "amend": "apply", "tests": "apply"},
        "used": {"author": [], "amend": ["blocked", "summary"], "tests": ["summary"]},
        "last_review": "",
        "commits": True,
        "saves": False,
        "upstream": "order",
        "order_kind": doc["kind"],
    }


REPLY_FIELDS = ["replies", "unchecked", "blocked", "upward", "rewritten", "unmarked", "questions", "ask", "summary"]
GATE_BUDGET = 20000


def place():
    if PLACE in ("feature", "source"):
        f = inp("feature")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", f):
            stop("place", f"the {PLACE} place needs the feature's id, not {f!r}")
        return feature_place(f) if PLACE == "feature" else source_place(f)
    if PLACE == "deliver":
        return deliver_place()
    if PLACE == "tests":
        if not features() or inp("upstream") != "order":
            stop("place", f"the tests place needs the order's features and upstream `order`, not {inp('features')!r}, "
                          f"{inp('upstream')!r}")
        return tests_place()
    if PLACE not in PLACES:
        stop("place", f"{PLACE!r} is not a place of the round (the places so far: {', '.join([*PLACES, 'feature', 'source', 'tests', 'deliver'])})")
    return PLACES[PLACE]


def artifacts():
    a = os.environ.get("ARTIFACTS_DIR", "")
    if not a:
        stop("state", "ARTIFACTS_DIR is not set: the round keeps its state in the run's artifacts")
    return Path(a)


def state_dir():
    d = artifacts() / "round" / PLACE
    d.mkdir(parents=True, exist_ok=True)
    return d


def run_id():
    try:
        return json.loads(os.environ["ARCHON_NODE_EXECUTION"])["runId"]
    except (KeyError, ValueError, TypeError):
        stop("state", "ARCHON_NODE_EXECUTION names no run: a turn's marker needs the run's id")


def turn_marker(kind, k):
    """A turn's marker (rule 2): `turn: <run> <place> <kind><k>`. The place is in it because two places
    run in one run and commit to one history (a feature sprint's ship: bdd-tests, then bdd-deliver):
    the tests' author turn 1 is not the delivery's (found by S7's fakes of the two ships)."""
    return f"turn: {run_id()} {PLACE} {kind}{k}"


def stop(step, why):
    """A technical stop: the node fails, and the run with it, naming why."""
    print(f"round {step}: STOP: {why}", file=sys.stderr)
    sys.exit(1)


def git(*a, check=True):
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *a], capture_output=True, text=True)
    if check and p.returncode:
        stop("git", f"git {' '.join(a)}: {p.stderr.strip()}")
    return p.stdout


def jenv(name):
    """A node's output passed in the environment: parsed JSON, or None when the node was skipped."""
    v = os.environ.get(name, "")
    if not v.strip():
        return None
    try:
        return json.loads(v)
    except ValueError:
        return v


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, data):
    tmp = f"{path}.tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def compact(value):
    """A value as Archon puts a node's output field into a text: JSON with no spaces."""
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


# ---------------------------------------------------------------------------------------------
# The checkout as a set of paths that differ from HEAD.

def tree():
    """{"head": HEAD, "paths": {path: sha256 | "-" (deleted)}} for every path that differs from
    HEAD: staged, changed in the tree or untracked (outside .archon/)."""
    out = git("status", "--porcelain=v1", "-z", "--untracked-files=all").split("\0")
    paths, i = set(), 0
    while i < len(out):
        line = out[i]
        i += 1
        if len(line) <= 3:
            continue
        paths.add(line[3:])
        if line[0] in "RC" and i < len(out):
            paths.add(out[i])
            i += 1
    state = {}
    for p in sorted(paths):
        if p.startswith(".archon/"):
            continue
        if os.path.islink(p):
            state[p] = "link:" + os.readlink(p)
        elif os.path.isfile(p):
            with open(p, "rb") as f:
                state[p] = hashlib.sha256(f.read()).hexdigest()
        else:
            state[p] = "-"
    return {"head": git("rev-parse", "HEAD").strip(), "paths": state}


def differs(then):
    """Every path whose state now is not its state in `then`: a path missing from one side is as
    that side's HEAD; the commits since `then`'s HEAD count too (a writer that committed)."""
    now = tree()
    names = set(then["paths"]) | set(now["paths"])
    if now["head"] != then["head"]:
        names |= {p for p in git("diff", "--name-only", "-z", then["head"], now["head"]).split("\0") if p}

    def at(side, p):  # the path's state on that side: as recorded, else as that side's HEAD has it
        if p in side["paths"]:
            return side["paths"][p]
        r = subprocess.run(["git", "show", f"{side['head']}:{p}"], capture_output=True)
        return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else "-"
    return sorted(p for p in names if not p.startswith(".archon/") and at(then, p) != at(now, p))


def match(path, pats):
    for p in pats:
        if p.endswith("/") and path.startswith(p):
            return True
        if path == p or fnmatch.fnmatch(path, p):
            return True
    return False


def own():
    return [g for g in inp("own").split() if g]


def lint_config():
    """The lint configuration files `docs/architecture/code.yaml` names (its `lint.config`), at
    HEAD and in the tree: the architecture gate says what to do with one written in an interview."""
    import yaml
    out = set()
    for text in (git("show", "HEAD:docs/architecture/code.yaml", check=False),
                 open("docs/architecture/code.yaml").read() if os.path.isfile("docs/architecture/code.yaml") else ""):
        try:
            doc = yaml.safe_load(text or "") or {}
        except yaml.YAMLError:
            continue
        cfg = (doc.get("lint") or {}).get("config") if isinstance(doc, dict) and isinstance(doc.get("lint"), dict) else None
        if isinstance(cfg, str):
            cfg = [cfg]
        out |= {str(c) for c in cfg or []}
    return out


# ---------------------------------------------------------------------------------------------
# State that survives the iterations (rule 3 of the plan's 2.3).

CARRY0 = {"author_n": 0, "kinds": {}, "review": "", "verdict": "", "gate_output": "", "quiet": 0,
          "asked": False, "questions": "", "asks": [], "answers": 0, "decided": "", "before": None,
          "fixing": [], "corrected": {},  # the source loop: what the next correction is to correct; each corrected example's next look
          # the tests: an answer whose amendment failed its check once (the same turn again), the
          # question asked again for a `blocked` answer, the answers given (each permits one more
          # author turn), the head of the last author turn's commit
          "amend": None, "reask": None, "bonus": 0, "last_head": "",
          # the delivery (S7): what round.ts carried (the last report, the failing validation's output, the
          # pull request, the open threads, the conflicts not asked yet), the last author turn's
          # validation (E56), the logs of an answer applied since the last author turn, the tests turns
          # that failed their checks since the answer
          "report": "", "report_json": "", "validation_red": "", "pr_url": "", "threads_open": 0, "conflicts": [],
          "last_validation": None, "last_logged": [], "tests_fails": 0,
          # a tests turn passed since the last answer or author turn (Fable's S7 check, F1): one that
          # changed no test makes no commit, so git alone would give the same turn again
          "tests_done": False}


def carry():
    c = dict(CARRY0)
    c.update(load(state_dir() / "carry.json", {}))
    return c


def markers():
    return load(state_dir() / "turns.json", [])


def put_back(path, copy, head="HEAD"):
    """A protected input as the run's copy has it, else as `head` (the turn's start: a writer's own
    commit is not the state to keep) has it, else absent. True when it had to be put back."""
    src = artifacts() / copy if copy else None
    if src is not None and src.is_file():
        want = src.read_bytes()
    else:
        p = subprocess.run(["git", "show", f"{head}:{path}"], capture_output=True)
        want = p.stdout if p.returncode == 0 else None
    have = Path(path).read_bytes() if os.path.isfile(path) else None
    if have == want:
        return False
    if want is None:
        os.remove(path)
    else:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(want)
    return True


def recorded(marker):
    """A turn the pack recorded: its marker in turns.json, or a whole line of a commit's message in
    this history (the pack writes it so; a message that only contains the words is no record)."""
    if not marker:
        return False
    if marker in markers():
        return True
    log = git("log", "--format=%B%x1e", "--fixed-strings", f"--grep={marker}", "HEAD")
    return any(marker in [ln.strip() for ln in body.splitlines()] for body in log.split("\x1e"))


def take_back(head, step):
    """A writer is told not to commit. One that did: its commits since `head` (the head its turn
    began at) are taken back into the checkout before anything reads the turn, so the turn's only
    commit is the pack's and every check compares with the head the turn began at. `git reset
    --mixed`: the files stay as they are, the index becomes `head`'s (the pack stages what it
    commits by path), and ORIG_HEAD names the writer's last commit. Not taken back, and judged as
    before: commits that are no straight line from `head`, a merge among them or in progress, a
    remote that already holds one or cannot be read. Returns the note."""
    now = git("rev-parse", "HEAD").strip()
    if now == head:
        return ""

    def ok(*a):
        return subprocess.run(["git", *a], capture_output=True).returncode == 0
    why = ""
    if not ok("merge-base", "--is-ancestor", head, now):
        why = "the head no longer descends from the turn's start"
    elif git("rev-list", "--merges", f"{head}..{now}").strip() or ok("rev-parse", "-q", "--verify", "MERGE_HEAD"):
        why = "a merge is among them or in progress"
    else:
        import publish as pub  # round.py has a function of that name
        try:
            there = pub.remote_head(pub.remote_for(inp("repo") or None), f"refs/heads/{pub.branch()}")
            if there and not ok("merge-base", "--is-ancestor", there, head):
                why = "the remote already holds a commit made since the turn began"
        except pub.Stop as e:
            why = f"the remote cannot be read ({e})"
    n = git("rev-list", "--count", f"{head}..{now}", check=False).strip() or "?"
    if not why:
        git("reset", "-q", "--mixed", head)
    note = (f"the writer committed by itself ({n} commit(s), the last {now[:12]}); "
            + (f"not taken back: {why}" if why else f"taken back into the checkout, the head is {head[:12]} again"))
    print(f"round {step}: {note}", file=sys.stderr)
    return note


def record_answer(pl, key, questions, answer):
    """The answer, word for word, into the run's copy of the log and from there into the log,
    once by its key (rc.22's `record`): the log is the workflow's and never an agent's."""
    copy = artifacts() / pl["log_copy"]
    body = copy.read_text() if copy.is_file() else pl["log_header"]
    mark = f"<!-- answer {key} -->"
    if mark not in body:
        n = max([int(x) for x in re.findall(r"^## Round (\d+)\s*$", body, re.M)] or [0]) + 1
        body += f"\n## Round {n}\n\n{mark}\n\n### Asked\n\n{questions}\n\n### Answered\n\n{answer}\n"
        copy.write_text(body)
        print(f"round pick: the answer recorded as round {n} of {pl['log']}", file=sys.stderr)
    else:
        print(f"round pick: the answer {key} was recorded already", file=sys.stderr)
    Path(pl["log"]).parent.mkdir(parents=True, exist_ok=True)
    Path(pl["log"]).write_text(body)


# ---------------------------------------------------------------------------------------------
# The texts: bdd-round/texts/<place>.<what>.md, each placeholder {{name}} filled in one pass.

def render(name, values):
    path = TEXTS / name
    if not path.is_file():
        stop("render", f"no text {path.relative_to(PACK)}")
    text = path.read_text()
    missing = sorted({m for m in re.findall(r"\{\{(\w+)\}\}", text) if m not in values})
    if missing:
        stop("render", f"{name}: no value for {', '.join('{{' + m + '}}' for m in missing)}")
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m.group(1)]), text)


def common_values():
    return {"subject": inp("subject"), "context": inp("context"), "kind": inp("kind"), "number": inp("number"),
            "feature": inp("feature"), "pack": str(PACK), "reference": inp("reference"), "artifacts": str(artifacts()),
            "features": inp("features")}


def marked_ids(f):
    """(the ids marked on_reference, every example id) of docs/requirements/<f>.yaml, each once in
    the file's order; (None, None) when the file does not parse."""
    import yaml
    try:
        doc = yaml.safe_load(open(f"docs/requirements/{f}.yaml")) or {}
    except (OSError, yaml.YAMLError):
        return None, None
    marked, every = [], []
    for r in (doc.get("rules") or []) if isinstance(doc, dict) else []:
        for e in (r.get("examples") or []) if isinstance(r, dict) else []:
            if not isinstance(e, dict) or str(e.get("id", "")) in every:
                continue
            every.append(str(e.get("id", "")))
            if e.get("on_reference") is True:
                marked.append(str(e.get("id", "")))
    return marked, every


def keep_copies(pl, refresh=False):
    """The run's own copies of the inputs a writer may not change that no node before the loop copies
    (`protected` entries whose copy is under round/: the source loop's parts and catalogue, the product's
    plan/upward.yaml): made at the loop's first turn from the files as they are; with
    `refresh`, the parts' copy made again after a script wrote into the parts (look.py record and
    unmarked), so what is put back is what the scripts last wrote."""
    for path, copy in pl["protected"]:
        if not copy.startswith("round/") or not os.path.isfile(path):
            continue
        dst = artifacts() / copy
        if not dst.is_file() or (refresh and path == pl.get("parts")):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(Path(path).read_bytes())


# ---------------------------------------------------------------------------------------------
# The feature interview's `upward` (rc23-plan.md 5.2): each quote held to the owner's answers.

def answered(log):
    """The owner's words in the log: every `### Answered` part, never what was asked."""
    text = Path(log).read_text() if os.path.isfile(log) else ""
    return [m.group(1) for m in re.finditer(r"^### Answered\s*\n(.*?)(?=^## Round |\Z)", text, re.M | re.S)]


def upward(pl, entries):
    """The reply's `upward` entries: those whose quote is the owner's, word for word, are added to
    the feature's upward file; the others are returned, refused. A quote is the owner's when it is
    a whole line of an answer, or, of twelve characters or more, a part of one. An answer is known
    by its quote: an entry whose quote holds, or is held in, the quote of an entry the file has
    already is that answer again, however its `what` is worded (each turn reads the whole log)."""
    from upward import norm
    answers = answered(pl["log"])
    said = [norm(a) for a in answers]
    lines = {norm(l) for a in answers for l in a.splitlines() if l.strip()}
    good, bad = [], []
    for e in entries if isinstance(entries, list) else [entries]:
        what = str(e.get("what", "")).strip() if isinstance(e, dict) else ""
        quote = str(e.get("quote", "")).strip() if isinstance(e, dict) else ""
        q = norm(quote)
        if not what:
            bad.append({"what": what, "quote": quote, "why": "what"})
        elif q and (q in lines or (len(q) >= 12 and any(q in a for a in said))):
            good.append({"what": what, "quote": quote})
        else:
            bad.append({"what": what, "quote": quote, "why": "quote"})
    if good:
        path = Path(pl["upward"])
        have = load(path, [])
        have = [h for h in have if isinstance(h, dict)] if isinstance(have, list) else []
        known = [norm(h.get("quote", "")) for h in have]
        new = []
        for g in good:
            q = norm(g["quote"])
            if any(q in k or k in q for k in known if k):
                continue
            new.append(g)
            known.append(q)
        if new:
            save(path, have + new)
            print(f"round after: {len(new)} upward entr{'y' if len(new) == 1 else 'ies'} for the product's owner, in {path}",
                  file=sys.stderr)
    return bad


# ---------------------------------------------------------------------------------------------
# The tests (rc.23 S6), a place upstream of an order: the answer logs, the examples, the ids.

def load_yaml(path):
    import yaml
    try:
        return yaml.safe_load(open(path, encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None


def rules_of(text):
    """The rules of a requirements file's text by id; None when it does not parse."""
    import yaml
    try:
        doc = yaml.safe_load(text or "") or {}
    except yaml.YAMLError:
        return None
    return {str(r.get("id")): r for r in (doc.get("rules") or []) if isinstance(r, dict)} if isinstance(doc, dict) else {}


def examples_of(feats):
    """Every browser-checked example of the features (not deferred, not of a rule checked by
    review), as tests.py reads them: {example id: (feature, its `then`)}."""
    out = {}
    for f in feats:
        doc = load_yaml(f"docs/requirements/{f}.yaml")
        if not isinstance(doc, dict) or doc.get("status") == "deferred":
            continue
        for r in doc.get("rules") or []:
            if isinstance(r, dict) and r.get("verify") != "review":
                for e in r.get("examples") or []:
                    if isinstance(e, dict):
                        out.setdefault(str(e.get("id")), (f, str(e.get("then", ""))))
    return out


def rule_owners():
    """The feature of each rule: the requirements file that holds it (rc.22's tests round script)."""
    import glob
    out = {}
    for path in sorted(glob.glob("docs/requirements/*.yaml")):
        if path.endswith("questions.yaml"):
            continue
        doc = load_yaml(path)
        for r in (doc.get("rules") or []) if isinstance(doc, dict) else []:
            if isinstance(r, dict):
                out[str(r.get("id"))] = os.path.basename(path)[:-5]
    return out


MARK = re.compile(r"<!-- bdd-round (\w+) ids: (.*?) -->")


def answered_ids(pl):
    """Every id an answer in the logs was asked about (rule 6, plan 5.1): each answer's marker in
    the log names them, so the memory survives a new run, as the answers do."""
    out = set()
    for p in pl["logs"]:
        if os.path.isfile(p):
            for m in MARK.finditer(Path(p).read_text()):
                out |= {i.strip() for i in m.group(2).split(",") if i.strip()}
    return out


def named_features(asks):
    return sorted({str(i).split("/")[0] for a in asks or [] if isinstance(a, dict) for i in a.get("ids") or [] if "/" in str(i)})


def logs_for(asks):
    """The logs an answer goes into (rc.22's answer recorder): the architect's for a question of the
    architect, else the owner's log of each feature its ids name, or of every feature of the order."""
    logs = set()
    foundation = PLACE == "deliver" and order_doc()["kind"] == "foundation"
    for a in asks or []:
        if not isinstance(a, dict):
            continue
        if a.get("role") == "architect" or foundation:
            logs.add(ARCH_LOG)
        else:
            logs |= {f"docs/requirements/{f}.owner.md" for f in (named_features([a]) or features())}
    return sorted(logs) or [ARCH_LOG if foundation or not features() else f"docs/requirements/{features()[0]}.owner.md"]


def amend_set(asks):
    """The amend turn's write-set (plan 2.3): the requirements of the features the answer is about. In
    the delivery also the architecture's files of the order when the architect was asked, the sprint is
    a foundation or an id asked about is a decision; unseal.yaml (an answer that opens a sealed file);
    and tests/changes.md, for the `requirements:` line amend.py check writes (a repair meets it)."""
    reqs = [f"docs/requirements/{f}.yaml" for f in (named_features(asks) or features())]
    if PLACE != "deliver":
        return reqs
    arch = order_doc()["kind"] == "foundation" or any(
        isinstance(a, dict) and (a.get("role") == "architect" or any("/" not in str(i) for i in a.get("ids") or []))
        for a in asks or [])
    hashed = [str(f.get("path")) for f in order_doc().get("files") or [] if isinstance(f, dict) and "sha256" in f]
    archs = [p for p in hashed if p.startswith("docs/architecture/")] + ["docs/architecture/interview/unseal.yaml"] if arch else []
    return reqs + archs + ["tests/changes.md"]


def record_order_answer(key, questions, answer, asks):
    """The answer, word for word, into each log it is about, once by its key, the ids asked about in
    its marker (plan 5.1); the run's copy first, then the log (rc.22's answer recorder). Returns the logs."""
    ids = sorted({str(i) for a in asks or [] if isinstance(a, dict) for i in a.get("ids") or []})
    out = []
    for log in logs_for(asks):
        copy = state_dir() / "logs" / log
        body = copy.read_text() if copy.is_file() else Path(log).read_text() if os.path.isfile(log) else \
            (ARCH_HEADER if log == ARCH_LOG else OWNER_HEADER)
        feat = log.split("/")[-1][:-len(".owner.md")]
        mine = [i for i in ids if i.split("/")[0] == feat] or ids
        if f"<!-- bdd-round {key} " not in body:
            n = max([int(x) for x in re.findall(r"^## Round (\d+)\s*$", body, re.M)] or [0]) + 1
            body += (f"\n## Round {n}\n\n<!-- bdd-round {key} ids: {', '.join(mine)} -->\n\n### Asked\n\n{questions}\n\n"
                     f"### Answered\n\n{answer}\n")
            print(f"round pick: the answer recorded as round {n} of {log}", file=sys.stderr)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(body)
        Path(log).parent.mkdir(parents=True, exist_ok=True)
        Path(log).write_text(body)
        out.append(log)
    return out


def mutant_back():
    """What a mutation step stopped by force left in the checkout, put back (mutate.py restore, from
    the journal in the git folder; plan 2.1, pick). Returns the paths the journal named."""
    j = Path(git("rev-parse", "--git-dir").strip()) / "bdd-mutation.json"
    if not j.is_file():
        return []
    noted = load(j, {})
    paths = sorted(set(noted.get("paths") or []) | set(noted.get("created") or [])) if isinstance(noted, dict) else []
    p = subprocess.run([sys.executable, "-B", str(G / "mutate.py"), "restore"], capture_output=True, text=True)
    if p.returncode:
        stop("pick", "mutate.py restore: a mutant left in the checkout cannot be put back: " + (p.stdout + p.stderr).strip()[-600:])
    print(f"round pick: a stopped mutant put back: {', '.join(paths) or 'the files its journal named'}", file=sys.stderr)
    return paths


def asked_only(turn):
    """The amend turn's second gate (plan 2.3, E7): only the rules asked about changed, or rules that
    are new. An example asked about (`home/R7.a`) opens its rule (`home/R7`)."""
    asked = {re.sub(r"\.[a-z]+$", "", str(i)) for a in turn.get("asks") or [] if isinstance(a, dict) for i in a.get("ids") or []}
    if not asked:
        return True, "no ids were asked about: not checked"
    changed, new = set(), set()
    for f in features():
        path = f"docs/requirements/{f}.yaml"
        old = rules_of(git("show", f"HEAD:{path}", check=False))
        now = rules_of(Path(path).read_text() if os.path.isfile(path) else "")
        if old is None or now is None:
            continue  # a file that does not parse: amend.py check says so
        for i in set(old) | set(now):
            if old.get(i) != now.get(i):
                (changed if i in old else new).add(f"{f}/{i}")
    extra = sorted(changed - asked)
    if extra:
        return False, (f"the answer's turn changed ids nobody asked about: {', '.join(extra)} "
                       f"(asked about: {', '.join(sorted(asked))})")
    return True, f"only ids asked about changed, or new ones: {', '.join(sorted(changed | new)) or 'none'}"


# ---------------------------------------------------------------------------------------------
# The delivery (rc.23 S7): what start.ts, brief.ts and writer.ts did, and what git says of answers.

FIXED_DOCS = {"foundation": ["architecture-format.md", "tests-format.md"],
              "coding": ["requirements-format.md", "architecture-format.md", "tests-format.md"]}


def commits_since_round():
    """(sha, subject) of every commit since the last `code: round` or `tests: the answer's tests`
    commit, newest first (read from git, rule 4: an iteration that dies before decide loses nothing)."""
    out = []
    for line in git("log", "--format=%H%x1f%s", "HEAD").splitlines():
        sha, _, subj = line.partition("\x1f")
        if subj.startswith(("code: round", "tests: the answer's tests")):
            break
        out.append((sha, subj))
    return out


def ids_changed_by(sha):
    """The ids a commit changed: `<feature>/<rule id>` of the requirements, the decision ids of the
    architecture (as amend.py's reopened ids are written)."""
    import yaml
    out = set()
    for f in git("diff-tree", "--no-commit-id", "--name-only", "-r", sha, check=False).split():
        if f.startswith("docs/requirements/") and f.count("/") == 2 and f.endswith(".yaml") and not f.endswith("questions.yaml"):
            key, field = os.path.basename(f)[:-5], "rules"
        elif f.startswith("docs/architecture/") and f.endswith(".yaml"):
            key, field = None, "decisions"
        else:
            continue
        docs = []
        for ref in (f"{sha}^", sha):
            try:
                d = yaml.safe_load(git("show", f"{ref}:{f}", check=False) or "") or {}
            except yaml.YAMLError:
                d = {}
            docs.append({str(x.get("id")): x for x in (d.get(field) or []) if isinstance(x, dict)} if isinstance(d, dict) else {})
        old, new = docs
        for i in set(old) | set(new):
            if old.get(i) != new.get(i):
                out.add(f"{key}/{i}" if key else i)
    return out


def tested_rules():
    """The rules a committed test checks (its title names `@R7.a`): R7."""
    rules = set()
    for f in git("ls-files", "-z", "--", "tests").split("\0"):
        if f and os.path.isfile(f) and f.endswith((".ts", ".js", ".mjs")):
            rules |= set(re.findall(r"@(R\d+)\.[a-z0-9]+", Path(f).read_text(errors="replace")))
    return rules


def tests_due():
    """The rules whose tests a `tests` turn rewrites (plan 2.2): an answer's commit since the last code
    round changed them, a committed test checks one of their examples, and no `tests: the answer's
    tests` commit followed (read from git)."""
    if order_doc()["kind"] != "coding":
        return []
    changed = set()
    for sha, subj in commits_since_round():
        if subj.startswith("clarification:"):
            changed |= {i for i in ids_changed_by(sha) if "/" in i}
    tested = tested_rules()
    return sorted(i for i in changed if i.split("/")[-1] in tested)


def answer_logs():
    """The answer logs the answers' commits since the last round changed (read from git: a tests turn
    in a new run still names them)."""
    logs = set()
    for sha, subj in commits_since_round():
        if subj.startswith("clarification:"):
            logs |= {f for f in git("diff-tree", "--no-commit-id", "--name-only", "-r", sha, check=False).split()
                     if f.endswith(".owner.md")}
    return sorted(logs)


def pending_reopened(st):
    """The ids an answer changed that no review has read yet (amend.py check --keep, as rc.22)."""
    v = load(st / "reopened.json", [])
    return [str(i) for i in v] if isinstance(v, list) else []


def left_text(report, validation, reopened, logged, tests_failed=None):
    """What the last round left, for again.md (brief.ts's `left`, word for word); and, new (Fable's S7
    check, F6), the tests turn's rewrite that failed its checks twice and is left uncommitted."""
    parts = []
    if validation:
        parts.append(f"- The pack's validation failed at the last head; its output is `{validation}`. A round whose "
                     "validation fails has no review, so it is the first thing to fix.")
    if report:
        parts.append(f"- The last review's report is `{report}`: its open findings for the writer are yours to fix or "
                     "decline. Its notes and its list of what is checked elsewhere are not work for you.")
    if reopened and logged:
        parts.append(f"- A person answered a question this delivery asked; the answer is in {', '.join(f'`{l}`' for l in logged)}, "
                     f"word for word, and has been applied to the order's files. It changed {', '.join(reopened)}: build to their "
                     "text as it now stands.")
    elif reopened:
        parts.append(f"- An answer earlier in this delivery changed {', '.join(reopened)}, and no review has read them since: "
                     "build to their text as it now stands.")
    elif logged:
        parts.append(f"- A person answered a question this delivery asked; the answer is in {', '.join(f'`{l}`' for l in logged)}, "
                     "word for word. It changed no id of the order; where it settles a finding, it is settled.")
    if tests_failed:
        due, where = tests_failed
        parts.append(f"- An answer changed rules the tests check ({', '.join(due)}), and the step that rewrites those tests "
                     f"failed its checks twice; what the checks said is `{where}`. Its changes under `tests/` are in the "
                     "checkout, not committed: finish them as the tests format says (\"After the code\"), each changed test "
                     "with its line in `tests/changes.md`.")
    return "\n".join(parts) if parts else "- Nothing: the last round left no finding and no failing validation."


def brief_values(c, n, folder, reopened):
    """first.md's and again.md's values, filled as brief.ts filled them."""
    kind = order_doc()["kind"]
    pack = str(PACK)
    if not inp("repo"):
        stop("pick", "no repository to commit to (the input repo)")
    return {"task": (PACK / ".shared" / "tasks" / f"{kind}.md").read_text().strip(), "order": inp("order") or ORDER,
            "pack": pack, "docs": ", ".join(f"`{pack}/.shared/docs/{d}`" for d in FIXED_DOCS[kind]),
            "engineering": f"{pack}/.shared/docs/engineering.md", "repo": inp("repo"), "writer": str(folder / "writer.json"),
            "threads": str(artifacts() / "threads.json"), "round": str(n),
            "left": left_text(c["report"], c["validation_red"], reopened, c["last_logged"],
                              (tests_due(), str(state_dir() / "gate-tests.txt")) if c["tests_fails"] >= 2 else None)}


def pick_order(pl, st, c, prev, ask, answer):
    """pick in a place upstream of an order (the tests, the delivery): an answer is an amend turn,
    logged at once into the logs it is about; an amendment whose check failed once is the same turn
    again; in the delivery, the tests an answer invalidated are a tests turn; every other turn is an
    author turn. The checkout is held to HEAD before the first turn (rc.22's writer contract, `before`),
    and to what the pack recorded after."""
    restored = mutant_back()
    base = load(st / "base.json", None)
    head = git("rev-parse", "HEAD").strip()
    protected = {p for p, _ in pl["protected"]}
    deliver = PLACE == "deliver"
    if base is None:
        # The loop's first turn: the pack committed everything before it (the order, frozen), so a
        # path that differs from HEAD outside tests/ (in the delivery: any path) is not this run's.
        stray = [p for p in differs({"head": head, "paths": {}}) if deliver or not match(p, own())]
        if stray:
            stop("pick", f"the checkout differs from HEAD{'' if deliver else ' outside ' + ' '.join(own())} before the first writer, at "
                         f"{', '.join(stray)}: the pack commits everything before a writer, so this is the pack's fault or "
                         + ("a change made by hand, or what an earlier run's writer left uncommitted (a new run does not "
                            "take it over). " if deliver else "a change made by hand, and not the writer's. ") + "Put each back (a file git tracks: \"git checkout HEAD "
                         "-- <path>\", which unstages it too; a file it does not track: remove it), then resume. An answer log among "
                         "them holds an answer of the owner that no commit carries: copy it aside first.")
        keep_copies(pl)
    else:
        for p, copy in pl["protected"]:
            if put_back(p, copy):
                print(f"round pick: {p} was changed by someone else than the workflow; putting it back", file=sys.stderr)

    key, logged_to, pending = "", [], c.get("amend")
    if prev.strip():
        if not (isinstance(ask, dict) and isinstance(ask.get("text"), str)):
            stop("pick", f"the wait's answer is not as Archon gives it: {prev[:200]}")
        if not answer.strip():
            stop("pick", "the answer given to the wait is empty: nothing to record or apply. A resume reads the "
                         "same answer, so this run cannot go on: start a fresh run with --supersedes.")
        key = hashlib.sha1(f"{run_id()}\n{c['answers']}\n{c['questions']}\n{answer}".encode()).hexdigest()[:12]
        logged_to = record_order_answer(key, c["questions"], answer, c["asks"])
        pending = {"key": key, "asks": c["asks"], "questions": c["questions"], "answer": answer, "logs": logged_to,
                   "fails": 0, "gate": "", "reask": c.get("reask")}
    kind, due = ("amend" if pending else "author"), []
    if deliver and not pending:
        # A tests turn (plan 2.2, E52): one this run recorded is that turn again; else git says one is due.
        due = tests_due()
        if recorded(turn_marker("tests", c["kinds"].get("tests", 0) + 1)) or (due and c["tests_fails"] < 2 and not c["tests_done"]):
            kind = "tests"
    k = c["kinds"].get(kind, 0) + 1
    n = c["author_n"] + (1 if kind == "author" else 0)
    marker = turn_marker(kind, k)
    resumed = recorded(marker)
    last = str(load(st / "turn.json", {}).get("marker") or "")
    if resumed and deliver and kind == "author" and (last == marker or last.startswith(marker + " again")) \
            and load(st / "reply.json", {}).get("machine"):
        # A machine failure was reported: mended, the turn is written again (rc.22's resume; S7 check, F2).
        # The attempt has a marker of its own, not recorded until its commit: a writer of it that commits
        # and dies is taken back by the next pick, as any unrecorded turn's.
        resumed = False
        marker = f"{marker} again{1 + sum(m.startswith(marker + ' again') for m in markers())}"
    writer = "none" if resumed else pl["writer"][kind]
    if base is not None:
        # What the pack last recorded; an amend turn resumed before its commit finds its own work too.
        allowed = own() + (amend_set(pending["asks"]) + [ORDER, FROZEN] if kind == "amend" else [])
        if deliver:
            # The delivery's author and tests turns may leave any path the code writer may write (a turn
            # stopped before its commit, a mutation step's commit); what is held is not (2.3).
            stray = [p for p in differs(base) if code_held(p) and not match(p, allowed) and p not in protected]
        else:
            stray = [p for p in differs(base) if not match(p, allowed) and p not in protected]
        if stray:
            stop("pick", f"the checkout differs from what the pack recorded at {', '.join(stray)}, outside this "
                         "place's own files. Put each back, then resume: a file git tracks with \"git checkout HEAD -- "
                         "<path>\", a file it does not track by removing it. Either the last turn stopped on the "
                         "path and it is still there, or the checkout was changed between two turns.")
    given = {"gate": c["gate_output"], "review": c["review"]}
    values = {**common_values(), **given}
    if kind == "amend":
        # Text 33: what the check said of a first attempt, when this is the second.
        given = {"gate": pending["gate"] or "nothing: the check refused no attempt before this one.", "review": ""}
        values = {**common_values(), **given, "logged": compact(pending["logs"]), "questions": pending["questions"],
                  "answer": pending["answer"]}
    folder, reopened = st / f"round-{n}", pending_reopened(st)
    if deliver:
        folder.mkdir(parents=True, exist_ok=True)
        if kind == "author":
            values = {**common_values(), **brief_values(c, n, folder, reopened)}
            given = {"report": c["report"], "report_json": c["report_json"], "validation": c["validation_red"],
                     "verdict": c["verdict"], "reopened": reopened, "logged": c["last_logged"]}
        elif kind == "tests":
            # Text 35: the rules the answers changed that a committed test checks; what the checks said of a
            # first attempt, when this is the second.
            values = {**common_values(), "reopened": ", ".join(due), "logged": compact(answer_logs() or c["last_logged"]),
                      "gate": c["gate_output"] if c["tests_fails"] else "nothing: the checks refused no attempt before this one."}
            given = {"gate": values["gate"], "reopened": due}
        else:
            values["order"] = inp("order") or ORDER
    # The answer's text is `<place>.amend.md` (plan 7.1), written on `apply`; the delivery's tests turn
    # `deliver.tests.md`; its code turn `first.md` in round 1, `again.md` after (brief.ts).
    name = {"amend": "amend", "tests": "tests"}.get(kind, writer)
    if deliver and kind == "author":
        name = "first" if n == 1 else "again"
    text = f"{pl['texts']}.{name}.md" if name not in ("first", "again") else f"{name}.md"
    prompt = render(text, values) if writer != "none" else ""
    if deliver and kind == "author" and prompt:
        (folder / "work.md").write_text(prompt)
    start = tree()
    save(st / "start.json", start)
    save(st / "base.json", start)
    turn = {"kind": kind, "writer": writer, "n": n, "k": k, "key": pending["key"] if pending else "", "marker": marker,
            "resumed": resumed, "answer": pending["answer"] if pending else "", "questions": pending["questions"] if pending else "",
            "asks": pending["asks"] if pending else [], "logs": pending["logs"] if pending else [],
            "fails": pending["fails"] if pending else 0, "reask": pending.get("reask") if pending else None,
            "head": start["head"], "given": given, "verdict": c["verdict"], "restored": restored,
            "dir": str(folder) if deliver else "", "writer_json": str(folder / "writer.json") if deliver else "",
            "reopened": reopened if deliver and kind == "author" else [], "due": due}
    save(st / "turn.json", turn)
    (st / "took.json").unlink(missing_ok=True)  # the note of a writer's commits taken back is this turn's
    if resumed:
        print(f"round pick: {kind}{k} was recorded before the stop: not written again", file=sys.stderr)
    # The answer reaches the sprint ticket with the amendment's own save (`amend`, which keeps the
    # ticket complete), as in rc.22; save_answer (an interview's checkpoint) does not run here.
    okind = order_doc()["kind"] if deliver else ""
    print(json.dumps({"kind": kind, "writer": writer, "n": n, "k": k, "key": turn["key"], "logged": False, "logs": "",
                      "prompt": prompt, **delivery_fields(
                          order_kind=okind if kind == "author" else "", order=(inp("order") or ORDER) if deliver else "",
                          dir=str(folder) if deliver else "",
                          task=str(PACK / ".shared" / "tasks" / f"{okind}.md") if deliver else "",
                          reopened=compact(reopened) if deliver else "", threads_open=int(c["threads_open"] or 0))},
                     ensure_ascii=False))


def delivery_fields(**kw):
    """pick's fields for the delivery's nodes (S7's rewiring): empty in every other place."""
    out = {"order_kind": "", "order": "", "dir": "", "task": "", "reopened": "", "threads_open": 0}
    out.update(kw)
    return out


def code_held(p):
    """A path the code writer may not change (plan 2.3, the stand's set): anything under docs/ (the
    order and its files, the answer logs, the pack's records), every path the order lists with a hash,
    and every sealed file the record at HEAD holds that the order does not unseal."""
    if p.startswith("docs/"):
        return True
    if "hashed" not in HELD:
        HELD["hashed"] = {str(f.get("path")) for f in order_doc().get("files") or [] if isinstance(f, dict) and "sha256" in f}
    if p in HELD["hashed"]:
        return True
    if "record" not in HELD:
        rec = jload_text(git("show", f"HEAD:{FROZEN}", check=False)) or {}
        unsealed = {str(f.get("path")) for f in order_doc().get("files") or [] if isinstance(f, dict) and "unseal" in f}
        HELD["record"] = {str(k) for k in (rec if isinstance(rec, dict) else {})} - unsealed
    return p in HELD["record"]


HELD = {}


def pick():
    pl = place()
    st = state_dir()
    c = carry()
    # An iteration that runs again after its decision was kept (the run died between decide and the
    # engine's record of it) is that turn again, not the next: the carry goes back to before it.
    last = jenv("PREV_DECIDE")
    last_turn = last.get("turn", "") if isinstance(last, dict) else ""
    if c["decided"] and c["decided"] != last_turn and c.get("before") is not None:
        print(f"round pick: {c['decided']} was decided, and the engine has no record of it: deciding it again",
              file=sys.stderr)
        c = {**CARRY0, **c["before"]}
        save(st / "carry.json", c)
    prev = os.environ.get("PREV_ASK", "")
    ask = jenv("PREV_ASK")
    answer = ask.get("text", "") if isinstance(ask, dict) else ""
    # A turn stopped before its record whose writer committed: taken back first, so this pick meets
    # what any stopped writer leaves, uncommitted work in the files.
    old = load(st / "turn.json", None)
    if isinstance(old, dict) and old.get("head") and not old.get("resumed") and not recorded(old.get("marker", "")):
        take_back(old["head"], "pick")
    if pl.get("upstream") == "order":
        return pick_order(pl, st, c, prev, ask, answer)

    # The log as the workflow wrote it: an agent's change, or a log the workflow did not write,
    # is undone before anything reads it (rc.22's `record`).
    log, copy = pl["log"], artifacts() / pl["log_copy"]
    if copy.is_file():
        if not os.path.isfile(log) or Path(log).read_bytes() != copy.read_bytes():
            print(f"round pick: {log} was changed by someone else than the workflow; putting it back", file=sys.stderr)
            Path(log).parent.mkdir(parents=True, exist_ok=True)
            Path(log).write_bytes(copy.read_bytes())
    elif os.path.isfile(log):
        print(f"round pick: a log appeared at {log} that the workflow did not write; removing it", file=sys.stderr)
        os.remove(log)

    # The checkout as the pack left it: a path that differs from what the pack last recorded,
    # outside the place's own files, is not this turn's to take (a path the last turn stopped on
    # is still there, or the checkout changed between the iterations).
    base = load(st / "base.json", None)
    if base is not None:
        protected = {p for p, _ in pl["protected"]} | ({pl["upward"]} if pl.get("upward") else set())
        stray = [p for p in differs(base) if not match(p, own()) and p not in protected]
        if stray:
            stop("pick", f"the checkout differs from what the pack recorded at {', '.join(stray)}, outside this "
                         "place's own files. Put each back, then resume: a file git tracks with \"git checkout HEAD -- "
                         "<path>\", a file it does not track by removing it. Either the last turn stopped on the "
                         "path and it is still there, or the checkout was changed between two turns.")

    key, logged = "", False
    if prev.strip():
        if not (isinstance(ask, dict) and isinstance(ask.get("text"), str)):
            stop("pick", f"the wait's answer is not as Archon gives it: {prev[:200]}")
        if not answer.strip():
            stop("pick", "the answer given to the wait is empty: nothing to record or apply. A resume reads the "
                         "same answer, so this run cannot go on: start a fresh run with --supersedes; the "
                         "interview continues from what the ticket holds.")
        key = hashlib.sha1(f"{run_id()}\n{c['answers']}\n{c['questions']}\n{answer}".encode()).hexdigest()[:12]
        record_answer(pl, key, c["questions"], answer)
        logged = True

    # A place whose first turn writes nothing (the source loop's first look) has it while no turn of
    # this run is decided. In the product interview the owner's answer `approve` (any case, with a
    # full stop or without, and nothing else) is a turn with no writer: the list as saved is checked.
    # Every other turn is an author turn.
    if pl.get("approve") and key and re.fullmatch(r"approve\.?", answer.strip(), re.I):
        kind = "none"
    else:
        kind = pl["first"] if pl.get("first") and not c["kinds"] else "author"
    k = c["kinds"].get(kind, 0) + 1
    n = c["author_n"] + (1 if kind == "author" else 0)
    marker = turn_marker(kind, k)
    resumed = marker in markers()
    writer = "none" if resumed else pl["writer"].get(kind, "none")
    given = {"gate": c["gate_output"], "review": c["review"]}
    if base is None:  # the loop's first turn: a resumed pick must not take a writer's file for the workflow's
        keep_copies(pl)
    if pl.get("first"):
        # The source's correction is told what the checks said only when they refused the last one
        # (text 29: "When this is a second attempt, the checks refused the first").
        given["gate"] = c["gate_output"] if c["verdict"] == "fail" else "nothing: the checks refused no correction before this one."
        if not (st / "marked.json").is_file():
            # The examples marked on_reference before any correction: one that loses its mark must
            # have its ground recorded (table_source, "marks").
            save(st / "marked.json", sorted(marked_ids(inp("feature"))[0] or []))
    prompt = ""
    if writer != "none":
        prompt = render(f"{pl['texts']}.{writer}.md", {**common_values(), **given, "answer": answer})
    start = tree()
    save(st / "start.json", start)
    save(st / "base.json", start)
    turn = {"kind": kind, "writer": writer, "n": n, "k": k, "key": key, "marker": marker, "resumed": resumed,
            "answer": answer, "questions": c["questions"] if key else "", "head": start["head"], "given": given}
    save(st / "turn.json", turn)
    (st / "took.json").unlink(missing_ok=True)  # the note of a writer's commits taken back is this turn's
    if resumed:
        print(f"round pick: {kind}{k} was recorded before the stop: not written again", file=sys.stderr)
    print(json.dumps({"kind": kind, "writer": writer, "n": n, "k": k, "key": key, "logged": logged,
                      "logs": log if logged else "", "prompt": prompt, **delivery_fields()}, ensure_ascii=False))


def after():
    pl = place()
    st = state_dir()
    turn = load(st / "turn.json", None)
    if turn is None:
        stop("after", "no turn.json: pick did not run in this iteration")
    raw = os.environ.get("THIS_WRITE", "").strip() or os.environ.get("THIS_APPLY", "").strip()
    reply = jenv("THIS_WRITE") or jenv("THIS_APPLY") or {}
    if turn["resumed"]:  # its reply was kept when it was written
        print(json.dumps({"ok": True, "changed": [], "put_back": [], "note": "resumed: the turn was recorded before the stop",
                          "answers": load(st / "reply.json", {}).get("answers_path", "")}))
        return
    # A writer's own commits, taken back before anything reads the turn (put_back, differs, the gates, commit).
    # Kept for the turn, so `after` run again says what it said the first time (the twice rule, E1).
    took = take_back(turn["head"], "after") if turn["writer"] != "none" else ""
    if took:
        save(st / "took.json", {"note": took})
    else:
        took = load(st / "took.json", {}).get("note", "")
    if PLACE == "deliver" and turn["kind"] == "author":
        return after_code(pl, st, turn, took)
    if turn["writer"] != "none":
        lacks = [f for f in pl["used"].get(turn["kind"], []) if not isinstance(reply, dict) or f not in reply]
        if lacks:
            stop("after", f"the writer's reply lacks {', '.join(lacks)}: {raw[:300]!r}; nothing of the turn "
                          "is recorded. Resume: the turn is written again")
    reply = {f: reply.get(f) for f in REPLY_FIELDS if f in reply} if isinstance(reply, dict) else {}
    # A field this place and kind do not use, filled: left out of what is kept, named in the note.
    used = set(pl["used"].get(turn["kind"], []))
    extra = sorted(f for f, v in reply.items() if f not in used and v not in (None, "", [], False))
    kept = {f: v for f, v in reply.items() if f in used}
    save(st / "reply.json", kept)

    back = [p for p, copy in pl["protected"] if put_back(p, copy, turn["head"])]
    for p in back:
        print(f"round after: {p} is not the writer's; put back", file=sys.stderr)
    changed = differs(load(st / "start.json", tree()))
    left = lint_config() if pl["lint_left"] else set()
    # A protected input is the writer's to leave alone, not a stop (plan 2.3): it was put back above,
    # also when the writer's own commit holds it (its content is the copy's again).
    protected = {p for p, _ in pl["protected"]}
    # The write-set by kind (plan 2.3): an amend turn writes the requirements of the features the
    # answer is about, and never tests/.
    ws = amend_set(turn["asks"]) if turn["kind"] == "amend" else ["tests/"] if turn["kind"] == "tests" else own()
    outside = [p for p in changed if not match(p, ws) and p not in left and p not in protected]
    if outside:
        moved = git("rev-parse", "HEAD").strip() != turn["head"]
        stop("after", f"the {turn['kind']} writer changed paths outside its write-set: {', '.join(outside)}; nothing "
                      "of the turn is recorded. "
                      + (f"The writer also committed: first `git reset --soft {turn['head']}`. " if moved else "")
                      + "Put each back as it was when the turn began (a file git tracks: "
                      "\"git checkout HEAD -- <path>\"; a new file: remove it), then resume: the turn is written again.")
    if pl.get("upward"):
        save(st / "upward.json", {"refused": upward(pl, kept.get("upward") or [])})
    if pl.get("upstream") == "order" and turn["kind"] == "author":
        tests_writer_did(turn, kept)
    note = "; ".join(x for x in (took, f"the reply filled fields this turn does not use, left out: {', '.join(extra)}" if extra else "") if x)
    print(json.dumps({"ok": True, "changed": changed, "put_back": back, "note": note, "answers": ""}, ensure_ascii=False))


def writer_file(path):
    """The code writer's file (first.md, again.md; writer.ts's reading): its answers to the last
    report's findings, its conflicts, its machine failures. Absent reads as three empty lists; a file
    that is not the agreed shape stops the run, since the round cannot tell an answer from noise."""
    if not os.path.isfile(path):
        return [], [], []
    try:
        doc = json.load(open(path))
    except ValueError as e:
        stop("after", f"{path} is no JSON ({e}); nothing of the turn is recorded. Resume: the turn is written again")
    doc = doc if isinstance(doc, dict) else {}
    answers, conflicts, machine = (doc.get(k) if isinstance(doc.get(k), list) else [] for k in ("answers", "conflicts", "machine"))

    def text(v):
        return isinstance(v, str) and v.strip() != ""
    for a in answers:
        if not (isinstance(a, dict) and text(a.get("finding")) and a.get("answer") in ("fixed", "declined") and text(a.get("evidence"))):
            stop("after", f"{path}: an answer is {{ finding, answer: fixed|declined, evidence }}, not {compact(a)}; nothing of the "
                          "turn is recorded. Resume: the turn is written again")
    for x in conflicts:
        if not (isinstance(x, dict) and isinstance(x.get("ids"), list) and x["ids"] and all(text(i) for i in x["ids"])
                and text(x.get("why"))):
            stop("after", f"{path}: a conflict is {{ ids: [...], why }}, not {compact(x)}; nothing of the turn is recorded. "
                          "Resume: the turn is written again")
    if not all(text(m) for m in machine):
        stop("after", f"{path}: machine is a list of sentences; nothing of the turn is recorded. Resume: the turn is written again")
    return answers, conflicts, machine


def after_code(pl, st, turn, took=""):
    """The code writer's turn (S7): its write-set (2.3: a changed path under docs/ or a sealed file the
    order does not unseal stops the run, naming the paths, before anything is committed), and what it
    handed back (writer.ts): the answers for the reviewer, every open finding for the writer the last
    report left given one (an unanswered one declined with no evidence), its conflicts and its
    machine failures, kept for decide."""
    changed = differs(load(st / "start.json", tree()))
    held = [p for p in changed if code_held(p)]
    if held:
        moved = git("rev-parse", "HEAD").strip() != turn["head"]
        stop("after", f"the code writer changed paths outside its write-set: {', '.join(held)}; nothing of the turn is "
                      "recorded. " + (f"The writer also committed: first `git reset --soft {turn['head']}`. " if moved else "")
                      + "Put each back as it was when the turn began (a file git tracks: \"git checkout HEAD -- <path>\"; a new "
                      "file: remove it), then resume: the turn is written again.")
    answers, conflicts, machine = writer_file(turn["writer_json"])
    code = jenv("THIS_CODE")
    summary = str(code.get("summary") or "") if isinstance(code, dict) else ""
    c = carry()
    report = jload_text(Path(c["report_json"]).read_text()) if c["report_json"] and os.path.isfile(c["report_json"]) else None
    open_ids = [str(f.get("id")) for f in (report or {}).get("findings") or [] if isinstance(f, dict) and f.get("for") == "writer"] \
        if isinstance(report, dict) else []
    given = {str(a["finding"]) for a in answers}
    unanswered = [{"finding": i, "answer": "declined", "evidence": "No evidence given: the writer did not answer this finding."}
                  for i in open_ids if i not in given]
    path = ""
    if answers or unanswered:
        path = str(Path(turn["dir"]) / "answers.md")
        lines = [f"- **{a['finding']}**: {a['answer']}. {a['evidence'].strip()}" for a in answers + unanswered]
        Path(path).write_text("# The writer's answers to the last report\n\n" + "\n".join(lines) + "\n")
    save(st / "reply.json", {"answers": answers, "conflicts": conflicts, "machine": machine, "summary": summary,
                             "answered": bool(answers), "unanswered": [a["finding"] for a in unanswered], "answers_path": path})
    print(json.dumps({"ok": True, "changed": changed, "put_back": [], "note": took, "answers": path}, ensure_ascii=False))


def tests_writer_did(turn, reply):
    """The tests writer's turn holds (plan S6): its `unchecked` names browser-checked examples of the
    sprint's features (A4), and it did its work, one of rc.22's four cases (its writer contract, `after`): a
    change under tests/ (against HEAD, or since the last author turn's commit, so a writer that
    committed by itself still changed the tests); a turn after an answer; from turn 2, the last
    gates passed and every finding of kind `test` of the last review is declined with a reason; in
    turn 1, a sprint with no browser-checked example. A failure stops the run, nothing recorded."""
    feats = features()
    examples = examples_of(feats)
    again = "; nothing of the turn is recorded. Resume: the turn is written again"
    bad = [str(u.get("example_id", "")) if isinstance(u, dict) else str(u) for u in reply.get("unchecked") or []
           if not isinstance(u, dict) or example_id(u) not in examples]
    if bad:
        stop("after", f"the writer's `unchecked` names {', '.join(bad)}, which is no browser-checked example of this sprint's "
                      f"features ({', '.join(feats)}){again}")
    c = carry()
    since = c["last_head"] or inp("base")
    if git("status", "--porcelain", "--untracked-files=all", "--", "tests").strip() or \
            (since and git("diff", "--name-only", since, "--", "tests", check=False).strip()):
        return
    if c["asked"]:
        return
    if turn["n"] == 1:
        if not examples:
            return
        stop("after", "round 1 and the writer changed nothing under tests/, while the sprint's features have browser-checked "
                      f"examples to test{again}")
    if c["verdict"] != "pass":
        stop("after", "the writer changed nothing under tests/, and the last round's gates failed: what they report is the "
                      f"writer's to fix{again}")
    review = jload_text(c["review"])
    declined = {str(r.get("id")) for r in reply.get("replies") or []
                if isinstance(r, dict) and r.get("done") == "declined" and str(r.get("why") or "").strip()}
    missing = [str(f.get("id")) for f in (review.get("findings") or [] if isinstance(review, dict) else [])
               if isinstance(f, dict) and f.get("kind") == "test" and str(f.get("id")) not in declined]
    if missing:
        stop("after", f"the writer changed nothing under tests/ and did not decline, with a reason, the findings "
                      f"{', '.join(missing)}{again}")


def example_id(u):
    """An `unchecked` entry's example id as the requirements write it (`R3.a`): a feature prefix the
    writer added (`home/R3.a`) is dropped (Fable's S6 check, F3)."""
    return str(u.get("example_id", "")).split("/")[-1] if isinstance(u, dict) else ""


def jload_text(text):
    try:
        return json.loads(text or "")
    except ValueError:
        return None


# ---------------------------------------------------------------------------------------------
# The gate tables, by place: (name, command) for the turn pick chose. Each runs in the checkout;
# exit 0 passes.

def table_architecture(turn):
    kind = inp("kind")
    py = [sys.executable, "-B"]
    t = [("architecture.py --interview", py + [str(G / "architecture.py"), "--interview"]),
         (f"launch.py form --kind {kind}", py + [str(G / "launch.py"), "form", "--kind", kind])]
    if kind == "coding":
        t.append(("order.py unsealed", py + [str(G / "order.py"), "unsealed"]))
    return t


def table_requirements(turn):
    """The feature interview's check (rc.22's `check`): the requirements gate and that the feature
    fits a sprint and its budget; and, when `after` refused an `upward` entry, one failing line for
    each (its quote is not the owner's)."""
    f = f"docs/requirements/{inp('feature')}.yaml"
    py = [sys.executable, "-B"]
    t = [("requirements.py", py + [str(G / "requirements.py"), f]),
         ("feasibility.py", py + [str(G / "feasibility.py"), f])]
    refused = load(state_dir() / "upward.json", {}).get("refused") or []
    if refused:
        log = f"docs/requirements/{inp('feature')}.owner.md"
        lines = "\n".join(
            "upward: an entry has no `what`" if r.get("why") == "what" else
            f"upward: the quote is not in the owner's log: \"{r['quote']}\", in the entry \"{r['what']}\". Copy a whole "
            f"line of an answer in {log} exactly, or leave the entry out if the owner did not decide it."
            for r in refused)
        t.append(("upward", lambda: (False, lines)))
    return t


def table_source(turn):
    """The source loop's check of a correction (rc.23 S4): the requirements gate, and that the feature
    still fits a sprint and its budget, run here where a failure has a writer (rc.22 ran feasibility.py
    first at `result`); and that every example the correction unmarked is unmarked on the words of an
    answer or a rule, word for word (look.py unmarked, on the reply `after` kept; it records each in
    the parts). The first look's turn corrects nothing and runs none."""
    if turn["kind"] != "author":
        return []
    f = inp("feature")
    req = f"docs/requirements/{f}.yaml"
    py = [sys.executable, "-B"]
    return [("requirements.py", py + [str(G / "requirements.py"), req]),
            ("feasibility.py", py + [str(G / "feasibility.py"), req]),
            ("look.py unmarked", py + [str(G / "look.py"), "unmarked", f, str(state_dir() / "reply.json")]),
            ("marks", lambda: marks_grounded(f))]


def marks_grounded(f):
    """Every example marked on_reference when the loop began that is still in the file and no longer
    marked has its ground in the parts (`- <id>: unmarked,`, which look.py unmarked writes when the
    quote holds): a mark is never lost by silence, also when a later correction names nothing. A file
    that does not parse passes here; requirements.py says so."""
    now, every = marked_ids(f)
    if now is None:
        return True, "the requirements do not parse: requirements.py says why"
    parts = Path(f"docs/requirements/{f}.parts.md")
    lines = parts.read_text().splitlines() if parts.is_file() else []
    lost = [i for i in load(state_dir() / "marked.json", []) if i in every and i not in now
            and not any(l.startswith(f"- {i}: unmarked,") for l in lines)]
    if not lost:
        return True, "every example that lost on_reference has its ground in the parts"
    return False, "\n".join(f"unmarked: {i} lost `on_reference` and no ground is recorded for it. Name it under `unmarked` "
                            "with `by` and `quote` (the words of an answer or a rule, copied exactly), or put "
                            "`on_reference: true` back." for i in lost)


def table_plan(turn):
    """The product interview's check (rc.22's `check`): the list's shape, on every turn, the owner's
    `approve` included (the list as saved)."""
    return [("plan_shape.py", [sys.executable, "-B", str(G / "plan_shape.py"), "--strict", "."])]


def table_tests(turn):
    """The tests (rc.23 S6). An author turn: rc.22's `validate.sh tests` against the sprint's base
    (the forms, tests.py static, the lint command, the reference and the red checks), whose output
    ends with one line per gate. An amend turn: rc.22's `amend.py check --stage tests` (only the
    order's files and the logs changed, the requirements' form, the frozen record written again),
    and, new, only the ids asked about changed, or ids that are new."""
    py = [sys.executable, "-B"]
    if turn["kind"] == "amend":
        return [("amend.py check", py + [str(G / "amend.py"), "check", "--kind", "coding", "--round", str(turn["n"] or 1),
                                         "--stage", "tests"]),
                ("only the ids asked about", lambda: asked_only(turn))]
    base = inp("base")
    return [(f"validate.sh tests --base {base}", ["bash", str(G / "validate.sh"), "tests", "--base", base])]


def table_deliver(turn):
    """The delivery (rc.23 S7). Its author turn has none: the commit comes first, then the block's
    `mutate` and `validate` (deliver_check.py), as rc.22's order (2.1). An amend turn: rc.22's
    `amend.py check` (the order's files and the logs, tests/changes.md's `requirements:` line, the
    kind's forms, the frozen record written again; the ids it changed kept until a review reads them)
    and only the ids asked about changed, or new ones. A tests turn (E52): `tests.py static` and the
    history, against the sprint's base."""
    py = [sys.executable, "-B"]
    if turn["kind"] == "amend":
        return [("amend.py check", py + [str(G / "amend.py"), "check", "--kind", order_doc()["kind"], "--round", str(turn["n"] or 1),
                                         "--keep", str(state_dir() / "reopened.json")]),
                ("only the ids asked about", lambda: asked_only(turn))]
    if turn["kind"] == "tests":
        base = inp("base") or str(order_doc().get("base") or "")
        env = dict(os.environ, BASE=base) if base else None
        return [("tests.py static", py + [str(G / "tests.py"), "static"]),
                ("tests.py history", (py + [str(G / "tests.py"), "history"], env))]
    return []


TABLES = {"architecture": table_architecture, "requirements": table_requirements, "source": table_source, "plan": table_plan,
          "tests": table_tests, "deliver": table_deliver}


def head_lines(name, ok, out):
    """A gate's own lines for the head (rule 5): its verdict; for a gate that ends with validate.sh's
    `== gates` block (one line per gate, rc.23 S1), the block's lines are the validation's own."""
    block = re.search(r"^== gates\n(.*?)(?=^== (?:all gates pass|a gate fails)\s*$|\Z)", out, re.M | re.S)
    if block:
        return [f"== {name}: {'pass' if ok else 'FAIL'}"] + ["   " + l for l in block.group(1).splitlines() if l.strip()]
    return [f"== {name}: pass" if ok else f"== {name}: FAIL: {(out.splitlines() or [''])[-1][:200]}"]


def gate():
    pl = place()
    st = state_dir()
    turn = load(st / "turn.json", None)
    if turn is None:
        stop("gate", "no turn.json: pick did not run in this iteration")
    table = TABLES[inp("gate") or PLACE](turn)
    results = []
    for name, cmd in table:
        if callable(cmd):
            ok, out = cmd()
            results.append((name, ok, out))
            continue
        cmd, env = cmd if isinstance(cmd, tuple) else (cmd, None)
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, env=env)
        except OSError as e:
            stop("gate", f"{name} cannot run: {e}")
        results.append((name, p.returncode == 0, (p.stdout + p.stderr).strip()))
    verdict = "pass" if all(ok for _, ok, _ in results) else "fail"
    whole = "\n\n".join(f"== {n}: {'pass' if ok else 'FAIL'}\n{o}" for n, ok, o in results)
    # An amend turn's result is kept apart: gate.txt stays the last author turn's, which the next
    # writer and the reviewer are pointed at.
    txt = {"amend": "gate-amend.txt", "tests": "gate-tests.txt"}.get(turn["kind"], "gate.txt")
    (st / txt).write_text(whole + "\n")
    if verdict == "pass":
        output = "pass"
    else:
        # Rule 5: every gate's own line first, then what the failing ones printed, within the budget.
        heads = "\n".join(l for n, ok, o in results for l in head_lines(n, ok, o))
        tails = "\n\n".join(f"== {n}\n{o}" for n, ok, o in results if not ok)
        room = max(GATE_BUDGET - len(heads) - 2, 0)
        output = heads + "\n\n" + (tails if len(tails) <= room else f"[cut: the whole is {st / txt}]\n" + tails[-room:])
    save(st / "gate.json", {"verdict": verdict, "output": output, "gates": [[n, ok] for n, ok, _ in results]})
    if pl.get("parts"):
        keep_copies(pl, refresh=True)  # look.py unmarked wrote into the parts
    record, paths = ("checkpoint" if not pl["commits"] and pl.get("saves", True) else ""), ""
    if turn["kind"] == "amend" and verdict == "pass":
        # As `reorder` follows `check` in rc.22: the order written again (revision + 1 over HEAD's),
        # so that `save` and `commit` carry the amended order and its paths.
        stage = [] if PLACE == "deliver" else ["--stage", "tests"]
        p = subprocess.run([sys.executable, "-B", str(G / "amend.py"), "order", "--round", str(turn["n"] or 1), *stage],
                           capture_output=True, text=True)
        try:
            o = json.loads(p.stdout)
        except ValueError:
            o = None
        if p.returncode or not isinstance(o, dict):
            stop("gate", "amend.py order: " + (p.stdout + p.stderr).strip()[-600:])
        if o.get("amended"):
            record, paths = "amend", str(o.get("paths_text") or "")
        g = load(st / "gate.json", {})
        save(st / "gate.json", {**g, "paths": paths})
    print(json.dumps({"verdict": verdict, "output": output, "save": bool(record), "record": record, "paths": paths},
                     ensure_ascii=False))


def this_gate(st):
    """This turn's gate result: the gate node's output as the engine recorded it (THIS_GATE), else
    what `gate` kept in gate.json."""
    g = jenv("THIS_GATE")
    if not (isinstance(g, dict) and g.get("verdict") in ("pass", "fail")):
        g = load(st / "gate.json", {})
    return {"verdict": "", "output": "", "paths": "", **g}


def at_head(path):
    return subprocess.run(["git", "cat-file", "-e", f"HEAD:{path}"], capture_output=True).returncode == 0


def publish(*a):
    """publish.py: every commit pushed at once, to the sprint's repository."""
    repo = ["--repo", inp("repo")] if inp("repo") else []
    p = subprocess.run([sys.executable, "-B", str(G / "publish.py"), *repo, *a], capture_output=True, text=True)
    sys.stderr.write(p.stdout + p.stderr)
    if p.returncode:
        stop("commit", "publish.py: " + (p.stdout + p.stderr).strip()[-600:])


def commit_order(pl, st, turn, g):
    """The record of a turn in a place that commits (the tests, rc.23 S6). An author turn: its tests
    committed and pushed whatever the gates said (`tests: round <n>`, rc.19), or, with nothing new,
    a push of what a stop left unpushed; the reviewer's range is rendered (rc.22's note). An amend
    turn whose check passed: the amended order and the files the answer changed (`gate`'s paths),
    `clarification: …` with `bdd-round-amendment: <key>`; one that failed commits nothing, and the
    same turn again repairs it from the tree. Every commit carries the turn's marker, and stages the
    answer logs `after` put back, so the pack's commit holds the workflow's log even where the
    writer committed its own (Fable's S4 check)."""
    kind, n, verdict = turn["kind"], turn["n"], g["verdict"]
    before = git("rev-parse", "HEAD").strip()
    logs = [p for p, _ in pl["protected"] if os.path.exists(p) or at_head(p)]
    if PLACE == "deliver" and kind == "author":
        # rc.22's commit_round: everything the writer left (changed, new, deleted, staged or not), in one
        # commit, pushed at once, whatever comes after; with nothing to commit, a push of what a stop or
        # a writer's own commit that `after` could not take back left unpushed. `after` held the turn to
        # its write-set first.
        git("-c", "core.fsmonitor=false", "add", "-A", "--", ".", ":(exclude).archon")
        summary = str(load(st / "reply.json", {}).get("summary") or "").strip()
        publish("commit", "--staged", "-m", f"code: round {n}", *(["-m", summary] if summary else []), "-m", turn["marker"])
    elif PLACE == "deliver" and kind == "tests":
        # The tests an answer invalidated, rewritten (E52): committed on a passing check only; a failing
        # one is the same turn again, from the tree.
        paths = ["tests"] + logs
        if verdict == "pass" and git("status", "--porcelain", "--untracked-files=all", "--", *paths).strip():
            publish("commit", "-m", f"tests: the answer's tests, round {n}", "-m", f"{', '.join(turn.get('due') or [])}; the gates: pass",
                    "-m", turn["marker"], "--", *paths)
        elif verdict == "pass":
            publish("push")
    elif kind == "author":
        # What the test runner leaves behind is never committed, whatever the repository ignores.
        if os.path.isdir("tests") and not os.path.isfile("tests/.gitignore"):
            Path("tests/.gitignore").write_text("node_modules/\ntest-results/\nplaywright-report/\n")
        paths = (["tests"] if os.path.isdir("tests") or at_head("tests") else []) + logs
        if paths and git("status", "--porcelain", "--untracked-files=all", "--", *paths).strip():
            publish("commit", "-m", f"tests: round {n}", "-m", f"{inp('features')}; the gates: {verdict}", "-m", turn["marker"],
                    "--", *paths)
        else:
            print("round commit: nothing to commit under tests/", file=sys.stderr)
            publish("push")
    elif kind == "amend" and verdict == "pass":
        if g["paths"].split():
            publish("commit", "-m", "clarification: a person's answer, applied to the sprint order" if PLACE == "deliver"
                    else "clarification: the owner's answer on the tests, applied to the sprint order",
                    "-m", f"bdd-round-amendment: {turn['key']}\n{turn['marker']}", "--", *sorted(set(g["paths"].split()) | set(logs)))
        else:
            publish("push")  # recorded before a stop: nothing new
    head = git("rev-parse", "HEAD").strip()
    subject = git("log", "-1", "--format=%s", head).strip() if head != before else ""
    save(st / "base.json", tree())
    save(st / "commit.json", {"head": head})
    review, prompt = "none", ""
    if kind == "author" and inp("review") == "tests":
        prev = carry()["last_head"]
        if not prev:
            rng = "Round 1: review every test."
        elif subprocess.run(["git", "diff", "--quiet", prev, head, "--", "tests", "docs/requirements/*.yaml"]).returncode == 0:
            rng = f"Round {n}. Nothing changed in tests/ or in the requirements since your last review."
        else:
            rng = (f"Round {n}. What changed in tests/ and in the requirements since your last review: "
                   f"`git diff {prev} {head} -- tests 'docs/requirements/*.yaml'`. Both are commits of this checkout.")
        review = "tests"
        prompt = render(f"{pl['texts']}.review.md", {**common_values(), "gate": g["output"], "range": rng,
                                                     "review": carry()["review"], "replies": compact(load(st / "reply.json", {}))})
    mk = markers()
    if turn["marker"] not in mk:
        save(st / "turns.json", mk + [turn["marker"]])
    print(json.dumps({"head": head, "committed": head != before, "review": review, "review_prompt": prompt, "subject": subject},
                     ensure_ascii=False))


def commit():
    pl = place()
    st = state_dir()
    turn = load(st / "turn.json", None)
    if turn is None:
        stop("commit", "no turn.json: pick did not run in this iteration")
    g = this_gate(st)
    if pl["commits"]:
        return commit_order(pl, st, turn, g)
    head = git("rev-parse", "HEAD").strip()
    # An interview records its turn in the run's artifacts, not in git (rc.22 commits nothing here).
    save(st / "base.json", tree())
    review, prompt = "none", ""
    if turn["kind"] == "author" and inp("review") == "checker":
        values = {**common_values(), "gate": g["output"], "review": carry()["review"]}
        if pl.get("decisions"):
            p = subprocess.run([sys.executable, "-B", str(G / "order.py"), "ids"], capture_output=True, text=True)
            if p.returncode:
                stop("commit", "order.py ids: " + (p.stdout + p.stderr).strip()[-600:])
            try:
                values["decisions"] = compact(json.loads(p.stdout)["decisions"])
            except (ValueError, KeyError, TypeError):
                stop("commit", "order.py ids printed no decisions: " + p.stdout[-300:])
        review = "checker"
        prompt = render(f"{pl['texts']}.review.md", values)
    elif inp("review") == "source":
        # The look at the source follows every turn of the source loop, the first included.
        review = "source"
        prompt = render(f"{pl['texts']}.review.md", common_values())
    # The marker last: a stop above leaves the turn unmarked, so a resume writes it again.
    mk = markers()
    if turn["marker"] not in mk:
        save(st / "turns.json", mk + [turn["marker"]])
    print(json.dumps({"head": head, "committed": False, "review": review, "review_prompt": prompt, "subject": ""},
                     ensure_ascii=False))


# ---------------------------------------------------------------------------------------------
# The policies: what a turn's result decides. Each returns (done, the questions, note) and
# updates the carry it is given.

def policy_interview(pl, c, turn, verdict, reply, review):
    """rc.22's interviews (their `tally` and `until_bash`): asked at once; done with nothing to ask,
    a passing check and no finding, or, nothing to ask and the check passing, after three rounds
    that asked nothing; a check still failing after five such rounds ends the loop (the node
    after the loop fails the run). A finding for anyone but the writer is the place's person's."""
    findings = (review or {}).get("findings") or [] if isinstance(review, dict) else []
    wrote = (reply.get("questions") or "").strip() if reply.get("ask") is True else ""
    parts = [wrote] if wrote else []
    whom = inp("whom") or "owner"
    theirs = [f for f in findings if isinstance(f, dict) and f.get("fix_by") != "writer"]
    if theirs:
        parts.append(f"From the review, for the {whom} (answer `F1: <your answer>`):\n"
                     + "\n".join(f"**F{i}** {f.get('where', '')}: {f.get('what', '')}" for i, f in enumerate(theirs, 1)))
    ask = bool(parts)
    c["quiet"] = c["quiet"] + (0 if ask else 1)
    if ask:
        done = False
    elif verdict == "pass":
        done = not findings or c["quiet"] >= 3
    else:
        done = c["quiet"] >= 5
    note = "the check still fails after five rounds that asked nothing" if done and verdict != "pass" else ""
    return done, "\n\n".join(parts), note


def look_record(pl, c, raw, review):
    """What the look at the source said, into the feature's parts by script, never by an agent
    (rc.22's `source_record`): look.py record writes each verdict with what the source showed, and
    an example the look left out as not seen; its counts and the look itself are kept in the run's
    artifacts, where `sourced` reads them after the loop. Returns the look: its counts, the ids that
    differ and each example's verdict."""
    a = artifacts()
    (a / "source-check.json").write_text(raw)
    looks = sum(c["kinds"].values())  # this turn's look is counted already
    p = subprocess.run([sys.executable, "-B", str(G / "look.py"), "record", inp("feature"), str(a / "source-check.json"),
                        "--round", f"requirements {looks}"], capture_output=True, text=True)
    sys.stderr.write(p.stderr)
    try:
        counts = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        counts = None
    if p.returncode or not isinstance(counts, dict):
        stop("decide", "look.py record: " + (p.stdout + p.stderr).strip()[-600:])
    keep_copies(pl, refresh=True)
    # As look.py record takes them: the examples marked on_reference in the file as it is now, each
    # once, its first verdict; an id the look names that is not marked starts no correction.
    marked = set(marked_ids(inp("feature"))[0] or [])
    verdicts = {}
    for e in review["examples"]:
        i, v = (str(e.get("id", "")), str(e.get("verdict", ""))) if isinstance(e, dict) else ("", "")
        if i in marked and i not in verdicts and v in ("holds", "differs", "not_seen"):
            verdicts[i] = v
    return {"counts": counts, "verdicts": verdicts, "differs": sorted(i for i, v in verdicts.items() if v == "differs")}


def policy_source(pl, c, turn, verdict, reply, review):
    """rc.22's source loop (its `until_bash`: done when the look finds nothing that differs), with
    the last correction looked at again (rc.23 S4, E47, E48): every turn ends with a look. Done when
    the look saw no example at all (the record is not kept: a later run looks again), or when nothing
    differs; another correction while the bound allows one; at the bound, done, with what still
    differs named. A correction whose check fails is repaired by the next correction; when the bound
    leaves none, the run stops, as rc.22's did on a correction its checks refused."""
    look = c["look"]
    bound = int(inp("bound") or 0)
    made = c["kinds"].get("author", 0)  # corrections made, this one included
    if turn["kind"] == "author":
        for i in c["fixing"]:
            c["corrected"] = {**c["corrected"], i: look["verdicts"].get(i, "not reported")}
    c["fixing"] = []
    if turn["kind"] == "author" and verdict != "pass":
        if made >= bound:
            g = load(state_dir() / "gate.json", {}).get("gates") or []
            stop("decide", f"the correction of the source still fails its checks after {made} corrections "
                           f"({', '.join(n for n, ok in g if not ok)}; the whole is {state_dir() / 'gate.txt'}), and the "
                           "bound allows no more. A resume looks once more and stops here again. Start a fresh run "
                           "with --supersedes: it starts the source check anew from the requirements the ticket holds; "
                           "nothing of this one is kept.")
        c["fixing"] = look["differs"]
        return False, "", "the correction's check fails: the next correction repairs it"
    if not (look["counts"].get("holds", 0) + look["counts"].get("differs", 0)):
        return True, "", "the look saw none of the examples: the record is not kept, and a later run looks again"
    if not look["differs"]:
        return True, "", ""
    if made >= bound:
        return True, "", (f"still differing after {made} corrections, the bound, and not corrected again: "
                          + ", ".join(look["differs"]))
    c["fixing"] = look["differs"]
    return False, "", ""


def policy_product(pl, c, turn, verdict, reply, review):
    """rc.22's product interview (its `tally` and `until_bash`): the owner is asked to approve the list
    once its shape check passes and the review leaves the writer nothing, or after three rounds the
    writer could not settle, with what is left shown; a finding for anyone but the writer waits for
    that ask and is shown with the list. The question is the writer's table, then what the review
    leaves. The owner's `approve` is a turn of its own (`none`, rc.23 S5): done when the shape check
    passes on the saved list; else the next author turn is given the check's words. New, as the
    interviews' (stand, E14): a check still failing after five rounds that asked nothing ends the
    loop, and the node after it fails the run."""
    if turn["kind"] == "none":
        if verdict == "pass":
            return True, "", ""
        c["verdict"], c["gate_output"] = "fail", load(state_dir() / "gate.json", {}).get("output", "")
        return False, "", "approved, but the shape check fails on the saved list: the writer mends it, and the owner is asked again"
    findings = (review or {}).get("findings") or [] if isinstance(review, dict) else []
    mine = [f for f in findings if isinstance(f, dict) and f.get("fix_by") == "writer"]
    theirs = [f for f in findings if isinstance(f, dict) and f.get("fix_by") != "writer"]
    quiet = c["quiet"] + 1
    if not (verdict == "pass" and (not mine or quiet >= 3)):
        c["quiet"] = quiet
        if verdict != "pass" and quiet >= 5:
            return True, "", "the shape check still fails after five rounds that asked nothing"
        return False, "", ""
    c["quiet"] = 0
    left = "\n".join(f"- {f.get('where', '')}: {f.get('what', '')}" for f in theirs + mine)
    table = str(reply.get("questions") or "").rstrip()
    return False, f"{table}\n\nWhat the review leaves for you to decide:\n\n{left or 'nothing'}", ""


def on_reference(gate_text):
    """What the gates saw on the reference, by example (rc.22's tests round script)."""
    seen = {}
    for line in gate_text.splitlines():
        m = re.match(r"reference: \[([^\]]*)\]", line)
        if m and "fails on the reference" in line:
            for x in m.group(1).split(","):
                seen.setdefault(x.strip(), " ".join(line.split()))
    return seen


def bound_stop(c, n, why):
    bound = int(inp("bound") or 0)
    if bound and n >= bound + c["bonus"]:
        stop("decide", f"the tests are not done after {n} author turns, the bound ({bound}, and one more for each answer of "
                       f"the owner): {why}. Every turn's tests are committed and pushed; what the gates said is "
                       f"{state_dir() / 'gate.txt'}. A resume runs this turn's gates and review again, with no writer, and "
                       "stops here again unless they now pass.")


def policy_tests(pl, c, turn, verdict, reply, review):
    """rc.22's tests round (its round script): a finding of kind `example` goes to the owner at once,
    from the third author turn on every open finding does; done when the gates pass and nothing is
    open, a review not done counting as open. With A4 (plan S6): an example the writer lists in
    `unchecked` is asked at once (text 6), unless an answer of the owner was already asked about it
    (rule 6, plan 5.1): then it is named in the note and keeps nothing open. The bound is counted in
    author turns, one more for each answer. An amend turn: amend_decision."""
    if turn["kind"] == "amend":
        return amend_decision(pl, c, turn, verdict, reply)
    n = turn["n"]
    found = [f for f in review.get("findings") or [] if isinstance(f, dict)]
    undone = 0 if review.get("reviewed", True) else 1
    by_id = {r.get("id"): r for r in reply.get("replies") or [] if isinstance(r, dict)}
    asked = [f for f in found if n >= 3 or f.get("kind") == "example"]
    gtxt = (state_dir() / "gate.txt").read_text() if (state_dir() / "gate.txt").is_file() else ""
    source, owner = on_reference(gtxt), rule_owners()

    def line(f):
        r = by_id.get(f.get("id"))
        said = (f"the writer declined it: {r.get('why', '')}" if r and r.get("done") == "declined"
                else "the writer says it fixed it" if r else "not yet before the writer")
        src = source.get(f.get("example_id", ""))
        return (f"- **{f.get('id')}** ({f.get('kind')}) {f.get('what', '')}\n  - the example: {f.get('example', '')}\n"
                f"  - the test: {f.get('test', '')}\n" + (f"  - on the source: {src[:400]}\n" if src else "")
                + f"  - {said}")

    def ids(f):
        feature = owner.get(str(f.get("example_id", "")).split(".")[0]) or (features()[0] if features() else "")
        return [f"{feature}/{f.get('example_id', '')}"] if feature else []

    lines = [line(f) for f in asked]
    asks = [{"role": "owner", "ids": ids(f), "question": line(f)} for f in asked]
    examples, answered = examples_of(features()), answered_ids(pl)
    new, old = [], []
    for u in reply.get("unchecked") or []:
        eid = example_id(u)
        fid = f"{examples.get(eid, ('', ''))[0]}/{eid}"
        (old if fid in answered else new).append((u, eid, fid))
    for i, (u, eid, fid) in enumerate(new, 1):
        q = (f"- **U{i}** (example) {eid}: the tests' writer cannot check it as written: {u.get('why', '')}\n"
             f"  - the example: {examples.get(eid, ('', ''))[1]}")
        lines.append(q)
        asks.append({"role": "owner", "ids": [fid], "question": q})
    note = (f"not asked again, the owner answered on it already: {', '.join(fid for _, _, fid in old)}" if old else "")
    if lines:
        c["_asks"] = asks
        return False, "\n".join(lines), note
    done = verdict == "pass" and len(found) + undone == 0
    if not done:
        bound_stop(c, n, "the gates fail" if verdict != "pass" else
                   f"{len(found)} finding(s) of the review open" + (", and the review was not done" if undone else ""))
    return done, "", note


def amend_decision(pl, c, turn, verdict, reply):
    """An answer's turn (plan 2.3, S6). Its check failed: the same turn again with what the check said,
    once; a second failure puts back what the answer changed (the logs keep the answer) and asks the
    person again. It passed (the commit is made): an answer that could not be applied as given
    (`blocked`) is asked again of the person who answered, with the writer's reason, the ids it names
    joining the ids asked about; a `blocked` reply to the answer of such a question is a technical
    stop (text 41). Amend turns count no round."""
    ids = sorted({str(i) for a in turn.get("asks") or [] if isinstance(a, dict) for i in a.get("ids") or []})
    if verdict != "pass":
        fails = int(turn.get("fails") or 0) + 1
        if fails < 2:
            c["amend"] = {**{k: turn[k] for k in ("key", "asks", "questions", "answer", "logs", "reask")}, "fails": fails,
                          "gate": GATE_NOW.get("output", "")}
            return False, "", "the amendment's check fails: the same turn again, with what it said"
        back = put_back_answer(pl)
        c["amend"], c["reask"] = None, None
        said = "\n".join("  " + l for l in GATE_NOW.get("output", "").splitlines()[:12])
        q = (f"- **A1** (answer) {', '.join(ids) or 'the last answer'}: your answer could not be applied: the check refused it "
             f"twice, and the files are as they were before it. What the check said:\n{said}")
        c["_asks"] = [{"role": answerer(turn), "ids": ids, "question": q}]
        return False, q, f"the amendment failed its check twice; put back: {', '.join(back) or 'nothing'}"
    c["amend"] = None
    c["_keep_asked"] = True  # the author turn after an answer may keep every test (rc.22's contract)
    blocked = [b for b in reply.get("blocked") or [] if isinstance(b, dict)]
    if not blocked:
        c["reask"] = None
        return False, "", ""
    why = "; ".join(f"{', '.join(str(i) for i in b.get('ids') or [])}: {b.get('why', '')}" for b in blocked)
    if turn.get("reask"):
        r = turn["reask"]
        stop("decide", f"The answer on {', '.join(r.get('ids') or [])} could not be applied ({r.get('why', '')}); the person "
                       f"was asked again with that reason, and the new answer could not be applied either ({why}). Both "
                       f"answers are in {', '.join(turn.get('logs') or r.get('logs') or [])}, word for word. No further answer "
                       "is asked for, and a resume decides this turn again and stops here again. What the two answers ask "
                       "for is settled where its text is written, the requirements of the features named (or the "
                       "architecture), and the sprint is delivered again from that order.")
    lines, asks, every = [], [], set(ids)
    for i, b in enumerate(blocked, 1):
        joined = sorted(set(ids) | set(order_ids(b.get("ids") or [])))
        every |= set(joined)
        q = f"- **B{i}** (answer) {', '.join(joined)}: your answer cannot be applied as given: {b.get('why', '')}"
        lines.append(q)
        asks.append({"role": answerer(turn), "ids": joined, "question": q})
    c["reask"] = {"ids": sorted(every), "why": why, "logs": turn.get("logs") or []}
    c["_asks"] = asks
    return False, "\n".join(lines), ""


def answerer(turn):
    """The person who answered (asked again about the answer): the owner in the tests; in the delivery
    the role the question went to, the architect when any of them was."""
    roles = {str(a.get("role")) for a in turn.get("asks") or [] if isinstance(a, dict)}
    return "architect" if "architect" in roles else "owner"


def order_ids(ids):
    """Ids a writer named, in the form the script reads (Fable's S6 check, F3): an id without its
    feature (`R5`, `R7.a`) gets the feature whose requirements hold its rule; an id of a feature
    outside the order, or of no rule the order's features hold, is left out (it stays in the reason); in the
    delivery, a decision's id is kept."""
    owners, feats, out = rule_owners(), set(features()), []
    for i in ids:
        i = str(i).strip()
        if "/" not in i:
            f = owners.get(i.split(".")[0])
            if not f:
                # In the delivery a decision's id (`A3`) is kept as written: the architect's answer may
                # change it (Fable's S7 check, F4).
                if PLACE == "deliver" and re.fullmatch(r"[A-Z]+\d+", i):
                    out.append(i)
                continue
            i = f"{f}/{i}"
        if i.split("/")[0] in feats:
            out.append(i)
    return out


def put_back_answer(pl):
    """What a failed amendment changed, put back as HEAD has it (the logs, which hold the answer, and
    tests/ are kept): the person is asked again on the files as they were."""
    protected = {p for p, _ in pl["protected"]}
    head = git("rev-parse", "HEAD").strip()
    back = [p for p in differs({"head": head, "paths": {}}) if p not in protected and not match(p, own())]
    for p in back:
        if at_head(p):
            git("checkout", "HEAD", "--", p)
        elif os.path.lexists(p):
            os.remove(p)
    return back


# ---------------------------------------------------------------------------------------------
# The delivery's policy (rc.23 S7): round.ts's, with B1, E59 and E56's decision.

OWN_TEXT = ("task", "format")


def role_of(ids):
    """Who is asked about these ids (round.ts's roleOf): a decision, the architect; only rules, the
    owner; none, the architect of a foundation and the owner of a feature sprint."""
    if any("/" not in i for i in ids):
        return "architect"
    if ids:
        return "owner"
    return "architect" if order_doc()["kind"] == "foundation" else "owner"


def answered_entries(pl):
    """Every answer the logs hold, by its key (plan 5.1): the ids asked about (each log's marker
    names that log's), the logs and their rounds."""
    out = {}
    for log in pl["logs"]:
        if not os.path.isfile(log):
            continue
        n = 0
        for line in Path(log).read_text().splitlines():
            m = re.match(r"^## Round (\d+)\s*$", line)
            if m:
                n = int(m.group(1))
            m = MARK.search(line)
            if m:
                e = out.setdefault(m.group(1), {"ids": set(), "where": []})
                e["ids"] |= {i.strip() for i in m.group(2).split(",") if i.strip()}
                e["where"].append(f"{log}, round {n}")
    return out


def amended_ids(key):
    """The ids the amendment of the answer `key` changed (its commit, by the trailer), at rule level."""
    sha = git("log", "-1", "--format=%H", "--fixed-strings", f"--grep=bdd-round-amendment: {key}", "HEAD").strip()
    return {re.sub(r"\.[a-z0-9]+$", "", i) for i in ids_changed_by(sha)} if sha else set()


def asked_before(pl, conflict):
    """E59 (plan 5.1): a conflict whose ids (without task and format) were all asked about in an answer
    the logs hold. Asked once and the answer changed none of them, or asked twice already: the
    technical stop's words; asked once and the answer changed one: None (asked once more, the text
    is new)."""
    ids = sorted({str(i) for i in conflict.get("ids") or []} - set(OWN_TEXT))
    if not ids:
        return None
    hits = [(k, e) for k, e in answered_entries(pl).items() if set(ids) <= e["ids"]]
    if not hits:
        return None
    feats = sorted({i.split("/")[0] for i in ids if "/" in i})
    where = "; ".join(w for _, e in hits for w in e["where"])
    settle = (f"It is settled where its text is written: the requirements of {', '.join(feats) or 'the features named'}, "
              "the architecture, or the pack's task text. A resume runs this turn's validation and review again, with no "
              "writer, and stops here again; the sprint is delivered again from the order once that text is changed.")
    if len(hits) >= 2:
        return (f"The conflict on {', '.join(ids)} was asked and answered twice ({where}); the writer still cannot meet "
                f"both: {conflict.get('why', '')}. No answer in this delivery reaches it. {settle}")
    rules = {re.sub(r"\.[a-z0-9]+$", "", i) for i in ids}
    if amended_ids(hits[0][0]) & rules:
        return None
    return (f"The conflict on {', '.join(ids)} was asked and answered ({where}), and the answer changed none of them; "
            f"the writer still cannot meet both: {conflict.get('why', '')}. No answer in this delivery reaches it. {settle}")


def rehearsal_stop(st, c, turn, v, changed):
    """E56 (plan 5.3): the rehearsal failed with class `script` at the same deploy command in this author
    turn and the last one, with the code changed between them: a technical stop (text 39), once per
    failure: a resume runs the rehearsal again with no writer, and if it fails the same way it is the
    writer's repair. Kept in e56.json, written before the stop, so the resume knows it was taken."""
    f = st / "e56.json"
    held = load(f, {})
    same = v.get("verdict") == "repair" and v.get("stage") == "rehearsal" and v.get("class") == "script"
    if not same:
        if held:
            f.unlink()
        return
    last = c.get("last_validation") or {}
    cmd = str(v.get("command") or "")
    if held.get("command") == cmd:
        return  # taken for this failure already: the writer's repair
    if changed and last.get("verdict") == "repair" and last.get("stage") == "rehearsal" and last.get("class") == "script" \
            and str(last.get("command") or "") == cmd:
        save(f, {"command": cmd, "turn": turn["marker"]})
        stop("decide", f"The rehearsal's deploy.{cmd or '?'} failed in two rounds running, with the code changed between them. "
                       "When the provider is down or refusing, this is not the writer's: resume the run when it answers. A "
                       "resume runs the rehearsal again without a writer; if it fails the same way, the writer gets its next "
                       "turn.")


def node_json(name):
    v = jenv(name)
    return v if isinstance(v, dict) else {}


def policy_deliver(pl, c, turn, verdict, reply, review):
    """round.ts (rc.22's `round`), the delivery's policy. A machine failure the writer reported, a
    validation that could not run, or a conflict that names nothing but the pack's own text (`task`,
    `format`; B1) stops the run. Fixable work outranks a question: a failing validation, findings for
    the writer, an open review thread start another author turn and no person is asked. With nothing
    fixable left every question goes to a person at once: the reviewer's questions, the writer's
    conflicts (with `task` and `format` left out of the ids that choose who is asked and of the ids
    shown, and text 8 at the end when one was named), a thread that needs a decision. Done: the
    validation passed at this head, the review is ready, no thread is open, the pull request was
    marked ready. A turn whose writer changed nothing and answered nothing, with no answer applied
    since the last, is a technical stop. New: a conflict asked and answered is asked once more only
    when the answer changed its text (E59); the same rehearsal failure twice running is one stop
    (E56). The bound: 6 author turns, one more per answer, counted here. An amend turn:
    amend_decision; a tests turn: another on a failing check, at most twice."""
    if turn["kind"] == "amend":
        out = amend_decision(pl, c, turn, verdict, reply)
        if verdict == "pass" and not c.get("reask"):
            c["last_logged"], c["tests_fails"], c["tests_done"] = list(turn.get("logs") or []), 0, False
        return out
    if turn["kind"] == "tests":
        if verdict == "pass":
            c["tests_fails"], c["tests_done"] = 0, True
            return False, "", ""
        c["tests_fails"] = int(c.get("tests_fails") or 0) + 1
        c["gate_output"] = GATE_NOW.get("output", "")
        return False, "", ("the tests turn's checks fail: the same turn again, with what they said" if c["tests_fails"] < 2 else
                           "the tests turn's checks failed twice: the code turn follows, and its validation holds the tests")
    st = state_dir()
    n = turn["n"]
    v = node_json("THIS_VALIDATE")
    kind = order_doc()["kind"]
    rv = node_json("THIS_REVIEW_FOUNDATION" if kind == "foundation" else "THIS_REVIEW_SPRINT")
    threads, ready, settle, pr = node_json("THIS_THREADS"), node_json("THIS_READY"), node_json("THIS_SETTLE"), node_json("THIS_PR")
    after_out = node_json("THIS_AFTER")
    machine = [str(m) for m in reply.get("machine") or []]
    named = [x for x in reply.get("conflicts") or [] if isinstance(x, dict)]

    def key(x):
        return ",".join(sorted(str(i) for i in x.get("ids") or []))
    conflicts = named + [x for x in c["conflicts"] if isinstance(x, dict) and key(x) not in {key(m) for m in named}]
    validation = str(v.get("verdict") or "")
    review = str(rv.get("verdict") or "")
    threads_open = int(threads.get("open") or 0) if threads else 0
    report_json = str(rv.get("report_json") or "") or c["report_json"]
    carried = {"report": str(rv.get("report") or "") or c["report"], "report_json": report_json,
               "validation_red": str(v.get("output") or "") if validation == "repair" else "",
               "pr_url": str(pr.get("url") or "") or c["pr_url"],
               "threads_open": int(c["threads_open"] or 0) if review == "" else threads_open,
               "verdict": review if review else ("red" if validation == "repair" else "")}
    amended = bool(c["last_logged"])
    changed = bool(turn.get("resumed")) or load(st / "commit.json", {}).get("head", turn["head"]) != turn["head"] \
        or bool(after_out.get("changed"))
    c.update(carried)
    c["last_logged"], c["tests_fails"], c["tests_done"] = [], 0, False
    last_validation = c.get("last_validation")
    c["last_validation"] = {k: v.get(k, "") for k in ("verdict", "stage", "class", "command")}

    if machine:
        stop("decide", f"the writer reports that the machine failed it: {' | '.join(machine)}. Mend the machine, then resume: "
                       "the turn is written again.")
    if validation == "stop":
        stop("decide", f"the validation could not run: {v.get('reason') or 'no reason given'}")
    if validation not in ("pass", "repair"):
        stop("decide", f"the validation gave no verdict ({json.dumps(validation)})")
    own = [x for x in conflicts if not ({str(i) for i in x.get("ids") or []} - set(OWN_TEXT))]
    if own:
        stop("decide", "the writer finds the pack's own text in conflict (the pack's text is mended after the run; a resume stops here again): "
                       + " | ".join(str(x.get("why", "")) for x in own))
    rehearsal_stop(st, {**c, "last_validation": last_validation}, turn, v, changed)

    questions = []
    if review:
        report = jload_text(Path(report_json).read_text()) if report_json and os.path.isfile(report_json) else None
        fids = {str(f.get("id")): [str(i) for i in f.get("ids") or []]
                for f in ((report or {}).get("findings") or [] if isinstance(report, dict) else []) if isinstance(f, dict)}
        raw_asks = rv.get("asks")
        for a in (raw_asks if isinstance(raw_asks, list) else jload_text(str(raw_asks or "")) or []):
            if isinstance(a, dict):
                questions.append({"role": a.get("role") or role_of([]), "ids": fids.get(str(a.get("finding")), []),
                                  "question": f"{a.get('question', '')} (the review's {a.get('finding', '')})"})
    for x in conflicts:
        ids = [str(i) for i in x.get("ids") or [] if str(i) not in OWN_TEXT]
        own_side = len(ids) != len(x.get("ids") or [])
        questions.append({"role": role_of(ids), "ids": ids, "question": f"The writer cannot meet both: {x.get('why', '')}"
                          + (" One side of this is the pack's own text, which no answer changes: an answer can change, drop "
                             "or move only the rule or decision named here." if own_side else ""), "conflict": x})
    if settle.get("ask") is True:
        questions.append({"role": role_of([]), "ids": [],
                          "question": f"A review thread needs a decision this run cannot make: {settle.get('summary', '')}"})
    if review:
        # The ids an answer changed wait until a review has read them: those it was given leave.
        c["_read"] = sorted(set(turn.get("reopened") or []))  # cut from reopened.json beside the carry's save (F7)

    fixable = validation == "repair" or review == "correct" or c["threads_open"] > 0
    stuck = not changed and not reply.get("answered") and not amended
    asked, done, note = [], False, ""
    if fixable:
        if stuck and not named:
            what = "the validation fails" if validation == "repair" else "findings for the writer" if review == "correct" \
                else "open review threads"
            stop("decide", f"round {n}: the writer changed nothing and answered nothing, and the round still has work ({what}); "
                           "another round would repeat it")
        if stuck:
            asked, reason, summary = questions, "writer_conflict", \
                f"The writer changed nothing and names {len(conflicts)} conflict(s) for a person."
        else:
            why = "the validation fails" if validation == "repair" else "findings for the writer are open" if review == "correct" \
                else "review threads are open"
            reason, summary = "another_round", f"Round {n}: {why}; another round."
    elif questions:
        asked, reason, summary = questions, "ask", f"Round {n}: {len(questions)} question(s) for a person, nothing fixable left."
    elif review == "ready" and ready.get("ready") is True:
        done, reason, summary = True, "delivered", f"Round {n}: the validation passed, the review is ready, the pull request is ready."
    else:
        stop("decide", f"round {n} ended with nothing to fix, nothing to ask and no ready pull request (review {json.dumps(review)}, "
                       f"ready {json.dumps(ready.get('ready'))})")
    # E59: a conflict asked and answered is asked again only when the answer changed its text, once.
    for q in asked:
        if q.get("conflict"):
            why = asked_before(pl, q["conflict"])
            if why:
                stop("decide", why)
    # Asked conflicts are settled by the answer; those not asked yet wait for the next round.
    c["conflicts"] = [] if asked else conflicts
    c["_out"] = {"reason": reason, "summary": summary}
    if asked:
        c["_asks"] = [{k: q[k] for k in ("role", "ids", "question")} for q in asked]
        return False, "\n\n".join(f"**Q{i}** (for the {q['role']}{'; ' + ', '.join(q['ids']) if q['ids'] else ''}): {q['question']}"
                                   for i, q in enumerate(asked, 1)), note
    if not done:
        bound = int(inp("bound") or 0)
        if bound and n >= bound + c["bonus"]:
            stop("decide", f"the delivery is not done after {n} author turns, the bound ({bound}, and one more for each answer): "
                           f"{summary} Every turn's code is committed and pushed. A resume runs this turn's validation, review and "
                           "decision again, with no writer, and stops here again unless they now pass.")
    return done, "", note


POLICIES = {"interview": policy_interview, "source": policy_source, "product": policy_product, "tests": policy_tests,
            "deliver": policy_deliver}
GATE_NOW = {}  # this turn's gate result, as decide read it


def decide():
    pl = place()
    st = state_dir()
    turn = load(st / "turn.json", None)
    if turn is None:
        stop("decide", "no turn.json: pick did not run in this iteration")
    c = carry()
    if c.get("decided") == turn["marker"] and c.get("before") is not None:
        c = {**CARRY0, **c["before"]}  # this turn was decided before a stop: decide it again from before
    before = {k: v for k, v in c.items() if k not in ("before",)}
    global GATE_NOW
    g = GATE_NOW = this_gate(st)
    reply = load(st / "reply.json", {})
    raw = {"checker": os.environ.get("THIS_REVIEW", ""), "source": os.environ.get("THIS_REVIEW_SOURCE", ""),
           "tests": os.environ.get("THIS_REVIEW_TESTS", "")}.get(inp("review"), "").strip()
    review = jenv({"checker": "THIS_REVIEW", "source": "THIS_REVIEW_SOURCE", "tests": "THIS_REVIEW_TESTS"}.get(inp("review"), "THIS_REVIEW"))
    if turn["kind"] == "author" and inp("review") == "checker" \
            and not (isinstance(review, dict) and isinstance(review.get("findings"), list)):
        stop("decide", f"the review's reply has no list of findings: {raw[:300]!r}. Resume: the turn is "
                       "reviewed and decided again, not written again")
    if turn["kind"] == "author" and inp("review") == "tests" \
            and not (isinstance(review, dict) and isinstance(review.get("findings"), list)):
        stop("decide", f"the review of the tests has no list of findings: {raw[:300]!r}. Resume: the turn is "
                       "reviewed and decided again, not written again")
    if inp("review") == "source" and not (isinstance(review, dict) and isinstance(review.get("examples"), list)):
        stop("decide", f"the look at the source has no list of examples: {raw[:300]!r}. Resume: the turn is "
                       "looked at and decided again, not written again")
    kind, n = turn["kind"], turn["n"]
    policy = POLICIES.get(inp("policy"))
    if policy is None:
        stop("decide", f"no policy {inp('policy')!r}")
    c["kinds"] = {**c["kinds"], kind: c["kinds"].get(kind, 0) + 1}
    if kind == "author":
        c["author_n"] = n
        c["verdict"], c["gate_output"] = g["verdict"], g["output"]
        if raw:
            c["review"] = raw
            if pl.get("last_review"):
                (artifacts() / pl["last_review"]).write_text(raw)
        if pl["commits"]:
            c["last_head"] = load(st / "commit.json", {}).get("head") or c["last_head"]
    if inp("review") == "source":
        c["review"] = raw  # every turn's look, the first included: the next correction is given it
        c["look"] = look_record(pl, c, raw, review)
    done, questions, note = policy(pl, c, turn, g["verdict"], reply, review)
    asks_given, keep_asked = c.pop("_asks", None), c.pop("_keep_asked", False)
    if inp("review") == "source":
        # The look's counts where `sourced` keeps them with the look, and with them each example a
        # correction was given and what the next look saw of it, and why the loop ended.
        save(artifacts() / "source-counts.json", {**c["look"]["counts"], "corrected": c["corrected"],
                                                 "note": note if done else ""})
    out = {"done": done, "ask": bool(questions), "questions": "", "asks": "[]", "whom": "", "n": n, "kind": kind,
           "verdict": c["verdict"], "review": c["review"], "conflicts": "[]", "asked": bool(questions), "note": note,
           "turn": turn["marker"],
           # the delivery's result, as round.ts gave it to update-pr-body and report (empty elsewhere)
           "reason": "", "summary": "", "report": c["report"], "report_json": c["report_json"], "pr_url": c["pr_url"],
           "threads_open": int(c["threads_open"] or 0)}
    out.update(c.pop("_out", {}))
    if PLACE == "deliver":
        out["conflicts"] = compact(c["conflicts"])
    if questions:
        whom = inp("whom") or "owner"
        if asks_given and whom == "ids":
            whom = " ".join(sorted({str(a.get("role")) for a in asks_given}))
        asks = asks_given or [{"role": whom, "ids": [], "question": questions}]
        c.update({"questions": questions, "asks": asks, "answers": c["answers"] + 1, "asked": True})
        if pl["commits"]:
            c["bonus"] += 1  # each answer permits one more author turn
        out.update({"questions": render(f"{pl['texts']}.ask.md", {**common_values(), "questions": questions}), "asks": compact(asks),
                    "whom": whom})
    else:
        c["asked"] = keep_asked
    if pl["commits"]:
        save(st / "base.json", tree())  # a failed amendment's files may have been put back
    read_ids = set(c.pop("_read", []) or [])
    c["decided"], c["before"] = turn["marker"], before
    if read_ids and (st / "reopened.json").is_file():
        # The ids a review read leave the file only once the decision is kept (Fable's S7 check, F7).
        save(st / "reopened.json", [i for i in pending_reopened(st) if i not in read_ids])
    save(st / "carry.json", c)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    steps = {"pick": pick, "after": after, "gate": gate, "commit": commit, "decide": decide}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    steps[sys.argv[1]]()
