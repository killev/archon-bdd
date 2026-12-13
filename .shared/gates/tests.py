#!/usr/bin/env python3
"""Gate 3: the UI tests against the requirements, checked by script alone.

The gate starts what the tests meet itself (<pack>/.shared/gates/serve.py, as
docs/architecture/app.yaml says), each on a free port, and gives the tests its address
in BASE_URL; it stops everything after.

  tests.py static     every test names the examples it checks (@R1.a in its title),
                      every browser-checked example has a test, the tests meet the
                      app only through its public interface, and they take their
                      address from BASE_URL;
  tests.py static --foundation
                      a product's foundation: at least one test is listed (the
                      placeholder page's), and a test that names no example is
                      accepted; every other rule of `static` holds;
  tests.py red        the new or changed tests fail on a check against the app as it
                      is now: the tests of a change, before code. On a product with a
                      foundation (app.yaml version 2, or docs/pack/foundation.json) that is the
                      working foundation: its start, its reset (the seed) and its stop
                      must all succeed, or the gate fails; there is never a blank page.
                      Only an older product's tree with no app yet (no app in app.yaml, its
                      folder or the file its start command runs not there) meets a blank
                      page at every address. A test counts as red only when it fails on a
                      check (an assertion): not when the runner itself reports an error,
                      exits other than with failed tests, or is refused; not when its
                      error is the harness's (no connection, a browser that does not
                      start, a closed page), a server error (5xx) or its own code; and
                      not when the app is not well after the tests (a service down,
                      `ready` not answering): then no failure proves anything;
  tests.py reference  the tests of every example marked `on_reference` pass on the
                      reference, the source the work copies: run before any code,
                      so a test asking for what the source does not do is caught
                      before anyone builds it;
  tests.py red|reference --only tests/<file>...
                      the same, of the tests of the named files alone (validate.sh
                      tests --only: the tests writer's shorter run while it works);
                      the pack's own gates never pass --only;
  tests.py final      every test passes, each feature within its own time budget;
                      and the pack's standard checks hold on every page the tests
                      opened: no text is cut off by its own box (clipped.js), in the
                      tests' own pages as they left them (page-report.js, put in by
                      the proxy) and in each page loaded afresh at every screen size
                      docs/architecture/tests.yaml's `standard_checks` names (absent:
                      settings.yaml `standard_sizes`; `none`: no standard check runs),
                      in Chromium from the tests' own packages (standard.mjs), but on
                      the pages whose path is or starts with one of its
                      `standard_skip` (a vendor's admin the product does not style);
  tests.py history    the branch's history shows requirements and tests before any
                      code, the new tests failing on a check at the last commit
                      before code, and every test (by its full title), every other
                      file under tests/ (by its path) and the requirements changed
                      after that commit given a reason by a line tests/changes.md
                      gained after it: "- `<title or path>`: <why>", and
                      "requirements: <why>" for the requirements.
                      What a changed path is: under docs/ but docs/pack/
                      (requirements and architecture), .alint.yml and the frozen
                      set's named files are the requirements; under tests/ the
                      tests; the rest of docs/pack/ (docs/pack/frozen.json), .archon/, *.md and
                      .gitignore none of the three; everything else code.

The features are docs/requirements/*.yaml but the question catalogues
(*questions.yaml). Features whose file says `status: deferred` are not built yet: their
examples wait. A feature without its own `budget` has the one
docs/architecture/tests.yaml gives (else <pack>/.shared/gates/settings.yaml's). Before each run
of the tests, the app's `reset` (docs/architecture/app.yaml) puts its data back; tests/run.sh
is given the copy under test (serve.App.test_values), so each test can set up the data it
needs in that copy (tests-format.md).

Usage: tests.py static [--foundation]|red [--only <file>...]|reference [--only <file>...]|final|history
(run from the repository root)
Prints what fails, one line each, and exits 1 when anything does.
"""
import contextlib
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import yaml

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve  # noqa: E402
import run  # noqa: E402  product commands: argument lists, strict bash
import safe  # noqa: E402  the one deleter
import frozen  # noqa: E402  the frozen set's named files (the order requirements, tests, code)

ROOT = os.getcwd()
HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = yaml.safe_load(open(os.path.join(HERE, "settings.yaml")))
REQUIREMENTS = "docs/requirements"
TESTS_YAML = "docs/architecture/tests.yaml"
CODE_YAML = "docs/architecture/code.yaml"
TAG = re.compile(r"@(R\d+\.[a-z0-9]+)(?![\w.-])")
SOURCE = re.compile(r"\.[cm]?[jt]sx?$")
# How a test may not meet the app: its source, its styles, ids or classes, code run
# inside it, or a fixed wait. (pattern, why, whether strings are kept when matching.)
FORBIDDEN = [
    (re.compile(r"\.(evaluate|evaluateHandle|evaluateAll)\s*\("), "runs code in the page", False),
    (re.compile(r"\$\$?eval\s*\("), "runs code in the page", False),
    (re.compile(r"\b(addInitScript|addScriptTag|addStyleTag|exposeFunction|route)\s*\("), "changes the page", False),
    (re.compile(r"\.content\s*\(\s*\)|\b(innerHTML|outerHTML)\b"), "reads the page's source", False),
    (re.compile(r"\.locator\s*\(\s*(['\"`])(?!(body|html)\1)"), "finds an element by selector", True),
    (re.compile(r"getAttribute\s*\(\s*['\"`](class|style|id)['\"`]"), "reads a class, style or id", True),
    (re.compile(r"\bgetByTestId\b"), "finds an element by test id", False),
    (re.compile(r"\bwaitForTimeout\s*\("), "waits a fixed time", False),
    (re.compile(r"\b(readFile|readFileSync)\b|\bfs\.\w+\s*\("), "reads files", False),
    (re.compile(r"\.send\s*\(\s*['\"`]((CSS|DOM|DOMSnapshot|Runtime|Debugger|Fetch|Tracing)\.|"
                r"Page\.getResourceContent|Network\.getResponseBody)"),
     "reads the page's styles, document or source, runs code in it, or intercepts its requests, "
     "through the devtools protocol", True),
]
HARNESS = re.compile(r"net::ERR_|ECONNREFUSED|ECONNRESET|EPIPE|socket hang up|webServer|Process from config|"
                     r"browserType\.launch|Executable doesn't exist|Target page, context or browser has been closed|"
                     r"Target closed|Browser closed|browser has disconnected|Worker process exited|"
                     r"page\.goto: Timeout|Navigation failed")
# An answer of the server's own failure (5xx) where a test expected a page: the app or a service
# it needs broke, which is no check of the change.
SERVER_ERROR = re.compile(r"^\s*Received(?: value)?:\s*5\d\d\s*$|\bstatus(?: code)?:?\s*5\d\d\b|"
                          r"\b5\d\d (Internal Server Error|Bad Gateway|Service Unavailable|Gateway Timeout)\b",
                          re.I | re.M)
# An assertion's own evidence: a matcher call, or the matcher's Expected / Received lines.
CHECK = re.compile(r"expect\([^\n]*?\)\.(?:not\.)?(?:to[A-Z]\w*|resolves|rejects)|"
                   r"^\s*(Expected|Received)( [a-z]+)*:", re.M)
# An action that found nothing (a click, a fill, a wait for an element) or a test that ran out of
# time without an assertion: the page lacks what the test acts on, which no assertion has said.
ACTION = re.compile(r"\b(locator|page|frame|elementHandle|keyboard|mouse)\.\w+: (Timeout|Error)|"
                    r"Test timeout of \d+ms exceeded|waiting for (getBy|locator)")
LIMIT = 900  # seconds any one Playwright run may take before it is stopped


def yaml_of(path):
    """A YAML file's mapping, or {} when it is not there or not a readable mapping."""
    try:
        doc = yaml.safe_load(open(path)) if os.path.isfile(path) else {}
    except yaml.YAMLError:
        return {}
    return doc if isinstance(doc, dict) else {}


def default_budget(root="."):
    """The budget of a feature that gives none: docs/architecture/tests.yaml's, else
    settings.yaml's (suite seconds, test seconds)."""
    b = yaml_of(os.path.join(root, TESTS_YAML)).get("budget")
    b = b if isinstance(b, dict) else {}
    return b.get("suite_seconds", SETTINGS["suite_seconds"]), b.get("test_seconds", SETTINGS["test_seconds"])


def requirements(root=".", deferred=None):
    """The browser-checked examples and the budgets of the features being built (not
    those deferred, whose example ids go into `deferred`)."""
    examples, budgets = {}, {}
    suite, each = default_budget(root)
    for f in sorted(glob.glob(os.path.join(root, REQUIREMENTS, "*.yaml"))):
        if f.endswith("questions.yaml"):  # a question catalogue or the lenses' questions, not a feature
            continue
        doc = yaml.safe_load(open(f)) or {}
        if doc.get("status") == "deferred":
            if deferred is not None:
                deferred.update(e["id"] for r in doc.get("rules") or [] for e in r.get("examples") or [])
            continue
        b = doc.get("budget") or {}
        budgets[f] = (b.get("suite_seconds", suite), b.get("test_seconds", each))
        for r in doc.get("rules") or []:
            if r.get("verify") == "review":
                continue
            for e in r.get("examples") or []:
                examples[e["id"]] = {"file": f, "on_reference": bool(e.get("on_reference"))}
    return examples, budgets


def browser_examples(root):
    """{id: the example as written} of every browser-checked example of the features being
    built in `root` (not deferred, not of a rule checked by review)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(root, REQUIREMENTS, "*.yaml"))):
        if f.endswith("questions.yaml"):
            continue
        doc = yaml_of(f)
        if doc.get("status") == "deferred":
            continue
        for r in doc.get("rules") or []:
            if isinstance(r, dict) and r.get("verify") != "review":
                for e in r.get("examples") or []:
                    if isinstance(e, dict):
                        out[str(e.get("id"))] = json.dumps(e, sort_keys=True, default=str)
    return out


def playwright(args, cwd=None, base_url=None, app=None):
    """Run tests/run.sh with a JSON report against `base_url`, the runner's output in a folder of
    the gate's (discarded with the report): the report, the seconds. With
    `app` (the copy under test, behind `base_url` or a proxy to it), also that copy's values
    (serve.App.test_values), so each test can set up the data it needs in that copy."""
    report_dir = safe.make("gate-report")
    out = os.path.join(report_dir, "report.json")
    # BASE_URL is always given: a listing (--list) gets an address nothing answers, so a runner
    # that reads it is not refused for discovery (tests-format.md, Layout).
    values = {"PLAYWRIGHT_JSON_OUTPUT_FILE": out, "PLAYWRIGHT_JSON_OUTPUT_NAME": out,
              "BASE_URL": base_url or "http://127.0.0.1:9"}
    if app is not None:
        values.update(app.test_values())
    here = cwd or os.getcwd()
    t = time.time()
    try:
        # --output: the runner's own files (traces, screenshots) go to the gate's folder, never
        # into the checkout, where a formatter or the history would meet them
        p = run.Command(["bash", "tests/run.sh"], here, values,
                        args=["--reporter=json", f"--output={os.path.join(report_dir, 'output')}", *args],
                        label="tests/run.sh").run(timeout=LIMIT)
        tail = (p.stdout + p.stderr)[-2000:]
        code = p.returncode
    except run.Refused as e:
        tail, code = f"tests/run.sh was refused, not run: {e}", None
    except subprocess.TimeoutExpired:
        tail, code = f"stopped after {LIMIT} s", None
    took = time.time() - t
    try:
        raw = run.read_child(out)  # written by the product's runner: no link, no FIFO, bounded
        rep = json.loads(raw) if raw is not None else {"errors": [{"message": tail}]}
        if not isinstance(rep, dict):
            raise ValueError("the report is not a JSON object")
    except ValueError as e:
        rep = {"errors": [{"message": f"{tail} ({e})"}]}
    safe.discard_quietly(report_dir)
    rep["_exit"] = code  # the runner's status: None when it was refused or stopped
    return rep, took


def errors(rep):
    return " ".join(e.get("message", "")[:300] for e in rep.get("errors") or [])


def tests_of(rep):
    """Each test of a report: title, file, line, tags, status, seconds, error."""
    out = []
    def walk(s):
        for sp in s.get("specs", []):
            for te in sp.get("tests", []):
                res = te.get("results") or [{}]
                err = " ".join(e.get("message", "") for r in res for e in (r.get("errors") or []))
                tags = set(TAG.findall(sp["title"])) | {t.lstrip("@") for t in sp.get("tags", [])
                                                        if TAG.fullmatch(t if t.startswith("@") else "@" + t)}
                out.append({"title": sp["title"], "file": sp.get("file", ""), "line": sp.get("line", 0),
                            "tags": tags, "status": te.get("status"),
                            "seconds": sum(r.get("duration", 0) for r in res) / 1000, "error": err})
        for c in s.get("suites", []):
            walk(c)
    for s in rep.get("suites", []):
        walk(s)
    return out


def failure_of(t):
    """Why a test failed: `check` (an assertion of what it checks: a matcher's own evidence),
    `harness` (no connection, a browser that did not start, a closed page: the runner or the
    app's reach), `server` (the app answered with its own failure, 5xx), `action` (a click, a
    fill or a wait that found nothing, or the test's time ran out, with no assertion), `code`
    (the test's own code). A message with an assertion and a harness or server failure is the
    latter: the assertion proves nothing."""
    err = t.get("error") or ""
    if HARNESS.search(err):
        return "harness"
    if SERVER_ERROR.search(err):
        return "server"
    if CHECK.search(err):
        return "check"
    return "action" if ACTION.search(err) else "code"


def on_check(t, strict=True):
    """A test failed on what it checks, not on the harness, a server error or its own code. Not
    `strict` (the mutation step: a mutant that removes what a test acts on is caught by it), an
    action that found nothing counts too."""
    return t["status"] in ("unexpected", "failed", "timedOut") \
        and failure_of(t) in (("check",) if strict else ("check", "action"))


def runner_failure(rep):
    """Why the test runner's run as a whole cannot be read as its tests' results, or None: it
    was refused or stopped, exited other than 0 (all passed) or 1 (tests failed), or reported
    an error of its own besides the tests' (a global setup, a configuration, a worker that died)."""
    code = rep.get("_exit")
    if code is None:
        return "the runner did not run to its end: " + (errors(rep)[:300] or "no report")
    if code not in (0, 1):
        return f"the runner exited {code}: " + (errors(rep)[:300] or "no error reported")
    if rep.get("errors"):
        return "the runner reported an error besides the tests' own: " + errors(rep)[:300]
    return None


def test_sources(root="."):
    return sorted(f for f in glob.glob(os.path.join(root, "tests/**/*"), recursive=True)
                  if "node_modules" not in f and SOURCE.search(f) and os.path.isfile(f))


def strip_strings(code):
    return re.sub(r"'(\\.|[^'\\])*'|\"(\\.|[^\"\\])*\"|`(\\.|[^`\\])*`", "''", code)


def grep_for(ids):
    return "|".join("@" + re.escape(i).replace("\\.", "\\.") + "(?![\\w.-])" for i in sorted(ids))


def start_script_missing(entry, root):
    """The file the app's start command runs, when it names one (`bash scripts/start.sh`,
    `node server.js`, `./run`) and it is not in the tree yet: the app's code is not written. The
    command is read as the runner reads it (run.as_argvs); one it refuses is not "missing": the
    start then fails with the runner's reason, and the app is never taken for absent."""
    try:
        argvs = run.as_argvs(entry.get("start") or "")
    except run.Refused:
        return None
    cwd = os.path.join(root, entry.get("cwd", "."))
    for w in argvs[0]:
        if w.startswith(("-", "@@")) or "=" in w:
            continue
        if "/" in w or re.search(r"\.(sh|bash|[cm]?js|ts|py|rb)$", w):
            return None if os.path.exists(os.path.join(cwd, w)) else w
    return None


class AppFailure(RuntimeError):
    """The app is there and failed: at its start, its reset (the seed) or its stop."""

    def __init__(self, phase, why):
        super().__init__(f"{phase}: {why}")
        self.phase, self.why = phase, why


def has_foundation(entry, root):
    """The product has a foundation: app.yaml says version 2 (whatever its `app` holds), its app
    declares services, or docs/pack/foundation.json is in the tree. Its app is always there; it never
    meets a blank page."""
    if os.path.lexists(os.path.join(root, frozen.PACK, "foundation.json")):
        return True
    if entry and (entry.get("_version") == 2 or entry.get("services")):
        return True
    doc = yaml_of(os.path.join(root, serve.APP_YAML))
    return doc.get("version") not in (None, 1)


@contextlib.contextmanager
def app_or_blank(root):
    """(url, why blank or None, the App or None): the app as the tree at `root` starts it, reset.

    A product with a foundation (has_foundation): its app must start, its reset (the seed) must
    pass and its stop must leave nothing, or AppFailure says which failed; never a blank page.
    An older product (app.yaml version 1, or none) whose app is not there yet (no app in
    app.yaml, its folder not in the tree, or the file its start command runs not in the tree)
    gets a blank page at every address; one whose app is there and does not start raises: a
    broken app is never taken for an absent one."""
    entry = serve.spec("app", root)
    entry = entry if isinstance(entry, dict) else None  # an `app` that is no mapping is no app
    if has_foundation(entry, root):
        if not isinstance(entry, dict) or entry.get("_version") != 2:
            raise AppFailure("start", f"{serve.APP_YAML} gives no app of version 2, and the product has a "
                                      "foundation")
        missing = start_script_missing(entry, root)
        if missing:
            raise AppFailure("start", f"{missing}, the file the app's start runs, is not in the tree: a "
                                      "foundation's app is always there")
        a = serve.App(entry, root, strict_stop=True)
        try:
            a.__enter__()
        except (RuntimeError, FileNotFoundError) as e:
            raise AppFailure("start", str(e))
        failed = False
        try:
            try:
                a.reset()
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                raise AppFailure("reset (the seed)", str(e))
            yield a.url, None, a
        except BaseException:
            failed = True
            raise
        finally:
            try:
                a.__exit__(None, None, None)
            except RuntimeError as e:
                if not failed:
                    raise AppFailure("stop", str(e))
                print(f"warning: and the app's stop failed too: {e}", file=sys.stderr)
        return
    if entry and start_script_missing(entry, root):
        entry = None
    if entry:
        try:
            a = serve.App(entry, root)
            a.__enter__()
        except FileNotFoundError:
            entry = None
        else:
            try:
                a.reset()
                yield a.url, None, a
            finally:
                a.__exit__(None, None, None)
            return
    with serve.Blank() as b:
        yield b.url, "the app is not there yet", None


def static(problems, foundation=False):
    """`foundation`: a product's foundation, which has no example and writes one test, of its
    placeholder page: at least one test is listed, and a test with no example is accepted."""
    waiting = set()
    examples, _ = requirements(deferred=waiting)
    rep, _ = playwright(["--list"])
    tests = tests_of(rep)
    if foundation and not tests:
        said = errors(rep)
        problems.append("a foundation lists no test: it writes one, of its placeholder page"
                        + (f" (the listing: {said})" if said else ""))
    elif not tests and examples:
        problems.append("no tests listed: " + errors(rep))
    named = set()
    for t in tests:
        if not t["tags"] and not foundation:
            problems.append(f"{t['file']}:{t['line']} '{t['title']}' names no example (@R<n>.<x>); a foundation's "
                            "placeholder test is removed by the first feature sprint's tests (tests-format.md, "
                            "\"The foundation's test\")")
        for tag in t["tags"]:
            if tag not in examples and tag not in waiting:
                problems.append(f"{t['file']}:{t['line']} '{t['title']}' names {tag}, no such browser-checked example")
            named.add(tag)
    for ex in sorted(set(examples) - named):
        problems.append(f"example {ex} ({examples[ex]['file']}) has no test")
    for f in test_sources():
        text = re.sub(r"//[^\n]*|/\*.*?\*/", "", open(f, encoding="utf-8", errors="replace").read(), flags=re.S)
        if re.search(r"playwright\.config\.", f):
            if re.search(r"\bwebServer\b", text):
                problems.append(f"{f}: starts its own server (webServer); the gates start the app and give its address in BASE_URL")
            if "BASE_URL" not in text:
                problems.append(f"{f}: does not take the address from BASE_URL")
            continue
        bare = strip_strings(text)
        for rx, why, strings in FORBIDDEN:
            for m in rx.finditer(text if strings else bare):
                n = (text if strings else bare)[:m.start()].count("\n") + 1
                problems.append(f"{f}:{n} {why}")
    if not os.path.isfile(serve.APP_YAML) or not serve.spec("app"):
        problems.append(f"{serve.APP_YAML} does not say how to start the app (app: start, cwd, ready)")
    return tests


WHY = {"harness": "on the harness (the runner, the browser or the app's reach), not a check",
       "server": "on a server error (the app or a service it needs broke), not a check",
       "action": "on an action that found nothing (a click, a fill or a wait) or on its time, not an assertion: "
                 "assert first that what it acts on is there (expect(...))",
       "code": "on its own code, not a check"}


def red(problems, only, label="red", root=".", files=()):
    """The tests titled in `only` (file, title) fail, each on a check: against the working app
    (a foundation's), or a blank page while an older product's app is not there yet. With
    `files`, the runner runs those test files alone."""
    unwell = None
    try:
        with app_or_blank(root) as (url, blank, app):
            before = app.snapshot() if app is not None else None
            unwell = app.health() if app is not None else None
            if unwell:
                unwell = f"before the tests: {unwell}"
            else:
                rep, _ = playwright([*files], cwd=root, base_url=url, app=app)
                unwell = app.health(since=before) if app is not None else None
    except AppFailure as e:
        problems.append(f"{label}: the app failed at its {e.phase}, so no test is judged red on it: {e.why}"); return
    except RuntimeError as e:
        problems.append(f"{label}: the app is there and does not start: {e}"); return
    if unwell and unwell.startswith("before the tests"):
        problems.append(f"{label}: the app was not well {unwell}: no test is judged red on it"); return
    why = runner_failure(rep)
    if why:
        problems.append(f"{label}: {why}: a failure of the run, not of a check; no test is judged red on it"); return
    if unwell:
        problems.append(f"{label}: the app was not well after the tests ({unwell}): a failure may be the app's or a "
                        "service's, not a check; no test is judged red on it"); return
    tests = {(t["file"], t["title"]): t for t in tests_of(rep)}
    if not tests:
        problems.append(f"{label}: no test ran: " + errors(rep)); return
    for key in sorted(only):
        t = tests.get(key)
        if t is None:
            problems.append(f"{label}: '{key[1]}' did not run")
        elif t["status"] == "expected":
            problems.append(f"{label}: '{key[1]}' passes before the code")
        elif t["status"] == "skipped":
            problems.append(f"{label}: '{key[1]}' was skipped")
        elif not on_check(t):
            problems.append(f"{label}: '{key[1]}' fails {WHY[failure_of(t)]}: {' '.join(t['error'].split())[:200]}")


def reference_line(t, ids):
    """A test that failed on the reference, on one line: the examples it checks, its title and its
    error whole (what it expected and what it got), colours dropped."""
    said = " ".join(re.sub(r"\x1b\[[0-9;]*m", "", t.get("error") or "").split())[:400]
    return (f"reference: [{','.join(sorted(set(t.get('tags') or []) & set(ids)))}] '{t['title']}' fails on the reference, "
            f"so it asks for what the source does not do: {said}")


def of_files(test_file, files):
    """Whether a test's file (as the runner reports it: from the tests' own folder, or from the
    repository root) is one of `files` (paths from the repository root, `tests/<file>`)."""
    f = test_file.replace(os.sep, "/")
    if any(p in (f, f"tests/{f}") for p in files):
        return True
    # A runner whose test folder is deeper than tests/ reports the path from there.
    return not os.path.isfile(f"tests/{f}") and any(p.startswith("tests/") and p.endswith(f"/{f}") for p in files)


def reference(problems, files=()):
    """The tests of every example marked on_reference pass on the reference. With `files`, only
    the tests of those files are run and judged."""
    examples, _ = requirements()
    ids = {x for x, e in examples.items() if e["on_reference"]}
    if not ids:
        print("reference: no example is marked on_reference"); return
    ref = serve.spec("reference")
    if not ref:
        problems.append(f"reference: examples are marked on_reference, and {serve.APP_YAML} has no reference"); return
    try:
        with serve.App(ref) as r:
            r.reset()
            rep, _ = playwright(["--grep", grep_for(ids), *files], base_url=r.url)
    except (RuntimeError, FileNotFoundError) as e:
        problems.append(f"reference: the reference does not start: {e}"); return
    tests = [t for t in tests_of(rep) if not files or of_files(t["file"], files)]
    if rep.get("errors"):
        problems.append("reference: the run did not finish cleanly: " + errors(rep))
    ran = set().union(*(t["tags"] for t in tests)) if tests else set()
    if files:
        print(f"reference: the tests of {', '.join(files)} alone (--only): an example whose tests are elsewhere is not judged")
    else:
        for x in sorted(ids - ran):
            problems.append(f"reference: no test of {x} ran on the reference")
    for t in tests:
        if t["status"] != "expected":
            problems.append(reference_line(t, ids))
    print(f"reference: {len(tests)} tests of {len(ids)} examples marked on_reference")


def standard_pages(pages, root="."):
    """The pages the standard checks read: those the tests opened, but the ones whose path
    is or starts with an entry of docs/architecture/tests.yaml's `standard_skip`."""
    skip = yaml_of(os.path.join(root, TESTS_YAML)).get("standard_skip") or []
    skip = [str(x).rstrip("/") for x in skip] if isinstance(skip, list) else []
    path = lambda p: p.split("?")[0]  # noqa: E731
    return sorted(p for p in pages if not any(path(p) == x or path(p).startswith(x + "/") for x in skip if x))


def standard_sizes(value):
    """tests.yaml's `standard_checks`: None for `none`, the list of [width, height] for
    `{sizes: ...}`, False for anything else."""
    if value == "none":
        return None
    sizes = value.get("sizes") if isinstance(value, dict) and set(value) == {"sizes"} else None
    pixels = lambda v: isinstance(v, int) and not isinstance(v, bool) and 0 < v <= 10000  # noqa: E731
    if isinstance(sizes, list) and sizes and all(isinstance(x, list) and len(x) == 2 and all(map(pixels, x)) for x in sizes):
        return sizes
    return False


CHROMIUM = ("They read each page in Chromium, from the tests' own packages: the tests' runner installs it, "
            "or `tests.yaml` says `standard_checks: none`.")


def standard(problems, url, reports, documents=()):
    """The pack's standard checks: what page-report.js saw in the tests' own pages, then
    every page the tests opened (its reports and the documents the proxy served), loaded
    afresh at every screen size tests.yaml's `standard_checks` names (standard.mjs); with
    `standard_checks: none`, none of it. Without the key (a product founded before it), the
    pack's eight sizes (settings.yaml)."""
    given = yaml_of(TESTS_YAML).get("standard_checks", "absent")
    sizes = SETTINGS["standard_sizes"] if given == "absent" else standard_sizes(given)
    if sizes is None:
        print("standard: tests.yaml says standard_checks: none, so no standard check runs"); return
    if sizes is False:
        problems.append("standard: tests.yaml's standard_checks must be {sizes: [[<width>, <height>], ...]} or none"); return
    opened = {r["url"] for r in reports if isinstance(r, dict) and r.get("url")} | set(documents)
    seen_pages = standard_pages(opened)
    if not opened:
        problems.append("standard: the tests ran but no page of the app was seen through the gates' proxy")
        return
    if not seen_pages:
        print("standard: every page the tests opened is in standard_skip"); return
    found = set()
    for r in reports:
        if isinstance(r, dict) and r.get("url") in seen_pages:
            for what in r.get("cut") or []:
                found.add((r["url"], f"{r['size'][0]}×{r['size'][1]}, in the state a test left it", what))
    out = None
    scratch = safe.make("gate-standard")
    try:
        # It loads the product's own Playwright package (tests/node_modules): product code, so it
        # runs through the runner, with the browsers the tests' runner installed.
        # About 3 s a page and size, six at once (standard.mjs), on top of the usual limit.
        p = run.Command(["node", os.path.join(HERE, "standard.mjs")], ROOT, root=ROOT,
                        args=[url, json.dumps(seen_pages), json.dumps(sizes)],
                        label="the standard checks").run(timeout=LIMIT + len(seen_pages) * len(sizes))
        if p.returncode == 0 and p.stdout.strip():
            out = json.loads(p.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, ValueError, run.Refused) as e:
        p = None
        problems.append(f"standard: the checks at every size did not run: {e}. {CHROMIUM}")
    finally:
        safe.discard_quietly(scratch)
    if out is None and p is not None:
        problems.append("standard: the checks at every size did not run: " + (p.stderr or p.stdout)[-300:].strip() + f". {CHROMIUM}")
    for x in (out or {}).get("cut", []):
        found.add((x["page"], x["size"], x["what"]))
    first = {}
    for page, size, what in sorted(found):  # one line per element and page, with the first size it is cut at
        first.setdefault((page, what), size)
    for (page, what), size in sorted(first.items()):
        problems.append(f"standard: on {page} at {size} the text of {what} is cut off by its own box "
                        "(it hides what overflows it): a visitor cannot read all of it")
    unread = (out or {}).get("unread", [])
    print(f"standard: {len(seen_pages)} pages in the tests' own state, {len(seen_pages) - len(unread)} of them "
          f"also at {len(sizes)} sizes; {len(first)} cut off")


def final(problems):
    examples, budgets = requirements()
    suite, each = default_budget()  # for a test that names no feature's example
    # A sprint whose rules are all held by review has no browser-checked example and may have no
    # test at all: nothing to run is not a failure (rc2-review 1). With an example, `static` already
    # refuses a missing test.
    if not examples:
        listed = tests_of(playwright(["--list"])[0]) if os.path.isfile(os.path.join("tests", "run.sh")) else []
        if not listed:
            print("final: no test and no browser-checked example: nothing to run")
            return
    entry = serve.spec("app")
    if not entry:
        problems.append(f"final: {serve.APP_YAML} has no app"); return
    founded = has_foundation(entry, ".")  # a failed stop of a foundation's app fails the gate
    work = safe.make("gate-final")
    feature_of = lambda t: next((examples[x]["file"] for x in sorted(t["tags"]) if x in examples), None)  # noqa: E731
    try:
        reporter = os.path.join(work, "page-report.js")
        with open(reporter, "w") as f:  # the standard checks' eyes in the tests' own pages
            f.write(open(os.path.join(HERE, "clipped.js")).read() + "\n" + open(os.path.join(HERE, "page-report.js")).read())
        with serve.App(entry, log=os.path.join(work, "app.log"), strict_stop=founded) as app, \
                serve.Proxy(app.url, head_file=reporter) as proxy:
            try:
                app.reset()
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                problems.append(f"final: the app's reset (the seed) failed: {e}"); return
            rep, took = playwright([], base_url=proxy.url, app=app)
            tests = tests_of(rep)
            why = runner_failure(rep)
            if why and tests and not rep.get("errors"):
                problems.append(f"final: {why}")
            elif rep.get("_exit") == 1 and tests and all(t["status"] == "expected" for t in tests):
                problems.append("final: the runner exited 1 though every test it reported passed")
            if not tests or rep.get("errors"):
                problems.append("final: the suite did not run cleanly: " + errors(rep))
                if not tests:
                    return
            spent = {}
            for t in tests:
                if t["status"] != "expected":
                    problems.append(f"final: '{t['title']}' {t['status']}: {t['error'][:200]}")
                f = feature_of(t)
                cap = budgets[f][1] if f else each
                if t["seconds"] > cap:
                    problems.append(f"budget: '{t['title']}' took {t['seconds']:.1f} s, over its {cap} s")
                spent[f] = spent.get(f, 0) + t["seconds"]
            for f, sec in spent.items():
                cap = budgets[f][0] if f else suite
                if sec > cap:
                    problems.append(f"budget: the tests of {f or 'no feature'} took {sec:.0f} s, over its {cap} s")
            whole = sum(s for s, _ in budgets.values()) or suite
            if took > whole:  # setup, hooks and start-up count too
                problems.append(f"budget: the whole run took {took:.0f} s, over the features' {whole} s together")
            print(f"suite: {len(tests)} tests, {took:.1f} s; by feature: "
                  + ", ".join(f"{os.path.basename(f or '-')} {sec:.0f}/{budgets[f][0] if f else suite} s"
                              for f, sec in spent.items()))
            time.sleep(1)  # the last page's report, read 0.8 s after it loaded
            app.reset()  # the pages as the seed has them, whatever the write tests changed
            standard(problems, app.url, proxy.reports.get("page", []), proxy.documents)
    except (RuntimeError, FileNotFoundError) as e:
        problems.append(f"final: the app does not start, or its stop failed: {e}")
    finally:
        safe.discard_quietly(work)


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd or ROOT, capture_output=True, text=True, check=True).stdout


def lint_config(root="."):
    """The lint configuration files docs/architecture/code.yaml names (lint.config)."""
    lint = yaml_of(os.path.join(root, CODE_YAML)).get("lint")
    files = lint.get("config") if isinstance(lint, dict) else None
    return {os.path.normpath(str(f)) for f in files} if isinstance(files, list) else set()


def kind(path, lint=frozenset()):
    """What a changed path is, for the order requirements, tests, code, read in this order: a
    named file of the frozen set (`lint`: the lint configuration, the files app.yaml names,
    docs/pack/foundation.json and docs/pack/deploy.json) or .alint.yml is the requirements; the
    rest of docs/pack/ (the pack's own records, docs/pack/frozen.json) is none of them; the rest
    of docs/ is the requirements and the architecture; then the tests (tests/); .archon/ (the
    project's own Archon settings), *.md and .gitignore are none of them; everything else is
    code."""
    if path == ".alint.yml" or os.path.normpath(path) in lint:
        return "requirements"
    if path.startswith(frozen.PACK + "/"):
        return "other"
    if path.startswith("docs/"):
        return "requirements"
    if path.startswith("tests/"):
        return "tests"
    if path.startswith(".archon/") or path.endswith(".md") or path in (".gitignore",):
        return "other"
    return "code"


class Discovery(Exception):
    """The test runner could not list the tests of a tree that has them."""


def bodies(tree):
    """Each test's (file, title) and a hash of its source lines, plus each test
    source file's hash of what is not a test (helpers, hooks, setup), in `tree`."""
    if not os.path.isfile(os.path.join(tree, "tests", "run.sh")):
        return {}, {}  # no tests in this tree yet (a base before the first sprint's tests)
    rep, _ = playwright(["--list"], cwd=tree)
    if rep.get("_exit") != 0 or (rep.get("errors") or []):
        raise Discovery(f"the tests at {os.path.relpath(tree, ROOT) if tree != ROOT else 'HEAD'} could not be "
                        f"listed (exit {rep.get('_exit')}): {errors(rep)[:400]}")
    real_tree = os.path.realpath(tree)
    by_file = {}
    for t in tests_of(rep):
        by_file.setdefault(t["file"], []).append(t)
    out, shared = {}, {}
    for f, ts in by_file.items():
        # A file name the report gives is the product's word: it must name a regular file inside
        # the tree, reached without a link (no absolute path, no '..').
        if not isinstance(f, str) or os.path.isabs(f) or ".." in f.split("/") or any(c in f for c in "*?["):
            raise Discovery(f"the test report names {f!r}, which is not a file of the tree")
        found = [os.path.join(tree, "tests", f), os.path.join(tree, f)] + \
            glob.glob(os.path.join(glob.escape(tree), "tests", "**", glob.escape(f)), recursive=True)
        path = next((x for x in found if os.path.isfile(x) and not os.path.islink(x)
                     and os.path.realpath(x).startswith(real_tree + os.sep)), None)
        if path is None:
            continue
        lines = open(path, encoding="utf-8").read().splitlines()
        ts.sort(key=lambda t: t["line"])
        same = {}  # tests of one title in one file (in different describe blocks) hash together
        for i, t in enumerate(ts):
            end = ts[i + 1]["line"] - 1 if i + 1 < len(ts) else len(lines)
            same.setdefault((f, t["title"]), []).append("\n".join(lines[t["line"] - 1:end]))
        for key, parts in same.items():
            out[key] = hashlib.sha256("\n\0\n".join(parts).encode()).hexdigest()
        rel = os.path.relpath(path, tree)
        shared[rel] = hashlib.sha256("\n".join(lines[:ts[0]["line"] - 1]).encode()).hexdigest()
    for f in test_sources(tree):
        rel = os.path.relpath(f, tree)
        if rel not in shared:
            shared[rel] = hashlib.sha256(open(f, "rb").read()).hexdigest()
    return out, shared


RUNNER_OUTPUT = ("tests/node_modules", "tests/test-results", "tests/playwright-report")
# "- `<name>`: <why>"; a name holding a backtick is fenced by more of them, as in Markdown.
NOTE = re.compile(r"^\s*[-*]\s+(`+)(.+?)\1\s*:\s*\S")


def harness(tree):
    """{path: digest} of every file under tests/ that git would keep and that is no
    test source: the manifests, lock files, scripts and fixtures, each with whether it
    may run and, for a link, where it points; not tests/changes.md or tests/mutations.md
    (the records of why tests changed and of the mutation step), nor what the runner
    installs or writes."""
    out = {}
    for rel in git("ls-files", "-co", "--exclude-standard", "--", "tests", cwd=tree).splitlines():
        path = os.path.join(tree, rel)
        if SOURCE.search(rel) or rel in ("tests/changes.md", "tests/mutations.md") or rel in RUNNER_OUTPUT \
                or rel.startswith(tuple(p + "/" for p in RUNNER_OUTPUT)):
            continue
        if os.path.islink(path):
            out[rel] = "link:" + os.readlink(path)
        elif os.path.isfile(path):
            mode = "x" if os.access(path, os.X_OK) else "-"
            out[rel] = mode + hashlib.sha256(open(path, "rb").read()).hexdigest()
    return out


def added_notes(rev):
    """The lines tests/changes.md gained after `rev`: (the names a `- `<name>`: <why>`
    line gives a reason for, whether a `requirements: <why>` line is among them)."""
    try:
        old = git("show", f"{rev}:tests/changes.md").splitlines()
    except subprocess.CalledProcessError:
        old = []
    now = open("tests/changes.md", encoding="utf-8").read().splitlines() if os.path.isfile("tests/changes.md") else []
    left, added = {}, []
    for line in old:
        left[line] = left.get(line, 0) + 1
    for line in now:
        if left.get(line):
            left[line] -= 1
        else:
            added.append(line)
    names = set()
    for m in filter(None, map(NOTE.match, added)):
        names |= {m.group(2), m.group(2).strip()}
    return names, any(re.match(r"\s*requirements:\s*\S", line) for line in added)


def checkout(rev, trees, link_modules=True):
    d = safe.make("gate-tree")
    trees.append(d)
    git("worktree", "add", "-q", "--detach", d, rev)
    if not link_modules:  # a checkout of the commit alone (the foundation check of the base)
        return d
    nm, lock = os.path.join(ROOT, "tests", "node_modules"), os.path.join(ROOT, "tests", "package-lock.json")
    theirs = os.path.join(d, "tests", "package-lock.json")
    if os.path.isdir(nm) and os.path.isfile(lock) and os.path.isfile(theirs) \
            and open(lock, "rb").read() == open(theirs, "rb").read():
        os.symlink(nm, os.path.join(d, "tests", "node_modules"))
    return d


def drop(trees):
    for d in trees:
        subprocess.run(["git", "worktree", "remove", "--force", d], cwd=ROOT, capture_output=True)
        if os.path.isdir(d):
            safe.discard_quietly(d)
        else:
            safe.release(d)


def base():
    if os.environ.get("BASE"):
        return os.environ["BASE"]
    for ref in ("origin/main", "main"):
        try:
            return git("merge-base", "HEAD", ref).strip()
        except subprocess.CalledProcessError:
            continue
    raise RuntimeError("no base: set BASE, or have origin/main or main")


def named_paths(ps):
    """Up to three paths of one commit, for the history's message."""
    return ", ".join(ps[:3]) + (f" and {len(ps) - 3} more" if len(ps) > 3 else "")


def unsealed_by_order():
    """The sealed files this sprint's order unseals (docs/order.yaml, `unseal`): this sprint's code
    may change them, as the writer's code, with no `requirements:` line."""
    try:
        doc = yaml.safe_load(open("docs/order.yaml")) or {}
    except (OSError, yaml.YAMLError):
        return set()
    files = doc.get("files") if isinstance(doc, dict) else None
    return {os.path.normpath(f["path"]) for f in files or [] if isinstance(f, dict) and "unseal" in f and isinstance(f.get("path"), str)}


def history(problems):
    b = base()
    commits = git("rev-list", "--reverse", f"{b}..HEAD").split()
    lint = ((lint_config() | {os.path.normpath(p) for p in frozen.extra_paths()}) - unsealed_by_order()) | set(frozen.WHEN_THERE)
    paths = [[f for f in git("diff-tree", "--no-commit-id", "--name-only", "-r", "-m", "-z", c).split("\0") if f]
             for c in commits]
    kinds = [{kind(f, lint) for f in ps} for ps in paths]
    first_code = next((i for i, k in enumerate(kinds) if "code" in k), None)
    if first_code is None:
        print("history: no code on the branch, nothing to check before it"); return
    tested = any("tests" in k for k in kinds[:first_code])
    before = commits[first_code - 1] if first_code else b
    named, requirements_noted = added_notes(before)
    trees = []
    try:
        tree_b, tree_0 = checkout(before, trees), checkout(b, trees)
        # The browser-checked examples the branch adds or changes: those need tests before
        # the code; a branch whose new promises are all checked by review needs none.
        old = browser_examples(tree_0)
        wanted = {x for x, e in browser_examples(tree_b).items() if old.get(x) != e}
        if wanted and not tested:
            problems.append(f"history: {commits[first_code][:8]} changes code before any test of the change")
            return
        p = subprocess.run([sys.executable, os.path.join(HERE, "requirements.py")], cwd=tree_b,
                           capture_output=True, text=True)
        if p.returncode:
            problems.append(f"history: at {before[:8]}, the last commit before code, the requirements fail "
                            "their gate:\n  " + p.stdout.strip().replace("\n", "\n  "))
        (at_b, sh_b), (at_0, _) = bodies(tree_b), bodies(tree_0)
        new = {t for t, h in at_b.items() if at_0.get(t) != h}
        if not new and wanted:
            problems.append(f"history: at {before[:8]}, the last commit before code, no test is new or changed")
        if new:
            red(problems, new, label=f"history: at {before[:8]}", root=tree_b)
        at_h, sh_h = bodies(ROOT)
        changed = sorted(t for t in set(at_b) | set(at_h) if at_b.get(t) != at_h.get(t))
        for f, title in changed:
            if title not in named:
                problems.append(f"history: test '{title}' changed after {before[:8]} (the tests before code), "
                                f"and no line tests/changes.md gained since gives why: - `{title}`: <why>")
        for f in sorted(set(sh_b) | set(sh_h)):
            if sh_b.get(f) != sh_h.get(f) and f not in named:
                problems.append(f"history: the shared part of {f} (helpers, hooks, setup) changed after "
                                f"{before[:8]}, and no line tests/changes.md gained since gives why: - `{f}`: <why>")
        hb, hh = harness(tree_b), harness(ROOT)
        for f in sorted(set(hb) | set(hh)):
            if hb.get(f) != hh.get(f) and f not in named:
                problems.append(f"history: {f} changed after {before[:8]} (the tests before code), "
                                f"and no line tests/changes.md gained since gives why: - `{f}`: <why>")
        late = [(c, sorted(dict.fromkeys(f for f in ps if kind(f, lint) == "requirements")))
                for c, ps in zip(commits[first_code:], paths[first_code:])]
        late = [(c, ps) for c, ps in late if ps]
        if late and not requirements_noted:
            problems.append(f"history: requirements or architecture (docs/ but docs/pack/, .alint.yml, the frozen set's named "
                            f"files) changed after the code started ({'; '.join(f'{c[:8]}: {named_paths(ps)}' for c, ps in late)}), "
                            "and tests/changes.md has no 'requirements:' line saying why")
        print(f"history: requirements and tests before code at {before[:8]}; {len(new)} new or changed tests; "
              f"{len(changed)} changed after it")
    finally:
        drop(trees)


def main():
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))  # clean up every `with` on a SIGTERM too
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    problems = []
    try:
        run_step(step, problems)
    except Discovery as e:
        problems.append(f"{step}: {e}")
    except NoStep:
        print(__doc__); return 2
    for p in problems:
        print(p)
    if not problems:
        print(f"tests {step}: pass")
    return 1 if problems else 0


class NoStep(Exception):
    pass


def only_files():
    """The files after `--only` (red and reference): test files of this checkout, `tests/<file>`."""
    extra = sys.argv[2:]
    if not extra:
        return []
    if extra[0] != "--only" or len(extra) < 2:
        raise NoStep(" ".join(sys.argv[1:]))
    files = [os.path.normpath(f).replace(os.sep, "/") for f in extra[1:]]
    for f in files:
        if not f.startswith("tests/") or ".." in f.split("/") or not os.path.isfile(f) or os.path.islink(f):
            raise Discovery(f"--only names {f}, which is no test file of this checkout (tests/<file>)")
    return files


def run_step(step, problems):
    if step == "static":
        extra = sys.argv[2:]
        if extra not in ([], ["--foundation"]):
            raise NoStep(" ".join([step, *extra]))
        static(problems, foundation=extra == ["--foundation"])
    elif step == "red":
        files = only_files()
        trees = []
        try:
            at_0, _ = bodies(checkout(base(), trees))
        finally:
            drop(trees)
        at, _ = bodies(ROOT)
        changed = {t for t, h in at.items() if at_0.get(t) != h and (not files or of_files(t[0], files))}
        if changed:
            red(problems, changed, files=files)
        else:
            print("red: no test is new or changed" + (f" in {', '.join(files)}" if files else ""))
    elif step == "reference":
        reference(problems, only_files())
    elif step == "final":
        final(problems)
    elif step == "history":
        history(problems)
    else:
        raise NoStep(step)


if __name__ == "__main__":
    sys.exit(main())
