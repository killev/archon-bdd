"""A transient forge failure is tried again (rc.18, .shared/forge.ts), through the fake host, with
the pack's real scripts; BDD_FORGE_WAIT_MS=0 (fakes/run) shortens the waits, never the attempts.

  C1  review-publish's comment.upsert answered 504 after the write (outcome unknown, as in S17-2's
      run 44ecc896): the script succeeds, one marked comment, two calls;
  C2  the same failure three times: the script fails with the forge's own error after exactly three
      calls;
  C3  a status 422, a rate limit (429) and a conflict refusal that carries what the forge observed:
      one call each, the failure as before;
  C5  threads' pr.thread.reply answered 504 after the write: the thread read back holds the reply,
      no second reply is sent; refused before the write: sent again, one reply, two calls;
  C8  bdd-split's publish: workitem.create answered 504 after the write fails as before rc.18 (one
      call); refused with 503, it is sent again (two calls, one issue);
  C7  fakes/lint-pack.py: a script that imports `forge` from `archon:script` itself is a finding.

C4 (pr.create) is in fakes/pr; C6 (pr.merge, never tried again) is fakes/snapshot's "a lost
merge answer: the run stops".
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

F = f"{FAKE_ROOT}/forge"
os.makedirs(F)
STATE = f"{F}/state.json"
REPO = {"host": "github.com", "path": "acme/shop"}
HEAD = "a" * 40
MARKER = "<!-- archon-review-report -->"


def fresh(failures, comments=(), threads=()):
    """The forge as each case finds it: pull request 3 at HEAD, with the given comments and threads."""
    jdump(STATE, {"failures": failures, "repos": [{
        "host": "github.com", "path": "acme/shop", "issues": [],
        "pulls": [{"number": 3, "head": "task", "base": "main", "head_revision": HEAD,
                   "comments": list(comments), "threads": list(threads)}]}]})


def calls(log, op):
    return [c for c in map(json.loads, open(log)) if c.get("op") == op] if os.path.isfile(log) else []


def pull():
    return jload(STATE)["repos"][0]["pulls"][0]


def publish(name):
    """review-publish of a ready round on pull request 3, at HEAD."""
    art = f"{F}/art-{name}"
    os.makedirs(art)
    write(f"{art}/report.md", "The review found nothing.\n")
    write(f"{art}/report.json", "{}\n")
    return host(".shared/scripts/review-publish.ts", state=STATE, cwd=F, log=f"{F}/{name}.log",
                inputs={"pr": json.dumps({"repo": REPO, "number": 3}), "head": HEAD, "verdict": "ready",
                        "summary": "s", "report_json": f"{art}/report.json", "report_md": f"{art}/report.md",
                        "asks": "[]", "elsewhere": "[]", "writer_open": "0"},
                engine={"ARTIFACTS_DIR": art,
                        "ARCHON_NODE_EXECUTION": json.dumps({"attempt": {"checkoutStart": {"kind": "git", "commit": HEAD}}})})


def marked():
    return [c for c in pull()["comments"] if c["body"].startswith(MARKER)]


LOST = {"op": "comment.upsert", "kind": "unavailable", "status": 504, "apply": True, "outcome": "outcome_unknown"}

# C1
fresh([dict(LOST, times=1)])
r = publish("c1")
n = len(calls(f"{F}/c1.log", "comment.upsert"))
if r.rc == 0 and len(marked()) == 1 and n == 2 and "attempt 1 of 3: unavailable, status 504, outcome_unknown" in r.err:
    ok("comment.upsert answered 504 after the write: tried again, the script succeeds, one marked comment, two calls")
else:
    fail(f"C1: exit {r.rc}, marked {len(marked())}, calls {n}: {r.err[-500:]}")

# C2
fresh([dict(LOST, times=3)])
r = publish("c2")
n = len(calls(f"{F}/c2.log", "comment.upsert"))
if r.rc == 1 and n == 3 and "review-publish: forge comment.upsert outcome_unknown: injected failure after the write" in r.err \
        and len(marked()) == 1:
    ok("the same failure three times: the forge's own error after exactly three calls")
else:
    fail(f"C2: exit {r.rc}, calls {n}, marked {len(marked())}: {r.err[-500:]}")

# C3
for name, failure, comments, said in (
        ("c3a", {"op": "comment.upsert", "kind": "forge_error", "status": 422, "times": 1}, (), "forge comment.upsert refused"),
        ("c3b", {"op": "comment.upsert", "kind": "rate_limited", "status": 429, "times": 1}, (), "forge comment.upsert refused"),
        ("c3c", None, ({"body": f"{MARKER}\none"}, {"body": f"{MARKER}\ntwo"}), "2 comments carry the marker")):
    fresh([failure] if failure else [], comments=comments)
    r = publish(name)
    n = len(calls(f"{F}/{name}.log", "comment.upsert"))
    if r.rc == 1 and n == 1 and said in r.err and "attempt 1 of 3" not in r.err:
        ok(f"{name}: not transient ({said}): one call, the failure as before")
    else:
        fail(f"C3 {name}: exit {r.rc}, calls {n}: {r.err[-500:]}")

# C5
THREAD = {"id": "T1", "comments": [{"body": "Why is the counter reset?", "author": "owner"}]}
ANSWERS = json.dumps([{"thread": "T1", "reply": "It is not any more: fixed in the last commit."}])


def threads(name):
    art = f"{F}/art-{name}"
    os.makedirs(art)
    return host("bdd-deliver/scripts/threads.ts", state=STATE, cwd=F, log=f"{F}/{name}.log",
                inputs={"pr": json.dumps({"repo": REPO, "number": 3, "url": "https://github.com/acme/shop/pull/3"}),
                        "answers": ANSWERS},
                engine={"ARTIFACTS_DIR": art})


def replies():
    return [c for c in pull()["threads"][0]["comments"] if c["body"].startswith("It is not any more")]


fresh([{"op": "pr.thread.reply", "kind": "unavailable", "status": 504, "times": 1, "apply": True, "outcome": "outcome_unknown"}],
      threads=[THREAD])
r = threads("c5a")
n = len(calls(f"{F}/c5a.log", "pr.thread.reply"))
if r.rc == 0 and len(replies()) == 1 and n == 1 and pull()["threads"][0]["resolved"]:
    ok("pr.thread.reply answered 504 after the write: read back, the reply is there, none sent again; the thread resolved")
else:
    fail(f"C5 after the write: exit {r.rc}, replies {len(replies())}, calls {n}: {r.err[-500:]}")
fresh([{"op": "pr.thread.reply", "kind": "unavailable", "status": 503, "times": 1, "outcome": "refused"}], threads=[THREAD])
r = threads("c5b")
n = len(calls(f"{F}/c5b.log", "pr.thread.reply"))
if r.rc == 0 and len(replies()) == 1 and n == 2:
    ok("pr.thread.reply refused with 503 (nothing written): sent again, one reply, two calls")
else:
    fail(f"C5 refused: exit {r.rc}, replies {len(replies())}, calls {n}: {r.err[-500:]}")

# C8: workitem.create through bdd-split's publish, which files the foundation sprint: tried again only
#     after a refusal (nothing written); an unknown outcome fails as before rc.18, and the resume's
#     same call recovers the issue by its marker.
SECTIONS = f"{F}/sections"
write(f"{SECTIONS}/features.yaml", "features:\n  - id: home\n")
write(f"{SECTIONS}/sections.json", json.dumps([{"path": "docs/requirements/plan/features.yaml", "kind": "file",
                                                "file": f"{SECTIONS}/features.yaml"}]))
CHOICE = json.dumps({"path": "foundation", "features": [], "delivered": [], "remaining": ["home"], "missing": []})


def split(name, failure):
    jdump(STATE, {"failures": [failure], "repos": [{"host": "github.com", "path": "acme/shop",
                  "issues": [{"number": 3, "title": "A small site", "labels": ["bdd-product"], "body": "A small site."}]}],
                  "items": [{"key": "issue-3", "projectKey": "acme/shop", "runs": [f"split-{name}"]}]})
    r = host("bdd-split/scripts/publish.ts", state=STATE, cwd=F, log=f"{F}/{name}.log",
             inputs={"repo_host": "github.com", "repo_path": "acme/shop", "choice": CHOICE, "out": SECTIONS, "partial": "null"},
             engine={"WORKFLOW_ID": f"split-{name}"})
    sprints = [i for i in jload(STATE)["repos"][0]["issues"] if i["body"].startswith("<!-- bdd:sprint 3 @foundation -->")]
    return r, len(calls(f"{F}/{name}.log", "workitem.create")), len(sprints)


r, n, filed = split("c8a", {"op": "workitem.create", "kind": "unavailable", "status": 504, "times": 1, "apply": True,
                            "outcome": "outcome_unknown"})
if r.rc == 1 and n == 1 and "forge workitem.create outcome_unknown" in r.err:
    ok("workitem.create answered 504 after the write: one call, the forge's error (the resume recovers it by its marker)")
else:
    fail(f"C8 unknown outcome: exit {r.rc}, calls {n}, filed {filed}: {r.err[-500:]}")
r, n, filed = split("c8b", {"op": "workitem.create", "kind": "unavailable", "status": 503, "times": 1, "outcome": "refused"})
if r.rc == 0 and n == 2 and filed == 1:
    ok("workitem.create refused with 503 (nothing written): sent again, two calls, one issue")
else:
    fail(f"C8 refused: exit {r.rc}, calls {n}, filed {filed}: {r.err[-500:]}")

# C7
LP = f"{FAKE_ROOT}/lint-pack"
copy_pack(LP)
os.makedirs(f"{LP}/fakes")
shutil.copy(os.path.join(FAKES, "lint-pack.py"), f"{LP}/fakes/lint-pack.py")
shutil.copy(os.path.join(FAKES, "lint-allow.txt"), f"{LP}/fakes/lint-allow.txt")
clean = run(["python3", f"{LP}/fakes/lint-pack.py"], merge=True)
write(f"{LP}/.shared/scripts/bare-forge.ts",
      "import { emit, forge as f } from 'archon:script';\nemit(f('pr.view', { selector: { kind: 'number', ref: { repo: { host: 'h', path: 'p' }, number: 1 } } }));\n")
r = run(["python3", f"{LP}/fakes/lint-pack.py"], merge=True)
if clean.rc == 0 and r.rc == 1 and "lint-pack: .shared/scripts/bare-forge.ts: forge imported from archon:script: forge" in r.out:
    ok("lint-pack: a script that imports forge from archon:script itself is a finding (the pack as it is: none)")
else:
    fail(f"C7: clean {clean.rc} {clean.out[-300:]} | with the script {r.rc} {r.out[-300:]}")

finish()
