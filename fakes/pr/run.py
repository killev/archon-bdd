"""archon-pr's publish step, inside fakes/run's wall, through the fake host backed by a real bare
repository.

The step is a script only (3a-analysis, change 1): no model judges which pull request a round
continues (in stage 3a the model in `prepare` declared none for the ship's own draft, and gave
three answers in three rounds). It takes what the caller holds:

  a. named 3: pull request 3 is continued and its head pushed;
  b. none named, an open pull request has the branch: that one is reused, none opened;
  c. none named, none open: one is opened from the caller's title and body file;
  d. none named, none open, no title or body: refused (nothing to open one with);
  e. no repository named (Archon's own workflows include archon-pr without one): the checkout's
     origin is the repository.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

os.environ["GIT_CONFIG_GLOBAL"] = f"{FAKE_ROOT}/gitconfig"
write(os.environ["GIT_CONFIG_GLOBAL"], "[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n")

F = f"{FAKE_ROOT}/forge"
os.makedirs(F)
STATE = f"{F}/state.json"
must(["git", "init", "-q", "--bare", "-b", "main", f"{F}/shop.git"])

C = f"{FAKE_ROOT}/checkout"
must(["git", "init", "-q", "-b", "main", C])
must(["git", "-C", C, "remote", "add", "origin", "https://github.com/acme/shop.git"])
must(["git", "-C", C, "config", f"url.{F}/shop.git.insteadOf", "https://github.com/acme/shop.git"])
write(f"{C}/README.md", "# shop\n")
git("-C", C, "add", "-A")
git("-C", C, "commit", "-qm", "base")
git("-C", C, "push", "-q", "origin", "main")
git("-C", C, "switch", "-q", "-c", "task")
write(f"{C}/a.txt", "a\n")
git("-C", C, "add", "-A")
git("-C", C, "commit", "-qm", "the ship's first commit")
git("-C", C, "push", "-q", "origin", "task")

REPO = {"host": "github.com", "path": "acme/shop"}
pull = {"number": 3, "head": "task", "base": "main", "title": "Foundation", "body": "", "draft": True,
        "state": "open", "merged": False, "head_repo": REPO, "labels": [], "comments": [], "files": [],
        "threads": []}
jdump(STATE, {"repos": [{"host": "github.com", "path": "acme/shop", "git": "shop.git", "issues": [],
                         "pulls": [pull]}]})


def remote_head():
    out = git("-C", C, "ls-remote", "origin", "refs/heads/task").out
    return out.split("\t")[0].strip()


def publish(name, named="", branch="", title="", body="", repo="github.com/acme/shop"):
    """One commit more on the checkout's branch, then publish-pr with what the caller holds."""
    write(f"{C}/round-{name}.txt", f"{name}\n")
    git("-C", C, "add", "-A")
    git("-C", C, "commit", "-qm", f"round {name}")
    head = git("-C", C, "rev-parse", "HEAD").out.strip()
    art = f"{F}/art-{name}"
    os.makedirs(art)
    if body:
        write(f"{art}/{body}", "The body of a new pull request.\n")
    r = host("archon-pr/scripts/publish-pr.ts", state=STATE, cwd=C, log=f"{F}/{name}.log",
             inputs={"repo": repo, "pull_request": named, "branch": branch, "base": "main",
                     "title": title, "body": body, "draft": "true", "publish_description": "false"},
             engine={"ARTIFACTS_DIR": art})
    return r, head


def remote(branch):
    out = git("-C", C, "ls-remote", "origin", f"refs/heads/{branch}").out
    return out.split("\t")[0].strip()


def pulls():
    return json.load(open(STATE))["repos"][0]["pulls"]


r, head = publish("a", named="3")
if r.rc == 0 and remote_head() == head and json.loads(r.out.strip().splitlines()[-1]).get("number") == 3:
    ok("named 3: pull request 3 is continued and its head pushed")
else:
    fail(f"named 3: exit {r.rc}: {r.out[-300:]} {r.err[-300:]}")

r, head = publish("b")
if r.rc == 0 and remote_head() == head and json.loads(r.out.strip().splitlines()[-1]).get("number") == 3 and len(pulls()) == 1:
    ok("none named, an open pull request has the branch: it is reused, none opened")
else:
    fail(f"none named, open: exit {r.rc}: {r.out[-300:]} {r.err[-300:]}")

git("-C", C, "switch", "-q", "-c", "other")
r, head = publish("c", title="Other work", body="pr-body.md")
made = [p for p in pulls() if p["head"] == "other"]
if r.rc == 0 and remote("other") == head and len(made) == 1 and made[0]["title"] == "Other work" and made[0]["draft"]:
    ok("none named, none open: one is opened, a draft, from the caller's title and body file")
else:
    fail(f"none named, none open: exit {r.rc}: {r.out[-300:]} {r.err[-300:]} {made}")

git("-C", C, "switch", "-q", "-c", "third")
r, head = publish("d")
if r.rc != 0 and "gave no title and body" in (r.out + r.err) and not [p for p in pulls() if p["head"] == "third"]:
    ok("none named, none open, no title or body: refused, nothing opened")
else:
    fail(f"no title: exit {r.rc}: {r.out[-300:]} {r.err[-300:]}")

git("-C", C, "switch", "-q", "task")
r, head = publish("e", named="3", repo="")
if r.rc == 0 and remote_head() == head and json.loads(r.out.strip().splitlines()[-1]).get("repo") == {"host": "github.com", "path": "acme/shop"}:
    ok("no repository named: the checkout's origin is the repository")
else:
    fail(f"no repo: exit {r.rc}: {r.out[-300:]} {r.err[-300:]}")

# The answer to the create lost after the pull request was opened (a 504, outcome unknown; rc.18,
# .shared/forge.ts): the forge read by the head finds it, and no second one is opened.
git("-C", C, "switch", "-q", "-c", "lost")
st = json.load(open(STATE))
st["failures"] = [{"op": "pr.create", "kind": "unavailable", "status": 504, "times": 1, "apply": True,
                   "outcome": "outcome_unknown"}]
jdump(STATE, st)
r, head = publish("f", title="Lost answer", body="pr-body.md")
made = [p for p in pulls() if p["head"] == "lost"]
creates = [c for c in map(json.loads, open(f"{F}/f.log")) if c.get("op") == "pr.create"]
if r.rc == 0 and len(made) == 1 and len(creates) == 1 and json.loads(r.out.strip().splitlines()[-1]).get("number") == made[0]["number"]:
    ok("pr.create's answer lost after the write: the pull request read by its head is the result; one opened, one create")
else:
    fail(f"lost create: exit {r.rc}: {r.out[-300:]} {r.err[-300:]} | pulls {len(made)} | creates {len(creates)}")

finish()
