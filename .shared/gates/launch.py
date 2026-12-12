#!/usr/bin/env python3
"""The launch check: the app of docs/architecture/app.yaml (version 2) builds, starts, answers,
resets and stops as its architecture says, on this machine; and the deployment answers the
commit it should.

  launch.py form [--kind foundation|coding]
      foundation (the default): app.yaml is version 2 and gives everything the launch check
      runs (services, Compose file, web service, build, start, stop, reset, dirty, fingerprint,
      ready, revision, probes). coding: app.yaml is in the form of its version (1 or 2).
  launch.py local [--revision <sha>] [--no-placeholder]
      One line per step; any failure fails the check; when the cleanup also fails, the first
      failure is the one reported last. In order:
      - the records of earlier checks whose owner is gone are reconciled (projects.py janitor);
      - the tree a commit made now would hold (tracked and new files, nothing ignored: no
        installed modules, no runner's output) copied apart; A and B are built from it, so a
        build that works only in this checkout fails here;
      - copy A: its project name allocated and recorded before anything starts; `build` (given
        $BDD_REVISION, the checkout's HEAD unless --revision); `start` (detached: it exits 0);
        `ready` answers; every service runs (healthy where it declares a health check) in
        exactly that project, from app.compose, restarting unless stopped, and only the web port
        is published, on 127.0.0.1, at a port Docker chose; `revision` answers that commit;
        every probe passes; with --no-placeholder (a feature sprint's full validation), the
        home address (/) answers without the words "Coming soon" (letter case ignored): the
        foundation's placeholder page is replaced by the first feature sprint; a probe that
        `needs` a service fails while every container of that service is stopped and passes
        once they are started again;
      - reset: fingerprint (one line), dirty, the fingerprint differs, reset, it is as before;
      - copy B beside A (its own project): build, start, ready, services, revision, probes;
        `dirty` on B leaves A's fingerprint as it was;
      - B and A stopped by their own `stop`: exit 0, and no container, network or volume left
        with either project's label; then the images built for them removed by that label, and
        nothing at all left; their ports closed.
  launch.py remote <sha> --url <url>
      The deployment at <url> answers `revision` with exactly <sha>, and every deploy.probes
      passes. No credential is read or sent.
  launch.py base [--base <ref>] [--record <file>]
      A coding sprint is built on a working foundation: the pinned base (--base, else $BASE, else
      the merge base of HEAD with origin/HEAD, origin/main or main; bdd-sprint-ship passes the commit its
      checkout was cut from) holds docs/pack/foundation.json (a regular file, a JSON object),
      and `launch.py local` passes on it, in a checkout of exactly that commit apart from this one
      (a temporary git worktree in a root of safe.py's, removed after), never in this tree, which
      already holds the sprint's changes. --record writes the base's commit to <file> once it
      passes (the base the sprint is pinned to, for the steps after).
  launch.py deploy-words [--if-unsealed <path>...]
      The word gate of the deploy scripts: the scripts app.yaml's `deploy.provision`, `deploy` and
      `promote` run, and every file they source, hold none of the words delete, remove, destroy,
      purge, prune, nor rm as a word, in any letter case, comments included; the flags `--rm`
      and `--remove-orphans` are not refused (the hard rule of
      architecture-format.md's `deploy`: the scripts delete nothing). Each line found is named.
      Without a deploy block it passes. With --if-unsealed (the full validation, the order's
      unsealed paths after it) it checks only when one of those paths is a deploy script or a
      file one sources; else it passes, saying so.
  launch.py deploy-offline [--if-unsealed <path>...]
      The deploy scripts decide by what they can reach (architecture-format.md's `deploy`: exit 2
      when nothing in the files can mend it): each of app.yaml's `deploy.provision`, `deploy` and
      `promote`, run through run.py with no network, from a copy of the tree a commit made now
      would hold, with an empty state folder ($BDD_STATE_DIR) and stand-in values for the
      variables `deploy.credentials` names and the ones the command is given ($BDD_SEED_KEY,
      $BDD_REVISION, $BDD_DEPLOYMENT), must exit 2 within settings.yaml's deploy.offline_seconds.
      Exit 0, 1, another code or a timeout fails, with the end of what it printed. The credential
      file is never read. Without a deploy block it passes; --if-unsealed as for deploy-words.
  launch.py janitor
      Reconcile the records whose owner is gone (projects.py).

Every command of the app runs through run.py (argument lists, strict bash, a short environment). Run from the repository root. Exits 1 on a failure.
"""
import json
import os
import re
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import yaml  # noqa: E402

import appform  # noqa: E402
import projects  # noqa: E402
import safe  # noqa: E402
from projects import StackError  # noqa: E402

APP_YAML = appform.APP_YAML
FOUNDATION_JSON = "docs/pack/foundation.json"
# The word gate of the deploy scripts (deploy-words): any of these, anywhere, and rm as a word;
# the flags `--rm` and `--remove-orphans` alone are not refused (taken out of a line before it is read).
DEPLOY_WORDS = re.compile(r"(delete|remove|destroy|purge|prune)|(?<![A-Za-z0-9_])(rm)(?![A-Za-z0-9_])", re.I)
EXEMPT_FLAGS = re.compile(r"(?<![A-Za-z0-9_-])--(?:rm|remove-orphans)(?![A-Za-z0-9_-])")
SETTINGS = yaml.safe_load(open(os.path.join(HERE, "settings.yaml")))
LAUNCH = SETTINGS.get("launch") or {}
BUILD_S = int(LAUNCH.get("build_seconds", 1800))
CMD_S = int(LAUNCH.get("command_seconds", 600))
SHA = re.compile(r"^[0-9a-f]{40}$")
PLACEHOLDER = re.compile(r"coming\s+soon", re.I)  # the foundation's placeholder page (tasks/foundation.md)


class Failed(Exception):
    pass


def load():
    if not os.path.isfile(APP_YAML):
        return None, [f"{APP_YAML} is missing"]
    try:
        doc = yaml.safe_load(open(APP_YAML))
    except yaml.YAMLError as e:
        return None, [f"{APP_YAML}: not YAML: {e}"]
    if not isinstance(doc, dict):
        return None, [f"{APP_YAML}: not a mapping"]
    return doc, []


def form(kind):
    doc, problems = load()
    if doc is not None:
        v = appform.version(doc)
        if v is None:
            problems.append(f"{APP_YAML}: version must be 1 or 2")
        elif v == 1:
            if kind == "foundation":
                problems.append(f"{APP_YAML}: a foundation writes version 2 (`version: 2`, every command a list "
                                "of words, services, probes): see the pack's architecture-format.md")
            else:
                import architecture
                architecture.app_spec(APP_YAML, problems)
        else:
            problems += [f"{APP_YAML}: {x}" for x in appform.problems_v2(doc, ".", complete=(kind == "foundation"))]
    for p in problems:
        print(p)
    print(f"launch form ({kind}): " + ("pass" if not problems else f"{len(problems)} problem(s)"))
    return 1 if problems else 0


# ------------------------------------------------------------------- local

def step(name, fn):
    try:
        r = fn()
    except (StackError, Failed) as e:
        print(f"FAIL {name}: {e}", flush=True)
        raise Failed(f"{name}: {e}")
    print(f"ok   {name}" + (f": {r}" if isinstance(r, str) and r else ""), flush=True)
    return r


def must_none(problems):
    if problems:
        raise Failed("; ".join(problems) if isinstance(problems, list) else str(problems))


def fingerprint(stack):
    lines = [x for x in stack.must("fingerprint", CMD_S).splitlines() if x.strip()]
    if len(lines) != 1:
        raise Failed(f"the fingerprint must print one line, it printed {len(lines)}")
    return lines[0].strip()


def poll(fn, seconds):
    """fn() → None when done, else why; tried until done or the time is up. The last why, or None."""
    end = time.monotonic() + seconds
    why = fn()
    while why and time.monotonic() < end:
        time.sleep(1)
        why = fn()
    return why


class Local:
    def __init__(self, doc, revision, no_placeholder=False):
        self.entry = doc["app"]
        self.revision = revision
        self.no_placeholder = no_placeholder
        self.docker = projects.Docker()
        self.stacks = []
        self.stopped = set()
        self.tree = None  # the files a commit would hold, copied apart: what A and B are built from
        _, self.ready_s = projects.ready_spec(self.entry)

    def new_stack(self, letter):
        project = projects.allocate("launch", suffix=f"-{letter}", daemon=self.docker.daemon())
        s = projects.Stack(self.entry, self.tree, project, self.docker, self.revision)
        self.stacks.append(s)
        return s

    def up(self, s, label):
        step(f"{label}: build ({s.project})", lambda: s.must("build", BUILD_S) and None)
        step(f"{label}: start, detached", lambda: s.start(CMD_S))
        deadline = time.monotonic() + self.ready_s
        step(f"{label}: ready", lambda: s.wait_ready(deadline) or f"{s.url}{projects.ready_spec(self.entry)[0]}")
        step(f"{label}: every service runs in its project, from app.compose, restarting unless stopped; "
             "only the web port, on 127.0.0.1",
             lambda: must_none(s.service_problems(deadline, standards=True)))

    def probes(self, s, label):
        for p in self.entry.get("probes") or []:
            step(f"{label}: probe {p['path']}", lambda p=p: must_none(projects.probe_problem(s.url, p)))

    def not_placeholder(self, s):
        def proof():
            status, body = projects.get(s.url + "/")
            if status is None:
                raise Failed(f"/: no answer ({body})")
            # the words as a visitor reads them: markup between them (Coming <b>soon</b>) is no way past
            text = re.sub(r"&nbsp;|&#160;", " ", re.sub(r"<[^>]*>", " ", body))
            if PLACEHOLDER.search(text):
                raise Failed("the home address still shows the foundation's placeholder (\"Coming soon\"): a feature "
                             "sprint puts a page of the product's own there (the task text, \"Fixed by the pack\")")
        step("A: the home page is not the placeholder", proof)

    def needs(self, s):
        for p in self.entry.get("probes") or []:
            for svc in p.get("needs") or []:
                def proof(p=p, svc=svc):
                    cids = s.containers_of(svc)  # every replica
                    first = None
                    try:
                        self.docker("stop", *cids, timeout=180)
                        why = poll(lambda: None if projects.probe_problem(s.url, p) else "still passes", 30)
                        if why:
                            first = f"{p['path']} still passes while {svc} is stopped: it does not prove {svc}"
                    finally:
                        try:
                            self.docker("start", *cids, timeout=180)
                        except StackError as e:
                            raise Failed("; ".join(x for x in (first, f"{svc} did not start again: {e}") if x))
                    if first:
                        raise Failed(first)
                    why = poll(lambda: projects.probe_problem(s.url, p), self.ready_s)
                    if why:
                        raise Failed(f"after {svc} started again: {why}")
                    must_none(s.service_problems(time.monotonic() + self.ready_s, standards=True))
                step(f"A: probe {p['path']} needs {svc}: fails while it is stopped, passes once started", proof)

    def reset_proof(self, s):
        def proof():
            f0 = fingerprint(s)
            s.must("dirty", CMD_S)
            f1 = fingerprint(s)
            if f1 == f0:
                raise Failed("dirty changed nothing the fingerprint sees: the reset cannot be proved")
            s.must("reset", CMD_S)
            f2 = fingerprint(s)
            if f2 != f0:
                raise Failed("after reset the fingerprint is not as before dirty: the reset does not put the data back")
        step("A: reset (fingerprint, dirty, differs, reset, as before)", proof)

    def isolation(self, a, b):
        def proof():
            fa = fingerprint(a)
            fb = fingerprint(b)
            b.must("dirty", CMD_S)
            if fingerprint(b) == fb:
                raise Failed("dirty on B changed nothing B's fingerprint sees")
            if fingerprint(a) != fa:
                raise Failed("dirty on copy B changed copy A: the copies share data")
        step("B: dirty on B leaves A as it was", proof)

    def stop(self, s, label):
        def proof():
            self.stopped.add(s.project)
            code, out = s.stop(CMD_S)
            if code:
                raise Failed(f"the app's stop failed (exit {code}): {out.strip()[-400:]}")
            left = self.docker.leftovers(s.project, ("container", "network", "volume"))
            if left:
                raise Failed(f"the stop left {left} with the label of {s.project}")
            must_none(self.docker.purge(s.project, ("image",)))
            left = self.docker.leftovers(s.project)
            if left:
                raise Failed(f"still there after the images were removed: {left}")
            if s.port and projects.port_open(s.port):
                raise Failed(f"port {s.port} still answers")
            projects.release(s.project)
        step(f"{label}: stopped by its stop; nothing of {s.project} left, images removed by label, port free", proof)

    def export(self):
        self.tree = safe.make("launch-tree")
        projects.export_tree(".", self.tree)
        return "nothing ignored is built"

    def run(self):
        step("the tree as a commit would hold it, copied apart", self.export)
        a = self.new_stack("a")
        self.up(a, "A")
        step("A: revision", lambda: self.revision_ok(a))
        self.probes(a, "A")
        if self.no_placeholder:
            self.not_placeholder(a)
        self.needs(a)
        self.reset_proof(a)
        b = self.new_stack("b")
        self.up(b, "B")
        step("B: revision", lambda: self.revision_ok(b))
        self.probes(b, "B")
        self.isolation(a, b)
        self.stop(b, "B")
        self.stop(a, "A")

    def revision_ok(self, s):
        path = self.entry["revision"]
        status, body = projects.get(s.url + path)
        if status != 200 or body.strip() != self.revision:
            raise Failed(f"{path} answers {status} {body.strip()[:60]!r}, not the commit {self.revision}")
        return self.revision[:12]

    def cleanup(self):
        """After a failure (or a cancel): each copy's stop and removal by label.
        Returns what could not be cleaned up."""
        problems = []
        for s in reversed(self.stacks):
            if projects.read(s.project) is None:
                continue  # stopped and released
            try:
                if s.started and s.project not in self.stopped:
                    code, out = s.stop(CMD_S)
                    if code:
                        problems.append(f"{s.project}: its stop failed (exit {code})")
            except StackError as e:
                problems.append(f"{s.project}: {e}")
            purge = self.docker.purge(s.project)
            try:
                rest = self.docker.leftovers(s.project)
            except StackError as e:
                rest = {"?": str(e)}
            if purge or rest:
                problems += [f"{s.project}: {x}" for x in purge] + ([f"{s.project}: still there: {rest}"] if rest else [])
            else:
                projects.release(s.project)
        return problems

    def close(self):
        for s in self.stacks:
            s.close()
        self.docker.close()
        if self.tree:
            safe.discard_quietly(self.tree)


def head():
    p = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=60)
    rev = p.stdout.strip()
    return rev if p.returncode == 0 and SHA.match(rev) else None


def local(args):
    revision = args[args.index("--revision") + 1] if "--revision" in args else head()
    if not revision or not SHA.match(revision):
        print(f"launch local: no commit to check the revision against ({revision!r})")
        return 1
    doc, problems = load()
    if doc is not None:
        if appform.version(doc) != 2:
            problems.append(f"{APP_YAML}: the launch check needs version 2")
        else:
            problems += appform.problems_v2(doc, ".", complete=True)
    if problems:
        for p in problems:
            print(f"FAIL form: {p}")
        print("launch local: FAIL at form")
        return 1
    print("ok   form: app.yaml version 2, complete", flush=True)
    for line in projects.janitor(out=lambda m: print(f"     {m}", flush=True)):
        print(f"     janitor left: {line}")
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))  # a cancel cleans up like a failure
    check = Local(doc, revision, no_placeholder="--no-placeholder" in args)
    failure = None
    try:
        check.run()
    except Failed as e:
        failure = str(e)
    except Exception as e:  # anything else is a failure of the check, with its cleanup
        failure = f"{type(e).__name__}: {e}"
        print(f"FAIL {failure}", flush=True)
    except BaseException as e:
        failure = f"stopped ({type(e).__name__}: {e})"
        raise
    finally:
        try:
            left = check.cleanup()
            for line in left:
                print(f"FAIL cleanup: {line}")
            if left and not failure:
                failure = "cleanup: " + "; ".join(left)
        finally:
            check.close()
            if failure:
                print(f"launch local: FAIL at {failure}", flush=True)
    if failure:
        return 1
    print("launch local: pass")
    return 0


# ------------------------------------------------------------------- the pinned base

def _git(*a, cwd=None, check=True):
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *a], cwd=cwd,
                       capture_output=True, text=True, timeout=120)
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {(p.stderr or p.stdout).strip()[-300:]}")
    return p


def pinned_base(args):
    """The commit the sprint is pinned to (foundation_history.base: --base, $BASE, the merge base)."""
    import foundation_history
    return foundation_history.base(args)


def base(args):
    try:
        b = pinned_base(args)
    except RuntimeError as e:
        print(f"launch base: {e}")
        return 1
    print(f"     the pinned base: {b}", flush=True)
    listed = _git("ls-tree", "-z", b, "--", FOUNDATION_JSON, check=False).stdout.split("\0")[0]
    meta = listed.split("\t")[0].split()
    if not meta or meta[:2] != ["100644", "blob"]:
        print(f"FAIL the base {b[:12]} has no {FOUNDATION_JSON} (a regular file): a coding sprint is built "
              "on a delivered foundation (bdd-foundation-ship builds it first)")
        print("launch base: FAIL")
        return 1
    try:
        rec = json.loads(_git("cat-file", "blob", meta[2]).stdout)
    except ValueError:
        rec = None
    if not isinstance(rec, dict):
        print(f"FAIL the base {b[:12]}'s {FOUNDATION_JSON} is not a JSON object")
        print("launch base: FAIL")
        return 1
    print(f"ok   the base {b[:12]} holds {FOUNDATION_JSON}", flush=True)
    import tests as T  # the gates' own temporary checkout of a commit (a worktree in a safe.py root)
    trees = []
    code = 1
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(143))  # a cancel removes the checkout too
    try:
        try:
            tree = T.checkout(b, trees, link_modules=False)
        except subprocess.CalledProcessError as e:
            print(f"FAIL the base {b[:12]} could not be checked out apart: {(e.stderr or '').strip()[-300:]}")
            print("launch base: FAIL")
            return 1
        print(f"ok   the base {b[:12]} checked out apart from this tree", flush=True)
        argv = [sys.executable, os.path.join(HERE, "launch.py"), "local", "--revision", b]
        p = subprocess.Popen(argv, cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        last = ""
        try:
            for line in p.stdout:
                print(f"     base: {line.rstrip()}", flush=True)
                last = line.strip() or last
            code = p.wait()
        except BaseException:
            p.terminate()
            try:
                p.wait(timeout=600)  # its own cleanup (stop, removal by label) runs on SIGTERM
            except subprocess.TimeoutExpired:
                p.kill()
            raise
    finally:
        T.drop(trees)
    if code != 0:
        print(f"FAIL the launch check on the base {b[:12]}: {last}")
        print("launch base: FAIL: the base is not a working foundation; the sprint does not start on it")
        return 1
    if "--record" in args:
        path = args[args.index("--record") + 1]
        with open(path, "w") as f:
            f.write(b + "\n")
    print(f"launch base: pass ({b})")
    return 0


def deploy_files(doc):
    """(every file the deploy scripts are and source, the problems reaching them)."""
    import run
    files, refused = [], []
    for key, script in appform.deploy_scripts(doc).items():
        if not os.path.isfile(script) or os.path.islink(script):
            refused.append(f"deploy.{key}'s script {script} is not a file of the repository")
            continue
        try:
            files += [rel for rel, _, _ in run.sourced(os.path.abspath(script), os.getcwd(), os.getcwd())]
        except run.Refused as e:
            refused.append(f"deploy.{key}: {e}")
    return list(dict.fromkeys(os.path.normpath(f).replace(os.sep, "/") for f in files)), refused


def unseals_none(args, files, refused):
    """With --if-unsealed: whether the order's unsealed paths (after it) hold no deploy script nor
    a file one sources, so the deploy gates have nothing of this sprint to hold."""
    if not args:
        return False
    unsealed = {os.path.normpath(a).replace(os.sep, "/") for a in args[1:]}
    return not unsealed & set(files) and not refused


def deploy_words(args):
    if args and args[0] != "--if-unsealed":
        print(__doc__)
        return 2
    doc, problems = load()
    if doc is None or appform.version(doc) != 2 or not isinstance(doc.get("deploy"), dict):
        print("launch deploy-words: no deploy block: pass")
        return 0
    files, refused = deploy_files(doc)
    if unseals_none(args, files, refused):
        print("launch deploy-words: the order unseals no deploy script: pass")
        return 0
    found = []
    for f in files:
        for n, line in enumerate(open(f, encoding="utf-8", errors="replace"), 1):
            for m in DEPLOY_WORDS.finditer(EXEMPT_FLAGS.sub(" ", line)):
                found.append(f"{f}:{n}: {m.group(0)!r} in: {line.strip()[:160]}")
    for line in refused + found:
        print(f"FAIL {line}")
    if found:
        print("launch deploy-words: the deploy scripts delete nothing, anywhere (architecture-format.md, `deploy`): "
              "the words delete, remove, destroy, purge, prune and rm are refused in them and in what they source, "
              "comments included. They need no cleanup: they run in a copy the pack throws away.")
    ok = not found and not refused
    print(f"launch deploy-words: {'pass' if ok else 'FAIL'} ({len(files)} file(s))")
    return 0 if ok else 1


OFFLINE_EXIT = 2  # architecture-format.md's `deploy`: nothing in the files can mend it
STAND_IN = "bdd-offline-stand-in"  # every credential's value in the offline run: no credential is read


def deploy_offline(args):
    """Each deploy command, with no network, exits 2: a script decides by what it could reach, so
    a provider that is down stops the run instead of costing the writer its rounds (rc.23 E56)."""
    if args and args[0] != "--if-unsealed":
        print(__doc__)
        return 2
    doc, problems = load()
    if doc is None or appform.version(doc) != 2 or not isinstance(doc.get("deploy"), dict):
        print("launch deploy-offline: no deploy block: pass")
        return 0
    files, refused = deploy_files(doc)
    if unseals_none(args, files, refused):
        print("launch deploy-offline: the order unseals no deploy script: pass")
        return 0
    try:
        probe = subprocess.run(["unshare", "--map-current-user", "--net", "--", "true"],
                               capture_output=True, text=True, timeout=30)
        cannot = "" if probe.returncode == 0 else (probe.stderr.strip() or f"exit {probe.returncode}")
    except (OSError, subprocess.TimeoutExpired) as e:
        cannot = str(e)
    if cannot:
        print("launch deploy-offline: NOT CHECKED: this machine cannot run a command with no network "
              f"({cannot[-300:]}); no deploy script was run and no file is at fault: pass")
        return 0
    import run
    deploy = doc["deploy"]
    limit = int((SETTINGS.get("deploy") or {}).get("offline_seconds", 60))
    names = [n for n in deploy.get("credentials") or [] if isinstance(n, str)]
    given = {"provision": {"BDD_SEED_KEY": STAND_IN} if deploy.get("seed") else {},
             "deploy": {"BDD_REVISION": head() or "0" * 40},
             "promote": {"BDD_DEPLOYMENT": "https://bdd-offline.invalid"}}
    failed = [f"FAIL {r}" for r in refused]
    root = safe.make("deploy-offline")
    try:
        tree, state = os.path.join(root, "tree"), os.path.join(root, "state")
        os.mkdir(tree)
        try:
            projects.export_tree(".", tree)
        except StackError as e:
            print(f"FAIL the tree as a commit would hold it could not be copied apart: {e}")
            print("launch deploy-offline: FAIL")
            return 1
        for key in ("provision", "deploy", "promote"):
            if not deploy.get(key):
                continue
            os.mkdir(state + "-" + key, 0o700)  # empty, as on a product's first run
            values = {**{n: STAND_IN for n in names}, "BDD_STATE_DIR": state + "-" + key, **given[key]}
            try:
                p = run.Command(deploy[key], tree, values, root=tree, label=f"deploy.{key}",
                                offline=True).run(timeout=limit)
            except run.Refused as e:
                failed.append(f"FAIL deploy.{key} was not run: {e}")
                continue
            except subprocess.TimeoutExpired:
                failed.append(f"FAIL deploy.{key} ran past {limit} s with no network (an empty $BDD_STATE_DIR, "
                              "stand-in values for the credentials): with nothing to reach, it must say so at once "
                              "and exit 2")
                continue
            if p.returncode == OFFLINE_EXIT:
                print(f"ok   deploy.{key} exits 2 with no network")
                continue
            said = (p.stdout + p.stderr).strip()[-1500:] or "(it printed nothing)"
            failed.append(f"FAIL deploy.{key} exited {p.returncode} with no network, not 2. The gate ran it with no "
                          "network, an empty $BDD_STATE_DIR and stand-in values for the credentials (no real one is "
                          "read). A script that cannot reach its provider, or whose provider answers with a failure "
                          "of its own, exits 2 (architecture-format.md, `deploy`); any other exit says the files are "
                          f"at fault. It printed:\n{said}")
    finally:
        safe.discard_quietly(root)
    for line in failed:
        print(line)
    print(f"launch deploy-offline: {'FAIL' if failed else 'pass'}")
    return 1 if failed else 0


# ------------------------------------------------------------------- remote

def remote(args):
    if not args or not SHA.match(args[0]):
        print("launch remote: give the 40-character commit the deployment must answer")
        return 2
    sha = args[0]
    if "--url" not in args or args.index("--url") + 1 >= len(args):
        print("launch remote: give the deployment's address with --url")
        return 2
    url = args[args.index("--url") + 1]
    doc, problems = load()
    if doc is None:
        print("\n".join(problems))
        return 1
    deploy = doc.get("deploy")
    app = doc.get("app") or {}
    if appform.version(doc) != 2 or not isinstance(deploy, dict):
        print(f"launch remote: {APP_YAML} has no deploy target (version 2, `deploy`)")
        return 1
    problems = appform.problems_v2(doc, ".")
    if problems or not app.get("revision"):
        for p in problems or ["app.revision is not given"]:
            print(f"FAIL form: {p}")
        print("launch remote: FAIL at form")
        return 1
    from urllib.parse import urlsplit
    u = urlsplit(str(url or ""))
    local_ok = u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")
    if not (u.scheme == "https" or local_ok) or not u.hostname or u.username or u.password or u.query or u.fragment:
        print(f"launch remote: {url!r} is not an https address (no credentials, no query)")
        return 1
    base = f"{u.scheme}://{u.netloc}{u.path.rstrip('/')}"
    failed = False
    path = app.get("revision")
    status, body = projects.get(base + path, timeout=30) if path else (None, "app.revision is not given")
    if status == 200 and body.strip() == sha:
        print(f"ok   revision {path}: {sha[:12]}")
    else:
        print(f"FAIL revision {path}: answers {status} {body.strip()[:60]!r}, not {sha}")
        failed = True
    for p in deploy.get("probes") or []:
        why = projects.probe_problem(base, p)
        print(f"FAIL probe {p['path']}: {why}" if why else f"ok   probe {p['path']}")
        failed = failed or bool(why)
    print("launch remote: " + ("FAIL" if failed else "pass"))
    return 1 if failed else 0


def main(argv):
    if argv[:1] == ["form"]:
        kind = argv[argv.index("--kind") + 1] if "--kind" in argv else "foundation"
        if kind not in ("foundation", "coding") or len(argv) not in (1, 3):
            print(__doc__)
            return 2
        return form(kind)
    if argv[:1] == ["local"]:
        return local(argv[1:])
    if argv[:1] == ["remote"]:
        return remote(argv[1:])
    if argv[:1] == ["base"]:
        return base(argv[1:])
    if argv[:1] == ["deploy-words"]:
        return deploy_words(argv[1:])
    if argv[:1] == ["deploy-offline"]:
        return deploy_offline(argv[1:])
    if argv == ["janitor"]:
        return 1 if projects.janitor() else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
