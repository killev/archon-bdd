#!/usr/bin/env python3
"""The kept copy of a product: the commit last snapshotted, running on this machine between
sprints, reached on 127.0.0.1 and through this machine's Tailscale address.

A copy is staged beside the one serving and replaces it only once the snapshot passed. Its tree
is the commit's files (`git archive`, written without following a link, links last and only
inside the tree) in a folder safe.py allocates under the product's folder
(~/.bdd-pack/live/<owner>__<name>/bdd-live-<sha12>-<random>/, .shared/deploy/state.py); its Docker
project is `bdd-live-<product slug>-<product digest>-<sha8>`, recorded in the product's state.json
and nowhere else (the gates' janitor never sees it); its commands run through run.py from that
tree, as the launch check runs them (build, a detached start, ready, every service, the revision,
every probe). It survives Archon's worktree sweep (its tree is not the checkout) and a Docker
restart (`restart: unless-stopped`). Removed only by its own `stop`, then by the exact label of its
project (projects.py), then its tree by safe.py: never by a pattern, never `prune`.

The Tailscale mapping of the kept copy is a `tailscale serve` foreground session started
detached (its own session, its output to tailscale.log in the product's folder), its process
recorded; a switch ends that recorded process (Tailscale drops the mapping with it) and starts one
for the new copy on the same port. Never `off`, never `reset`. A session does not survive a
restart of the machine: the next snapshot starts one again.

  live.py stage <sha> --repo R          stage a candidate copy of <sha> from the checkout (run
                                        again: the staged copy is checked and kept; a copy left
                                        half-staged by a crash is removed first)
  live.py promote <sha> --repo R        the candidate becomes the copy serving: the Tailscale
                                        session switched to it, then the previous copy retired
  live.py retire <sha> --repo R         stop and remove a candidate (never the copy serving)
  live.py serving --repo R              the copy serving: its commit and what its revision answers
  live.py reserve --repo R --run X --pr N --head H     the product's reservation, held to merge
  live.py release --repo R --run X --pr N
  live.py status --repo R

Run from the product's checkout (stage reads the commit there). One JSON document on stdout;
exit 0 when `ok`, 1 when not, 2 when refused.
"""
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
GATES = os.path.join(os.path.dirname(HERE), "gates")
sys.path.insert(0, HERE)
sys.path.insert(0, GATES)

import yaml  # noqa: E402

import appform  # noqa: E402
import projects  # noqa: E402
import safe  # noqa: E402
import state  # noqa: E402
from projects import StackError  # noqa: E402

SETTINGS = yaml.safe_load(open(os.path.join(GATES, "settings.yaml"))) or {}
LAUNCH = SETTINGS.get("launch") or {}
DEPLOY = SETTINGS.get("deploy") or {}
BUILD_S = int(LAUNCH.get("build_seconds", 1800))
CMD_S = int(LAUNCH.get("command_seconds", 600))
SHA = re.compile(r"^[0-9a-f]{40}$")
APP_YAML = appform.APP_YAML


class Failed(Exception):
    pass


def project_name(repo, sha):
    _, owner, name = state.repo_parts(repo)
    slug = re.sub(r"[^a-z0-9]+", "-", f"{owner}-{name}".lower()).strip("-")[:24].strip("-") or "product"
    digest = hashlib.sha256(repo.lower().encode()).hexdigest()[:6]
    p = f"bdd-live-{slug}-{digest}-{sha[:8]}"
    if not projects.LIVE.match(p):
        raise state.Refused(f"{p} is no kept copy's project name")
    return p


# ------------------------------------------------------------------- the tree

def export(sha, tree, checkout="."):
    """The commit's files into `tree` (empty, allocated): regular files and folders first, each
    opened below the tree without following a link; then links, only to a place inside the tree."""
    if not SHA.match(sha or ""):
        raise state.Refused(f"{sha!r} is not a 40-character commit")
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tree, "LANG": "C", "GIT_CONFIG_NOSYSTEM": "1"}
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-C", checkout,
                        "archive", "--format=tar", sha], capture_output=True, timeout=600, env=env)
    if p.returncode:
        raise Failed(f"git archive {sha[:12]}: {p.stderr.decode('utf-8', 'replace').strip()[-300:]}")
    links = []
    root_fd = os.open(tree, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with tarfile.open(fileobj=io.BytesIO(p.stdout), mode="r:") as t:
            for m in t.getmembers():
                parts = m.name.rstrip("/").split("/")
                if m.name.startswith("/") or any(x in ("", ".", "..") for x in parts) or m.name == "pax_global_header":
                    if m.name == "pax_global_header":
                        continue
                    raise Failed(f"the commit names {m.name!r}")
                if m.issym():
                    links.append((parts, m.linkname))
                    continue
                if not (m.isdir() or m.isfile()):
                    raise Failed(f"the commit holds {m.name}, which is neither a file nor a folder nor a link")
                fd = _open_dir(root_fd, parts if m.isdir() else parts[:-1])
                try:
                    if m.isfile():
                        data = t.extractfile(m).read()
                        f = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                    0o755 if m.mode & 0o111 else 0o644, dir_fd=fd)
                        with os.fdopen(f, "wb") as out:
                            out.write(data)
                finally:
                    if fd != root_fd:
                        os.close(fd)
        for parts, target in links:
            where = os.path.normpath(os.path.join(*parts[:-1], target)) if len(parts) > 1 else os.path.normpath(target)
            if os.path.isabs(target) or where == ".." or where.startswith(".." + os.sep):
                raise Failed(f"the commit's link {'/'.join(parts)} points outside its tree ({target})")
            fd = _open_dir(root_fd, parts[:-1])
            try:
                os.symlink(target, parts[-1], dir_fd=fd)
            finally:
                if fd != root_fd:
                    os.close(fd)
    finally:
        os.close(root_fd)


def _open_dir(root_fd, parts):
    """The folder `parts` below the tree, made where missing, each step opened without a link."""
    fd = root_fd
    for x in parts:
        try:
            os.mkdir(x, 0o755, dir_fd=fd)
        except FileExistsError:
            pass
        nfd = os.open(x, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        if fd != root_fd:
            os.close(fd)
        fd = nfd
    return fd


def entry_of(tree):
    p = os.path.join(tree, APP_YAML)
    if os.path.islink(p) or not os.path.isfile(p):
        raise Failed(f"{APP_YAML} is missing at the commit")
    doc = yaml.safe_load(open(p))
    if not isinstance(doc, dict) or appform.version(doc) != 2:
        raise Failed(f"{APP_YAML} is not version 2 at the commit")
    problems = appform.problems_v2(doc, tree, complete=True)
    if problems:
        raise Failed("; ".join(problems))
    return doc["app"]


# ------------------------------------------------------------------- one copy

def _stack(copy, docker):
    entry = entry_of(copy["tree"])
    s = projects.Stack(entry, copy["tree"], copy["project"], docker, copy["sha"])
    return entry, s


def _revision_ok(entry, url, sha):
    status, body = projects.get(url + entry["revision"], timeout=10)
    if status != 200 or body.strip() != sha:
        return f"{entry['revision']} answers {status} {body.strip()[:60]!r}, not {sha}"
    return None


def stage(repo, sha, checkout="."):
    """A candidate copy of `sha`, staged and proved, beside the copy serving."""
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        cur = st.get("current")
        if cur and cur.get("sha") == sha:
            return {"ok": True, "copy": cur, "serving": True}
        old = st["candidates"].get(sha)
    if old:
        if old.get("status") == "staged":
            why = check(old)
            if why is None:
                return {"ok": True, "copy": old, "reused": True}
        retire(repo, sha)  # half-staged by a crash, failed, or no longer answering: made anew
    project = project_name(repo, sha)
    tree = safe.make(f"live-{sha[:12]}", parent=d)
    copy = {"sha": sha, "project": project, "tree": tree, "status": "staging", "at": state.now(), "port": None, "url": None}
    with state.locked(repo):
        st = state.load(d)
        st["candidates"][sha] = copy
        state.save(d, st)
    docker = projects.Docker()
    s = None
    try:
        export(sha, tree, checkout)
        entry, s = _stack(copy, docker)
        s.must("build", BUILD_S)
        s.start(CMD_S)
        ready_s = projects.ready_spec(entry)[1] or 180
        s.wait_ready(time.monotonic() + ready_s)
        problems = s.service_problems(time.monotonic() + ready_s, standards=True)
        if problems:
            raise Failed("; ".join(problems))
        why = _revision_ok(entry, s.url, sha)
        if why:
            raise Failed(why)
        for p in entry.get("probes") or []:
            why = projects.probe_problem(s.url, p)
            if why:
                raise Failed(f"probe {why}")
        copy.update(status="staged", port=s.port, url=s.url)
        with state.locked(repo):
            st = state.load(d)
            st["candidates"][sha] = copy
            state.save(d, st)
        return {"ok": True, "copy": copy}
    except (Failed, StackError, safe.Refused, state.Refused, OSError, subprocess.TimeoutExpired) as e:
        reason = f"the kept copy of {sha[:12]} could not be staged: {e}"
        left = retire(repo, sha)
        with state.locked(repo):
            st = state.load(d)
            if sha in st["candidates"]:
                st["candidates"][sha]["reason"] = reason
                st["candidates"][sha]["status"] = "failed"
                state.save(d, st)
        return {"ok": False, "reason": reason + (f" (and its removal: {'; '.join(left)})" if left else "")}
    finally:
        if s is not None:
            s.close()
        docker.close()


def check(copy):
    """Why a copy does not answer as it should (its port read again: Docker may have moved it), or None."""
    docker = projects.Docker()
    try:
        entry, s = _stack(copy, docker)
        s.web_port()
        if s.port != copy.get("port"):
            copy["port"], copy["url"] = s.port, s.url
        return _revision_ok(entry, s.url, copy["sha"])
    except (Failed, StackError, OSError) as e:
        return str(e)
    finally:
        docker.close()


def _remove(copy, docker):
    """Stop a copy by its own `stop`, remove what is left by its project's exact label, then its
    tree. The problems left (nothing is removed by a pattern)."""
    problems = []
    tree = copy.get("tree")
    if tree and os.path.isdir(tree) and not os.path.islink(tree):
        try:
            _, s = _stack(copy, docker)
            try:
                code, out = s.stop(CMD_S)
                if code:
                    problems.append(f"its stop failed (exit {code}): {out.strip()[-300:]}")
            finally:
                s.close()
        except (Failed, StackError) as e:
            problems.append(f"its stop could not run: {e}")
    try:
        purged = docker.purge(copy["project"])
        left = docker.leftovers(copy["project"])
    except StackError as e:
        purged, left = [], {"?": [str(e)]}
    if left:
        return problems + purged + [f"still there with the label of {copy['project']}: {left}"]
    if tree:
        try:
            safe.discard(tree)
        except FileNotFoundError:
            pass
        except (safe.Refused, OSError) as e:
            return problems + [f"its tree {tree} was not removed: {e}"]
    return [f"(removed by its label) {p}" for p in problems]


def retire(repo, sha):
    """Remove the candidate copy of `sha` (never the copy serving). The problems that remain."""
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        copy = st["candidates"].get(sha)
        if (st.get("current") or {}).get("sha") == sha:
            return []
    if not copy:
        return []
    docker = projects.Docker()
    try:
        problems = _remove(copy, docker)
    finally:
        docker.close()
    hard = [p for p in problems if not p.startswith("(removed by its label)")]
    with state.locked(repo):
        st = state.load(d)
        if hard:
            st["candidates"][sha] = dict(copy, status="retire_failed", problems=hard)
        else:
            st["candidates"].pop(sha, None)
        state.save(d, st)
    return problems


# ------------------------------------------------------------------- Tailscale

def _tailscale_on():
    return bool(DEPLOY.get("tailscale", True)) and bool(LAUNCH.get("tailscale", True))


def _end_session(ts, rec):
    if not rec or not rec.get("pid"):
        return None
    if not projects.stop_worker(int(rec["pid"]), rec.get("start")):
        return f"the tailscale serve session {rec['pid']} still runs"
    end = time.monotonic() + 10
    while ts.mappings(rec["port"]) and time.monotonic() < end:
        time.sleep(0.3)
    if ts.mappings(rec["port"]):
        return f"the mapping on port {rec['port']} is still there after its session ended"
    return None


def switch_tailscale(d, old, target):
    """End the old session (by its recorded process), start one for `target` on the same port.
    On a failure the old target is mapped again. Returns the new record."""
    ts = projects.Tailscale()
    ip, name = ts.me()
    port = int(old["port"]) if old and old.get("port") else ts.free_port()
    why = _end_session(ts, old)
    if why:
        raise Failed(why)
    log = os.path.join(d, "tailscale.log")
    try:
        proc = ts.start(port, target, log=log)
    except StackError as e:
        if old and old.get("target"):
            try:
                back = ts.start(port, old["target"], log=log)
                old.update(pid=back.pid, start=projects.process_start(back.pid))
            except StackError:
                pass
        raise Failed(f"the Tailscale mapping could not be switched: {e}")
    return {"port": port, "pid": proc.pid, "start": projects.process_start(proc.pid), "target": target,
            "address": f"http://{name}:{port}"}


def promote(repo, sha):
    """The staged candidate of `sha` becomes the copy serving; the previous copy is retired after."""
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        cur = st.get("current")
        if cur and cur.get("sha") == sha:
            return {"ok": True, "copy": cur, "tailscale": st.get("tailscale"), "retired": [], "problems": []}
        copy = st["candidates"].get(sha)
        if not copy or copy.get("status") != "staged":
            return {"ok": False, "reason": f"no staged copy of {sha[:12]} to promote"}
        why = check(copy)
        if why:
            return {"ok": False, "reason": f"the staged copy of {sha[:12]} does not answer: {why}"}
        ts_rec = st.get("tailscale")
        problems = []
        if _tailscale_on():
            try:
                ts_rec = switch_tailscale(d, st.get("tailscale"), copy["url"])
            except (Failed, StackError) as e:
                state.save(d, st)
                return {"ok": False, "reason": str(e)}
        st["tailscale"] = ts_rec
        st["candidates"].pop(sha, None)
        st["current"] = dict(copy, status="serving", since=state.now())
        if cur:
            st["candidates"][cur["sha"]] = dict(cur, status="retiring")
        state.save(d, st)
    retired = []
    if cur:
        problems += retire(repo, cur["sha"])
        retired.append(cur["sha"])
    return {"ok": True, "copy": st["current"], "tailscale": ts_rec, "retired": retired, "problems": problems}


def serving(repo):
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
    cur = st.get("current")
    if not cur:
        return {"ok": True, "copy": None}
    why = check(cur)
    return {"ok": why is None, "copy": cur, "reason": why, "tailscale": st.get("tailscale")}


# ------------------------------------------------------------------- the reservation

def reserve(repo, run, pr, head, hours=None):
    """Take the product's reservation for this run and pull request (held until its merge or
    release); another run's is taken over only after `hours`."""
    hours = float(hours if hours is not None else DEPLOY.get("reservation_hours", 12))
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
        new = {"run": run, "pr": int(pr), "head": head, "since": (res or {}).get("since", t) if res and res.get("run") == run else t}
        if taken:
            new["taken_over"] = taken
        st["reservation"] = new
        state.save(d, st)
    return {"ok": True, "reservation": new}


def release(repo, run, pr):
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
        res = st.get("reservation")
        if res and res.get("run") == run and int(res.get("pr", 0)) == int(pr):
            st["reservation"] = None
            state.save(d, st)
            return {"ok": True, "released": True}
    return {"ok": True, "released": False}


def status(repo):
    d = state.product_dir(repo)
    with state.locked(repo):
        st = state.load(d)
    return {"ok": True, "current": st.get("current"), "candidates": st.get("candidates"),
            "reservation": st.get("reservation"), "tailscale": st.get("tailscale"), "remote": st.get("remote")}


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    opts, pos, i = {}, [], 1
    while i < len(argv):
        if argv[i] in ("--repo", "--run", "--pr", "--head", "--hours") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    op = argv[0]
    try:
        repo = opts.get("repo") or ""
        state.repo_parts(repo)
        if op in ("stage", "promote", "retire"):
            if len(pos) != 1 or not SHA.match(pos[0]):
                raise state.Refused(f"{op} <40-character commit>")
            if op == "stage":
                res = stage(repo, pos[0])
            elif op == "promote":
                res = promote(repo, pos[0])
            else:
                left = retire(repo, pos[0])
                res = {"ok": not [p for p in left if not p.startswith("(removed")], "problems": left}
        elif op == "serving":
            res = serving(repo)
        elif op == "reserve":
            res = reserve(repo, opts["run"], int(opts["pr"]), opts["head"], opts.get("hours"))
        elif op == "release":
            res = release(repo, opts["run"], int(opts["pr"]))
        elif op == "status":
            res = status(repo)
        else:
            raise state.Refused(f"no command {op}")
    except (state.Refused, safe.Refused, KeyError, ValueError) as e:
        print(json.dumps({"ok": False, "reason": f"refused: {e}"}))
        return 2
    print(json.dumps(res, sort_keys=True))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
