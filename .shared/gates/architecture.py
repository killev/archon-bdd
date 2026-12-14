#!/usr/bin/env python3
"""The form of the architecture, checked by script alone.

Every docs/architecture/<area>.yaml but app.yaml (format:
<pack>/.shared/docs/architecture-format.md) must:
- name its area as the file's stem (`area`) and hold its `decisions`; an
  `owner_log` is architecture.owner.md, the log the requirements workflow writes;
- give each decision an id A<number>, unique across docs/architecture/, the decision
  itself (`decision`), where it comes from (`source`, exactly one form: `by: brief`
  with the brief's words, as they stand in docs/requirements/product.brief.md, in `quote`; `by: architect` with the architect's words, as
  they stand in an answer of architecture.owner.md, in `quote`; `by: standard` with
  the practice named in `standard`), and how it is held (`verify`, exactly one of
  `alint: <rule id>`, `review: <how a reviewer checks it>` and `operator: <what a person
  observes after deployment>`);
- link `verify.alint` only to a rule that `alint list` reports for .alint.yml, which
  must pass `alint validate-config`;
- when the architecture's catalogue docs/architecture/interview/questions.yaml exists,
  settle each of its questions: listed in some decision's `settles`, or in
  docs/architecture/interview/no-decision.yaml (`Qn: <why>`), not in both, and nothing
  listed that the catalogue lacks;
- when the catalogue holds a base question (`base`: a foundation founded on rc.24 or later,
  .shared/docs/architecture-base.yaml), hold every `by: standard` decision to the architect's
  word: (a) it settles at least one question; (b) each has a `default`; (c) the architect's log
  leaves each to its default (`Qn: standard`, `rest: standard` after it was asked, or
  `all: standard` in a round that asked its sprint's questions), and no `Qn:` line answers it in the architect's own words (the last `Qn:`
  line of the log counts; `rest:` and `all:` never cover a question answered in words); (d) for
  a base question, the decision holds the default's words and `source.standard` is the
  question's; and (e) a base question is in no-decision.yaml only after the architect's
  `Qn: none`. A catalogue with no base question (a product founded before rc.24) is read as
  before: its `by: standard` decisions need no `settles`.
And:
- code.yaml gives the linter: `lint.config`, a list of its configuration files (paths
  from the repository root, each on disk; the foundation writes them; none under docs/ nor
  .alint.yml, tests/changes.md or tests/mutations.md, which the pack writes), and
  `lint.command` (`lint.install` is optional); or `lint: none`, when the architect decided
  the product has no linter (base question C1);
- tests.yaml gives the `environment` every example runs in, the default `budget`
  (suite_seconds, test_seconds) and the `costs` of an example by kind, `default`
  among them, in seconds; and, when it is there, `state`: what a test's setup writes
  directly, a list of `{table, columns}` (names of letters, digits and `_`; `columns` not
  empty, no column twice, no table twice). When it must be there is for review. Its
  `standard_checks`, when there, is `{sizes: [[<width>, <height>], ...]}` or `none`;
- app.yaml says how the gates start the app. Version 1 (no `version`): `app.start` and
  `app.ready` (a path). Version 2 (`version: 2`, what a new foundation writes; appform.py): every
  command a list of words; `start` and `stop`; `ready: {path, timeout_seconds}`; with `services`,
  the Compose file and the web service; probes; an optional `deploy` target. A `reference`, when
  there is one, gives `start` and `ready`, or a `url`.

--form-only skips the checks that need files the foundation sprint has not built yet:
that the lint configuration files code.yaml names are on disk. Everything else,
.alint.yml and alint included, is checked.

--interview is the architecture interview's view: the lint configuration files are not looked
for on disk, and each must be as HEAD has it (git shows no staged, unstaged or untracked change
to any of them, renames included; one in neither HEAD nor the tree passes), since the
architecture names them and writes none: a foundation's delivery writes them, and in a feature
sprint they are the base's, sealed (one is changed through interview/unseal.yaml, by the
sprint's delivery).

Whether a decision is right, and whether a change meets it, is for review.
Usage: architecture.py [--form-only | --interview]   (run from the repository root; needs alint)
Prints the problems, one per line; exits 1 when there is any.
"""
import glob
import json
import os
import re
import subprocess
import sys

import yaml

sys.dont_write_bytecode = True  # before the pack's own modules: no cache beside the frozen gates
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run  # noqa: E402  the one parser of product commands
import appform  # noqa: E402  the form of app.yaml version 2
from tests import standard_sizes  # noqa: E402  tests.yaml's standard_checks, read one way
from requirements import DELEGATE, answered_text, norm, owner_rounds  # noqa: E402  (the owner's log, read one way)

ARCH = "docs/architecture"
ALINT = ".alint.yml"
LOG = "architecture.owner.md"
CATALOGUE = "docs/architecture/interview/questions.yaml"
NO_DECISION = "docs/architecture/interview/no-decision.yaml"
BRIEF = "docs/requirements/product.brief.md"
SOURCES = {"brief": "quote", "architect": "quote", "standard": "standard"}  # by -> the field it needs
VERIFY = ("alint", "review", "operator")


def text(x):
    return isinstance(x, str) and bool(x.strip())


def seconds(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0


def load(path, p):
    """A YAML file's mapping, or None after saying why it is not one."""
    try:
        doc = yaml.safe_load(open(path))
    except yaml.YAMLError as e:
        p(f"not YAML: {e}")
        return None
    if not isinstance(doc, dict):
        p("is not a mapping of keys")
        return None
    return doc


def alint(*args):
    """Run alint: (exit code, stdout, stderr), or None when it is not installed."""
    try:
        r = subprocess.run(["alint", *args], capture_output=True, text=True, timeout=300)
    except FileNotFoundError:
        return None
    return r.returncode, r.stdout, r.stderr


def command_problem(value):
    """Why a command from app.yaml or code.yaml would not run, read as the runner reads it (a
    list, or a plain command line), or None."""
    if not (text(value) or (isinstance(value, list) and value)):
        return "is empty"
    try:
        run.as_argvs(value)
    except run.Refused as e:
        return f"is not a command the runner reads: {e}. Write it as a list of words, e.g. [bash, scripts/x.sh]"
    return None


def single_problem(value):
    """Why a start command is not one command (a start runs for the app's whole life, so it
    cannot be an `&&` chain), or None."""
    try:
        return None if len(run.as_argvs(value)) == 1 else "is an `&&` chain; a start is one command"
    except run.Refused:
        return None  # command_problem says why


EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # git's empty tree: the base of a repository with no commit
PACK_WRITES = (".alint.yml", "tests/changes.md", "tests/mutations.md")  # and everything under docs/


def pack_writes(path):
    """Whether the pack writes this path in its own format (docs/, .alint.yml, tests/changes.md,
    tests/mutations.md): never a lint configuration file, or the seal would leave it, and
    code.yaml itself, out of the architecture's record."""
    c = os.path.normpath(path).replace(os.sep, "/")
    return c == "docs" or c.startswith("docs/") or c in PACK_WRITES


def untouched(files, p):
    """The interview's view of lint.config: each file as HEAD has it (a foundation has none yet; a
    feature sprint has the base's, sealed). Changed is anything git shows against HEAD: staged
    (an edit, an add, a delete, either side of a rename), not staged, or untracked (ignored files
    too)."""
    if not files:
        return
    head = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], capture_output=True, text=True, timeout=60)
    head = head.stdout.strip() if head.returncode == 0 else EMPTY_TREE
    touched = set()
    for cmd in (["diff", "--cached", "--name-only", "--no-renames", "-z", head],
                ["diff", "--name-only", "--no-renames", "-z"],
                ["ls-files", "-z", "--others"]):
        r = subprocess.run(["git", "--literal-pathspecs", *cmd, "--", *files], capture_output=True, text=True, timeout=60)
        if r.returncode:
            return p(f"lint.config: git {cmd[0]} fails (exit {r.returncode}): {r.stderr.strip()[:300]}")
        touched |= {os.path.normpath(x) for x in r.stdout.split("\0") if x}
    for f in files:
        if os.path.normpath(f) in touched:
            p(f"lint.config: {f} is written or changed here: the architecture names the lint configuration "
              "files and writes none (a foundation's delivery writes them; a feature sprint changes one "
              "through interview/unseal.yaml)")


def lint_block(doc, p, mode):
    lint = doc.get("lint")
    if lint == "none":
        return  # the architect decided the product has no linter (base question C1)
    if not isinstance(lint, dict):
        return p("no `lint` block: the linter's and the formatter's configuration files (config) and command (command)")
    files = lint.get("config")
    if not isinstance(files, list) or not files or not all(text(f) for f in files):
        p("lint.config must be a list of the linter's and the formatter's configuration files, paths from the repository root")
        files = []
    inside = []
    for f in files:
        f = str(f)
        if os.path.isabs(f) or os.path.normpath(f).split(os.sep)[0] == "..":
            p(f"lint.config: {f} is not a path inside the repository")
        elif pack_writes(f):
            p(f"lint.config: {f} is a file the pack writes (docs/, .alint.yml, tests/changes.md, "
              "tests/mutations.md), not a configuration file of the linter or the formatter")
        elif mode is None and not os.path.isfile(f):
            p(f"lint.config: {f} is not on disk")
        else:
            inside.append(f)
    if mode == "--interview":
        untouched(inside, p)
    why = command_problem(lint.get("command"))
    if why:
        p(f"lint.command must say what runs the linter (exits 0 when clean, run from the repository root): it {why}")
    if "install" in lint:
        why = command_problem(lint.get("install"))
        if why:
            p(f"lint.install, when given, must say what the command needs installed first: it {why}")


def tests_block(doc, p):
    if not text(doc.get("environment")):
        p("no `environment`: the one environment every example runs in")
    b = doc.get("budget")
    if not isinstance(b, dict) or not all(seconds(b.get(k)) for k in ("suite_seconds", "test_seconds")):
        p("budget must be {suite_seconds: <n>, test_seconds: <n>}, seconds above 0")
    costs = doc.get("costs")
    if not isinstance(costs, dict) or not seconds(costs.get("default")):
        p("costs must give `default`, the seconds an example of no named kind takes")
    elif not all(seconds(v) for v in costs.values()):
        p("costs: every kind's cost must be seconds above 0: "
          + ", ".join(f"{k}: {v!r}" for k, v in costs.items() if not seconds(v)))
    if "state" in doc:
        state_block(doc["state"], p)
    if "standard_checks" in doc and standard_sizes(doc["standard_checks"]) is False:
        p("standard_checks must be {sizes: [[<width>, <height>], ...]}, the screen sizes the standard checks "
          "read each page at, or none: they do not run")


NAME = re.compile(r"^[A-Za-z0-9_]+$")


def state_block(state, p):
    """`state`: every table a test's setup writes directly, and each column it writes there."""
    if not isinstance(state, list):
        return p("state must be a list of {table, columns}: every table a test's setup writes, and its columns")
    tables = set()
    for i, e in enumerate(state, 1):
        if not isinstance(e, dict) or set(e) != {"table", "columns"}:
            p(f"state entry {i} must be {{table, columns}}, not {e!r}")
            continue
        t, cols = e["table"], e["columns"]
        if not isinstance(t, str) or not NAME.fullmatch(t):
            p(f"state entry {i}: table {t!r} is not a name (letters, digits, _)")
        elif t in tables:
            p(f"state: table {t} is listed twice")
        else:
            tables.add(t)
        if not isinstance(cols, list) or not cols:
            p(f"state entry {i} ({t}): columns must be a list of the columns the setup writes, not empty")
            continue
        bad = [c for c in cols if not isinstance(c, str) or not NAME.fullmatch(c)]
        if bad:
            p(f"state entry {i} ({t}): {', '.join(repr(c) for c in bad)} is not a column name (letters, digits, _)")
        twice = sorted({c for c in cols if isinstance(c, str) and cols.count(c) > 1})
        if twice:
            p(f"state entry {i} ({t}): column {', '.join(twice)} is listed twice")


def app_spec(path, problems):
    p = lambda msg: problems.append(f"{path}: {msg}")  # noqa: E731
    if not os.path.isfile(path):
        return p("is missing: it says how the gates start the app (app: start, ready)")
    doc = load(path, p)
    if doc is None:
        return
    v = appform.version(doc)
    if v is None:
        return p(f"version must be 1 or 2 (it is {doc.get('version')!r}); a new foundation writes version 2")
    if v == 2:
        for line in appform.problems_v2(doc, "."):
            p(line)
        reference_spec(doc, p)
        return
    app = doc.get("app")
    if not isinstance(app, dict):
        return p("no `app`: how the gates start the work being built")
    why = command_problem(app.get("start")) or single_problem(app.get("start"))
    if why:
        p(f"app.start must be the command that serves the app on $PORT: it {why}")
    if not (isinstance(app.get("ready"), str) and app["ready"].startswith("/")):
        p("app.ready must be a path (starting with /) that answers 2xx once the app is up")
    if "cwd" in app and not text(app["cwd"]):
        p("app.cwd, when given, must not be empty")
    elif "cwd" in app and (os.path.isabs(str(app["cwd"])) or ".." in str(app["cwd"]).split("/")):
        p("app.cwd must be a folder inside the repository (relative, no '..')")
    for key in ("reset", "stop"):
        if key in app:
            why = command_problem(app[key])
            if why:
                p(f"app.{key}, when given, {why}")
    reference_spec(doc, p)


def reference_spec(doc, p):
    ref = doc.get("reference")
    if ref is not None:
        if not isinstance(ref, dict):
            p("reference must say how to start the source the work copies, or its url")
        elif not text(ref.get("url")) and not (ref.get("start") and isinstance(ref.get("ready"), str)
                                                 and ref["ready"].startswith("/")):
            p("reference needs `start` and `ready` (a path), or a `url`")
        elif ref.get("start"):
            why = command_problem(ref["start"]) or single_problem(ref["start"])
            if why:
                p(f"reference.start {why}")
            for key in ("reset", "stop"):
                if key in ref:
                    why = command_problem(ref[key])
                    if why:
                        p(f"reference.{key}, when given, {why}")


def check(path, seen, links, problems, mode, settled, standards=None):
    p = lambda msg: problems.append(f"{path}: {msg}")  # noqa: E731
    doc = load(path, p)
    if doc is None:
        return 0
    stem = os.path.splitext(os.path.basename(path))[0]
    if doc.get("area") != stem:
        p(f"area must be {stem!r}, the file's stem (it is {doc.get('area')!r})")
    log = doc.get("owner_log", LOG)
    if log != LOG:
        p(f"owner_log must be {LOG}, the log the requirements workflow writes")
    decisions = doc.get("decisions")
    if not isinstance(decisions, list):
        p("no `decisions` list")
        decisions = []
    said = None  # the architect's answers, read once
    brief = open(BRIEF).read() if os.path.isfile(BRIEF) else None
    for i, d in enumerate(decisions, 1):
        if not isinstance(d, dict):
            p(f"decision {i} is not a mapping")
            continue
        did = str(d.get("id", ""))
        where = f"decision {did or i}"
        if not re.fullmatch(r"A\d+", did):
            p(f"{where}: id must be A<number>")
        elif did in seen:
            p(f"{where}: id used twice" + (f" (also in {seen[did]})" if seen[did] != path else ""))
        else:
            seen[did] = path
        if not text(d.get("decision")):
            p(f"{where}: no `decision` saying what is decided")
        src = d.get("source")
        by = src.get("by") if isinstance(src, dict) else None
        if by not in SOURCES:
            p(f"{where}: source.by must be one of {', '.join(SOURCES)}")
        else:
            field = SOURCES[by]
            if not text(src.get(field)):
                p(f"{where}: by: {by} needs `{field}`")
            other = [k for k in set(SOURCES.values()) - {field} if k in src]
            if other:
                p(f"{where}: source has exactly one form; by: {by} takes `{field}`, not {', '.join(other)}")
            if by == "brief" and text(src.get("quote")):
                if brief is None:
                    p(f"{where}: by: brief, and {BRIEF} is not there")
                elif norm(src["quote"]) not in norm(brief):
                    p(f"{where}: by: brief needs the brief's words as they stand in {BRIEF}")
            if by == "standard" and standards is not None:
                standards.append((path, where, d))
            if by == "architect" and text(src.get("quote")):
                lp = os.path.join(ARCH, LOG)
                if said is None:
                    said = answered_text(lp) if os.path.isfile(lp) else ""
                if not os.path.isfile(lp):
                    p(f"{where}: by: architect, and {lp} is not there")
                elif norm(src["quote"]) not in norm(said):
                    p(f"{where}: by: architect needs the architect's words as they stand in an answer of {LOG}")
        settles = d.get("settles", [])
        if not isinstance(settles, list) or not all(isinstance(q, str) and re.fullmatch(r"[QX]\d+", q) for q in settles):
            p(f"{where}: settles must be a list of question ids (Q<n>, X<n>)")
        else:
            settled.update(settles)
        v = d.get("verify")
        keys = list(v) if isinstance(v, dict) else []
        if len(keys) > 1:
            # A flow-style `{review: a, b}` parses as two keys (`b` with no value): the decision
            # would fall out of the order's `review` list without a word.
            p(f"{where}: verify has {len(keys)} keys ({', '.join(map(repr, keys))}), not one: alint, review or operator;"
              " in a `{...}` mapping, quote a value that holds a comma")
        elif len(keys) != 1 or keys[0] not in VERIFY:
            p(f"{where}: verify must have exactly one key: alint (a rule id of {ALINT}), review (how a reviewer checks it) or operator (what a person observes after deployment)")
        elif not text(v[keys[0]]):
            p(f"{where}: verify.{keys[0]} is empty")
        elif keys[0] == "alint":
            links.append((path, did, v["alint"].strip()))
    if stem == "code":
        lint_block(doc, p, mode)
    if stem == "tests":
        tests_block(doc, p)
    return len(decisions)


def catalogue_entries():
    """The catalogue's questions by id ({} when there is none)."""
    if not os.path.isfile(CATALOGUE):
        return {}
    try:
        doc = yaml.safe_load(open(CATALOGUE)) or []
    except yaml.YAMLError:
        return {}
    return {str(q.get("id")): q for q in doc if isinstance(q, dict)} if isinstance(doc, list) else {}


ANSWER_LINE = re.compile(r"^\s*[-*]?\s*(Q\d+|X\d+)\s*:[ \t]*(\S.*)$", re.I | re.M)
LEFT_ALONE = re.compile(r"standard[\s.!]*", re.I)


class Log:
    """The architect's log, read for the base questions' rule: which questions are left to their
    default, and which are answered `none`. A `Qn:` line is the architect's word on Qn, and the
    last one in the log counts: `Qn: standard` leaves it to its default, `Qn: none` decides
    nothing, any other words answer it. `Qn: standard` alone leaves it to its default; with more
    words after it, the line is the architect's words. `rest: standard` (every question asked so far) and
    `all: standard` (every question of the sprints whose questions that round asked: an earlier
    sprint's `all:` never answers a later sprint's questions) cover only a question no `Qn:` line
    answers: a question answered in words beside them, or in a later round, is not left to its
    default (rc.24 S0, P8: requirements.py's reading counts it, a gap kept there for now)."""

    def __init__(self, path, entries):
        rounds = owner_rounds(open(path).read()) if os.path.isfile(path) else []
        self.entries = entries
        self.own, self.covered, self.all_sprints, asked = {}, set(), set(), set()
        for ids, answer in rounds:
            asked |= ids
            for m in ANSWER_LINE.finditer(answer):
                q, said = m.group(1).upper(), m.group(2).strip()
                self.own[q] = ("standard" if LEFT_ALONE.fullmatch(said) else
                               "none" if re.fullmatch(r"none\W*", said, re.I) else "words")
            for m in DELEGATE.finditer(answer):
                who = m.group(1).upper()
                if who == "ALL":
                    self.all_sprints |= {str(entries[i].get("sprint")) for i in ids if i in entries}
                elif who == "REST":
                    self.covered |= set(asked)

    def left(self, q):
        q = q.upper()
        if self.own.get(q) == "standard":
            return True
        return q not in self.own and (q in self.covered
                                      or str(self.entries.get(q, {}).get("sprint")) in self.all_sprints)

    def none(self, q):
        return self.own.get(q.upper()) == "none"


def base_rule(entries, standards, log, problems):
    """rc.24: in a catalogue that holds a base question, every `by: standard` decision is a
    question's default the architect left to it, (a) to (d) of the module's text."""
    for path, where, d in standards:
        p = lambda msg: problems.append(f"{path}: {where}: {msg}")  # noqa: E731
        settles = d.get("settles")
        settles = [q for q in settles if isinstance(q, str)] if isinstance(settles, list) else []
        if not settles:
            p("by: standard settles no question: a standard is written only as the default of a question the "
              "architect left to it")
            continue
        for q in settles:
            entry = entries.get(q)
            if entry is None and q.startswith("Q"):
                continue  # coverage says the catalogue has no such question
            default = (entry or {}).get("default")
            if not text(default):
                p(f"by: standard, but {q} has no default: only the brief or the architect answers it")
            elif not log.left(q):
                own = log.own.get(q.upper())
                p(f"by: standard, but the architect answered {q} in words: write the decision `by: architect`, quoting them"
                  if own == "words" else
                  f"by: standard, but the architect answered '{q}: none': it makes no decision; list {q} in {NO_DECISION} "
                  "with those words" if own == "none" else
                  f"by: standard, but the architect has not left {q} to its default ('{q}: standard', "
                  f"'rest: standard' after it was asked, or 'all: standard'): ask it")
            elif entry.get("base") and not (norm(default) in norm(d.get("decision", ""))
                                            and norm((d.get("source") or {}).get("standard", "")) == norm(entry.get("standard", ""))):
                p(f"by: standard must hold {q}'s default as the catalogue gives it, and name its `standard`")


def coverage(settled, problems, entries=None, log=None):
    if not os.path.isfile(CATALOGUE):
        return
    catalogue = {str(q.get("id")) for q in (yaml.safe_load(open(CATALOGUE)) or []) if isinstance(q, dict)}
    none = {}
    if os.path.isfile(NO_DECISION):
        none = yaml.safe_load(open(NO_DECISION)) or {}
        if not isinstance(none, dict) or not all(text(v) for v in none.values()):
            problems.append(f"{NO_DECISION}: each entry is `Qn: <why it needs no decision>`")
            none = {}
    none = {str(k) for k in none}
    for q in sorted(catalogue - settled - none, key=lambda x: int(x[1:])):
        problems.append(f"{CATALOGUE}: {q} is settled by no decision (`settles`) and not in {NO_DECISION}")
    for q in sorted(settled & none):
        problems.append(f"{q} is both settled by a decision and listed in {NO_DECISION}")
    for q in sorted((none - settled) & catalogue, key=lambda x: int(x[1:]) if x[1:].isdigit() else 0):
        if log is not None and (entries or {}).get(q, {}).get("base") and not log.none(q):
            problems.append(f"{NO_DECISION}: {q} is a base question: it leaves only by the architect's '{q}: none'; "
                            "settle it with a decision, or ask it")
    for q in sorted((settled | none) - catalogue):
        if q.startswith("Q"):
            problems.append(f"{q} is listed as settled, and {CATALOGUE} has no such question")


def settled_check(settled, standards, problems):
    """Every question of the catalogue settled (coverage), and, when the catalogue holds a base
    question, every `by: standard` decision held to the architect's word (base_rule)."""
    entries = catalogue_entries()
    log = None
    if any(q.get("base") for q in entries.values()):  # rc.24: no decision enters without the architect's word
        log = Log(os.path.join(ARCH, LOG), entries)
        base_rule(entries, standards, log, problems)
    coverage(settled, problems, entries, log)


def alint_rules(problems, links):
    """.alint.yml loads, and every verify.alint names one of its rules."""
    if not os.path.isfile(ALINT):
        problems.append(f"{ALINT} is missing: the rules the decisions link to")
        return
    r = alint("validate-config", "-f", "json", ALINT)
    if r is None:
        problems.append("alint is not installed, so the links to .alint.yml cannot be checked")
        return
    code, out, err = r
    try:
        verdict = json.loads(out)
    except ValueError:
        verdict = {"valid": code == 0, "error": (out + err).strip()}
    if code or not verdict.get("valid"):
        problems.append(f"{ALINT}: alint validate-config fails: {verdict.get('error') or (out + err).strip()}")
        return
    code, out, err = alint("list", "-f", "json", "-c", ALINT)
    try:
        ids = {str(x.get("id")) for x in json.loads(out).get("rules") or []}
    except (ValueError, AttributeError):
        problems.append(f"{ALINT}: alint list fails (exit {code}): {(err or out).strip()[:300]}")
        return
    for path, did, rule in links:
        if rule not in ids:
            problems.append(f"{path}: decision {did}: verify.alint names {rule!r}, which is no rule of {ALINT}")


def main():
    args = sys.argv[1:]
    if args not in ([], ["--form-only"], ["--interview"]):
        print(__doc__)
        return 2
    mode = args[0] if args else None
    problems, seen, links, settled, standards = [], {}, [], set(), []
    files = sorted(f for f in glob.glob(os.path.join(ARCH, "*.yaml")) if os.path.basename(f) != "app.yaml")
    for name in ("code.yaml", "tests.yaml"):
        if not os.path.isfile(os.path.join(ARCH, name)):
            problems.append(f"{ARCH}/{name} is missing")
    count = sum(check(f, seen, links, problems, mode, settled, standards) for f in files)
    settled_check(settled, standards, problems)
    app_spec(os.path.join(ARCH, "app.yaml"), problems)
    alint_rules(problems, links)
    for line in problems:
        print(line)
    if problems:
        return 1
    print(f"architecture: {len(files)} file(s), {count} decision(s), {len(links)} linked to {ALINT}, pass the form check"
          + {"--form-only": " (form only: the lint configuration files were not looked for)",
             "--interview": " (interview: no lint configuration file written or changed)"}.get(mode, ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
