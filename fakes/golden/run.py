#!/usr/bin/env python3
"""The sprint order and its amendment, byte for byte against golden files (plan step 10).

A small product is built from fixture/ in a repository with fixed commit dates and authors, so
its base commit has the same id on every machine:
  - fixture/base: the foundation, sealed (app.yaml names ops/start.sh and ops/reset.sh; decision
    A1 is already there, held by review);
  - fixture/sprint: what a feature sprint's requirements add (A3 by review, A4 by a person after
    deployment; counter's R1 by review, R2 an operator check, R3 by a test) and an answer of the
    architecture interview opening ops/reset.sh for A3.
`order.py write` then writes docs/order.yaml, compared with expected/order-1.yaml: every changed
file whole with its hash, the opened file as `{path, unseal}`, and only this sprint's ids in
`review` and `operator`. The order is committed, and an answer during the delivery is applied
(fixture/answer: R1 changed, the owner's log, ops/start.sh opened for A3); `amend.py order --round
2` writes the order again, compared with expected/order-2.yaml: revision 2, the changed files
hashed again, the log added, the second `unseal` entry. What each command prints is compared too.

  run.py            the check (as fakes/run runs it)
  run.py --update   write the expected files from this run (only after reading the diff)
"""
import difflib
import os
import shutil
import subprocess
import sys
import tempfile

PACK = os.environ.get("PACK") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.environ.get("FAKE_ROOT")
HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "fixture")
EXPECTED = os.path.join(HERE, "expected")
GATES = os.path.join(PACK, ".shared", "gates")
UPDATE = "--update" in sys.argv[1:]

fails = 0


def ok(msg):
    print(f"ok   {msg}")


def fail(msg, detail=""):
    global fails
    fails += 1
    print(f"FAIL {msg}{chr(10) + detail if detail else ''}")


def env(root):
    cfg = os.path.join(root, "gitconfig")
    with open(cfg, "w") as f:
        f.write("[user]\n\tname = golden\n\temail = golden@example.invalid\n[init]\n\tdefaultBranch = main\n")
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e.update(GIT_CONFIG_GLOBAL=cfg, GIT_CONFIG_NOSYSTEM="1",
             GIT_AUTHOR_NAME="golden", GIT_AUTHOR_EMAIL="golden@example.invalid", GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",
             GIT_COMMITTER_NAME="golden", GIT_COMMITTER_EMAIL="golden@example.invalid",
             GIT_COMMITTER_DATE="2026-01-01T00:00:00Z", TZ="UTC")
    return e


def run(repo, e, *cmd):
    p = subprocess.run(list(cmd), cwd=repo, env=e, capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout, p.stderr


def lay(src, repo):
    """Copy a fixture layer over the repository, files only, modes kept."""
    for base, _, files in os.walk(src):
        for name in files:
            s = os.path.join(base, name)
            d = os.path.join(repo, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)


def compare(name, got):
    path = os.path.join(EXPECTED, name)
    if UPDATE:
        with open(path, "w") as f:
            f.write(got)
        print(f"     wrote expected/{name}")
        return True
    want = open(path).read() if os.path.isfile(path) else ""
    if got == want:
        return True
    diff = "".join(difflib.unified_diff(want.splitlines(True), got.splitlines(True), f"expected/{name}", "this run"))
    fail(f"{name} differs from its golden file", diff[-3000:])
    return False


def main():
    root = ROOT or tempfile.mkdtemp(prefix="bdd-golden-")  # never inside the pack
    repo = os.path.join(root, "golden-repo")
    if os.path.exists(repo):
        if os.path.dirname(repo) != root:
            raise SystemExit(f"refusing to remove {repo}")
        shutil.rmtree(repo)
    os.makedirs(repo)
    e = env(root)
    py = [sys.executable, "-B"]

    run(repo, e, "git", "init", "-q", "-b", "main")
    lay(os.path.join(FIXTURE, "base"), repo)
    run(repo, e, "git", "add", "-A")
    rc, out, err = run(repo, e, "git", "commit", "-qm", "the foundation, sealed")
    base = run(repo, e, "git", "rev-parse", "HEAD")[1].strip()
    if rc or not compare("base.txt", base + "\n"):
        if rc:
            fail("the fixture's base commit", err)
    else:
        ok(f"the fixture's base commit has the same id everywhere ({base[:12]})")

    # The sprint's requirements, as the requirements workflow leaves them in the checkout.
    lay(os.path.join(FIXTURE, "sprint"), repo)
    rc, out, err = run(repo, e, *py, os.path.join(GATES, "order.py"), "write", "--sprint", "6", "--product", "1",
                       "--kind", "coding", "--feature", "counter", "--out", "docs/order.yaml")
    if rc:
        fail("order.py write on the fixture", err)
    else:
        order1 = open(os.path.join(repo, "docs/order.yaml")).read()
        if compare("order-1.yaml", order1) and compare("order-1.out.json", out):
            ok("order.py write: docs/order.yaml byte for byte as golden (whole files hashed, the opened file as "
               "`unseal`, only this sprint's ids under review and operator), and what it prints")

    # The ship commits the order; an answer during the delivery changes R1, logs it, opens a file.
    run(repo, e, "git", "add", "-A")
    run(repo, e, "git", "commit", "-qm", "the sprint's requirements and its order")
    lay(os.path.join(FIXTURE, "answer"), repo)
    rc, out, err = run(repo, e, *py, os.path.join(GATES, "amend.py"), "order", "--round", "2")
    if rc:
        fail("amend.py order on the answered fixture", err)
    else:
        order2 = open(os.path.join(repo, "docs/order.yaml")).read()
        if compare("order-2.yaml", order2) and compare("order-2.out.json", out):
            ok("amend.py order: the amended order byte for byte as golden (revision 2, the changed files hashed "
               "again, the owner's log added, the second file opened as `unseal`), and what it prints")

    # Run again before the amendment's commit: the same order, the same output (plan E1).
    rc, out2, err = run(repo, e, *py, os.path.join(GATES, "amend.py"), "order", "--round", "2")
    again = open(os.path.join(repo, "docs/order.yaml")).read()
    if not UPDATE:
        want = open(os.path.join(EXPECTED, "order-2.yaml")).read() if os.path.isfile(os.path.join(EXPECTED, "order-2.yaml")) else None
        if rc == 0 and again == want and out2 == open(os.path.join(EXPECTED, "order-2.out.json")).read():
            ok("amend.py order run twice before its commit writes the same order and prints the same (E1)")
        else:
            fail("amend.py order run twice", f"exit {rc}\n{err}\n{out2}")


if __name__ == "__main__":
    main()
    print(f"== {fails} failed")
    sys.exit(1 if fails else 0)
