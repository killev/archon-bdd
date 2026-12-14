#!/usr/bin/env python3
"""The snapshot before a sprint's merge (bdd-snapshot/bdd-snapshot.yaml): its deterministic steps,
one command per node, from the sprint's checkout; and a delivery round's rehearsal. Every step
reads the checkout's HEAD itself and records what it did in the product's state (state.py) before
it answers, so a crash and a resume find it there: nothing is deployed twice, and the attempts'
budget is kept.

The product deploys itself: the pack runs its `deploy.provision`, `deploy.deploy` and, when it has
one, `deploy.promote` (product.py, each in a clean copy of the commit) and checks what they did.
With `promote` the environment has a permanent address apart from each deployment's; without it,
one address, the one `provision` prints, which each `deploy` replaces and must print again.

  snapshot.py reserve   --repo R --pr N          the product's reservation for this run (held to merge)
  snapshot.py provision --repo R --pr N          the product's `provision` at HEAD; the environment's
                                                 address it printed (the permanent one, with
                                                 `promote`) recorded in the state
  snapshot.py begin     --repo R --pr N          debit an attempt (at most settings deploy.attempts):
                                                 an attempt still open at this head (a crash, an
                                                 outage) or already passed is continued, not debited
                                                 again; after a failed one a resume opens the next
  snapshot.py remote    --repo R --pr N          the product's `deploy` of HEAD (with `promote`: the
                                                 permanent address left where it pointed; without:
                                                 the address `provision` printed), its revision, its
                                                 seed, its content (deploy.probes): verdict pass or
                                                 stop (the delivery's last round rehearsed these
                                                 files: no failure here goes back to a writer)
  snapshot.py cutover   --repo R --pr N          the product's `promote` of the passed deployment; the
                                                 permanent address read until it answers HEAD; probes.
                                                 Without `promote`: no command; the attempt's own
                                                 address answers HEAD and passes the probes
  snapshot.py evidence  --repo R --pr N --base B --product P --sprint S
                                                 the record the merge requires
  snapshot.py summary   --repo R --pr N          how the snapshot of this run ended; on a failure its
                                                 reservation released
  snapshot.py recheck   --repo R --pr N --base B (the merge) evidence for exactly HEAD and B, and the
                                                 recorded address answers HEAD
  snapshot.py shown     --repo R --pr N          (the merge) the evidence recorded, or null
  snapshot.py release   --repo R --pr N          (the merge) the reservation released
  snapshot.py rehearse  --repo R --pr N [--mode foundation|all] [--unsealed '<JSON list>']
                                                 (a delivery round's validation, author_check.py) the
                                                 working tree as a candidate commit: `provision`,
                                                 `deploy`, the permanent address left where it
                                                 pointed (with `promote`), revision, seed, probes;
                                                 in a foundation that has `promote` also `promote`,
                                                 then the permanent address answers the candidate
                                                 and passes the probes. A failure's reason up to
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
import product  # noqa: E402
import projects  # noqa: E402
import run  # noqa: E402
import state  # noqa: E402

SETTINGS = (yaml.safe_load(open(os.path.join(GATES, "settings.yaml"))) or {}).get("deploy") or {}
MAX = int(SETTINGS.get("attempts", 3))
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
    return appform.deploy_target(doc)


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
    return state.redact(text, product.secrets_of(state.product_dir(repo)))[-limit:]


def _deploy_of(doc):
    """app.yaml's deploy block, checked; a form problem is the files' (class script)."""
    d = doc.get("deploy")
    problems = []
    appform.deploy_problems(d, problems, ".")
    if problems:
        raise product.Failed("script", "docs/architecture/app.yaml's deploy block: " + "; ".join(problems))
    if not (isinstance(doc.get("app"), dict) and isinstance(doc["app"].get("revision"), str)):
        raise product.Failed("script", "app.revision is not given: the pack cannot check what a deployment serves")
    return d


def _promotes(deploy):
    """Whether the environment has a permanent address apart from each deployment's (`promote`)."""
    return isinstance(deploy, dict) and "promote" in deploy


def _permanent(repo):
    """The environment's address `provision` last printed (the permanent one, with `promote`), as the
    state records it."""
    d = state.product_dir(repo)
    with state.locked(repo):
        url = (state.load(d).get("address") or {}).get("url")
    if not url:
        raise product.Failed("script", "no address of the test environment is recorded: provision has not run for "
                                       "this product")
    return url


def _provision(repo, tree, deploy):
    """The product's `provision` in `tree`; the environment's address it printed, recorded."""
    d = state.product_dir(repo)
    extra = {"BDD_SEED_KEY": product.seed_key(d, create=True)} if deploy.get("seed") else {}
    url, _ = product.command("provision", tree, repo, deploy, extra)
    with state.locked(repo):
        st = state.load(d)
        st["address"] = {"url": url, "at": state.now()}
        state.save(d, st)
    return url


def _deployed(repo, key, sha, tree, deploy, path):
    """The address of a deployment of `sha` under `key`: one recorded that still answers its
    revision is reused; else the product's `deploy`, recorded when it returns."""
    d = state.product_dir(repo)
    with state.locked(repo):
        rec = (state.load(d).get("deployments") or {}).get(key)
    # A recorded address is reused only while it has the declared form: the seed key goes to it.
    if (rec and rec.get("sha") == sha and appform.address_taken(rec.get("url"), deploy.get("address"), command="deploy")
            and product.answers(rec["url"], path) == sha):
        return rec["url"]
    url, _ = product.command("deploy", tree, repo, deploy, {"BDD_REVISION": sha})
    with state.locked(repo):
        st = state.load(d)
        st.setdefault("deployments", {})[key] = {"sha": sha, "url": url, "at": state.now()}
        state.save(d, st)
    return url


def _remote_checks(repo, sha, key, tree, doc):
    """deploy (with `promote`: the permanent address left where it pointed; without: the address
    `provision` printed), revision, seed, content: the deployment's address and what the seed
    loaded, or product.Failed."""
    deploy = _deploy_of(doc)
    path = doc["app"]["revision"]
    permanent = _permanent(repo)
    if _promotes(deploy):
        # What the permanent address served before the deploy is recorded first; after it, any
        # other answer, or none, is the address moved.
        before = product.answers(permanent, path)
        url = _deployed(repo, key, sha, tree, deploy, path)
        after = product.answers(permanent, path)
        if after != before:
            raise product.Failed("script", f"deploy.deploy moved the permanent address {permanent}: it answered "
                                           f"{before or 'nothing'} before the deploy and {after or 'nothing'} after; "
                                           "deploy must leave it where it points (promote moves it)", command="deploy",
                                 url=url)
    else:
        url = _deployed(repo, key, sha, tree, deploy, path)
        if not product.same(url, permanent):
            raise product.Failed("script", f"deploy.deploy printed {url}, not the address provision printed ({permanent}): "
                                           "without `promote` the environment has one address, and deploy prints it",
                                 command="deploy", url=url)
    product.revision(url, sha, path)
    loaded = None
    if deploy.get("seed"):
        loaded = product.seed(url, sha, deploy["seed"]["endpoint"], product.seed_key(state.product_dir(repo)))
    for p in deploy.get("probes") or []:
        why = projects.probe_problem(url, p)
        if why:
            raise product.Failed("probe", f"{url}: {why}", url=url)
    return url, loaded


def _promoted(repo, tree, deploy, url, sha, path, permanent):
    """The product's `promote` of `url`; then the permanent address read until it answers `sha` or
    settle_seconds pass (the provider moves an address at once and serves it a little later)."""
    product.command("promote", tree, repo, deploy, {"BDD_DEPLOYMENT": url})
    deadline = time.monotonic() + int(SETTINGS.get("settle_seconds", 120))
    poll = float(os.environ.get("BDD_DEPLOY_POLL_SECONDS") or 5)
    while True:
        status, body = projects.get(permanent + path, timeout=int(SETTINGS.get("http_seconds", 60)))
        if status == 200 and body.strip() == sha:
            return
        if time.monotonic() >= deadline:
            raise product.Failed("promote", f"after promote the permanent address {permanent} answers {status} "
                                            f"{body.strip()[:60]!r}, not {sha}", command="promote")
        time.sleep(poll)


def _sealed(tree, deploy, name, mode, unsealed):
    """True when deploy.<name> (`provision` or `promote`) is sealed for this round: a feature
    sprint's (`mode` all) script none of whose files (itself and what it sources) the order
    unseals. Such a script no writer of this sprint may change. A foundation writes its own."""
    if mode != "all" or name not in ("provision", "promote"):
        return False
    try:
        script = appform._script(run.as_argvs(deploy[name])[0])
        if not script:
            return False
        files = [os.path.normpath(rel).replace(os.sep, "/") for rel, _, _ in run.sourced(os.path.join(tree, script), tree, tree)]
    except (run.Refused, KeyError, IndexError):
        return False
    return not (set(files) & unsealed)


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


def provision(repo, pr):
    """The product's `provision` at HEAD: everything the deployment needs exists; the permanent
    address recorded. A failure stops the run, its reason recorded for the summary."""
    h = head()
    d = state.product_dir(repo)
    try:
        doc = app_doc()
        deploy = _deploy_of(doc)
        with product.deploy_lock(repo), product.Exported(h) as tree:
            url = _provision(repo, tree, deploy)
    except (product.Failed, product.Refused, state.Refused) as e:
        cls = getattr(e, "cls", "refused")
        reason = redacted(repo, f"provision at {h[:12]} failed ({cls}): {e}")
        with state.locked(repo):
            st = state.load(d)
            st["provisioned"] = {"run": run_id(), "pr": int(pr), "head": h, "ok": False, "class": cls, "reason": reason}
            state.save(d, st)
        raise Stop(reason)
    with state.locked(repo):
        st = state.load(d)
        st["provisioned"] = {"run": run_id(), "pr": int(pr), "head": h, "ok": True, "url": url}
        state.save(d, st)
    return {"ok": True, "url": url}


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
        if last and last["head"] == h and last["status"] in ("begun", "pass"):
            # The same attempt, run again (a crash, an outage, a cutover that failed): continued
            # where it stopped, not debited. After a failed deployment a resume opens the next.
            a, resumed = last, True
        else:
            if last and last["status"] == "begun":
                last["status"] = "abandoned"
            if len(al) >= MAX:
                raise Stop(f"the snapshot's {MAX} attempts are spent")
            a, resumed = {"n": len(al) + 1, "head": h, "status": "begun", "at": state.now()}, False
            al.append(a)
        state.save(d, st)
    return {"attempt": a["n"], "head": h, "resumed": resumed, "max": MAX}


def remote(repo, pr):
    h = head()
    a = last_attempt(repo, pr)
    if not a or a["head"] != h:
        raise Stop("no attempt is open at HEAD")
    if a["status"] != "begun":  # this step ran already (a resume): its verdict as recorded
        return {"verdict": "pass" if a["status"] == "pass" else "stop", "attempt": a["n"], "class": a.get("cls", ""),
                "reason": a.get("reason", ""), "url": a.get("url", ""), "max": MAX}
    try:
        with product.deploy_lock(repo), product.Exported(h) as tree:
            url, loaded = _remote_checks(repo, h, f"snapshot:{key_of(pr)}:{a['n']}:{h}", tree, app_doc())
    except product.Failed as e:
        reason = redacted(repo, str(e))
        # A missing credential, a script's exit 2, no answer to the pack's own request: the attempt
        # stays open, so a resume (once it is fixed) continues it, debiting nothing. Anything else
        # ends the attempt, and a resume opens the next: a new deployment of the same files.
        transient = e.cls in product.TRANSIENT
        if not transient and a["n"] >= MAX:
            reason = f"{MAX} attempts failed; the last: {reason}"
        elif e.cls in product.REPAIRABLE:
            reason += ("\nThe same files passed these checks in the delivery's last round; resume the run to deploy "
                       "again.")
        update_attempt(repo, pr, a["n"], status="begun" if transient else "stop", cls=e.cls, reason=reason,
                       url=e.extra.get("url", ""))
        return {"verdict": "stop", "attempt": a["n"], "class": e.cls, "reason": reason, "url": e.extra.get("url", ""),
                "max": MAX}
    except (product.Refused, state.Refused) as e:
        reason = redacted(repo, f"refused: {e}")
        update_attempt(repo, pr, a["n"], status="stop", cls="refused", reason=reason)
        return {"verdict": "stop", "attempt": a["n"], "class": "refused", "reason": reason, "url": "", "max": MAX}
    update_attempt(repo, pr, a["n"], status="pass", deployment=url, url=url, loaded=loaded)
    return {"verdict": "pass", "attempt": a["n"], "class": "", "reason": "", "url": url, "max": MAX}


# ------------------------------------------------------------------- cutover, evidence, merge

def cutover(repo, pr):
    h = head()
    a = last_attempt(repo, pr)
    if not a or a["head"] != h or a["status"] != "pass":
        raise Stop("no attempt passed at HEAD: nothing to cut over")
    d = state.product_dir(repo)
    try:
        doc = app_doc()
        deploy = _deploy_of(doc)
        path = doc["app"]["revision"]
        if not _promotes(deploy):
            return _one_address(repo, pr, a, h, deploy, path)
        permanent = _permanent(repo)
        # Where the address points is read first: a cutover run again (a resume after a late
        # address) finds it already moved and makes no second switch (stage 3b, run 221de7a7).
        if product.answers(permanent, path) != h:
            with product.deploy_lock(repo), product.Exported(h) as tree:
                _promoted(repo, tree, deploy, a["url"], h, path, permanent)
    except (product.Failed, product.Refused, state.Refused) as e:
        try:
            moved = product.answers(_permanent(repo), app_doc()["app"]["revision"]) == h
        except (product.Failed, KeyError, TypeError):
            moved = False
        reason = redacted(repo, (f"the permanent address was switched to {h[:12]}, then failed its check: {e}" if moved else
                                 f"the permanent address was not switched to {h[:12]}: {e}"))
        # The attempt's `status` stays the deploy's verdict (`pass`): a cutover that failed is run
        # again whole on a resume (stage 3b, run 221de7a7, refused its own `stop` here).
        update_attempt(repo, pr, a["n"], cls=getattr(e, "cls", "refused"), reason=reason, aliased=moved)
        raise Stop(reason)
    for p in deploy.get("probes") or []:
        why = projects.probe_problem(permanent, p)
        if why:
            reason = redacted(repo, f"the permanent address serves {h[:12]} but fails its probe: {why}")
            update_attempt(repo, pr, a["n"], cls="probe", reason=reason, aliased=True)
            raise Stop(reason)
    with state.locked(repo):
        st = state.load(d)
        st["remote"] = {"url": permanent, "deployment": a["url"], "sha": h, "at": state.now(),
                        "run": run_id(), "pr": int(pr)}
        state.save(d, st)
    update_attempt(repo, pr, a["n"], cutover=True)
    return {"ok": True, "remote": permanent}


def _one_address(repo, pr, a, h, deploy, path):
    """The cutover of an environment with one address (no `promote`): nothing runs; the attempt's
    own address answers HEAD and passes the probes, and is recorded as the evidence's. Run again,
    it reads the same address again and deploys nothing. When it fails (something replaced the
    deployment since `remote`), the attempt ends: a resume deploys again as the next attempt. An
    address that gives no answer at all ends nothing: the attempt stays passed (class provider),
    and a resume reads it again."""
    d = state.product_dir(repo)
    url = a["url"]
    status, body = projects.get(url + path, timeout=int(SETTINGS.get("http_seconds", 60)))
    if status is None:
        reason = redacted(repo, f"the address {url} gave no answer: {body}\nResume the run to read it again.")
        update_attempt(repo, pr, a["n"], cls="provider", reason=reason)  # status stays `pass`: nothing is debited
        raise Stop(reason)
    why = None if status == 200 and body.strip() == h else \
        f"the address {url} answers {status} {body.strip()[:60]!r}, not {h[:12]}"
    if why is None:
        for p in deploy.get("probes") or []:
            why = projects.probe_problem(url, p)
            if why:
                why = f"the address {url} serves {h[:12]} but fails its probe: {why}"
                break
    if why:
        reason = redacted(repo, why + ("\nResume the run to deploy again." if a["n"] < MAX else ""))
        update_attempt(repo, pr, a["n"], status="stop", cls="revision" if status != 200 or body.strip() != h else "probe",
                       reason=reason)
        raise Stop(reason)
    with state.locked(repo):
        st = state.load(d)
        st["remote"] = {"url": url, "deployment": url, "sha": h, "at": state.now(), "run": run_id(), "pr": int(pr)}
        state.save(d, st)
    update_attempt(repo, pr, a["n"], cutover=True)
    return {"ok": True, "remote": url}


def evidence(repo, pr, base, product_n, sprint):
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
            rem = st.get("remote") or {}
            if rem.get("sha") != h:
                raise Stop("the test environment does not serve HEAD")
        else:
            rem = {}
        ev = {"repo": repo, "product": int(product_n), "sprint": int(sprint), "pr": int(pr), "head": h, "base": base,
              "run": run_id(), "deploy": target,
              "validation": "the merge runs the full validation at this head",
              "remote": {"url": rem.get("url"), "deployment": rem.get("deployment"), "revision": rem.get("sha")} if target else None,
              "attempts": len(attempts(st, pr)), "at": state.now()}
        st["evidence"][str(int(pr))] = ev
        state.save(d, st)
    return {"ok": True, **ev}


def summary(repo, pr):
    """How this run's snapshot ended. On anything but evidence at HEAD, the reason given and the
    reservation released."""
    d = state.product_dir(repo)
    h = head()
    with state.locked(repo):
        st = state.load(d)
        ev = st["evidence"].get(str(int(pr)))
        al = list(attempts(st, pr))
        rem = st.get("remote")
        prov = st.get("provisioned") or {}
    if ev and ev.get("head") == h and ev.get("run") == run_id():
        return 0, {"passed": True, "reason": "", "evidence": ev}
    last = al[-1] if al else None
    failed_provision = prov.get("reason") if (prov.get("run") == run_id() and prov.get("head") == h
                                              and not prov.get("ok")) else None
    reason = (last or {}).get("reason") or failed_provision or (
        "the snapshot stopped before its first attempt; the run's log says why"
        if not al else f"the snapshot stopped at attempt {last['n']} ({last['status']}); the run's log says why")
    aliased = any(x.get("aliased") for x in al)
    # The stopped run does nothing more until it is resumed (its reserve runs again then): the
    # product is not held for it meanwhile.
    release(repo, run_id(), int(pr))
    return 1, {"passed": False, "reason": redacted(repo, reason), "attempts": len(al),
               "serving_remote": {"sha": (rem or {}).get("sha"), "url": (rem or {}).get("url")} if rem else None,
               "unmerged_on_remote": aliased or bool(rem and rem.get("run") == run_id() and rem.get("sha") == h)}


def shown(repo, pr):
    """The evidence recorded for the pull request (what the test environment's address serves), or null."""
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
    return st["evidence"].get(str(int(pr)))


def recheck(repo, pr, base):
    """For the merge: the evidence is for exactly HEAD and `base`, and the address it records (the
    permanent one, with `promote`) answers HEAD now."""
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
    doc = app_doc()
    status, body = projects.get(ev["remote"]["url"] + doc["app"]["revision"], timeout=30)
    if status != 200 or body.strip() != h:
        where = "the permanent address" if _promotes(doc.get("deploy")) else "the address"
        return 1, {"ok": False, "reason": redacted(repo, f"{where} answers {status} {body.strip()[:60]!r}, "
                                                          f"not {h[:12]}")}
    return 0, {"ok": True, "deploy": True, "remote": ev["remote"]["url"]}


def rehearse(repo, pr, mode="all", unsealed=()):
    """The working tree (tracked and untracked, not ignored files) as a commit object of its own,
    never moving HEAD or the index; in a copy of it, the product's `provision` and `deploy`, the
    permanent address left where it pointed (with `promote`; without, `deploy` prints the address
    `provision` printed), revision, seed, content; in a foundation (`mode` foundation) that has
    `promote` also `promote`, then the permanent address answers the candidate and passes the
    probes. Same tree, same candidate: deployed once. A failure of a sealed `provision` or
    `promote` (a feature sprint's, none of its files in `unsealed`, the order's unsealed paths) is
    a stop: no writer of this sprint may change it. The product's deploy lock is held throughout."""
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
        tree_id = git("write-tree", env=env).strip()
        cand = git("commit-tree", tree_id, "-p", head(), "-m", "bdd rehearsal candidate", env=env).strip()
    finally:
        if os.path.lexists(index):
            os.unlink(index)
    deploy, url, loaded = None, "", None
    try:
        with product.deploy_lock(repo), product.Exported(cand) as tree:
            try:
                deploy = _deploy_of(doc)
                _provision(repo, tree, deploy)
                url, loaded = _remote_checks(repo, cand, f"rehearsal:{int(pr)}:{cand}", tree, doc)
                if mode == "foundation" and _promotes(deploy):
                    permanent = _permanent(repo)
                    _promoted(repo, tree, deploy, url, cand, doc["app"]["revision"], permanent)
                    for p in deploy.get("probes") or []:
                        why = projects.probe_problem(permanent, p)
                        if why:
                            raise product.Failed("probe", f"the permanent address {permanent} after promote: {why}")
            except product.Failed as e:
                reason = redacted(repo, str(e), 12000)
                stop = e.cls not in product.REPAIRABLE
                if not stop and e.cls in ("script", "promote") and deploy \
                        and _sealed(tree, deploy, e.extra.get("command"), mode, set(unsealed)):
                    stop = True
                    reason += (f"\ndeploy.{e.extra.get('command')} is sealed and this sprint's order does not unseal it: "
                               "no writer of this sprint may change it.")
                return 1, {"verdict": "stop" if stop else "repair", "class": e.cls, "reason": reason, "candidate": cand,
                           "command": e.extra.get("command", "")}
    except (product.Refused, state.Refused) as e:
        return 1, {"verdict": "stop", "class": "refused", "reason": redacted(repo, f"refused: {e}"), "candidate": cand}
    return 0, {"verdict": "pass", "class": "", "reason": "", "candidate": cand, "url": url, "loaded": loaded}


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
        elif op == "provision":
            res = provision(repo, pr)
        elif op == "begin":
            res = begin(repo, pr)
        elif op == "remote":
            res = remote(repo, pr)
            code = 1 if res["verdict"] == "stop" else 0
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
            if opts.get("mode", "all") not in ("foundation", "all"):
                raise state.Refused("rehearse --mode foundation|all")
            unsealed = json.loads(opts.get("unsealed", "[]"))
            if not isinstance(unsealed, list) or not all(isinstance(x, str) for x in unsealed):
                raise state.Refused("rehearse --unsealed <a JSON list of the order's unsealed paths>")
            code, res = rehearse(repo, pr, opts.get("mode", "all"),
                                 {os.path.normpath(x).replace(os.sep, "/") for x in unsealed})
        else:
            raise state.Refused(f"no step {op}")
    except Stop as e:
        print(json.dumps({"ok": False, "reason": redacted(repo, str(e))}))
        return 1
    except (state.Refused, product.Refused, ValueError) as e:
        print(json.dumps({"ok": False, "reason": f"refused: {e}"}))
        return 2
    print(json.dumps(res, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
