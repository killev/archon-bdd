#!/usr/bin/env python3
"""The snapshot before a sprint's merge (bdd-snapshot/bdd-snapshot.yaml): its deterministic steps,
one command per node, from the sprint's checkout. Every step reads the checkout's HEAD itself and
records what it did in the product's state (state.py) before it answers, so a crash and a resume
find it there: nothing is deployed, staged or committed twice, and the attempts' budget is kept.

  snapshot.py reserve  --repo R --pr N           the product's reservation for this run (held to merge)
  snapshot.py begin    --repo R --pr N           debit an attempt (at most settings deploy.attempts):
                                                 an attempt a crash left unfinished at this head is
                                                 continued, not debited again
  snapshot.py local    --repo R --pr N           stage the kept copy's candidate of HEAD (live.py)
  snapshot.py remote   --repo R --pr N           deploy HEAD, check its revision, seed it, check its
                                                 content (deploy.probes): verdict pass, repair (a
                                                 repairable failure with an attempt left) or stop
  snapshot.py scope    --repo R --pr N           the repair's whole diff (tracked, untracked,
                                                 ignored, links, modes) inside deploy.files
  snapshot.py commit   --repo R --pr N --kind K --base B --approved true|false --why <text> [--findings <text>]
                                                 the repair, when its review approved it,
                                                 committed: its tests/changes.md line,
                                                 the frozen record, publish.py; then the full
                                                 validation at the new head
  snapshot.py cutover  --repo R --pr N           the permanent address to the passed candidate,
                                                 read back; the kept copy switched (live.py promote)
  snapshot.py evidence --repo R --pr N --base B --product P --sprint S
                                                 the record the merge requires
  snapshot.py summary  --repo R --pr N           how the snapshot of this run ended; on a failure the
                                                 run's candidate copies are retired (the copy serving
                                                 stays) and its reservation released
  snapshot.py recheck  --repo R --pr N --base B  (the merge) evidence for exactly HEAD and B, and both
                                                 copies answer HEAD
  snapshot.py shown    --repo R --pr N           (the merge) the evidence recorded, or null
  snapshot.py release  --repo R --pr N           (the merge) the reservation released
  snapshot.py rehearse --repo R --pr N           (a delivery round's validation, author_check.py) the
                                                 working tree as a candidate commit, deployed,
                                                 revision, seed, probes; a failure's reason up to
                                                 12000 characters

The run is $WORKFLOW_ID. One JSON document on stdout; exit 0 when the step did its part, 1 when it
failed (its reason recorded in the state), 2 when refused.
"""
import json
import os
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
GATES = os.path.join(os.path.dirname(HERE), "gates")
sys.path.insert(0, HERE)
sys.path.insert(0, GATES)

import yaml  # noqa: E402

import appform  # noqa: E402
import live  # noqa: E402
import projects  # noqa: E402
import state  # noqa: E402
import vercel  # noqa: E402

SETTINGS = (yaml.safe_load(open(os.path.join(GATES, "settings.yaml"))) or {}).get("deploy") or {}
MAX = int(SETTINGS.get("attempts", 3))
TRANSIENT = {"auth", "quota", "provider", "token"}
SAFE_GIT = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]
SHA = re.compile(r"^[0-9a-f]{40}$")


class Stop(Exception):
    """The step failed; the message is the reason (recorded, then shown)."""


def git(*a, check=True, env=None):
    p = subprocess.run(["git", *SAFE_GIT, *a], capture_output=True, text=True, timeout=600,
                       env=env)
    if check and p.returncode:
        raise Stop(f"git {' '.join(a[:3])}: {(p.stderr or p.stdout).strip()[-300:]}")
    return p.stdout


def head():
    h = git("rev-parse", "HEAD").strip()
    if not SHA.match(h):
        raise Stop(f"HEAD is not a commit: {h}")
    return h


def run_id():
    r = os.environ.get("WORKFLOW_ID", "")
    if not re.match(r"^[A-Za-z0-9_.:-]{1,200}$", r):
        raise state.Refused("$WORKFLOW_ID names no run")
    return r


def app_doc(rev=None):
    """app.yaml at the checkout (or at a commit): the deploy section, the revision path."""
    text = git("show", f"{rev}:{appform.APP_YAML}") if rev else open(appform.APP_YAML).read()
    doc = yaml.safe_load(text)
    return doc if isinstance(doc, dict) else {}


def deploy_target(doc):
    return appform.version(doc) == 2 and isinstance(doc.get("deploy"), dict)


def key_of(pr):
    return f"{run_id()}:{int(pr)}"


def attempts(st, pr):
    return st["attempts"].setdefault(key_of(pr), [])


def update_attempt(repo, pr, n, **fields):
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        for a in attempts(st, pr):
            if a["n"] == n:
                a.update(fields)
        state.save(d, st)


def last_attempt(repo, pr):
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        al = attempts(st, pr)
        return dict(al[-1]) if al else None


def redacted(repo, text, limit=3000):
    """Cut to its end: 3000 characters for the state file and the issue; the rehearsal's reason
    goes whole (up to 12000) into the round's validation output, for the next writer."""
    return state.redact(text, vercel.secrets_of(state.product_dir(repo)))[-limit:]


# ------------------------------------------------------------------- steps

def take(repo, run, pr, head_, hours=None):
    """Take the product's reservation for this run and pull request (held until its merge or
    release); another run's is taken over only after `hours`."""
    hours = float(hours if hours is not None else SETTINGS.get("reservation_hours", 12))
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        res = st.get("reservation")
        t = state.now()
        if res and res.get("run") != run:
            age = (t - float(res.get("since", 0))) / 3600
            if age < hours:
                return {"ok": False, "reason": f"the product is reserved by run {res.get('run')} (pull request "
                                               f"#{res.get('pr')}, head {str(res.get('head'))[:12]}) since "
                                               f"{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(float(res.get('since', 0))))}; "
                                               "a snapshot runs for one sprint of a product at a time"}
            taken = {"from": res.get("run"), "at": t, "age_hours": round(age, 1)}
        else:
            taken = None
        new = {"run": run, "pr": int(pr), "head": head_, "since": (res or {}).get("since", t) if res and res.get("run") == run else t}
        if taken:
            new["taken_over"] = taken
        st["reservation"] = new
        state.save(d, st)
    return {"ok": True, "reservation": new}


def release(repo, run, pr):
    """The reservation given back, when this run and pull request hold it."""
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        res = st.get("reservation")
        if res and res.get("run") == run and int(res.get("pr", 0)) == int(pr):
            st["reservation"] = None
            state.save(d, st)
            return {"ok": True, "released": True}
    return {"ok": True, "released": False}


def reserve(repo, pr):
    return take(repo, run_id(), int(pr), head())


def begin(repo, pr):
    h = head()
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        res = st.get("reservation") or {}
        if res.get("run") != run_id() or int(res.get("pr", 0)) != int(pr):
            raise Stop("this run does not hold the product's reservation")
        res["head"] = h
        al = attempts(st, pr)
        last = al[-1] if al else None
        if last and last["head"] == h and not last.get("committed"):
            # The same attempt, run again (a crash, a resume): continued where it stopped, not debited.
            a, resumed = last, True
        else:
            if last and last["status"] == "begun":
                last["status"] = "abandoned"
            if len(al) >= MAX:
                raise Stop(f"the snapshot's {MAX} attempts are spent")
            a, resumed = {"n": len(al) + 1, "head": h, "status": "begun", "at": state.now()}, False
            al.append(a)
        state.save(d, st)
    # Written once per attempt, before any repair (a crash right after the debit left none, and
    # nothing was repaired since): what the scope compares the repair against.
    baseline(a["n"], h)
    return {"attempt": a["n"], "head": h, "resumed": resumed, "max": MAX}


def local(repo, pr):
    h = head()
    a = last_attempt(repo, pr)
    if not a or a["head"] != h:
        raise Stop("no attempt is open at HEAD")
    if a["status"] != "begun":  # this attempt went past its local stage already (a resume)
        ok = a["status"] in ("pass", "repair")
        return {"ok": ok, "url": (a.get("local") or {}).get("url", ""), "attempt": a["n"], "reason": "" if ok else a.get("reason", "")}
    res = live.stage(repo, h)
    if res.get("ok"):
        update_attempt(repo, pr, a["n"], local={"url": res["copy"]["url"], "project": res["copy"]["project"]})
        return {"ok": True, "url": res["copy"]["url"], "attempt": a["n"], "reason": ""}
    # The attempt stays open: a resume stages it again, debiting nothing.
    reason = redacted(repo, res.get("reason", "the kept copy could not be staged"))
    update_attempt(repo, pr, a["n"], cls="local", reason=reason)
    return {"ok": False, "url": "", "reason": reason, "attempt": a["n"]}


def _remote_checks(repo, phase, sha, key, doc):
    """Deploy, revision, seed, content: the deployment's URL, or vercel.Failed."""
    args = ["--repo", repo, "--phase", phase]
    dep = vercel.run("deploy", [sha, *args, "--key", key])
    url = dep["url"]
    vercel.run("revision", [url, *args, "--sha", sha])
    seeded = vercel.run("seed", [url, *args, "--sha", sha])
    for p in (doc.get("deploy") or {}).get("probes") or []:
        why = projects.probe_problem(url, p)
        if why:
            raise vercel.Failed("probe", f"{url}: {why}", deployment=dep["deployment"], url=url)
    return dep, seeded


def remote(repo, pr):
    h = head()
    a = last_attempt(repo, pr)
    if not a or a["head"] != h:
        raise Stop("no attempt is open at HEAD")
    doc = app_doc()
    files = appform.deploy_files(doc)
    if a["status"] != "begun":  # the local stage stopped it, or this step ran already (a resume)
        verdict = {"pass": "pass", "repair": "repair"}.get(a["status"], "stop")
        return {"verdict": verdict, "attempt": a["n"], "class": a.get("cls", ""), "reason": a.get("reason", ""),
                "url": a.get("url", ""), "files": files, "max": MAX}
    try:
        dep, seeded = _remote_checks(repo, "snapshot", h, f"snapshot:{key_of(pr)}:{a['n']}:{h}", doc)
    except vercel.Failed as e:
        reason = redacted(repo, str(e))
        repairable = e.cls in vercel.REPAIRABLE
        verdict = "repair" if repairable and a["n"] < MAX else "stop"
        if repairable and verdict == "stop":
            reason = f"{MAX} attempts failed; the last: {reason}"
        # An outage, a refused credential, a quota: the run stops with the reason and the attempt
        # stays open, so a resume (once it is fixed) continues it: the same deployment found again,
        # no attempt debited. Anything else ends the attempt.
        status = "begun" if e.cls in TRANSIENT else ("repair" if verdict == "repair" else "stop")
        update_attempt(repo, pr, a["n"], status=status, cls=e.cls, reason=reason, url=e.extra.get("url", ""))
        live.retire(repo, h)  # the candidate of a failed attempt is stopped; the copy serving stays
        return {"verdict": verdict, "attempt": a["n"], "class": e.cls, "reason": reason, "url": e.extra.get("url", ""),
                "files": files, "max": MAX}
    except (vercel.Refused, state.Refused) as e:
        reason = redacted(repo, f"refused: {e}")
        update_attempt(repo, pr, a["n"], status="stop", cls="refused", reason=reason)
        live.retire(repo, h)
        return {"verdict": "stop", "attempt": a["n"], "class": "refused", "reason": reason, "url": "", "files": files,
                "max": MAX}
    update_attempt(repo, pr, a["n"], status="pass", deployment=dep["deployment"], url=dep["url"],
                   loaded=seeded.get("loaded"))
    return {"verdict": "pass", "attempt": a["n"], "class": "", "reason": "", "url": dep["url"], "files": files, "max": MAX}


# ------------------------------------------------------------------- the repair's scope

def _status():
    """[(XY, path)] of the checkout against HEAD: tracked changes, untracked and ignored files."""
    out = git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=traditional")
    parts = out.split("\0")
    res, i = [], 0
    while i < len(parts):
        e = parts[i]
        i += 1
        if len(e) < 4:
            continue
        xy, path = e[:2], e[3:]
        res.append((xy, path))
        if xy[0] in "RC":  # a rename names its source next
            res.append((xy, parts[i]))
            i += 1
    return res


def _fingerprint():
    fp = {}
    for xy, path in _status():
        if xy in ("??", "!!"):
            try:
                st = os.lstat(path)
                fp[path] = [st.st_mode, st.st_size, st.st_mtime_ns]
            except FileNotFoundError:
                pass
    return fp


def _baseline_path(n, h):
    art = os.environ.get("ARTIFACTS_DIR")
    if not art or not os.path.isdir(art):
        raise Stop("$ARTIFACTS_DIR is not set: the repair's baseline has nowhere to go")
    return os.path.join(art, f"snapshot-baseline-{n}-{h[:12]}.json")


def baseline(n, h):
    """What is untracked or ignored before a repair (kept from the attempt's first begin)."""
    p = _baseline_path(n, h)
    if not os.path.exists(p):
        with open(p, "w") as f:
            json.dump(_fingerprint(), f)


def scope(repo, pr):
    h = head()
    a = last_attempt(repo, pr)
    if not a or a["head"] != h:
        raise Stop("no attempt at HEAD")
    allowed = set(appform.deploy_files(app_doc(h)))  # the scope as committed, not as the repair left it
    try:
        before = json.load(open(_baseline_path(a["n"], h)))
    except (OSError, ValueError):
        raise Stop("the attempt's baseline of untracked and ignored files is missing")
    now = _fingerprint()
    paths, bad = set(), []
    for xy, path in _status():
        if xy not in ("??", "!!"):
            paths.add(path)
    for path, fp in now.items():
        if before.get(path) != fp:
            paths.add(path)
    for path in before:
        if path not in now:
            paths.add(path)
    for line in git("diff", "--raw", "-z", "HEAD").split("\0"):
        m = re.match(r"^:(\d{6}) (\d{6}) ", line)
        if m and m.group(1) != m.group(2) and m.group(1) != "000000" and m.group(2) != "000000":
            bad.append(f"a mode changed ({m.group(1)} to {m.group(2)})")
    for p in sorted(paths):
        if p not in allowed:
            bad.append(f"{p} is not a deploy file")
        elif os.path.islink(p):
            bad.append(f"{p} is a link")
        elif os.path.lexists(p) and not os.path.isfile(p):
            bad.append(f"{p} is not a regular file")
    if not paths:
        bad.append("the repair changed nothing")
    if bad:
        reason = "the deploy repair went outside its scope (deploy.files: " + ", ".join(sorted(allowed)) + "): " + "; ".join(bad)
        update_attempt(repo, pr, a["n"], status="stop", cls="scope", reason=reason)
        return 1, {"ok": False, "paths": sorted(paths), "reason": reason}
    return 0, {"ok": True, "paths": sorted(paths), "reason": ""}


def commit(repo, pr, kind, base, why, approved, findings):
    h = head()
    a = last_attempt(repo, pr)
    if not a or a["head"] != h or a["status"] != "repair":
        raise Stop("no repaired attempt at HEAD to commit")
    if not approved:
        reason = redacted(repo, "the deploy repair was not approved by its review: " + " ".join(str(findings).split())[:1500])
        update_attempt(repo, pr, a["n"], status="stop", cls="review", reason=reason)
        raise Stop(reason)
    code, sc = scope(repo, pr)
    if code:
        raise Stop(sc["reason"])
    reason = " ".join(str(why).split())[:300] or "the deploy files corrected"
    line = f"requirements: deploy repair (snapshot attempt {a['n']}, pull request #{int(pr)}): {redacted(repo, reason)}\n"
    os.makedirs("tests", exist_ok=True)
    if os.path.islink("tests") or os.path.islink("tests/changes.md"):
        raise Stop("tests/ or tests/changes.md is a link")
    with open("tests/changes.md", "a", encoding="utf-8") as f:
        f.write(line)
    rec = subprocess.run([sys.executable, os.path.join(GATES, "frozen.py"), "record"], capture_output=True, text=True)
    if rec.returncode:
        update_attempt(repo, pr, a["n"], status="stop", cls="frozen", reason=rec.stdout[-1500:])
        raise Stop(f"the frozen set cannot be recorded: {rec.stdout[-1500:]}")
    paths = sc["paths"] + ["tests/changes.md", "docs/frozen.json"]
    pub = subprocess.run([sys.executable, os.path.join(GATES, "publish.py"), "--repo", repo, "commit",
                          "-m", f"deploy: repair of snapshot attempt {a['n']}", "-m", reason, "--", *paths],
                         capture_output=True, text=True)
    if pub.returncode:
        update_attempt(repo, pr, a["n"], status="stop", cls="publish", reason=(pub.stdout + pub.stderr)[-1500:])
        raise Stop(f"the repair could not be committed and pushed: {(pub.stdout + pub.stderr)[-1500:]}")
    new = head()
    mode = "foundation" if kind == "foundation" else "all"  # validate.sh's mode for the claimed kind
    val = subprocess.run(["bash", os.path.join(GATES, "validate.sh"), mode, "--base", base], capture_output=True, text=True)
    if val.returncode:
        update_attempt(repo, pr, a["n"], status="stop", cls="validation", committed=new,
                       reason=f"the full validation fails at the repaired head {new[:12]}:\n" + (val.stdout + val.stderr)[-2000:])
        raise Stop(f"the full validation fails at {new}")
    update_attempt(repo, pr, a["n"], committed=new, validated=True)
    return {"ok": True, "head": new, "paths": sc["paths"]}


# ------------------------------------------------------------------- cutover, evidence, merge

def cutover(repo, pr):
    h = head()
    a = last_attempt(repo, pr)
    if not a or a["head"] != h or a["status"] != "pass":
        raise Stop("no attempt passed at HEAD: nothing to cut over")
    d = state.product_dir(repo)
    try:
        moved = vercel.run("alias", [a["url"], "--repo", repo, "--phase", "snapshot"])
    except (vercel.Failed, vercel.Refused) as e:
        # The switch may have applied with its answer lost: where the address points is read back.
        try:
            now = vercel.run("status", ["--repo", repo]).get("deployment")
        except (vercel.Failed, vercel.Refused, state.Refused):
            now = None
        moved = now is not None and now == a.get("deployment")
        reason = redacted(repo, (f"the permanent address was switched to {h[:12]}, then failed its check: {e}" if moved else
                                 f"the permanent address was not switched to {h[:12]}: {e}"))
        # The attempt's `status` stays the deploy's verdict (`pass`): a cutover that failed is run
        # again whole on a resume (stage 3b, run 221de7a7, refused its own `stop` here).
        update_attempt(repo, pr, a["n"], cls=getattr(e, "cls", "alias"), reason=reason, aliased=moved)
        live.retire(repo, h)
        raise Stop(reason)
    for p in (app_doc().get("deploy") or {}).get("probes") or []:
        why = projects.probe_problem(moved["url"], p)
        if why:
            reason = f"the permanent address serves {h[:12]} but fails its probe: {why}"
            update_attempt(repo, pr, a["n"], cls="alias", reason=reason, aliased=True)
            live.retire(repo, h)
            raise Stop(reason)
    with state.locked(repo):
        st = state.load(d)
        st["remote"] = {"url": moved["url"], "deployment": moved["deployment"], "sha": h, "at": state.now(),
                        "run": run_id(), "pr": int(pr)}
        state.save(d, st)
    # A failed run's report retires this run's candidates; a cutover run again stages its copy
    # again, as `local` does, before it promotes it.
    pro = live.promote(repo, h)
    if not pro.get("ok") and str(pro.get("reason", "")).startswith("no staged copy"):
        res = live.stage(repo, h)
        if res.get("ok"):
            update_attempt(repo, pr, a["n"], local={"url": res["copy"]["url"], "project": res["copy"]["project"]})
            pro = live.promote(repo, h)
    if not pro.get("ok"):
        reason = f"the kept copy was not switched to {h[:12]}: {pro.get('reason')}"
        update_attempt(repo, pr, a["n"], cls="local", reason=reason, aliased=True)
        live.retire(repo, h)
        raise Stop(reason)
    update_attempt(repo, pr, a["n"], cutover=True, problems=pro.get("problems") or [])
    return {"ok": True, "remote": moved["url"], "local": pro["copy"]["url"],
            "retired": pro.get("retired"), "problems": pro.get("problems") or []}


def evidence(repo, pr, base, product, sprint):
    h = head()
    doc = app_doc()
    d = state.product_dir(repo)
    a = last_attempt(repo, pr)
    target = deploy_target(doc)
    with state.locked(repo):
        st = state.load(d)
        res = st.get("reservation") or {}
        if res.get("run") != run_id() or int(res.get("pr", 0)) != int(pr):
            raise Stop("this run does not hold the product's reservation")
        if target:
            if not a or a["head"] != h or a["status"] != "pass" or not a.get("cutover"):
                raise Stop("no attempt passed and cut over at HEAD")
            cur, rem = st.get("current") or {}, st.get("remote") or {}
            if cur.get("sha") != h or rem.get("sha") != h:
                raise Stop("the copies do not serve HEAD")
        else:
            cur, rem = {}, {}
        led = vercel.ledger(d)
        repaired = any(x.get("committed") == h and x.get("validated") for x in attempts(st, pr))
        ev = {"repo": repo, "product": int(product), "sprint": int(sprint), "pr": int(pr), "head": h, "base": base,
              "run": run_id(), "deploy": target,
              "validation": "validate.sh passed at this head after the snapshot's repair" if repaired
              else "the merge runs the full validation at this head",
              "local": {"url": cur.get("url"), "project": cur.get("project"), "revision": cur.get("sha")} if target else None,
              "remote": {"url": rem.get("url"), "deployment": rem.get("deployment"), "revision": rem.get("sha")} if target else None,
              "database": [r.get("store") for r in ((led.get("record") or {}).get("resources") or [])] if target else [],
              "attempts": len(attempts(st, pr)), "at": state.now()}
        st["evidence"][str(int(pr))] = ev
        state.save(d, st)
    return {"ok": True, **ev}


def summary(repo, pr):
    """How this run's snapshot ended. On anything but evidence at HEAD, this run's candidates are
    retired (the copy serving is not a candidate) and the reason given."""
    d = state.product_dir(repo)
    h = head()
    with state.locked(repo):
        st = state.load(d)
        ev = st["evidence"].get(str(int(pr)))
        al = list(attempts(st, pr))
        cur, rem = st.get("current"), st.get("remote")
    if ev and ev.get("head") == h and ev.get("run") == run_id():
        return 0, {"passed": True, "reason": "", "evidence": ev}
    last = al[-1] if al else None
    for sha in {x["head"] for x in al}:
        live.retire(repo, sha)
    reason = (last or {}).get("reason") or ("the snapshot stopped before its first attempt; the run's log says why"
                                            if not al else f"the snapshot stopped at attempt {last['n']} ({last['status']}); the run's log says why")
    aliased = any(x.get("aliased") for x in al)
    # The stopped run does nothing more until it is resumed (its reserve runs again then): the
    # product is not held for it meanwhile.
    release(repo, run_id(), int(pr))
    return 1, {"passed": False, "reason": redacted(repo, reason), "attempts": len(al),
               "serving_local": {"sha": (cur or {}).get("sha"), "url": (cur or {}).get("url")} if cur else None,
               "serving_remote": {"sha": (rem or {}).get("sha"), "url": (rem or {}).get("url")} if rem else None,
               "unmerged_on_remote": aliased or bool(rem and rem.get("run") == run_id() and rem.get("sha") == h)}


def shown(repo, pr):
    """The evidence recorded for the pull request (what the copies were cut over to), or null."""
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
    return st["evidence"].get(str(int(pr)))


def recheck(repo, pr, base):
    """For the merge: the evidence is for exactly HEAD and `base`, and both copies answer HEAD now."""
    h = head()
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        ev = st["evidence"].get(str(int(pr)))
    if not ev:
        return 1, {"ok": False, "reason": f"no snapshot evidence for pull request #{int(pr)}"}
    if ev.get("head") != h or ev.get("base") != base:
        return 1, {"ok": False, "reason": f"the snapshot evidence is for head {str(ev.get('head'))[:12]} on base "
                                          f"{str(ev.get('base'))[:12]}, not {h[:12]} on {base[:12]}: stale"}
    if not ev.get("deploy"):
        return 0, {"ok": True, "deploy": False}
    serving = live.serving(repo)
    if not serving.get("ok") or (serving.get("copy") or {}).get("sha") != h:
        return 1, {"ok": False, "reason": f"the kept copy does not answer {h[:12]}: {serving.get('reason')}"}
    doc = app_doc()
    status, body = projects.get(ev["remote"]["url"] + doc["app"]["revision"], timeout=30)
    if status != 200 or body.strip() != h:
        return 1, {"ok": False, "reason": f"the permanent address answers {status} {body.strip()[:60]!r}, not {h[:12]}"}
    return 0, {"ok": True, "deploy": True, "local": serving["copy"]["url"], "remote": ev["remote"]["url"]}


def rehearse(repo, pr):
    """The working tree (tracked and untracked, not ignored files) as a commit object of its own,
    never moving HEAD or the index; deployed, revision, seed, content. Same tree, same candidate:
    deployed once."""
    doc = app_doc()
    if not deploy_target(doc):
        return 0, {"verdict": "pass", "skipped": True, "reason": "no deploy target", "candidate": ""}
    tmp = state.product_dir(repo)
    index = os.path.join(tmp, f".rehearsal-index-{os.getpid()}")
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "LANG": "C", "GIT_INDEX_FILE": index,
           "GIT_AUTHOR_NAME": "bdd rehearsal", "GIT_AUTHOR_EMAIL": "rehearsal@bdd.invalid",
           "GIT_COMMITTER_NAME": "bdd rehearsal", "GIT_COMMITTER_EMAIL": "rehearsal@bdd.invalid",
           "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z"}
    try:
        git("read-tree", "HEAD", env=env)
        git("add", "-A", "--", ".", env=env)
        tree = git("write-tree", env=env).strip()
        cand = git("commit-tree", tree, "-p", head(), "-m", "bdd rehearsal candidate", env=env).strip()
    finally:
        if os.path.lexists(index):
            os.unlink(index)
    try:
        dep, seeded = _remote_checks(repo, "rehearsal", cand, f"rehearsal:{int(pr)}:{cand}", doc)
    except vercel.Failed as e:
        stop = e.cls not in vercel.REPAIRABLE
        return 1, {"verdict": "stop" if stop else "repair", "class": e.cls, "reason": redacted(repo, str(e), 12000),
                   "candidate": cand}
    except (vercel.Refused, state.Refused) as e:
        return 1, {"verdict": "stop", "class": "refused", "reason": redacted(repo, f"refused: {e}"), "candidate": cand}
    return 0, {"verdict": "pass", "class": "", "reason": "", "candidate": cand, "url": dep["url"],
               "loaded": seeded.get("loaded")}


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    opts, i = {}, 1
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            print(json.dumps({"ok": False, "reason": f"refused: unexpected {argv[i]!r}"}))
            return 2
    op, repo, pr = argv[0], opts.get("repo", ""), opts.get("pr", "")
    try:
        state.repo_parts(repo)
        if not re.match(r"^[1-9][0-9]*$", pr):
            raise state.Refused("--pr names the pull request's number")
        code = 0
        if op == "reserve":
            res = reserve(repo, pr)
            code = 0 if res.get("ok") else 1
        elif op == "begin":
            res = begin(repo, pr)
        elif op == "local":
            res = local(repo, pr)
            code = 0 if res.get("ok") else 1
        elif op == "remote":
            res = remote(repo, pr)
            code = 1 if res["verdict"] == "stop" else 0
        elif op == "scope":
            code, res = scope(repo, pr)
        elif op == "commit":
            if opts.get("kind") not in ("coding", "foundation") or not SHA.match(opts.get("base", "")) \
                    or opts.get("approved") not in ("true", "false"):
                raise state.Refused("commit --kind coding|foundation --base <commit> --approved true|false "
                                    "--why <text> [--findings <text>]")
            res = commit(repo, pr, opts["kind"], opts["base"], opts.get("why", ""), opts["approved"] == "true",
                         opts.get("findings", ""))
        elif op == "cutover":
            res = cutover(repo, pr)
        elif op == "evidence":
            if not SHA.match(opts.get("base", "")):
                raise state.Refused("evidence --base <commit> --product <n> --sprint <n>")
            res = evidence(repo, pr, opts["base"], opts.get("product", "0"), opts.get("sprint", "0"))
        elif op == "summary":
            code, res = summary(repo, pr)
        elif op == "recheck":
            if not SHA.match(opts.get("base", "")):
                raise state.Refused("recheck --base <commit>")
            code, res = recheck(repo, pr, opts["base"])
        elif op == "shown":
            res = {"ok": True, "evidence": shown(repo, pr)}
        elif op == "release":
            res = release(repo, run_id(), int(pr))
        elif op == "rehearse":
            code, res = rehearse(repo, pr)
        else:
            raise state.Refused(f"no step {op}")
    except Stop as e:
        print(json.dumps({"ok": False, "reason": redacted(repo, str(e))}))
        return 1
    except (state.Refused, vercel.Refused, ValueError) as e:
        print(json.dumps({"ok": False, "reason": f"refused: {e}"}))
        return 2
    print(json.dumps(res, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
