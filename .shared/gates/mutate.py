#!/usr/bin/env python3
"""The mutation step after the code: realistic mistakes put into the sprint's real code, to
find where the UI tests are weak (format: <pack>/.shared/docs/mutation.md). Two kinds, from
one folder <dir>:

  <dir>/mutants.yaml  code patches a model wrote, at most settings.yaml mutation.max_patches:
                      [{id: C1, breaks: R3.a, sees: "...", patch: C1.patch}], each patch a
                      unified diff of the app's source from the repository root, any language
                      and styles too
  <dir>/logic.yaml    line ranges of the sprint's JavaScript or TypeScript a model chose:
                      [{file: app/src/x.ts, lines: "40-62", examples: [R35.a]}]; the Stryker
                      instrumenter puts its logic mutants there (conditions, booleans,
                      and/or, equality), at most mutation.max_logic_mutants run, in at most
                      mutation.max_logic_lines lines

  mutate.py check <dir>           the folder's form: ids, examples that have tests, patches that
                                  change only committed code (both sides of a rename or a deletion;
                                  no path git quotes, no symbolic link, no file git does not track),
                                  ranges inside committed files; runs nothing
  mutate.py patches <dir> [ids]   the tests of the patches' examples run once on the code as it
                                  is (an example whose tests fail there judges no mutant), then
                                  each patch (or those named): applied, the app started from it
                                  (docs/architecture/app.yaml), the data reset, the tests of its
                                  example run, the code put back exactly
  mutate.py logic <dir> [ids]     the ranges instrumented and the app started once, with the
                                  switch (switch.cjs) in its Node processes and, in the browser, a
                                  script the proxy puts at the top of every page (an app.yaml
                                  version 2 app with services: the switch is mounted into every
                                  service's containers through the gates' Compose override, its
                                  control folder read-only and its out folder writable, with the
                                  container paths and the preload given explicitly); the tests of the
                                  ranges' examples run once with no mutant on, which also tells
                                  which mutants the tests run at all. Each mutant they run (or each
                                  named, `L<n>`) is then switched on in turn without a restart;
                                  one that runs only while the app is built or starts gets a start
                                  of its own with it on; one no test runs is `not reached`, not run.
                                  A mutant survives only when its own tests ran its mutated code
                                  (the switch tells which ran); one that passed without running
                                  gets a start of its own, and is `not reached` when it still does
                                  not run. An app the instrumented code does not start in judges
                                  no logic mutant (`does not start`); the patches' verdicts stand.
                                  The files are put back exactly, however it ends
  mutate.py report <dir>          <dir>/survivors.md: what survived, as the test writer reads it
  mutate.py ready                 whether the step can judge anything, before a model writes a
                                  mutant: one JSON line {run, why}. Not when the sprint has no
                                  browser-checked example, or none has a test, or the tests of
                                  those that have one do not pass on the committed code (the
                                  baseline): each is a skip with its reason, never a failure
  mutate.py restore               put back what a run stopped by force left in the code (from the
                                  journal every run keeps in the checkout's git folder): the files
                                  a mutant changed, those it created, and any other committed file
                                  that changed while the app ran with it; every other mode does it
                                  first

An app.yaml version 2 app with services is built again for every start, from the tree as it is
then (the patched or the instrumented code), its build given that tree's own key
($BDD_REVISION, serve.tree_key); a start whose running app does not answer that key at its
`revision` path is refused (an image not built from this tree is never judged), and a patch's
result records the key it was judged at (`built_from`).

A mutant is killed when a test of its examples fails on a check; it survives when every test
of its examples ran and passed. A run whose tests were skipped, timed out or broke on the
harness judges nothing (`not judged`; the app is started again after it). The tests run first
on the code as it is; when they cannot run there at all (no browser, a broken configuration),
or none of the examples passes, the stage cannot run. Each mode keeps to
its time budget (mutation.patch_minutes, mutation.logic_minutes); what is left is `not run`.
An entry of <dir> that is malformed gets that verdict; the others still run.
Results: <dir>/results.json, one entry per mutant, the latest run of each, saved as each ends.
Usage: run from the repository root; the files a mutant changes must have no change not
committed (the tests may: the test writer runs survivors again while it strengthens them). Exits 1 when
a stage cannot run (the files are not lists, the app does not start without mutants, the tests do
not run on it, the instrumenter cannot be installed, the code cannot be put back): a technical
failure, never a verdict; 0 otherwise, whatever the verdicts. `check` exits 1 on any flaw.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve  # noqa: E402
import safe  # noqa: E402  the one deleter
import run  # noqa: E402  reading what product code wrote
import tests as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LIMITS = T.SETTINGS["mutation"]
LOGIC = re.compile(r"\.(?:[cm]?[jt]sx?)$")
RANGE = re.compile(r"^(\d+)-(\d+)$")
HIT_LIMIT = 1000000  # as switch.cjs: how often one mutant's mutated code may run before it throws


class Stage(Exception):
    """A stage that cannot run: a technical failure of the step, not a verdict."""


def load(path, default):
    try:
        with open(path) as f:
            return T.yaml.safe_load(f) if path.endswith((".yaml", ".yml")) else json.load(f)
    except FileNotFoundError:
        return default


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True)


def changed(paths=None):
    """Changes not committed to tracked files (of `paths`, when given)."""
    return git("status", "--porcelain", "--untracked-files=no", "--", *(paths or ["."])).stdout.strip()


def journal_path():
    return os.path.join(git("rev-parse", "--git-dir").stdout.strip() or ".git", "bdd-mutation.json")


def dirty():
    """The committed files that have changes now."""
    return sorted(x for x in git("diff", "--name-only", "--no-renames", "-z", "HEAD", "--").stdout.split("\0") if x)


def note(paths, created=()):
    """What a mutant is about to change, kept where a run stopped by force leaves it to the next;
    with the committed files that had changes before it, so any other that changes while the app
    runs with it (a generated file a start rewrites) is put back too."""
    with open(journal_path(), "w") as f:
        json.dump({"paths": sorted(paths), "created": sorted(created), "dirty": dirty()}, f)


def restore():
    """Put back what the journal says a mutant changed; nothing when there is no journal."""
    j = journal_path()
    if not os.path.isfile(j):
        return
    try:
        noted = json.load(open(j))
    except ValueError:
        noted = {"paths": [], "created": []}
    put_back(noted.get("paths", []), noted.get("created", []), noted.get("dirty"))
    os.remove(j)


MANIFEST = re.compile(r"(^|/)(package(-lock)?\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|"
                      r"requirements[^/]*\.txt|Pipfile(\.lock)?|poetry\.lock|pyproject\.toml|uv\.lock|Gemfile(\.lock)?|"
                      r"go\.(mod|sum)|Cargo\.(toml|lock)|composer\.(json|lock)|pom\.xml|[^/]*\.gradle(\.kts)?)$"
                      r"|(^|/)migrations?/")
MAX_PATCH_LINES = 30


def tested_examples():
    """The browser-checked examples that have a test, by listing the tests."""
    examples, _ = T.requirements()
    rep, _ = T.playwright(["--list"])
    named = [t["tags"] for t in T.tests_of(rep)]
    return {x for x in examples if any(x in tags for tags in named)}


QUOTED = re.compile(r'^(?:diff --git .*"|--- "|\+\+\+ "|(?:rename|copy) (?:from|to) ")', re.M)


def patch_paths(text):
    """Every path a patch touches, old and new side, and the files it creates."""
    paths, created, current = set(), set(), None
    for line in text.splitlines():
        m = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
        if m:
            paths.update(m.groups()); current = m.group(2); continue
        m = re.match(r"^(?:--- a/|\+\+\+ b/|rename from |rename to |copy from |copy to )(.+)$", line)
        if m:
            paths.add(m.group(1).strip())
        if line.startswith("new file mode") and current:
            created.add(current)
    return paths, created


def git_patch_paths(p):
    """The paths git itself reads in the patch file `p` (both sides of a rename), or None."""
    a = git("apply", "--numstat", "-z", p)
    if a.returncode:
        return None
    paths, fields = set(), a.stdout.split("\0")
    i = 0
    while i < len(fields):
        head = fields[i]
        if not head:
            i += 1; continue
        parts = head.split("\t")
        if len(parts) == 3 and parts[2]:
            paths.add(parts[2]); i += 1
        else:  # a rename or copy: its old and new path follow
            paths.update(x for x in fields[i + 1:i + 3] if x); i += 3
    return paths


def unsafe(f):
    """Why a mutant may not change the file `f` of this checkout, or None."""
    if os.path.islink(f) or any(os.path.islink(os.path.join(*f.split("/")[:k])) for k in range(1, f.count("/") + 1)):
        return f"{f} is a symbolic link or lies under one"
    if not os.path.realpath(f).startswith(os.path.realpath(".") + os.sep):
        return f"{f} lies outside this checkout"
    if os.path.exists(f) and git("ls-files", "--error-unmatch", "--", f).returncode:
        return f"{f} is not a committed file (a mutant changes the committed code only)"
    return None


def check(d, problems, bad=None):
    """The form of <dir>: what `patches` and `logic` would run. Returns (patches, ranges).
    A problem of one entry goes into `bad` (id or range: why) when given, else into `problems`."""
    known = tested_examples()
    patches = load(os.path.join(d, "mutants.yaml"), []) or []
    ranges = load(os.path.join(d, "logic.yaml"), []) or []
    if not isinstance(patches, list) or not isinstance(ranges, list) \
            or not all(isinstance(x, dict) for x in patches + ranges):
        problems.append("mutants.yaml and logic.yaml are each a list of entries"); return [], []
    flaws = {}

    def flaw(key, why):
        flaws.setdefault(key, []).append(why)
    ids, lint = set(), T.lint_config()
    for i, m in enumerate(patches, 1):
        mid = str(m.get("id", ""))
        if not re.fullmatch(r"C\d+", mid) or mid in ids:
            flaw(f"mutants.yaml #{i}", f"id {mid!r} must be C<number>, once"); continue
        ids.add(mid)
        if len(ids) > LIMITS["max_patches"]:
            flaw(mid, f"past the limit of {LIMITS['max_patches']} patches"); continue
        if m.get("breaks") not in known:
            flaw(mid, f"breaks {m.get('breaks')!r}, not a browser-checked example that has a test")
        if not str(m.get("sees", "")).strip():
            flaw(mid, "does not say what a visitor sees")
        p = os.path.join(d, str(m.get("patch", "")))
        if not os.path.isfile(p):
            flaw(mid, f"no patch file {m.get('patch')!r}"); continue
        text = open(p, encoding="utf-8", errors="replace").read()
        if "GIT binary patch" in text or "Binary files " in text:
            flaw(mid, "a binary patch: a mutant is a change of text"); continue
        touched, _ = patch_paths(text)
        if QUOTED.search(text):
            flaw(mid, "the patch names a path git quotes (an unusual character): a mutant changes plainly named files"); continue
        theirs = git_patch_paths(p)
        if theirs is not None and not theirs <= touched:
            flaw(mid, f"git reads paths in the patch this check does not: {', '.join(sorted(theirs - touched))[:200]}"); continue
        if not touched:
            flaw(mid, "the patch names no file")
        for f in sorted(touched):
            why = unsafe(f)
            if why:
                flaw(mid, why)
        wrong = sorted(f for f in touched if T.kind(f, lint) != "code" or MANIFEST.search(f))
        if wrong:
            flaw(mid, f"the patch changes {', '.join(wrong)}: a mutant changes the code only, never the tests, "
                      "the docs, a manifest, a lock file or a migration")
        size = sum(1 for x in text.splitlines() if x[:1] in "+-" and not x.startswith(("+++", "---")))
        if size > MAX_PATCH_LINES:
            flaw(mid, f"{size} changed lines, at most {MAX_PATCH_LINES}: one small mistake")
        a = git("apply", "--check", p)
        if a.returncode:
            flaw(mid, f"the patch does not apply: {a.stderr.strip()[:200]}")
    lines = 0
    for i, r in enumerate(ranges, 1):
        f, rng = str(r.get("file", "")), RANGE.match(str(r.get("lines", "")))
        where = f"logic.yaml #{i} ({f})"
        if not os.path.isfile(f) or not LOGIC.search(f) or T.kind(f, lint) != "code" or MANIFEST.search(f):
            flaw(where, "not a JavaScript or TypeScript file of the code in this tree"); continue
        why = unsafe(f)
        if why:
            flaw(where, why); continue
        if not rng or int(rng.group(1)) > int(rng.group(2)):
            flaw(where, f"lines {r.get('lines')!r} must be \"<first>-<last>\""); continue
        n = sum(1 for _ in open(f, encoding="utf-8", errors="replace"))
        if int(rng.group(2)) > n:
            flaw(where, f"lines {r.get('lines')} past the file's {n} lines")
        ex = r.get("examples") or []
        if not ex or any(x not in known for x in ex):
            flaw(where, f"examples {ex!r} must be browser-checked examples that have a test")
        if where not in flaws:
            lines += int(rng.group(2)) - int(rng.group(1)) + 1
            if lines > LIMITS["max_logic_lines"]:
                flaw(where, f"past the limit of {LIMITS['max_logic_lines']} lines in all")
    for key, whys in flaws.items():
        if bad is None:
            problems.append(f"{key}: " + "; ".join(whys))
        else:
            bad[key] = "; ".join(whys)
    good_patches = [m for i, m in enumerate(patches, 1) if str(m.get("id", "")) not in flaws
                    and f"mutants.yaml #{i}" not in flaws and str(m.get("id", "")) in ids]
    good_ranges = [r for i, r in enumerate(ranges, 1) if f"logic.yaml #{i} ({r.get('file', '')})" not in flaws]
    return (good_patches, good_ranges) if bad is not None else (patches, ranges)


# The runner's own notice when --max-failures stopped it: the whole message, colour codes aside (a
# worker's crash that quotes it is still an error).
STOPPED_EARLY = re.compile(r"\s*Testing stopped early after \d+ maximum allowed failures\.?\s*")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def run_tests(url, examples, first_failure=True, app=None):
    """The tests of `examples` at `url`: (verdict, detail, {example: passed}). Killed when a
    test fails on a check; survived only when every example had a test that ran and passed.
    `app`, the copy behind `url`: its values go to the tests (T.playwright)."""
    _, each = T.default_budget()
    args = ["--grep", T.grep_for(set(examples)), f"--timeout={int(each * 1000)}"]
    if first_failure:
        args.append("--max-failures=1")
    rep, took = T.playwright(args, base_url=url, app=app)
    res = T.tests_of(rep)
    passed = {x: bool([t for t in res if x in t["tags"]]) and all(t["status"] == "expected" for t in res if x in t["tags"])
              for x in examples}
    if first_failure and any(t["status"] in ("unexpected", "failed", "timedOut") for t in res):
        # --max-failures=1 did its job: the runner's notice that it stopped early is not an error
        rep["errors"] = [e for e in rep.get("errors") or [] if not STOPPED_EARLY.fullmatch(ANSI.sub("", e.get("message", "")))]
    why = T.runner_failure(rep)
    if why:  # the run as a whole failed: no test's result is read, a kill neither
        return "not judged", why[:300], passed
    killing = [t for t in res if t["status"] in ("unexpected", "failed") and T.on_check(t, strict=False)]
    if killing:
        return "killed", f"'{killing[0]['title']}': {killing[0]['error'][:200]}", passed
    if rep.get("errors") or not res:
        return "not judged", "the tests did not run cleanly: " + T.errors(rep)[:200], passed
    if all(passed.values()):
        return "survived", f"{len(res)} tests passed in {took:.0f} s", passed
    odd = next(t for t in res if t["status"] != "expected")
    if first_failure:  # the first failure was the harness's: a later test may still fail on a check
        return run_tests(url, examples, first_failure=False, app=app)
    return "not judged", f"'{odd['title']}' {odd['status']}: {odd['error'][:200]}", passed


def baseline(url, examples, app=None):
    """The tests of `examples` on the code with no mutant on: {example: passed}. A stage that
    cannot run when they do not run there at all (no browser, an error of the whole run) or
    when none of the examples passes: no mutant could be judged."""
    _, each = T.default_budget()
    rep, _ = T.playwright(["--grep", T.grep_for(set(examples)), f"--timeout={int(each * 1000)}"], base_url=url,
                          app=app)
    res = T.tests_of(rep)
    why = T.runner_failure(rep)
    if why:
        raise Stage("the tests do not run cleanly on the code without mutants: " + why[:300])
    if rep.get("errors") or not res:
        raise Stage("the tests do not run cleanly on the code without mutants: " + (T.errors(rep) or "no test ran")[:300])
    passed = {x: bool([t for t in res if x in t["tags"]]) and all(t["status"] == "expected" for t in res if x in t["tags"])
              for x in examples}
    if not any(passed.values()):
        odd = next((t for t in res if t["status"] != "expected"), None)
        raise Stage("no example's tests pass on the code without mutants"
                    + (f": '{odd['title']}' {odd['status']}: {odd['error'][:200]}" if odd else ""))
    return passed


def save(d, entries):
    path = os.path.join(d, "results.json")
    results = load(path, {}) or {}
    results.update(entries)
    with open(path, "w") as f:
        json.dump(results, f, indent=1)


def put_back(paths, created=(), before=None):
    """The files a mutant changed, as they were committed; the files it created (that were not
    there before it), gone; and, when `before` lists the committed files that had changes before
    it, every other committed file that changed meanwhile, as committed too."""
    tracked = [f for f in paths if git("ls-files", "--error-unmatch", "--", f).returncode == 0]
    if before is not None:
        tracked += [f for f in dirty() if f not in before and f not in tracked]
    if tracked:
        git("checkout", "--", *tracked)
    for f in created:
        if os.path.lexists(f) and not os.path.isdir(f) and git("ls-files", "--error-unmatch", "--", f).returncode != 0:
            os.remove(f)
    left = changed(tracked) if tracked else ""
    if before is not None:
        left = "\n".join(x for x in [left] + [f for f in dirty() if f not in before] if x)
    if left:
        raise Stage("the code could not be put back after a mutant: " + left[:300])


def patches_run(d, only, problems):
    restore()
    bad = {}
    patches, _ = check(d, problems, bad)
    if problems:
        return
    for k, why in bad.items():
        if re.fullmatch(r"C\d+", k) and (not only or k in only):
            save(d, {k: {"kind": "patch", "examples": [], "sees": "", "patch": "", "verdict": "malformed", "detail": why}})
            print(f"{k:5} malformed: {why}")
        elif k.startswith("mutants.yaml"):
            print(f"{k}: malformed, not run: {why}")
    chosen = [m for m in patches if not only or m["id"] in only]
    if not chosen:
        return
    touched = sorted(set().union(*(patch_paths(open(os.path.join(d, m["patch"]), encoding="utf-8",
                                                    errors="replace").read())[0] for m in chosen)))
    if changed(touched):
        raise Stage("the files the patches change have changes not committed: " + changed(touched)[:200])
    entry = serve.spec("app")
    if not entry:
        raise Stage(f"{serve.APP_YAML} has no app")
    out, start = {}, time.time()
    before = dirty()
    try:
        with serve.App(entry) as app:  # the tests once on the code as it is
            app.reset()
            base = baseline(app.url, sorted({m["breaks"] for m in chosen}), app=app)
    except (RuntimeError, FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise Stage(f"the app does not start from the committed code: {e}")
    finally:
        put_back([], (), before)  # a start that rewrote a committed file
    for m in chosen:
        mid, p = m["id"], os.path.abspath(os.path.join(d, m["patch"]))
        t0 = time.time()
        entry_out = {"kind": "patch", "examples": [m["breaks"]], "sees": m.get("sees", ""), "patch": m["patch"]}
        if not base.get(m["breaks"]):
            verdict, detail = "not judged", f"the tests of {m['breaks']} do not pass on the code without any mutant"
        elif time.time() - start > LIMITS["patch_minutes"] * 60:
            verdict, detail = "not run", f"over the time budget of {LIMITS['patch_minutes']} minutes"
        else:
            paths, _ = patch_paths(open(p, encoding="utf-8", errors="replace").read())
            note(paths, [f for f in paths if not os.path.lexists(f)])
            app = None
            try:
                if git("apply", p).returncode:
                    verdict, detail = "does not apply", "git apply refused it"
                else:
                    try:
                        app = serve.App(entry)
                        app.__enter__()
                        if app.docker_services:  # the running image is the patched tree's (checked at start)
                            entry_out["built_from"] = app.revision
                        app.reset()
                        verdict, detail, _ = run_tests(app.url, [m["breaks"]], app=app)
                    except (RuntimeError, FileNotFoundError, subprocess.TimeoutExpired) as e:
                        verdict, detail = "does not start", str(e)[-300:]
            finally:
                try:
                    restore()  # the code back first, then the app stopped
                finally:
                    if app:
                        app.__exit__(None, None, None)
        out[mid] = {**entry_out, "verdict": verdict, "detail": detail, "seconds": round(time.time() - t0)}
        built = f", built from {entry_out['built_from'][:12]}" if entry_out.get("built_from") else ""
        print(f"{mid:5} {m['breaks']:8} {verdict} ({out[mid]['seconds']} s{built})", flush=True)
        save(d, {mid: out[mid]})


def instrumenter():
    """The folder the Stryker instrumenter is installed in, installing it the first time:
    apart from the project, whose dependencies stay its own."""
    ver = LIMITS["instrumenter"]
    home = os.path.join(os.path.expanduser("~"), ".cache", "bdd-pack", f"stryker-instrumenter-{ver}")
    if not os.path.isfile(os.path.join(home, "node_modules", "@stryker-mutator", "instrumenter", "package.json")):
        os.makedirs(os.path.dirname(home), exist_ok=True)
        new = safe.make("stryker-install", parent=os.path.dirname(home))
        try:
            p = subprocess.run(["npm", "install", "--prefix", new, "--no-audit", "--no-fund", "--loglevel=error",
                                f"@stryker-mutator/instrumenter@{ver}"], capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired) as e:
            safe.discard_quietly(new)
            raise Stage(f"the Stryker instrumenter {ver} could not be installed: {e}")
        if p.returncode:
            safe.discard_quietly(new)
            raise Stage(f"the Stryker instrumenter {ver} could not be installed: {p.stderr[-300:]}")
        try:
            os.rename(new, home)  # whole or not at all; another run that got there first wins
            safe.release(new)
        except OSError:
            safe.discard_quietly(new)
    return home


def browser_switch(active, report):
    """The script the proxy puts at the top of every page: the mutant on (or none), the moment
    its mutated code first runs told to the proxy (`/__bdd/hit`), and, while `report`, each
    instrumented mutant the page runs, told the moment it first runs (`/__bdd/coverage`).
    Synchronous requests, so a test that closes the page at once loses nothing."""
    on = json.dumps(active) if active else "undefined"
    js = (f"globalThis.__stryker__={{activeMutant:{on},hitLimit:{HIT_LIMIT}}};(()=>{{const tell=(k,b)=>{{try{{"
          "const x=new XMLHttpRequest();x.open('POST','/__bdd/'+k,false);x.send(JSON.stringify(b))}catch(e){}};")
    if active:
        js += (f"let h=0,told=false;Object.defineProperty(globalThis.__stryker__,'hitCount',{{enumerable:true,"
               f"get(){{return h}},set(v){{h=v;if(v>0&&!told){{told=true;tell('hit',{on})}}}}}});")
    if report:
        js += ("globalThis.__stryker__.mutantCoverage={perTest:{},"
               "static:new Proxy({},{set(t,k,v){const fresh=!(k in t);t[k]=v;if(fresh)tell('coverage',[String(k)]);return true}})};")
    return js + "})();"


def logic_run(d, only, problems):
    restore()
    bad = {}
    _, ranges = check(d, problems, bad)
    if problems:
        return
    for k, why in bad.items():
        if k.startswith("logic.yaml"):
            print(f"{k}: malformed, not run: {why}")
    if not ranges:
        print("logic: no ranges to run"); return
    files = sorted({r["file"] for r in ranges})
    if changed(files):
        raise Stage("the files of the logic ranges have changes not committed: " + changed(files)[:200])
    spec = {}
    for r in ranges:
        a, b = map(int, RANGE.match(str(r["lines"])).groups())
        spec.setdefault(r["file"], []).append([a, b])
    home = instrumenter()
    entry = serve.spec("app")
    if not entry:
        raise Stage(f"{serve.APP_YAML} has no app")
    in_docker = entry.get("_version") == 2 and bool(entry.get("services"))
    work = safe.make("gate-mutate")
    # The control files (which mutant is on, the phase, the page script the proxy injects, the
    # switch itself) live where the app cannot write; what the app's processes report goes to
    # `outdir`, the one folder it may write, and is read back without following links
    # (run.read_child). In Docker the two are mounted into every service: control read-only, out
    # writable (projects.mutation_override), at container paths given explicitly.
    control, outdir = os.path.join(work, "control"), os.path.join(work, "out")
    os.makedirs(control)
    os.makedirs(outdir)
    active, head = os.path.join(control, "active"), os.path.join(control, "head.js")
    with open(os.path.join(HERE, "switch.cjs"), "rb") as src, open(os.path.join(control, "switch.cjs"), "wb") as dst:
        dst.write(src.read())
    if in_docker:
        os.chmod(outdir, 0o777)  # the container's user may be another than this one
    env = {"BDD_MUTANT_FILE": active, "BDD_MUTANT_OUT": outdir,
           "NODE_OPTIONS": (os.environ.get("NODE_OPTIONS", "") + f' --require "{os.path.join(control, "switch.cjs")}"').strip()}
    out, start, app, proxy = {}, time.time(), None, None

    def switch(mid, report=False):
        with open(active, "w") as f:
            f.write(mid or "")
        with open(head, "w") as f:
            f.write(browser_switch(mid, report))

    def up():
        nonlocal app, proxy
        if in_docker:  # mounted, not passed: the lifecycle commands are Docker's CLI, not the app
            app = serve.App(entry, mutation={"control": control, "out": outdir})
        else:
            app = serve.App(entry, env=env)
        app.__enter__()
        proxy = serve.Proxy(app.url, head_file=head)
        proxy.__enter__()

    def down():
        nonlocal app, proxy
        for x in (proxy, app):
            if x:
                x.__exit__(None, None, None)
        app = proxy = None

    def hits_clear():
        for name in os.listdir(outdir):
            if name.startswith("active.hit-"):
                os.unlink(os.path.join(outdir, name))  # the entry itself, a link included
        if proxy:
            proxy.reports.pop("hit", None)

    def hit(raw):
        """Whether the mutated code of mutant `raw` ran since hits_clear(), in the app's Node
        processes (switch.cjs) or in a page (the browser switch)."""
        time.sleep(0.3)  # what a process writes as the tests end
        for name in os.listdir(outdir):
            if name.startswith("active.hit-"):
                try:
                    data = run.read_child(os.path.join(outdir, name), 1 << 20)
                    if data is not None and raw in data.decode("utf-8", "replace").split():
                        return True
                except ValueError:
                    pass
        return any(str(b) == raw for b in (proxy.reports.get("hit", []) if proxy else []))

    def own_start(m):
        """The tests of mutant `m` on an app started with it on (its data reset with none on)."""
        down()
        hits_clear()
        switch(m["id"])
        try:
            up()
            switch(None)
            app.reset()
            switch(m["id"])
            verdict, detail, _ = run_tests(proxy.url, m["examples"], app=app)
            return verdict, detail, hit(m["id"])
        except (RuntimeError, FileNotFoundError, subprocess.TimeoutExpired) as e:
            return "does not start", str(e)[-300:], None  # no run of its tests: no hit either way
        finally:
            switch(None)
            down()

    def ids_in(pattern):
        found = {}
        for name in os.listdir(outdir):
            m = re.fullmatch(pattern, name)
            if m:
                try:
                    data = run.read_child(os.path.join(outdir, name))
                    found[m.group(1)] = set(json.loads(data)) if data else set()
                except (ValueError, TypeError):
                    found[m.group(1)] = set()
        return found

    try:
        note(files)
        with open(os.path.join(work, "spec.json"), "w") as f:
            json.dump([{"file": f, "ranges": rs} for f, rs in spec.items()], f)
        p = subprocess.run(["node", os.path.join(HERE, "instrument.mjs"), home, os.path.join(work, "spec.json"),
                            os.path.join(work, "mutants.json")], capture_output=True, text=True, timeout=300)
        if p.returncode:
            raise Stage(f"the instrumenter failed: {p.stderr[-400:]}")
        found = json.load(open(os.path.join(work, "mutants.json")))
        for m in found:  # the examples whose tests a mutant runs: those of every range its line is in
            m["examples"] = sorted({x for r in ranges if r["file"] == m["file"]
                                    and int(r["lines"].split("-")[0]) <= m["line"] <= int(r["lines"].split("-")[1])
                                    for x in r["examples"]})
        # Started once with no mutant on: built and started (what runs then is `static`), then the
        # tests of every range's examples, which say which mutants the tests run at all.
        switch(None, report=True)
        try:
            up()
        except (RuntimeError, FileNotFoundError, subprocess.TimeoutExpired) as e:
            # A range the build or the start refuses once instrumented (a value the framework
            # reads statically): no logic mutant is judged; the patches' verdicts stand.
            why = f"the app does not start from the instrumented code: {str(e)[-250:]}"
            for m in found:
                if not only or f"L{m['id']}" in only:
                    out[f"L{m['id']}"] = {"kind": "logic", "examples": m["examples"], "file": m["file"], "line": m["line"],
                                          "mutator": m["mutator"], "original": m["original"],
                                          "replacement": m["replacement"], "verdict": "does not start", "detail": why}
            print(f"logic: {len(found)} mutants, none judged: {why}")
            return
        with open(active + ".phase", "w") as f:
            f.write("tests")
        time.sleep(1)
        app.reset()
        every = sorted({x for m in found for x in m["examples"]})
        base = baseline(proxy.url, every, app=app)
        time.sleep(1.5)  # the last coverage the pages and the server send
        loaded = bool(ids_in(r"active\.loaded-([0-9a-z]+)"))
        statics, covs = ids_in(r"active\.static-([0-9a-z]+)"), ids_in(r"active\.cov-([0-9a-z]+)")
        static = set().union(*statics.values()) if statics else set()
        runtime = set()
        for pid, ids in covs.items():  # a process that ended before the tests (a build) ran only `static` code
            (runtime if pid in statics else static).update(ids)
        for body in proxy.reports.get("coverage", []):
            runtime.update(str(x) for x in body or [])
        switch(None)
        # What runs: one per line first, in the order of the ranges, then the rest; at most max_logic_mutants.
        first, rest, lines = [], [], set()
        for m in found:
            (rest if (m["file"], m["line"]) in lines else first).append(m)
            lines.add((m["file"], m["line"]))
        order = [m for m in first + rest if not only or f"L{m['id']}" in only]
        # Those switched while the app runs first; those that run only at the start last, each with a start of its own.
        order.sort(key=lambda m: m["id"] not in runtime and m["id"] in static)
        ran, switched = 0, set()  # switched: verdicts reached in the running app, without a start of their own
        for m in order:
            mid = f"L{m['id']}"
            t0 = time.time()
            record = {"kind": "logic", "examples": m["examples"], "file": m["file"], "line": m["line"],
                      "mutator": m["mutator"], "original": m["original"], "replacement": m["replacement"]}
            reached = m["id"] in runtime or m["id"] in static
            ran_it = None  # whether its mutated code ran while it was on (the switch's hit), once known
            if not all(base.get(x) for x in m["examples"]):
                verdict, detail = "not judged", f"the tests of {', '.join(m['examples'])} do not pass without any mutant"
            elif not reached:
                verdict = "not reached"
                detail = (f"no test of {', '.join(m['examples'])} runs this code"
                          + ("" if loaded else "; the app's server did not take the switch (no Node process of the "
                                               "app loaded its preload), so code that runs only on the server is never reached"))
            elif ran >= LIMITS["max_logic_mutants"] or time.time() - start > LIMITS["logic_minutes"] * 60:
                verdict, detail = "not run", "over the step's limit of mutants or of time"
            elif m["id"] in runtime:
                ran += 1
                if app is None:
                    up()
                ran_it = False
                try:
                    app.reset()  # with no mutant on: the data as the tests expect it
                    hits_clear()
                    switch(m["id"])
                    verdict, detail, _ = run_tests(proxy.url, m["examples"], app=app)
                    ran_it = hit(m["id"])
                except (RuntimeError, subprocess.TimeoutExpired) as e:
                    verdict, detail = "not judged", f"the data could not be reset: {e}"[:300]
                finally:
                    switch(None)
                if verdict == "not judged":  # a hang or a broken harness: the next mutant gets a fresh app
                    down(); up()
                elif not ran_it:
                    # Its tests passed or failed without running it while it was on (code that runs
                    # once per process, a cached page): a start of its own with it on.
                    verdict, detail, ran_it = own_start(m)
                    if verdict != "does not start":
                        switched.discard(m["id"])
                if verdict in ("killed", "survived"):
                    switched.add(m["id"])
            else:  # runs only while the app is built or starts: a start of its own with it on
                ran += 1
                verdict, detail, ran_it = own_start(m)
            if verdict in ("killed", "survived") and not ran_it:
                verdict, detail = (("not reached", f"its tests never ran its mutated code while it was on ({detail})")
                                   if verdict == "survived" else
                                   ("not judged", f"a test failed though its mutated code never ran: a flaky test ({detail})"))
            if ran_it is not None and verdict != "does not start":
                record["hit"] = bool(ran_it)
            out[mid] = {**record, "verdict": verdict, "detail": detail, "seconds": round(time.time() - t0)}
            save(d, {mid: out[mid]})
            if verdict not in ("not reached",):
                print(f"{mid:5} {m['file']}:{m['line']} {m['mutator']} -> {m['replacement'][:50]!r}: {verdict}", flush=True)
        # The tests once more with no mutant on. When they fail in the app the mutants were
        # switched in but pass in a fresh one, a mutant's state stayed in the running app: the
        # kills found there are not trusted (a survivor still is: its tests passed anyway).
        if ran:
            if app is None:
                up()
            app.reset()
            if run_tests(proxy.url, every, first_failure=False, app=app)[0] != "survived":
                down(); up()
                app.reset()
                if run_tests(proxy.url, every, first_failure=False, app=app)[0] != "survived":
                    raise Stage("with no mutant on, the tests no longer pass after the mutants ran, even in a fresh "
                                "start: a mutant's state was carried over, so this run's verdicts are not trusted")
                for mid in [f"L{x}" for x in switched]:
                    if out.get(mid, {}).get("verdict") == "killed":
                        out[mid].update(verdict="not judged", detail="killed in an app an earlier mutant left state in")
                        save(d, {mid: out[mid]})
        unreached = sum(v["verdict"] == "not reached" for v in out.values())
        over = sum(v["verdict"] == "not run" for v in out.values())
        print(f"logic: {len(found)} mutants, {ran} run, {unreached} not reached by the tests, {over} not run (over the "
              "limit)" + ("" if loaded else " (the app's server did not take the switch)"))
    except subprocess.TimeoutExpired as e:
        raise Stage(f"the instrumenter took too long: {e}")
    finally:
        try:
            restore()  # the code back first, then the app stopped
        finally:
            down()
            save(d, out)
            safe.discard_quietly(work)


def report(d):
    results = load(os.path.join(d, "results.json"), {}) or {}
    key = lambda x: (x[0], int(x[1:]))  # noqa: E731
    lines = ["# Mutants the UI tests let through", "",
             "Each survived: every test of its examples ran and passed with it in the code. For each, strengthen a",
             "test of its example so that it fails on it, or decline it with the reason (bdd pack: .shared/docs/mutation.md).", ""]
    alive = {k: v for k, v in results.items() if v["verdict"] == "survived"}
    for k in sorted(alive, key=key):
        v = alive[k]
        if v["kind"] == "patch":
            lines += [f"## {k}: breaks {', '.join(v['examples'])}", "", f"A visitor sees: {v['sees']}", "",
                      f"The patch: `{v['patch']}` in this folder.", ""]
        else:
            lines += [f"## {k}: {v['file']}:{v['line']}, the tests of {', '.join(v['examples'])}", "",
                      f"{v['mutator']}: `{v['original']}` with `{v['replacement']}` in its place.", ""]
    unreached = {k: v for k, v in results.items() if v["verdict"] == "not reached"}
    if unreached:
        lines += ["## Not reached", "",
                  "No test of their examples runs these lines (a gap when a visitor meets them; when the app's server did",
                  "not take the switch, server code is never reached and says nothing):", ""]
        lines += [f"- {k}: {v['file']}:{v['line']} `{v['original']}`: {v['detail']}" for k, v in sorted(unreached.items(), key=lambda x: key(x[0]))]
        lines.append("")
    others = {k: v for k, v in results.items() if v["verdict"] not in ("survived", "killed", "not reached")}
    if others:
        lines += ["## Not judged", ""] + [f"- {k}: {v['verdict']}: {v['detail'][:200]}" for k, v in sorted(others.items(), key=lambda x: key(x[0]))]
    killed = sum(v["verdict"] == "killed" for v in results.values())
    lines += ["", f"{len(alive)} survived, {killed} killed, {len(unreached)} not reached, {len(others)} not judged, of {len(results)}."]
    with open(os.path.join(d, "survivors.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def ready():
    """{run, why}: whether a mutant could be judged here (rc2-review 2)."""
    examples, _ = T.requirements()
    if not examples:
        return {"run": False, "why": "the sprint has no browser-checked example: no test could judge a mutant"}
    tested = tested_examples()
    if not tested:
        return {"run": False, "why": "no browser-checked example has a test: no test could judge a mutant"}
    entry = serve.spec("app")
    if not entry:
        return {"run": False, "why": f"{serve.APP_YAML} has no app: the tests cannot run"}
    before = dirty()
    try:
        with serve.App(entry) as app:
            app.reset()
            baseline(app.url, sorted(tested), app=app)
    except Stage as e:
        return {"run": False, "why": f"the baseline does not pass, so no mutant could be judged: {e}"}
    except (RuntimeError, FileNotFoundError, subprocess.TimeoutExpired) as e:
        return {"run": False, "why": f"the app does not start from the committed code, so no mutant could be judged: {e}"}
    finally:
        put_back([], (), before)
    return {"run": True, "why": f"{len(tested)} browser-checked example(s) with tests pass on the committed code"}


def main():
    serve._stop_on_term()
    if len(sys.argv) == 2 and sys.argv[1] == "ready":
        try:
            restore()
            res = ready()
        except Stage as e:
            res = {"run": False, "why": f"the step cannot run: {e}"}
        print(json.dumps(res))
        return 0
    if len(sys.argv) == 2 and sys.argv[1] == "restore":
        try:
            restore()
        except Stage as e:
            print(f"restore: {e}")
            return 1
        return 0
    if len(sys.argv) < 3 or sys.argv[1] not in ("check", "patches", "logic", "report"):
        print(__doc__)
        return 2
    mode, d, only = sys.argv[1], sys.argv[2], set(sys.argv[3:])
    problems = []
    try:
        restore()  # what a run stopped by force left in the code, before anything reads it
        if mode == "check":
            p, r = check(d, problems)
            if not problems:
                print(f"mutation folder: {len(p)} patches, {len(r)} logic ranges")
        elif mode == "patches":
            patches_run(d, only, problems)
        elif mode == "logic":
            logic_run(d, only, problems)
        else:
            report(d)
    except Stage as e:
        problems.append(f"{mode}: {e}")
    for x in problems:
        print(x)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
