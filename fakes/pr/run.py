"""archon-pr's publish step when the caller names the pull request to continue, inside fakes/run's
wall, through the fake host backed by a real bare repository.

Stage 3a, run ad99db4f: the ship named its own draft pull request, and the model in `prepare`
declared none; publish refused and the run failed. The caller's named pull request decides:

  a. named 3, prepare declared none: pull request 3 is continued and its head pushed;
  b. named 3, prepare declared 3: the same;
  c. named 3, prepare declared 4: refused, nothing pushed.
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


def publish(name, declared):
    """One commit more, then publish-pr with the caller naming pull request 3."""
    write(f"{C}/round-{name}.txt", f"{name}\n")
    git("-C", C, "add", "-A")
    git("-C", C, "commit", "-qm", f"round {name}")
    head = git("-C", C, "rev-parse", "HEAD").out.strip()
    art = f"{F}/art-{name}"
    os.makedirs(art)
    r = host("archon-pr/scripts/publish-pr.ts", state=STATE, cwd=C, log=f"{F}/{name}.log",
             inputs={"repo": json.dumps(REPO), "head_repo": json.dumps(REPO), "head": "task", "base": "main",
                     "existing": json.dumps(declared), "title": "Foundation", "body": "null",
                     "description": "null", "publish_description": "false", "draft": "true",
                     "pull_request": "3", "branch": ""},
             engine={"ARTIFACTS_DIR": art})
    return r, head


r, head = publish("a", None)
out = r.out.strip()
if r.rc == 0 and remote_head() == head and json.loads(out.splitlines()[-1]).get("number") == 3 \
        and "continuing 3, which the caller named" in r.err:
    ok("named 3, prepare declared none: pull request 3 is continued and its head pushed")
else:
    fail(f"named 3, declared none: exit {r.rc}: {out[-300:]} {r.err[-300:]}")

r, head = publish("b", 3)
if r.rc == 0 and remote_head() == head and json.loads(r.out.strip().splitlines()[-1]).get("number") == 3:
    ok("named 3, prepare declared 3: pull request 3 is continued and its head pushed")
else:
    fail(f"named 3, declared 3: exit {r.rc}: {r.out[-300:]} {r.err[-300:]}")

before = remote_head()
r, head = publish("c", 4)
if r.rc != 0 and "the caller named pull request 3 to continue, but prepare declared 4" in (r.out + r.err) \
        and remote_head() == before != head:
    ok("named 3, prepare declared 4: refused, nothing pushed")
else:
    fail(f"named 3, declared 4: exit {r.rc}: {r.out[-300:]} {r.err[-300:]}")

finish()
