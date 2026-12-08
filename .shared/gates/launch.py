#!/usr/bin/env python3
"""The launch check: the app of docs/architecture/app.yaml (version 2) builds, starts, answers,
resets and stops as its architecture says, on this machine; and the deployment answers the
commit it should.

  launch.py form [--kind foundation|coding]
      foundation (the default): app.yaml is version 2 and gives everything the launch check
      runs (services, Compose file, web service, build, start, stop, reset, dirty, fingerprint,
      ready, revision, probes). coding: app.yaml is in the form of its version (1 or 2).
  launch.py local [--no-tailscale] [--revision <sha>]
      One line per step; any failure fails the check; when the cleanup also fails, the first
      failure is the one reported last. In order:
      - the records of earlier checks whose owner is gone are reconciled (projects.py janitor);
      - copy A: its project name allocated and recorded before anything starts; `build` (given
        $BDD_REVISION, the checkout's HEAD unless --revision); `start` (detached: it exits 0);
        `ready` answers; every service runs (healthy where it declares a health check) in
        exactly that project, from app.compose, restarting unless stopped, and only the web port
        is published, on 127.0.0.1, at a port Docker chose; `revision` answers that commit;
        every probe passes; a probe that `needs` a service fails while every container of that
        service is stopped and passes once they are started again;
      - reset: fingerprint (one line), dirty, the fingerprint differs, reset, it is as before;
      - copy B beside A (its own project): build, start, ready, services, revision, probes;
        `dirty` on B leaves A's fingerprint as it was;
      - Tailscale (unless --no-tailscale, or settings.yaml's launch.tailscale is false): a
        foreground `tailscale serve` session on a port no mapping uses, to A (its process
        recorded); the first probe passes through this machine's Tailscale address; the session
        ends, and its mapping with it (Tailscale removes only that one);
      - B and A stopped by their own `stop`: exit 0, and no container, network or volume left
        with either project's label; then the images built for them removed by that label, and
        nothing at all left; their ports closed.
  launch.py remote <sha> [--url <url>]
      The deployment (docs/deploy.json's `url`, or --url) answers `revision` with exactly <sha>,
      and every deploy.probes passes. No credential is read or sent.
  launch.py base [--base <ref>] [--no-tailscale] [--record <file>]
      A coding sprint is built on a working foundation: the pinned base (--base, else $BASE, else
      the merge base of HEAD with origin/HEAD, origin/main or main; bdd-sprint-ship passes the commit its
      checkout was cut from) holds docs/foundation.json (a regular file, a JSON object),
      and `launch.py local` passes on it, in a checkout of exactly that commit apart from this one
      (a temporary git worktree in a root of safe.py's, removed after), never in this tree, which
      already holds the sprint's changes. --record writes the base's commit to <file> once it
      passes (the base the sprint is pinned to, for the steps after).
  launch.py deploy-delta [--base <ref>]
      What the sprint changes of the deploy target against the pinned base, as one line of JSON:
      {"base", "provision", "target_added", "project_changed", "added_resources",
      "changed_resources", "removed_resources", "added_secret_names", "removed_secret_names"}.
      `provision` is true when the provider must create or change something before the next
      deploy (a target, a project, a resource or a secret name the base did not have): the
      snapshot's deterministic `provision` operation (.shared/deploy/vercel.py) does it, before
      the deploy, never an agent. What the sprint removes is only reported: no operation deletes.
  launch.py janitor
      Reconcile the records whose owner is gone (projects.py).

Every command of the app runs through run.py (argument lists, a scan, a sandbox; Docker allowed
because they are the app's lifecycle commands). Run from the repository root. Exits 1 on a failure.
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
from projects import StackError  # noqa: E402

APP_YAML = appform.APP_YAML
DEPLOY_JSON = "docs/deploy.json"
SEED_KEY = "BDD_SEED_KEY"  # the secret the deployment's seed endpoint checks (.shared/deploy/vercel.py, plan step 7)
SETTINGS = yaml.safe_load(open(os.path.join(HERE, "settings.yaml")))
LAUNCH = SETTINGS.get("launch") or {}
BUILD_S = int(LAUNCH.get("build_seconds", 1800))
CMD_S = int(LAUNCH.get("command_seconds", 600))
SHA = re.compile(r"^[0-9a-f]{40}$")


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
    def __init__(self, doc, revision, tailscale):
        self.entry = doc["app"]
        self.revision = revision
        self.docker = projects.Docker()
        self.ts = projects.Tailscale() if tailscale else None
        self.stacks = []
        self.stopped = set()
        self.mapping = None
        _, self.ready_s = projects.ready_spec(self.entry)

    def new_stack(self, letter):
        project = projects.allocate("launch", suffix=f"-{letter}", daemon=self.docker.daemon())
        s = projects.Stack(self.entry, ".", project, self.docker, self.revision)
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

    def tailscale(self, a):
        def proof():
            ip, name = self.ts.me()
            port = self.ts.free_port()
            target = a.url
            proc = self.ts.start(port, target)
            self.mapping = (a.project, port, proc)
            projects.update(a.project, tailscale={"port": port, "target": target, "pid": proc.pid,
                                                  "start": projects.process_start(proc.pid)})
            first = (self.entry.get("probes") or [{"path": projects.ready_spec(self.entry)[0], "status": 200}])[0]
            why = poll(lambda: projects.probe_problem(f"http://{ip}:{port}", first, host=f"{name}:{port}"), 30)
            if why:
                raise Failed(f"through http://{name}:{port} ({ip}): {why}")
            why = self.ts.end(proc, port)
            if why:
                raise Failed(why)
            self.mapping = None
            projects.update(a.project, tailscale=None)
            return f"{name}:{port} answered; its serve session ended and its mapping with it"
        step("A: through this machine's Tailscale address", proof)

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

    def run(self):
        a = self.new_stack("a")
        self.up(a, "A")
        step("A: revision", lambda: self.revision_ok(a))
        self.probes(a, "A")
        self.needs(a)
        self.reset_proof(a)
        b = self.new_stack("b")
        self.up(b, "B")
        step("B: revision", lambda: self.revision_ok(b))
        self.probes(b, "B")
        self.isolation(a, b)
        if self.ts:
            self.tailscale(a)
        self.stop(b, "B")
        self.stop(a, "A")

    def revision_ok(self, s):
        path = self.entry["revision"]
        status, body = projects.get(s.url + path)
        if status != 200 or body.strip() != self.revision:
            raise Failed(f"{path} answers {status} {body.strip()[:60]!r}, not the commit {self.revision}")
        return self.revision[:12]

    def cleanup(self):
        """After a failure (or a cancel): the mapping, then each copy's stop and removal by label.
        Returns what could not be cleaned up."""
        problems = []
        kept = set()
        if self.mapping and self.ts:
            project, port, proc = self.mapping
            try:
                why = self.ts.end(proc, port)
                if why:
                    problems.append(why)
                    kept.add(project)
                else:
                    projects.update(project, tailscale=None)
            except (StackError, OSError) as e:
                problems.append(str(e))
                kept.add(project)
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
            elif s.project in kept:
                problems.append(f"{s.project}: its record is kept for the janitor (its Tailscale session)")
            else:
                projects.release(s.project)
        return problems

    def close(self):
        for s in self.stacks:
            s.close()
        self.docker.close()


def head():
    p = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=60)
    rev = p.stdout.strip()
    return rev if p.returncode == 0 and SHA.match(rev) else None


def local(args):
    tailscale = "--no-tailscale" not in args and bool(LAUNCH.get("tailscale", True))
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
    check = Local(doc, revision, tailscale)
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
    listed = _git("ls-tree", "-z", b, "--", "docs/foundation.json", check=False).stdout.split("\0")[0]
    meta = listed.split("\t")[0].split()
    if not meta or meta[:2] != ["100644", "blob"]:
        print(f"FAIL the base {b[:12]} has no docs/foundation.json (a regular file): a coding sprint is built "
              "on a delivered foundation (bdd-foundation-ship builds it first)")
        print("launch base: FAIL")
        return 1
    try:
        rec = json.loads(_git("cat-file", "blob", meta[2]).stdout)
    except ValueError:
        rec = None
    if not isinstance(rec, dict):
        print(f"FAIL the base {b[:12]}'s docs/foundation.json is not a JSON object")
        print("launch base: FAIL")
        return 1
    print(f"ok   the base {b[:12]} holds docs/foundation.json", flush=True)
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
        if "--no-tailscale" in args:
            argv.append("--no-tailscale")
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


def _deploy(text):
    try:
        doc = yaml.safe_load(text) if text is not None else None
    except yaml.YAMLError:
        return None
    if not isinstance(doc, dict) or appform.version(doc) != 2:
        return {}
    d = doc.get("deploy")
    return d if isinstance(d, dict) else {}


def deploy_delta(args):
    try:
        b = pinned_base(args)
    except RuntimeError as e:
        print(f"launch deploy-delta: {e}", file=sys.stderr)
        return 1
    p = _git("show", f"{b}:{APP_YAML}", check=False)
    at_base = _deploy(p.stdout if p.returncode == 0 else None)
    try:
        here = _deploy(open(APP_YAML).read()) if os.path.isfile(APP_YAML) else {}
    except OSError as e:
        print(f"launch deploy-delta: {APP_YAML}: {e}", file=sys.stderr)
        return 1
    if at_base is None or here is None:
        print(f"launch deploy-delta: {APP_YAML} is not YAML (at the base or here)", file=sys.stderr)
        return 1

    def resources(d):
        return {str(r.get("id")): r for r in d.get("resources") or [] if isinstance(r, dict)}

    def names(d):
        # What the provider holds for the target: the secrets the architecture names and, with a
        # seed endpoint, the seed's key (the provision operation creates it: plan step 7).
        return {str(x) for x in d.get("secret_names") or []} | ({SEED_KEY} if d.get("seed") else set())
    rb, rh = resources(at_base), resources(here)
    out = {
        "base": b,
        "target_added": bool(here) and not at_base,
        "project_changed": bool(here) and bool(at_base) and here.get("project") != at_base.get("project"),
        "added_resources": sorted(set(rh) - set(rb)),
        "changed_resources": sorted(i for i in rh if i in rb and rh[i] != rb[i]),
        "removed_resources": sorted(set(rb) - set(rh)),
        "added_secret_names": sorted(names(here) - names(at_base)),
        "removed_secret_names": sorted(names(at_base) - names(here)),
    }
    out["provision"] = bool(out["target_added"] or out["project_changed"] or out["added_resources"]
                            or out["changed_resources"] or out["added_secret_names"])
    print(json.dumps(out, sort_keys=True))
    return 0


# ------------------------------------------------------------------- remote

def remote(args):
    if not args or not SHA.match(args[0]):
        print("launch remote: give the 40-character commit the deployment must answer")
        return 2
    sha = args[0]
    url = args[args.index("--url") + 1] if "--url" in args else None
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
    if url is None:
        try:
            url = json.load(open(DEPLOY_JSON)).get("url")
        except (OSError, ValueError, AttributeError) as e:
            print(f"launch remote: {DEPLOY_JSON} gives no url: {e}")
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
    if argv[:1] == ["deploy-delta"]:
        return deploy_delta(argv[1:])
    if argv == ["janitor"]:
        return 1 if projects.janitor() else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
