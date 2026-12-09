#!/usr/bin/env python3
"""A fake Archon host CLI (the "fake forge") for the pack's model-free tests.

README
======
A pack script imports `archon:script`; every host call that module makes runs
`<ARCHON_CLI_COMMAND> <command words> <args>` and reads one JSON document on stdout. This
file is that command for a fake: it answers from a JSON state file instead of Archon and a
forge, so a scenario runs real pack scripts with no Archon, no GitHub and no network.

    FAKE_FORGE_STATE  the state file (required). The folder holding it is the fake's whole
                      world: every file it writes (the state, the log, a lock) is there,
                      and a request file (`--data-file`) must be there too.
    FAKE_FORGE_LOG    the call log, one JSON line per call (default: forge.log beside the
                      state). Must lie inside the state's folder.

Use it through host() in fakes/lib/fake.py, which sets ARCHON_CLI_COMMAND to this file, points TMPDIR
into the state's folder (where `archon:script` writes its request files) and runs one
script with Archon's Bun and fakes/lib/archon-script.preload.ts. That preload is Archon's
own `archon:script` module, written by Archon; regenerate it after an Archon upgrade:

    bin/archon script preload --out archon-bdd/fakes/lib/archon-script.preload.ts
    bin/archon script preload --out archon-bdd/fakes/lib/archon-script.preload.ts --check

Commands answered
-----------------
forge <op> --json --data-file <file>    see OPS below; answers as the host does:
    {"operationId", "ok": true, "result": {"op", "value"}} exit 0, or
    {"operationId", "ok": false, "error": {"kind", "message"}, "mutation"?} exit 1.
    An op the fake lacks, or one listed in the state's "unsupported", is an
    `unsupported_op` failure, as from a forge plugin without the operation.
workflow runs --item-of <run> --json    the run's item (ItemRead), or exit 1 not_found
workflow link --item-of <run> --kind <k> (--to|--from) <key> --json
workflow merged --item-of <run> --change <c> --at <t> [--commit <sha>] --json
workflow landing --item-of <run> --branch <b> --json
workflow title --item-of <run> --text <t> --json
workflow get <run> --json --verbose   {"id", "status", "nodes"} from the state's "runs"
    (a run it lacks: no node), or exit 1 when the state's "runs" lists it as missing
Any other command answers {"ok": false, "error": {"kind": "unsupported_op", ...}} exit 1.

State file (every field optional but "repos"; defaults are filled in and saved)
------------------------------------------------------------------------------
{
  "now": "2026-01-01T00:00:00.000Z",          every timestamp the fake writes
  "actor": {"login": "archon-bot", "id": "1000", "type": "bot"},   who writes
  "unsupported": ["pr.merge"],                  ops this forge lacks
  "failures": [{"op": "workitem.label.add", "kind": "unavailable", "times": 1,
                "outcome": "refused" | "outcome_unknown", "apply": false}],
                                                injected failures, used up in order
  "repos": [{
    "host": "github.com", "path": "acme/shop", "default_branch": "main",
    "branches": {"main": "<sha>"},
    "labels": [{"name": "bug", "color": "d73a4a", "description": ""}],
    "files": {"<revision or branch>": {"<path>": "<text>"}},
    "checks": {"<revision>": [{"name": "ci", "state": "green" | "red" | "pending"}]},
    "issues": [{"number": 7, "title": "", "body": "", "state": "open",
                "close_reason": null, "labels": [], "author": "owner",
                "comments": [{"id": "1", "body": "", "author": "owner"}]}],
    "pulls": [{"number": 9, "head": "feat", "base": "main", "title": "", "body": "",
               "draft": false, "state": "open", "merged": false,
               "head_revision": "<sha>", "base_revision": "<sha>", "labels": [],
               "comments": [], "files": [{"path": "a", "status": "modified"}],
               "threads": [{"id": "T1", "resolved": false, "path": "a", "line": 1,
                            "comments": [{"id": "5", "body": "", "author": "rev"}]}]}]
  }],
  "items": [{"key": "issue-7", "projectKey": "acme/shop", "runs": ["<run id>"]}],
  "links": [],                                  written by `workflow link`
  "runs": {"<run id>": {"status": "running", "nodes": [{"nodeId": "take", "state": "failed",
           "error": "..."}]}}                 read by `workflow get`; "missing": true makes it exit 1
}
Issues and pull requests share one numbering per repository, as on GitHub.

A repository with `git` (a bare repository inside the state's folder) is backed by real refs,
as GitHub is: a pull request's head and base revisions are read from it while it is open,
`pr.create` refuses a head branch it lacks and reports a head that differs from the request's
as an applied but unverified creation, and `pr.merge` writes a real merge commit to the base
branch there. Without `git`, `branches` stands in for the refs.

As Archon's GitHub adapter does: a comment upsert whose body does not begin with the exact
marker is refused and writes nothing; `pr.merge` takes only the `head` condition (another is
refused as unsupported) and refuses a pull request that is not open and ready at that head, with
the earlier merge's evidence when it is merged already. As Archon's host does after the forge
answers: a `pr.merge` applied, or refused because the pull request is merged already, records the
merge (the forge's landed commit, `via: forge`) and its base branch as the landing on the item of
the run ($WORKFLOW_ID), keeping a merge or landing the item already has. A merge whose answer is
lost (an injected failure after the write) records nothing.

Log line: {"command", "op"?, "request"?, "args"?, "write": bool, "ok": bool,
           "error"?: <kind>, "changed"?: bool}. `write` is true for a forge mutation and the
item writes (link, merged, landing, title), whether or not it was applied.

What it does not do: checks.logs, checks.rerun, pr.reviews, pr.review.submit, pr.close
only as below, workitem.search/list/opened/label.added/labels.set, assignees,
attachment.put, actor.self, `state *`, `workflow items|notice`, `trigger fire`, and the
host's own request schema checks beyond the fields each op reads. It is deterministic:
no clock, no randomness; ids and digests come from the state and the request. It opens no
socket and writes nothing outside the state's folder (a `git` repository lies inside it).
"""
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True

FORGE = "github"
PLUGIN = {"name": "fake-forge", "version": "0.0.0"}
MERGE_CONDITIONS = ["head"]

# The forge contract's mutation operations (ForgeFailure['mutation']['op']).
MUTATIONS = {
    "pr.merge", "checks.rerun", "pr.create", "pr.edit-body", "pr.ready", "pr.draft", "pr.close",
    "comment.upsert", "workitem.comment.upsert", "workitem.create", "workitem.close",
    "workitem.labels.set", "workitem.label.add", "workitem.label.remove", "workitem.assignee.add",
    "workitem.assignee.remove", "repo.label.ensure", "pr.thread.reply", "pr.thread.resolve",
    "pr.review.submit", "workitem.edit-body", "attachment.put",
}
ITEM_WRITES = {"link", "merged", "landing", "title"}
LINK_KINDS = ("depends_on", "part_of", "duplicate_of")


class Fail(Exception):
    """A forge failure. `evidence` is what a refusal observed (observed, workitem, label)."""

    def __init__(self, kind, message, outcome="refused", evidence=None, status=None):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.outcome = outcome
        self.evidence = evidence or {}
        self.status = status


class Invalid(Fail):
    """The request does not parse: the host refuses it before dispatch, with no mutation."""

    def __init__(self, message):
        super().__init__("invalid_request", message)


class Refused(Exception):
    """A host command (not forge) refused: exit 1 with {"ok": false, "error": <reason>}."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def git(git_dir, *args, check=True):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.path.dirname(git_dir),
           "GIT_AUTHOR_NAME": "fake forge", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
           "GIT_COMMITTER_NAME": "fake forge", "GIT_COMMITTER_EMAIL": "forge@example.invalid",
           "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "--git-dir", git_dir, *args],
                       capture_output=True, text=True, env=env)
    if check and p.returncode:
        raise Fail("unavailable", f"the fake forge's git failed: {(p.stderr or p.stdout).strip()[-300:]}")
    return p


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fake_sha(*parts):
    return hashlib.sha1("\0".join(str(p) for p in parts).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------------------------
# The state


class World:
    def __init__(self, state):
        self.s = state
        state.setdefault("now", "2026-01-01T00:00:00.000Z")
        state.setdefault("seq", 0)
        state.setdefault("repos", [])
        state.setdefault("items", [])
        state.setdefault("links", [])
        state.setdefault("failures", [])
        state.setdefault("unsupported", [])
        actor = state.setdefault("actor", {})
        actor.setdefault("login", "archon-bot")
        actor.setdefault("id", "1000")
        actor.setdefault("type", "bot")
        for repo in state["repos"]:
            self._repo_defaults(repo)

    @property
    def now(self):
        return self.s["now"]

    def next_id(self):
        self.s["seq"] += 1
        return str(self.s["seq"])

    def _repo_defaults(self, repo):
        for key in ("host", "path"):
            if not isinstance(repo.get(key), str) or repo[key] == "":
                raise SystemExit(f"fake-host: a repo in the state has no {key}")
        repo.setdefault("default_branch", "main")
        repo.setdefault("branches", {})
        repo.setdefault("labels", [])
        repo.setdefault("files", {})
        repo.setdefault("checks", {})
        for label in repo["labels"]:
            label.setdefault("color", "ededed")
            label.setdefault("description", "")
        for issue in repo.setdefault("issues", []):
            issue.setdefault("title", "")
            issue.setdefault("body", "")
            issue.setdefault("state", "open")
            issue.setdefault("close_reason", None)
            issue.setdefault("labels", [])
            issue.setdefault("author", "owner")
            for c in issue.setdefault("comments", []):
                self._comment_defaults(c)
        for pr in repo.setdefault("pulls", []):
            pr.setdefault("title", "")
            pr.setdefault("body", "")
            pr.setdefault("draft", False)
            pr.setdefault("state", "open")
            pr.setdefault("merged", False)
            pr.setdefault("head_repo", {"host": repo["host"], "path": repo["path"]})
            pr.setdefault("head_revision", repo["branches"].get(pr["head"]) or fake_sha(repo["path"], pr["head"]))
            pr.setdefault("base_revision", repo["branches"].get(pr["base"]) or fake_sha(repo["path"], pr["base"]))
            pr.setdefault("labels", [])
            pr.setdefault("author", "owner")
            pr.setdefault("files", [])
            pr.setdefault("merged_at", None)
            pr.setdefault("merge_commit", None)
            for c in pr.setdefault("comments", []):
                self._comment_defaults(c)
            for t in pr.setdefault("threads", []):
                t.setdefault("resolved", False)
                t.setdefault("outdated", False)
                t.setdefault("path", None)
                t.setdefault("line", None)
                for c in t.setdefault("comments", []):
                    self._comment_defaults(c)

    def _comment_defaults(self, c):
        if "id" not in c:
            c["id"] = self.next_id()
        c["id"] = str(c["id"])
        c.setdefault("body", "")
        c.setdefault("author", "owner")

    # -- lookups -------------------------------------------------------------------------------

    def repo(self, ref_repo):
        host, path = ref_repo["host"].lower(), ref_repo["path"].lower()
        for repo in self.s["repos"]:
            if repo["host"].lower() == host and repo["path"].lower() == path:
                return repo
        raise Fail("not_found", f"no repository {ref_repo['host']}/{ref_repo['path']}")

    def hosts(self):
        return sorted({r["host"].lower() for r in self.s["repos"]} | {h.lower() for h in self.s.get("hosts", [])})

    def find(self, ref):
        """(kind, record) for the issue or pull request a ref names."""
        repo = self.repo(ref["repo"])
        for issue in repo["issues"]:
            if issue["number"] == ref["number"]:
                return repo, "issue", issue
        for pr in repo["pulls"]:
            if pr["number"] == ref["number"]:
                return repo, "pr", pr
        raise Fail("not_found", f"no issue or pull request {repo['host']}/{repo['path']}#{ref['number']}")

    def issue(self, ref):
        repo, kind, rec = self.find(ref)
        if kind != "issue":
            raise Fail("not_found", f"{repo['path']}#{ref['number']} is a pull request, not an issue")
        return repo, rec

    def pull(self, ref):
        repo, kind, rec = self.find(ref)
        if kind != "pr":
            raise Fail("not_found", f"{repo['path']}#{ref['number']} is an issue, not a pull request")
        return repo, rec

    def subject(self, subject):
        repo, kind, rec = self.find(subject["ref"])
        if kind != subject["kind"]:
            raise Fail("not_found", f"{repo['path']}#{subject['ref']['number']} is no {subject['kind']}")
        return repo, kind, rec

    def next_number(self, repo):
        numbers = [i["number"] for i in repo["issues"]] + [p["number"] for p in repo["pulls"]]
        return max(numbers, default=0) + 1

    # -- refs ----------------------------------------------------------------------------------

    def ref(self, repo, number):
        return {"repo": self.rr(repo), "number": number}

    def branch(self, repo, name):
        """The commit a branch is at: from the repository's real refs (`git`), else `branches`."""
        g = repo.get("git")
        if not g:
            return repo["branches"].get(name)
        if not os.path.isdir(g):
            return None  # not made yet: no refs
        p = git(g, "rev-parse", "--verify", "-q", f"refs/heads/{name}^{{commit}}", check=False)
        return p.stdout.strip() or None

    def live(self, repo, pr):
        """The pull request as the forge reads it now: while it is open, its head and base revisions
        follow their branches (a push to the head moves it)."""
        if pr.get("lag_reads", 0) > 0:
            # A forge that has not caught up with a landed push: this many reads keep the stale head.
            pr["lag_reads"] -= 1
            return pr
        if repo.get("git") and pr["state"] == "open" and not pr["merged"]:
            head = self.branch(repo, pr["head"])
            if head:
                pr["head_revision"] = head
            base = self.branch(repo, pr["base"])
            if base:
                pr["base_revision"] = base
        return pr

    # -- records -------------------------------------------------------------------------------

    def rr(self, repo):
        return {"host": repo["host"], "path": repo["path"]}

    def url(self, repo, kind, number):
        return f"https://{repo['host']}/{repo['path']}/{'issues' if kind == 'issue' else 'pull'}/{number}"

    def person(self, repo, who):
        if isinstance(who, dict):
            return {"host": repo["host"], "id": str(who.get("id", "u-" + str(who.get("login")))),
                    "login": who.get("login"), "type": who.get("type", "user")}
        if who is None:
            return None
        return {"host": repo["host"], "id": "u-" + who, "login": who, "type": "user"}

    def me(self, repo):
        return self.person(repo, self.s["actor"])

    def subject_record(self, repo, kind, rec):
        state = "closed" if rec["state"] == "closed" or rec.get("merged") else "open"
        return {"ref": self.ref(repo, rec["number"]), "kind": kind,
                "url": self.url(repo, kind, rec["number"]), "state": state}

    def pr_record(self, repo, pr):
        self.live(repo, pr)
        return {
            "repo": self.rr(repo), "number": pr["number"], "schemaVersion": 1,
            "url": self.url(repo, "pr", pr["number"]), "head": pr["head"], "base": pr["base"],
            "is_draft": bool(pr["draft"]), "state": "merged" if pr["merged"] else pr["state"],
            "head_repo": pr["head_repo"], "head_revision": pr["head_revision"],
            "base_revision": pr["base_revision"], "maintainer_can_modify": pr.get("maintainer_can_modify", True),
        }

    def comment_record(self, repo, kind, number, c):
        return {"ref": self.ref(repo, number), "id": c["id"],
                "url": f"{self.url(repo, kind, number)}#issuecomment-{c['id']}", "bodyDigest": digest(c["body"])}


# ---------------------------------------------------------------------------------------------
# Request checks: only the fields each op reads, as the host's schema would refuse them.


def need(obj, key, kind=str, allow_empty=False):
    if not isinstance(obj, dict) or key not in obj:
        raise Invalid(f"{key}: required")
    value = obj[key]
    if kind is int:
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise Invalid(f"{key}: expected a positive integer")
    elif not isinstance(value, kind) or (kind is str and not allow_empty and value == ""):
        raise Invalid(f"{key}: expected {kind.__name__}")
    return value


def need_repo(obj, key="repo"):
    repo = need(obj, key, dict)
    need(repo, "host")
    need(repo, "path")
    return repo


def need_ref(obj, key="ref"):
    ref = need(obj, key, dict)
    need_repo(ref)
    need(ref, "number", int)
    return ref


def need_subject(obj):
    subject = need(obj, "subject", dict)
    if subject.get("kind") not in ("issue", "pr"):
        raise Invalid("subject.kind: expected issue or pr")
    need_ref(subject)
    return subject


def one_line(value, what):
    if "\n" in value or "\r" in value:
        raise Invalid(f"{what} must be one line")
    return value


def target_of(req):
    """The mutation's target, as the host's mutationTarget computes it; None when unparsable."""
    if isinstance(req.get("repo"), dict):
        return req["repo"]
    if isinstance(req.get("subject"), dict):
        return req["subject"].get("ref")
    return req.get("ref")


def applied(req, changed, **rest):
    return dict({"target": target_of(req), "outcome": "applied", "changed": changed}, **rest)


# ---------------------------------------------------------------------------------------------
# Forge operations: each takes (world, request) and returns the result value.


def op_metadata(w, req):
    need(req, "host")
    return {"name": PLUGIN["name"], "version": PLUGIN["version"], "protocol": 1, "forge": FORGE,
            "hosts": w.hosts(), "capabilities": sorted(o for o in OPS if o not in w.s["unsupported"]),
            "token_env": [], "mutationConditions": {"pr.merge": list(MERGE_CONDITIONS)}}


def parse_remote(text):
    """The {host, path, subject} a remote or web URL names, like the pack's urlRepo."""
    t = text.strip()
    m = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://(?:[^@/]*@)?([^/:]+)(?::\d+)?(/.*)?$", t)
    if m:
        host, path = m.group(1), (m.group(2) or "")
    else:
        m = re.match(r"^(?:[^@/]+@)?([^:/]+):(?!//)(.+)$", t)
        if not m or len(m.group(1)) == 1:
            return None
        host, path = m.group(1), m.group(2)
    host = host.lower()
    if host == "ssh.github.com":
        host = "github.com"
    parts = [p for p in path.split("/") if p]
    subject = None
    if len(parts) >= 4 and parts[2] in ("pull", "issues") and parts[3].isdigit():
        subject = {"kind": "pr" if parts[2] == "pull" else "issue", "number": int(parts[3])}
        parts = parts[:2]
    if len(parts) < 2:
        return None
    path = "/".join(parts)
    if path.endswith(".git"):
        path = path[:-4]
    return host, path, subject


def op_resolve(w, req):
    if "remote" not in req or not (req["remote"] is None or isinstance(req["remote"], str)):
        raise Invalid("remote: expected string or null")
    none = {"kind": "none", "forge": "none"}
    parsed = parse_remote(req["remote"]) if req["remote"] else None
    if parsed is None or parsed[0] not in w.hosts():
        return none
    host, path, subject = parsed
    if req.get("web") is True and subject is None:
        return none
    repo = {"host": host, "path": path}
    try:
        repo = w.rr(w.repo(repo))
    except Fail:
        pass
    value = {"kind": "resolved", "forge": FORGE, "repo": repo, "plugin": dict(PLUGIN)}
    if subject is not None and req.get("web") is True:
        value["subject"] = subject
    return value


def op_workitem_view(w, req):
    ref = need_ref(req)
    repo, kind, rec = w.find(ref)
    value = w.subject_record(repo, kind, rec)
    value.update({"title": rec["title"], "body": rec["body"], "labels": list(rec["labels"]),
                  "author": w.person(repo, rec["author"])})
    return value


def op_workitem_comments(w, req):
    subject = need_subject(req)
    repo, kind, rec = w.subject(subject)
    return {"workitem": w.subject_record(repo, kind, rec),
            "comments": [{"id": c["id"], "author": w.person(repo, c["author"]),
                          "url": f"{w.url(repo, kind, rec['number'])}#issuecomment-{c['id']}", "body": c["body"]}
                         for c in rec["comments"]]}


def first_line(body):
    return re.split(r"\r?\n", body, maxsplit=1)[0]


def upsert(w, repo, kind, rec, marker, body):
    """The one comment whose first line is `marker`: replaced in place, or created. A body that
    does not begin with the exact marker is refused before anything is written (GitHub's adapter:
    the marker is how the comment is found again)."""
    if first_line(body) != marker:
        raise Fail("invalid_request", "Comment body must begin with the exact canonical marker")
    found = [c for c in rec["comments"] if first_line(c["body"]) == marker]
    if len(found) > 1:
        raise Fail("conflict", f"{len(found)} comments carry the marker", evidence={"workitem": w.subject_record(repo, kind, rec)})
    if found:
        changed = found[0]["body"] != body
        found[0]["body"] = body
        c = found[0]
    else:
        c = {"id": w.next_id(), "body": body, "author": dict(w.s["actor"])}
        rec["comments"].append(c)
        changed = True
    return changed, w.comment_record(repo, kind, rec["number"], c)


def op_workitem_comment_upsert(w, req):
    subject = need_subject(req)
    marker = one_line(need(req, "marker"), "comment marker")
    body = need(req, "body", allow_empty=True)
    repo, kind, rec = w.subject(subject)
    changed, comment = upsert(w, repo, kind, rec, marker, body)
    return applied(req, changed, workitem=w.subject_record(repo, kind, rec), comment=comment)


def op_comment_upsert(w, req):
    ref = need_ref(req)
    marker = one_line(need(req, "marker"), "comment marker")
    body = need(req, "body", allow_empty=True)
    repo, pr = w.pull(ref)
    changed, comment = upsert(w, repo, "pr", pr, marker, body)
    return applied(req, changed, comment=comment)


def op_workitem_create(w, req):
    need_repo(req)
    title = need(req, "title")
    body = need(req, "body", allow_empty=True)
    marker = one_line(need(req, "marker"), "marker")
    if first_line(body) != marker:
        raise Invalid("body must begin with the exact marker")
    repo = w.repo(req["repo"])
    found = [i for i in repo["issues"] if first_line(i["body"]) == marker]
    if len(found) > 1:
        raise Fail("conflict", f"{len(found)} issues carry the marker")
    if found:
        issue, changed = found[0], False
    else:
        issue = {"number": w.next_number(repo), "title": title, "body": body, "state": "open",
                 "close_reason": None, "labels": [], "author": dict(w.s["actor"]), "comments": []}
        repo["issues"].append(issue)
        changed = True
    return applied(req, changed, workitem=w.subject_record(repo, "issue", issue), markerDigest=digest(marker),
                   titleDigest=digest(issue["title"]), bodyDigest=digest(issue["body"]))


def op_workitem_close(w, req):
    ref = need_ref(req)
    reason = need(req, "reason")
    if reason not in ("completed", "not_planned", "duplicate"):
        raise Invalid("reason: expected completed, not_planned or duplicate")
    repo, issue = w.issue(ref)
    if issue["state"] == "closed":
        if issue["close_reason"] != reason:
            raise Fail("conflict", f"the issue is closed as {issue['close_reason']}",
                       evidence={"workitem": w.subject_record(repo, "issue", issue)})
        changed = False
    else:
        issue["state"], issue["close_reason"], changed = "closed", reason, True
    return applied(req, changed, workitem=w.subject_record(repo, "issue", issue), reason=reason)


def op_workitem_edit_body(w, req):
    ref = need_ref(req)
    body = need(req, "body", allow_empty=True)
    repo, issue = w.issue(ref)
    changed = issue["body"] != body
    issue["body"] = body
    return applied(req, changed, workitem=w.subject_record(repo, "issue", issue), bodyDigest=digest(body))


def ensure_label(w, repo, name, color="ededed", description=""):
    for label in repo["labels"]:
        if label["name"].lower() == name.lower():
            return label, False
    label = {"name": name, "color": color, "description": description}
    repo["labels"].append(label)
    return label, True


def op_workitem_label(add):
    def run(w, req):
        subject = need_subject(req)
        name = need(req, "name")
        repo, kind, rec = w.subject(subject)
        has = name in rec["labels"]
        if add and not has:
            # GitHub creates a label it does not know when an issue is given it.
            ensure_label(w, repo, name)
            rec["labels"].append(name)
        elif not add and has:
            rec["labels"].remove(name)
        return applied(req, has != add, workitem=w.subject_record(repo, kind, rec), labels=list(rec["labels"]))
    return run


def op_repo_labels_list(w, req):
    need_repo(req)
    repo = w.repo(req["repo"])
    return {"repo": w.rr(repo), "labels": [{"name": label["name"]} for label in repo["labels"]]}


def op_repo_label_ensure(w, req):
    need_repo(req)
    name = need(req, "name")
    color = need(req, "color")
    description = need(req, "description", allow_empty=True)
    repo = w.repo(req["repo"])
    label, changed = ensure_label(w, repo, name, color, description)
    return applied(req, changed, label={"name": label["name"], "color": label["color"],
                                        "descriptionDigest": digest(label["description"])})


def op_repo_file(w, req):
    need_repo(req)
    path = need(req, "path")
    revision = need(req, "revision")
    repo = w.repo(req["repo"])
    text = repo["files"].get(revision, {}).get(path)
    if text is None:
        raise Fail("not_found", f"{path} at {revision} is not in the repository")
    return {"repo": w.rr(repo), "path": path, "revision": revision, "text": text}


def op_pr_view(w, req):
    selector = need(req, "selector", dict)
    if selector.get("kind") == "number":
        ref = need_ref(selector)
        repo, pr = w.pull(ref)
    elif selector.get("kind") == "head":
        need_repo(selector)
        need_repo(selector, "headRepo")
        head = need(selector, "head")
        repo = w.repo(selector["repo"])
        head_repo = selector["headRepo"]
        found = [p for p in repo["pulls"]
                 if p["head"] == head
                 and p["head_repo"] is not None
                 and p["head_repo"]["host"].lower() == head_repo["host"].lower()
                 and p["head_repo"]["path"].lower() == head_repo["path"].lower()
                 and (selector.get("base") is None or p["base"] == selector["base"])
                 and (selector.get("state") == "any" or (p["state"] == "open" and not p["merged"]))]
        if not found:
            return None
        pr = max(found, key=lambda p: p["number"])
    else:
        raise Invalid("selector.kind: expected number or head")
    closed_at = pr.get("closed_at") or (w.now if pr["state"] == "closed" or pr["merged"] else None)
    return {"pr": w.pr_record(repo, pr), "title": pr["title"], "body": pr["body"],
            "author": w.person(repo, pr["author"]),
            "timestamps": {"created_at": pr.get("created_at", w.now), "merged_at": pr["merged_at"],
                           "closed_at": closed_at}}


def op_pr_create(w, req):
    need_repo(req)
    need_repo(req, "headRepo")
    head = need(req, "head")
    head_revision = need(req, "headRevision")
    base = need(req, "base")
    title = need(req, "title")
    body = need(req, "body", allow_empty=True)
    draft = need(req, "draft", bool)
    repo = w.repo(req["repo"])
    hr = req["headRepo"]
    actual = head_revision
    if repo.get("git"):
        actual = w.branch(repo, head)
        if actual is None:
            raise Fail("not_found", f"the head branch {head} is not on the forge")
        if w.branch(repo, base) is None:
            raise Fail("not_found", f"the base branch {base} is not on the forge")
    for p in repo["pulls"]:
        if (p["head"] == head and p["base"] == base and p["state"] == "open" and not p["merged"]
                and p["head_repo"]["host"].lower() == hr["host"].lower()
                and p["head_repo"]["path"].lower() == hr["path"].lower()):
            if p["head_revision"] != head_revision or p["draft"] != draft:
                raise Fail("conflict", f"an open pull request #{p['number']} has that head",
                           evidence={"observed": w.pr_record(repo, p)})
            return applied(req, False, pr=w.pr_record(repo, p))
    pr = {"number": w.next_number(repo), "head": head, "base": base, "title": title, "body": body,
          "draft": draft, "state": "open", "merged": False, "head_repo": {"host": hr["host"], "path": hr["path"]},
          "head_revision": actual,
          "base_revision": w.branch(repo, base) or fake_sha(repo["path"], base),
          "labels": [], "author": dict(w.s["actor"]), "files": [], "comments": [], "threads": [],
          "created_at": w.now, "merged_at": None, "merge_commit": None}
    repo["pulls"].append(pr)
    if actual != head_revision:
        # Created, but the read-back differs from the request: GitHub's adapter reports it unverified.
        raise Fail("invalid_response", "Created pull request did not match requested fields",
                   outcome="verification_failed", evidence={"observed": w.pr_record(repo, pr)})
    return applied(req, True, pr=w.pr_record(repo, pr))


def op_pr_edit_body(w, req):
    ref = need_ref(req)
    body = need(req, "body", allow_empty=True)
    repo, pr = w.pull(ref)
    changed = pr["body"] != body
    pr["body"] = body
    return applied(req, changed, pr=w.pr_record(repo, pr), bodyDigest=digest(body))


def op_pr_draft(draft):
    def run(w, req):
        ref = need_ref(req)
        repo, pr = w.pull(ref)
        if pr["state"] != "open" or pr["merged"]:
            raise Fail("conflict", "the pull request is not open", evidence={"observed": w.pr_record(repo, pr)})
        changed = pr["draft"] != draft
        pr["draft"] = draft
        return applied(req, changed, pr=w.pr_record(repo, pr))
    return run


def op_pr_close(w, req):
    ref = need_ref(req)
    repo, pr = w.pull(ref)
    if pr["merged"]:
        raise Fail("conflict", "the pull request is merged", evidence={"observed": w.pr_record(repo, pr)})
    changed = pr["state"] != "closed"
    pr["state"] = "closed"
    return applied(req, changed, pr=w.pr_record(repo, pr))


def op_pr_merge(w, req):
    ref = need_ref(req)
    method = need(req, "method")
    if method not in ("merge", "squash"):
        raise Invalid("method: expected merge or squash")
    conditions = need(req, "conditions", dict)
    if not isinstance(conditions.get("head"), str) or not conditions["head"]:
        raise Fail("invalid_request", "A merge requires the approved head condition")
    if any(k != "head" for k in conditions):
        raise Fail("unsupported_op", "GitHub enforces only the head merge condition")
    head = conditions["head"]
    repo, pr = w.pull(ref)
    observed = {"observed": w.pr_record(repo, pr)}
    if pr["merged"]:
        raise Fail("conflict", "Pull request is not open and ready at the requested head",
                   evidence=dict(observed, merge_at=pr["merged_at"], landed=pr["merge_commit"]))
    if pr["state"] != "open" or pr["draft"] or pr["head_revision"] != head:
        raise Fail("conflict", "Pull request is not open and ready at the requested head", evidence=observed)
    base_before = pr["base_revision"]
    if repo.get("git"):
        g = repo["git"]
        tree = git(g, "merge-tree", "--write-tree", base_before, head, check=False)
        if tree.returncode:
            raise Fail("conflict", "GitHub declined the merge", evidence=observed)
        commit = git(g, "commit-tree", tree.stdout.split()[0], "-p", base_before, "-p", head,
                     "-m", f"Merge pull request #{pr['number']} from {pr['head']}").stdout.strip()
        git(g, "update-ref", f"refs/heads/{pr['base']}", commit, base_before)
    else:
        commit = fake_sha("merge", repo["path"], pr["number"], head, method)
        repo["branches"][pr["base"]] = commit
    pr["merged"], pr["state"], pr["merged_at"], pr["merge_commit"] = True, "closed", w.now, commit
    return applied(req, True, pr=w.pr_record(repo, pr), method=method, conditions=dict(conditions),
                   enforcedConditions=sorted(conditions), landed={"commit": commit, "tree": None,
                                                                 "parents": [base_before, head]},
                   merged_at=w.now)


def record_run_merge(w, response):
    """What Archon's host records after a `pr.merge` answers (forge.ts recordRunFacts): the merge
    and its landing branch on the run's item, from the forge's answer, never from the request;
    the first record is kept."""
    if response.get("ok"):
        value = response["result"]["value"]
        facts = {"change": value["pr"]["url"], "commit": value["landed"]["commit"], "at": value.get("merged_at"),
                 "branch": value["pr"]["base"]}
    else:
        m = response.get("mutation") or {}
        if m.get("op") != "pr.merge" or m.get("outcome") != "refused" or (m.get("observed") or {}).get("state") != "merged":
            return
        facts = {"change": m["observed"]["url"], "commit": ((m.get("merge") or {}).get("landed") or {}).get("commit"),
                 "at": (m.get("merge") or {}).get("merged_at"), "branch": m["observed"]["base"]}
    run = os.environ.get("WORKFLOW_ID")
    it = run_item(w, run) if run else None
    if it is None or not facts["at"]:
        return
    from_run = {"runId": run, "nodePath": os.environ.get("FAKE_NODE_PATH", "script")}
    if not it.get("merged"):
        it["merged"] = {"change": facts["change"], "commit": facts["commit"], "at": facts["at"],
                        "recordedAt": w.now, "via": "forge", "fromRun": from_run}
    elif it["merged"].get("change") != facts["change"]:
        return
    if not it.get("landing"):
        it["landing"] = {"branch": facts["branch"], "recordedAt": w.now, "fromRun": from_run}


def op_pr_merge_state(w, req):
    ref = need_ref(req)
    repo, pr = w.pull(ref)
    w.live(repo, pr)
    return {"ref": w.ref(repo, pr["number"]), "head_revision": pr["head_revision"], "base_branch": pr["base"],
            "base_revision": pr["base_revision"], "behind": int(pr.get("behind", 0)),
            "mergeable": pr.get("mergeable", "clean"), "merge_commit": pr["merge_commit"]}


def op_pr_files(w, req):
    ref = need_ref(req)
    repo, pr = w.pull(ref)
    files = [{"path": f["path"], "previous_path": f.get("previous_path"), "status": f.get("status", "modified"),
              "patch": f.get("patch")} for f in pr["files"]]
    return {"ref": w.ref(repo, pr["number"]), "head_revision": pr["head_revision"], "files": files}


def op_pr_threads(w, req):
    ref = need_ref(req)
    repo, pr = w.pull(ref)
    url = w.url(repo, "pr", pr["number"])
    return {"ref": w.ref(repo, pr["number"]), "threads": [
        {"id": t["id"], "resolved": bool(t["resolved"]), "outdated": bool(t["outdated"]), "path": t["path"],
         "line": t["line"], "comments": [{"id": c["id"], "author": w.person(repo, c["author"]), "body": c["body"],
                                          "url": f"{url}#discussion_r{c['id']}"} for c in t["comments"]]}
        for t in pr["threads"]]}


def thread_of(w, req):
    ref = need_ref(req)
    tid = need(req, "thread")
    repo, pr = w.pull(ref)
    for t in pr["threads"]:
        if t["id"] == tid:
            return repo, pr, t
    raise Fail("not_found", f"no review thread {tid} on #{pr['number']}")


def op_pr_thread_reply(w, req):
    body = need(req, "body")
    repo, pr, t = thread_of(w, req)
    c = {"id": w.next_id(), "body": body, "author": dict(w.s["actor"])}
    t["comments"].append(c)
    record = w.comment_record(repo, "pr", pr["number"], c)
    record["url"] = f"{w.url(repo, 'pr', pr['number'])}#discussion_r{c['id']}"
    return applied(req, True, thread=t["id"], comment=record)


def op_pr_thread_resolve(w, req):
    repo, pr, t = thread_of(w, req)
    changed = not t["resolved"]
    t["resolved"] = True
    return applied(req, changed, thread=t["id"], resolved=True)


STATES = {"green": ("completed", "success"), "red": ("completed", "failure"), "pending": ("pending", None)}


def check_summary(repo, revision):
    units, counts = [], {"total": 0, "green": 0, "red": 0, "pending": 0, "gated": 0, "unknown": 0}
    for i, c in enumerate(repo["checks"].get(revision, [])):
        state = c.get("state", "green")
        phase, result = STATES.get(state, ("unknown", "unknown"))
        state = state if state in STATES else "unknown"
        units.append({"unit": {"kind": "check", "id": str(c.get("id", i + 1)), "name": c["name"]},
                      "nativeState": phase, "phase": phase, "nativeResult": result, "result": result,
                      "state": state, "rerun": None})
        counts["total"] += 1
        counts[state] += 1
    if counts["total"] == 0:
        overall = "none"
    else:
        overall = next(s for s in ("red", "pending", "unknown", "green") if counts[s] > 0)
    return units, {"state": overall, "counts": counts}


def op_checks_state(w, req):
    ref = need_ref(req)
    repo, pr = w.pull(ref)
    units, summary = check_summary(repo, pr["head_revision"])
    return {"units": units, "summary": summary, "ref": w.ref(repo, pr["number"]), "revision": pr["head_revision"],
            "required": None}


def op_checks_commit(w, req):
    need_repo(req)
    at = need(req, "at", dict)
    repo = w.repo(req["repo"])
    if at.get("kind") == "revision":
        revision, branch = need(at, "revision"), None
    elif at.get("kind") == "default_branch":
        branch = repo["default_branch"]
        revision = repo["branches"].get(branch) or fake_sha(repo["path"], branch)
    else:
        raise Invalid("at.kind: expected revision or default_branch")
    units, summary = check_summary(repo, revision)
    return {"units": units, "summary": summary, "repo": w.rr(repo), "branch": branch, "revision": revision}


OPS = {
    "metadata": op_metadata,
    "resolve": op_resolve,
    "workitem.view": op_workitem_view,
    "workitem.comments": op_workitem_comments,
    "workitem.comment.upsert": op_workitem_comment_upsert,
    "workitem.create": op_workitem_create,
    "workitem.close": op_workitem_close,
    "workitem.edit-body": op_workitem_edit_body,
    "workitem.label.add": op_workitem_label(True),
    "workitem.label.remove": op_workitem_label(False),
    "comment.upsert": op_comment_upsert,
    "repo.labels.list": op_repo_labels_list,
    "repo.label.ensure": op_repo_label_ensure,
    "repo.file": op_repo_file,
    "pr.view": op_pr_view,
    "pr.create": op_pr_create,
    "pr.edit-body": op_pr_edit_body,
    "pr.ready": op_pr_draft(False),
    "pr.draft": op_pr_draft(True),
    "pr.close": op_pr_close,
    "pr.merge": op_pr_merge,
    "pr.merge-state": op_pr_merge_state,
    "pr.files": op_pr_files,
    "pr.threads": op_pr_threads,
    "pr.thread.reply": op_pr_thread_reply,
    "pr.thread.resolve": op_pr_thread_resolve,
    "checks.state": op_checks_state,
    "checks.commit": op_checks_commit,
}


def mutation_evidence(op, req, fail, w):
    """The `mutation` a failed write carries, so the caller knows whether anything was written."""
    target = target_of(req) if isinstance(req, dict) else None
    if op not in MUTATIONS or isinstance(fail, Invalid) or not isinstance(target, dict):
        return None
    evidence = {"op": op, "target": target, "outcome": fail.outcome}
    if op == "pr.merge":
        merge = {"method": req.get("method"), "conditions": dict(req.get("conditions") or {})}
        if fail.evidence.get("merge_at"):
            merge["merged_at"] = fail.evidence["merge_at"]
            merge["landed"] = {"commit": fail.evidence.get("landed"), "tree": None, "parents": None}
        evidence["merge"] = merge
    if fail.outcome == "refused":
        for key in ("observed", "workitem", "label"):
            if key in fail.evidence:
                evidence[key] = fail.evidence[key]
    if fail.outcome == "verification_failed":
        evidence["leaveBehind"] = "the fake forge was told to fail this write after applying it"
    return evidence


def forge(w, op, req, why=None):
    """(exit code, response, log fields)."""
    operation_id = f"fake-op-{w.next_id()}"
    log = {"command": "forge", "op": op, "request": req, "write": op in MUTATIONS}
    try:
        if not isinstance(req, dict):
            raise Invalid(why or "the request is not a JSON object")
        if op not in OPS or op in w.s["unsupported"]:
            raise Fail("unsupported_op", f"the fake forge does not support {op}")
        injected = None
        for f in w.s["failures"]:
            if f.get("op") == op and f.get("times", 1) > 0:
                f["times"] = f.get("times", 1) - 1
                injected = f
                break
        if injected is not None and not injected.get("apply"):
            raise Fail(injected.get("kind", "unavailable"), "injected failure", injected.get("outcome", "refused"),
                       status=injected.get("status"))
        value = OPS[op](w, req)
        if injected is not None:
            raise Fail(injected.get("kind", "unavailable"), "injected failure after the write",
                       injected.get("outcome", "outcome_unknown"), status=injected.get("status"))
    except Fail as fail:
        error = {"kind": fail.kind, "message": fail.message}
        if fail.status is not None:
            error["status"] = fail.status
        response = {"operationId": operation_id, "ok": False, "error": error}
        mutation = mutation_evidence(op, req, fail, w)
        if mutation is not None:
            response["mutation"] = mutation
        log.update(ok=False, error=fail.kind)
        if op == "pr.merge":
            record_run_merge(w, response)
        return 1, response, log
    response = {"operationId": operation_id, "ok": True, "result": {"op": op, "value": value}}
    if op == "pr.merge":
        record_run_merge(w, response)
    log["ok"] = True
    if isinstance(value, dict) and "changed" in value:
        log["changed"] = value["changed"]
    return 0, response, log


# ---------------------------------------------------------------------------------------------
# workflow commands: the run's item


def item_entry(w, key):
    for it in w.s["items"]:
        if it["key"] == key:
            return it
    it = {"key": key, "runs": []}
    w.s["items"].append(it)
    return it


def item_ref(it):
    return {"id": it.get("id") or f"item-{it['key']}", "projectKey": it.get("projectKey", "fake"),
            "key": it["key"], "title": it.get("title")}


def run_item(w, run):
    for it in w.s["items"]:
        if run in it.get("runs", []):
            return it
    return None


def item_read(w, it, run):
    links = []
    for link in w.s["links"]:
        if link["from"]["key"] == it["key"]:
            direction, other = "outgoing", link["to"]
        elif link["to"]["key"] == it["key"]:
            direction, other = "incoming", link["from"]
        else:
            continue
        links.append({"id": link["id"], "kind": link["kind"], "direction": direction, "other": other,
                      "at": link["at"], "via": link["via"], "by": link["by"], "fromRun": link["fromRun"],
                      "ended": link["ended"]})
    landing = it.get("landing")
    return {
        "item": item_ref(it),
        "standing": {"runId": run, "state": "running", "pack": it.get("pack")},
        "runs": [], "queued": [], "skipped": [], "hold": None, "held": [], "runLimit": None,
        "startLimits": [], "waits": [], "questions": [], "answers": [], "links": links,
        "merged": it.get("merged"),
        "landing": None if landing is None else {"branch": landing["branch"], "from": {"kind": "own"}},
        "priority": None, "ended": None, "workOrder": None, "dependsOn": [], "degraded": [],
    }


def workflow(w, words, flags):
    sub = words[0] if words else ""
    log = {"command": f"workflow {sub}".strip(), "args": flags, "write": sub in ITEM_WRITES}
    run = flags.get("item-of")
    if sub == "runs" and run is not None:
        it = run_item(w, run)
        if it is None:
            log.update(ok=False, error="not_found")
            return 1, {"ok": False, "error": "not_found"}, log
        log["ok"] = True
        return 0, item_read(w, it, run), log
    if sub == "get" and len(words) == 2:
        rec = (w.s.get("runs") or {}).get(words[1]) or {}
        if rec.get("missing"):
            log.update(ok=False, error="not_found")
            return 1, {"ok": False, "error": "not_found"}, log
        log["ok"] = True
        return 0, {"id": words[1], "status": rec.get("status", "running"), "nodes": rec.get("nodes", [])}, log
    if sub in ITEM_WRITES and run is not None:
        try:
            it = run_item(w, run)
            if it is None:
                raise Refused("no_item")
            from_run = {"runId": run, "nodePath": os.environ.get("FAKE_NODE_PATH", "script")}
            value = item_write(w, sub, it, flags, from_run)
        except Refused as r:
            log.update(ok=False, error=r.reason)
            return 1, {"ok": False, "error": r.reason}, log
        log["ok"] = True
        return 0, value, log
    return unsupported(w, log, " ".join(["workflow"] + words))


def item_write(w, sub, it, flags, from_run):
    if sub == "link":
        kind = flags.get("kind")
        if kind not in LINK_KINDS:
            raise Refused("unknown_kind")
        if ("to" in flags) == ("from" in flags):
            raise Refused("name exactly one of --to and --from")
        other = item_entry(w, flags.get("to") or flags.get("from"))
        if other["key"] == it["key"]:
            raise Refused("self_link")
        src, dst = (it, other) if "to" in flags else (other, it)
        for link in w.s["links"]:
            if (link["kind"] == kind and link["from"]["key"] == src["key"] and link["to"]["key"] == dst["key"]
                    and link["ended"] is None):
                return dict(link, created=False)
        link = {"id": f"link-{w.next_id()}", "kind": kind, "from": item_ref(src), "to": item_ref(dst), "at": w.now,
                "via": "cli", "by": None, "fromRun": from_run, "ended": None}
        w.s["links"].append(link)
        return dict(link, created=True)
    if sub == "merged":
        if not flags.get("change") or not flags.get("at"):
            raise Refused("--change and --at are required")
        if it.get("merged"):
            return {"merge": it["merged"], "recorded": False}
        it["merged"] = {"change": flags["change"], "commit": flags.get("commit"), "at": flags["at"],
                        "recordedAt": w.now, "via": "cli", "fromRun": from_run}
        return {"merge": it["merged"], "recorded": True}
    if sub == "landing":
        if not flags.get("branch"):
            raise Refused("--branch is required")
        it["landing"] = {"branch": flags["branch"], "recordedAt": w.now, "fromRun": from_run}
        return it["landing"]
    if sub == "title":
        text = flags.get("text", "")
        if text == "" or len(text) > 200 or "\n" in text:
            raise Refused("the title is empty, too long or more than one line")
        it["title"] = text
        return item_ref(it)
    raise Refused("unknown item write")


def unsupported(w, log, what):
    log.update(ok=False, error="unsupported_op")
    return 1, {"operationId": f"fake-op-{w.next_id()}", "ok": False,
               "error": {"kind": "unsupported_op", "message": f"the fake host does not support `{what}`"}}, log


# ---------------------------------------------------------------------------------------------


def parse(args):
    """Command words, then --flag value pairs (--json alone); after `--`, the rest is words."""
    words, flags, i = [], {}, 0
    while i < len(args):
        a = args[i]
        if a == "--":
            words.extend(args[i + 1:])
            break
        if a.startswith("--"):
            name = a[2:]
            if name == "json" or i + 1 >= len(args) or args[i + 1].startswith("--"):
                flags[name] = True
            else:
                flags[name] = args[i + 1]
                i += 1
        else:
            words.append(a)
        i += 1
    return words, flags


def inside(path, folder):
    return os.path.commonpath([path, folder]) == folder


def die(message, code=3):
    print(f"fake-host: {message}", file=sys.stderr)
    sys.exit(code)


def main(argv):
    state_path = os.environ.get("FAKE_FORGE_STATE", "")
    if not state_path:
        die("FAKE_FORGE_STATE is not set")
    state_path = os.path.realpath(state_path)
    folder = os.path.dirname(state_path)
    if not os.path.isfile(state_path):
        die(f"no state file {state_path}")
    log_path = os.path.realpath(os.environ.get("FAKE_FORGE_LOG") or os.path.join(folder, "forge.log"))
    if not inside(log_path, folder):
        die(f"the log {log_path} is outside the state's folder {folder}")

    words, flags = parse(argv)
    with open(os.path.join(folder, ".fake-forge.lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with open(state_path) as f:
            w = World(json.load(f))
        for repo in w.s["repos"]:
            if repo.get("git"):
                g = os.path.realpath(os.path.join(folder, repo["git"]))
                if not inside(g, folder):
                    die(f"the repository {repo['path']}'s git ({repo['git']}) is not inside the state's folder")
                repo["git"] = g
        if words[:1] == ["forge"] and len(words) == 2:
            op, data = words[1], flags.get("data-file")
            request, why = None, None
            if not isinstance(data, str):
                why = "--data-file is required"
            elif not inside(os.path.realpath(data), folder):
                # Read nothing outside the folder: the request counts as not given.
                why = "the request file is outside the fake's folder (fake.host() points TMPDIR there)"
            else:
                try:
                    with open(os.path.realpath(data)) as f:
                        request = json.load(f)
                except (OSError, ValueError) as e:
                    why = f"the request file does not read as JSON: {e}"
            code, response, log = forge(w, op, request, why)
        elif words[:1] == ["workflow"]:
            code, response, log = workflow(w, words[1:], flags)
        else:
            code, response, log = unsupported(w, {"command": " ".join(words), "args": flags, "write": False},
                                              " ".join(words))
        tmp = os.path.join(folder, ".fake-forge-state.tmp")
        with open(tmp, "w") as f:
            json.dump(w.s, f, indent=1, sort_keys=True)
            f.write("\n")
        os.replace(tmp, state_path)
        with open(log_path, "a") as f:
            f.write(json.dumps(log, sort_keys=True) + "\n")
    if not response.get("ok", True) and code == 1:
        error = response.get("error")
        print(f"fake-host: {error.get('message') if isinstance(error, dict) else error}", file=sys.stderr)
    sys.stdout.write(json.dumps(response) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
