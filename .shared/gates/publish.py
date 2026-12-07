#!/usr/bin/env python3
"""Every commit of a sprint goes to GitHub at once: commit, then push right after, by a direct
command (the owner's rule; no git hook does it).

The push names its target: a remote whose URL names the sprint's repository (`--repo`; else the
only remote, else `origin`), and the full ref of the branch the checkout is on. A remote whose push
URL names another repository is refused. It pushes the commit it made (its id, not a moving HEAD),
never forces, follows no tags and no submodules, and reads that exact ref back: the push counts
only when the remote holds this very commit.

Before a commit it reconciles what a stopped run left: a commit made but not pushed (the remote ref
behind it and an ancestor) is pushed first. When nothing is staged (and no merge is in progress)
nothing is committed, so the node can be run again. A remote that moved elsewhere is refused.

The gates' git commands here run outside the sandbox, so they run with no hooks and no filesystem
monitor (core.hooksPath=/dev/null, core.fsmonitor=false); the checkout's .git is never writable to
product commands (run.py), so its config cannot be changed from inside the sandbox.

Usage (from the checkout; options before the command):
  publish.py [--repo <host>/<owner>/<name> | --repo file:<path>] commit -m <subject> [-m <body>]
             (--staged | -- <path>...)
      --staged: commit what is staged (a merge in progress too). -- <paths>: stage them (literally)
      and refuse when anything else is staged
  publish.py [--repo …] push     push when the remote ref is behind HEAD
  publish.py [--repo …] verify   exit 0: the remote holds HEAD; 1: it lacks N commits HEAD has (a
                                 push repairs it); 3: it holds another history; 2: an error
"""
import os
import re
import subprocess
import sys
import urllib.parse

sys.dont_write_bytecode = True

SAFE = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]


class Stop(Exception):
    code = 2


class Diverged(Stop):
    code = 3


def git(*a, check=True):
    p = subprocess.run(["git", *SAFE, *a], capture_output=True, text=True)
    if check and p.returncode:
        raise Stop(f"git {' '.join(a)}: {(p.stderr or p.stdout).strip()}")
    return p


def url_repo(url):
    """host/owner/name a remote URL names (https, ssh://, user@host:path); `file:<real path>` for
    a local path; or None."""
    u = url.strip()
    if u.startswith("file://"):
        return "file:" + os.path.realpath(urllib.parse.urlsplit(u).path)
    if u.startswith("/") or u.startswith("."):
        return "file:" + os.path.realpath(u)
    if re.match(r"^[a-z][a-z0-9+.-]*://", u, re.I):
        p = urllib.parse.urlsplit(u)
        host, path = (p.hostname or ""), p.path
    else:
        m = re.match(r"^(?:[^@/]+@)?([^:/]+):(?!//)(.+)$", u)
        if not m or len(m.group(1)) == 1:
            return None
        host, path = m.group(1), m.group(2)
    host = host.lower()
    if host == "ssh.github.com":
        host = "github.com"
    path = re.sub(r"\.git$", "", path.strip("/"))
    return f"{host}/{path}" if host and "/" in path else None


def remote_for(repo):
    lines = git("config", "--get-regexp", r"^remote\..*\.url$", check=False).stdout.splitlines()
    remotes = {}
    for line in lines:
        key, _, url = line.partition(" ")
        remotes.setdefault(key[len("remote."):-len(".url")], []).append(url)
    if repo and repo.startswith("file:"):
        repo = "file:" + os.path.realpath(repo[len("file:"):])
    if repo:
        names = sorted(n for n, urls in remotes.items() if any(url_repo(u) == repo for u in urls))
        if not names:
            raise Stop(f"no remote of this checkout names {repo}")
        if len(names) > 1:
            raise Stop(f"several remotes name {repo} ({', '.join(names)}): ambiguous")
        name = names[0]
    else:
        names = sorted(remotes)
        if len(names) == 1:
            name = names[0]
        elif "origin" in names:
            name = "origin"
        else:
            raise Stop("this checkout has several remotes and none is origin: give --repo")
    fetch = {url_repo(u) for u in remotes[name]}
    push_urls = git("config", "--get-all", f"remote.{name}.pushurl", check=False).stdout.split()
    if any(url_repo(u) not in fetch for u in push_urls):
        raise Stop(f"remote {name} pushes to another repository than it fetches from: refused")
    return name


def branch():
    b = git("branch", "--show-current").stdout.strip()
    if not b:
        raise Stop("the checkout is on no branch: there is nothing to push")
    return b


def remote_head(remote, ref):
    for line in git("ls-remote", remote, ref).stdout.splitlines():
        sha, _, name = line.partition("\t")
        if name == ref:
            return sha
    return ""


def state(remote, ref):
    """(head, there, how): how is 'same', 'behind' (the remote lacks commits HEAD descends from it
    by) or 'diverged'."""
    head = git("rev-parse", "HEAD").stdout.strip()
    there = remote_head(remote, ref)
    if there == head:
        return head, there, "same"
    if not there or git("merge-base", "--is-ancestor", there, head, check=False).returncode == 0:
        return head, there, "behind"
    return head, there, "diverged"


def push(remote, ref):
    head, there, how = state(remote, ref)
    if how == "same":
        return head, False
    if how == "diverged":
        raise Diverged(f"{remote} {ref} holds {there[:12]}, which HEAD does not descend from: not pushed "
                       "(a pushed commit was rewritten, or someone else pushed); nothing is forced")
    git("push", "-q", "--no-follow-tags", "--recurse-submodules=no", remote, f"{head}:{ref}")
    landed = remote_head(remote, ref)
    if landed != head:
        raise Stop(f"pushed {head[:12]} to {remote} {ref}, but the remote reads {landed[:12] or 'nothing'}")
    return head, True


def main(argv):
    repo = None
    while argv and argv[0].startswith("--"):
        if argv[0] == "--repo" and len(argv) > 1:
            repo, argv = argv[1], argv[2:]
        else:
            print(__doc__, file=sys.stderr)
            return 2
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    cmd, rest = argv[0], argv[1:]
    try:
        remote = remote_for(repo)
        ref = f"refs/heads/{branch()}"
        if cmd == "verify":
            head, there, how = state(remote, ref)
            if how == "same":
                print(f"{remote} {ref} holds HEAD ({head[:12]})")
                return 0
            if how == "diverged":
                print(f"{remote} {ref} holds {there[:12]}, another history than HEAD ({head[:12]})")
                return 3
            n = git("rev-list", "--count", f"{there}..HEAD" if there else "HEAD").stdout.strip()
            print(f"{remote} {ref} lacks {n} commit(s) of HEAD ({head[:12]})")
            return 1
        if cmd == "push":
            head, pushed = push(remote, ref)
            print(f"{'pushed' if pushed else 'already on'} {remote} {ref}: {head[:12]}")
            return 0
        if cmd == "commit":
            messages, paths, staged, i = [], None, False, 0
            while i < len(rest):
                if rest[i] == "--":
                    paths = rest[i + 1:]
                    break
                if rest[i] == "-m" and i + 1 < len(rest):
                    messages.append(rest[i + 1])
                    i += 2
                elif rest[i] == "--staged":
                    staged = True
                    i += 1
                else:
                    raise Stop(f"unknown or incomplete argument {rest[i]!r}")
            if not messages or staged == bool(paths):
                raise Stop("commit needs -m <subject> and either --staged or -- <path>...")
            push(remote, ref)  # what a stopped run committed and did not push goes first
            if paths:
                git("add", "-A", "--", *[f":(literal){p}" for p in paths])
                staged_names = git("diff", "--cached", "--name-only", "-z").stdout.split("\0")
                scope = [os.path.normpath(p) for p in paths]
                stray = [n for n in staged_names if n and not any(
                    n == s or n.startswith(s.rstrip("/") + "/") for s in scope)]
                if stray:
                    raise Stop(f"staged besides the named paths: {', '.join(stray[:5])}; nothing committed")
            merging = git("rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
            if not merging and git("diff", "--cached", "--quiet", check=False).returncode == 0:
                head, _ = push(remote, ref)
                print(f"nothing to commit; {remote} {ref} holds {head[:12]}")
                return 0
            m = []
            for msg in messages:
                m += ["-m", msg]
            git("commit", "-q", "--no-verify", *m)
            head, _ = push(remote, ref)
            print(git("log", "--oneline", "-1").stdout.strip() + f"  (pushed to {remote} {ref})")
            return 0
        raise Stop(f"unknown command {cmd!r}")
    except Stop as e:
        print(f"publish.py: {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
