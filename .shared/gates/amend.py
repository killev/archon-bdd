#!/usr/bin/env python3
"""The amendment (C6, plan R7): what an answer during a delivery changed, checked and written into
the sprint order, by script. bdd-deliver and bdd-tests run it after the answer was logged and
applied, before the order and the changed files are saved into the ticket and committed.

  amend.py check --kind foundation|coding --round <n> [--keep <file>]
      Checks what the working tree changed against HEAD (the last commit, before the answer):
      only the order's hashed files, the answer logs, and for a feature sprint tests/changes.md
      (the `requirements:` line below; since rc.23 S7 the tests are a `tests` turn's); never a
      file the order lists as `unseal` (sealed code for the writer, not an answer's text). An
      answer may open a sealed file for this sprint (a feature sprint's delivery only): an entry
      added to docs/architecture/interview/unseal.yaml, checked as the architecture interview's
      are (a sealed file, a decision this sprint adds or changes, why); `order` then lists it as
      `{path, unseal}` and the ship's seal seals it again. Then, for a
      feature sprint whose requirements or architecture changed, one `requirements:` line in
      tests/changes.md (before the gates: the tests' form reads it); the kind's gates
      (foundation: the architecture and app.yaml's form; coding: the requirements' and the
      architecture's forms); the frozen record written again. Prints JSON
      {changed: [paths], reopened: [ids]} and exits 0; exits 1 with the problems when a path
      outside those, or a failing gate, is found. With --keep, the reopened ids are added to that
      JSON list, where they wait until a review has read them (bdd-deliver's round script takes
      them out): a resumed round and a round whose validation fails lose none.
  amend.py check|order ... --stage tests
      The same in bdd-tests, before any code: the tests under tests/ are the writer's work in
      progress, not the answer's: they are neither checked nor carried here (the tests' own commit
      carries them); the gate is the requirements' and the architecture's form only, and no
      `requirements:` line is written (a change before the code needs none).
  amend.py order --round <n>
      Writes docs/order.yaml again from the order committed at HEAD: `revision` one above HEAD's,
      every hashed file hashed again, the answer logs and any new file of the requirements or the
      architecture added, `review` and `operator` read again against the order's base. Prints
      JSON {amended, revision, reopened, paths, paths_text}: `paths` (and the same, space-separated,
      as `paths_text`) is what the save and the commit carry.

Both are safe to run twice (plan E1; Archon 0.18 runs a resumed round again in full): they
compare with HEAD, which the amendment's commit moves only once, so a second run before the
commit writes the same order and the same line, and none after it (bdd-deliver skips the
amendment once its commit is made).

Usage: run from the repository root.
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml  # noqa: E402

GATES = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, GATES)
import order as orders  # noqa: E402

ORDER = orders.ORDER_PATH
FROZEN = "docs/pack/frozen.json"
CHANGES = "tests/changes.md"
ARCH_LOG = "docs/architecture/architecture.owner.md"


def git(*args, check=True):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check).stdout


def committed_order():
    r = subprocess.run(["git", "show", f"HEAD:{ORDER}"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"amend.py: HEAD holds no {ORDER}; the ship commits the order before the delivery")
    doc = yaml.safe_load(r.stdout)
    if not isinstance(doc, dict) or not isinstance(doc.get("files"), list):
        raise SystemExit(f"amend.py: HEAD's {ORDER} is not a sprint order")
    return doc


def changed_paths():
    """Every path the working tree adds, changes or deletes against HEAD (outside .archon/)."""
    out = git("status", "--porcelain", "-z", "--untracked-files=all").split("\0")
    paths, i = [], 0
    while i < len(out):
        line = out[i]
        i += 1
        if len(line) <= 3:
            continue
        paths.append(line[3:])
        if line[0] in "RC" and i < len(out):
            paths.append(out[i])
            i += 1
    return sorted({p for p in paths if not p.startswith(".archon/")})


def is_log(path):
    return path == ARCH_LOG or (path.startswith(f"{orders.REQ}/") and path.endswith(".owner.md") and path.count("/") == 2)


def unsealed(order):
    """The order's `unseal` entries: sealed code the writer may change, never an answer's text."""
    return {f.get("path") for f in order["files"] if isinstance(f, dict) and "unseal" in f}


def allowed(path, order, kind, stage="deliver"):
    files = {f.get("path") for f in order["files"] if isinstance(f, dict) and "sha256" in f}
    if path in files or path in (ORDER, FROZEN) or is_log(path):
        return True
    if path == orders.UNSEAL:
        return kind == "coding" and stage == "deliver"
    # The tests are not the answer's (rc.23 S7: a `tests` turn rewrites them after it); only the
    # `requirements:` line this check writes into tests/changes.md is.
    return kind == "coding" and stage == "deliver" and path == CHANGES


def unseal_problems(order):
    """An answer that opens a sealed file: each new entry of unseal.yaml checked as the interview's are."""
    _, problems = orders.unsealed(order["base"])
    return problems


def stage_of(argv):
    stage = argv[argv.index("--stage") + 1] if "--stage" in argv else "deliver"
    if stage not in ("deliver", "tests"):
        raise SystemExit(f"amend.py: --stage is deliver or tests, not {stage!r}")
    return stage


def answer_paths(stage):
    """What the answer changed: in bdd-tests the tests in progress are the writer's, not the answer's."""
    return [p for p in changed_paths() if not (stage == "tests" and p.startswith("tests/"))]


def run_gate(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr)[-4000:]


def gates(kind, stage="deliver"):
    if stage == "tests":
        cmds = [["bash", os.path.join(GATES, "validate.sh"), "requirements"]]
    elif kind == "foundation":
        cmds = [[sys.executable, "-B", os.path.join(GATES, "architecture.py"), "--form-only"],
                [sys.executable, "-B", os.path.join(GATES, "launch.py"), "form", "--kind", "foundation"]]
    else:
        cmds = [["bash", os.path.join(GATES, "validate.sh"), "requirements"]]
    problems = []
    for cmd in cmds:
        code, out = run_gate(cmd)
        if code:
            problems.append(f"{' '.join(os.path.basename(c) for c in cmd[1:3])} fails after the answer:\n{out}")
    return problems


def reopened_ids():
    ids = orders.changed_ids("HEAD")
    return ids["decisions"] + ids["rules"]


def changes_line(n, paths):
    return f"requirements: the answer in round {n} of this delivery changed {', '.join(paths)}"


def check(argv):
    kind = argv[argv.index("--kind") + 1] if "--kind" in argv else ""
    n = argv[argv.index("--round") + 1] if "--round" in argv else ""
    if kind not in ("foundation", "coding") or not n.isdigit():
        print("amend.py check: --kind foundation|coding --round <n>", file=sys.stderr)
        return 2
    stage = stage_of(argv)
    order = committed_order()
    if order.get("kind") != kind:
        print(f"amend.py check: the order is a {order.get('kind')} sprint, not {kind}", file=sys.stderr)
        return 1
    if stage == "tests" and kind != "coding":
        print("amend.py check: bdd-tests amends a feature sprint only", file=sys.stderr)
        return 1
    changed = answer_paths(stage)
    code = sorted(set(changed) & unsealed(order))
    if code:
        print("amend.py check: the answer was applied to " + ", ".join(code) + ", which the order lists as `unseal`: "
              "sealed code the writer changes, not text an answer changes", file=sys.stderr)
        return 1
    if orders.UNSEAL in changed and not allowed(orders.UNSEAL, order, kind, stage):
        print(f"amend.py check: {orders.UNSEAL} changed: only an answer in a feature sprint's delivery opens a sealed "
              "file (a foundation writes its sealed files itself; bdd-tests' answers are on examples)", file=sys.stderr)
        return 1
    if orders.UNSEAL in changed:
        problems = unseal_problems(order)
        if problems:
            print("amend.py check: the answer's entry of " + orders.UNSEAL + " is refused:\n" + "\n".join(problems), file=sys.stderr)
            return 1
    outside = [p for p in changed if not allowed(p, order, kind, stage)]
    if outside:
        print("amend.py check: the answer was applied outside the order's files: " + ", ".join(outside), file=sys.stderr)
        return 1
    if kind == "coding" and stage == "deliver":
        reqs = [p for p in changed if p.startswith("docs/") and p not in (ORDER, FROZEN)]
        if reqs:
            line = changes_line(n, reqs)
            text = open(CHANGES).read() if os.path.isfile(CHANGES) else ""
            if text.splitlines().count(line) <= git("show", f"HEAD:{CHANGES}", check=False).splitlines().count(line):
                os.makedirs("tests", exist_ok=True)
                with open(CHANGES, "a") as f:
                    f.write(("" if text == "" or text.endswith("\n") else "\n") + line + "\n")
    problems = gates(kind, stage)
    if problems:
        print("\n\n".join(problems), file=sys.stderr)
        return 1
    rec = ["record", "--unsealed"] if kind == "foundation" else ["record"]
    code, out = run_gate([sys.executable, "-B", os.path.join(GATES, "frozen.py"), *rec])
    if code:
        print(f"amend.py check: frozen.py {' '.join(rec)} fails:\n{out}", file=sys.stderr)
        return 1
    reopened = reopened_ids()
    keep = argv[argv.index("--keep") + 1] if "--keep" in argv else ""
    if keep:
        held = json.load(open(keep)) if os.path.isfile(keep) else []
        os.makedirs(os.path.dirname(keep) or ".", exist_ok=True)
        with open(keep + ".tmp", "w") as f:
            json.dump(sorted(set(held) | set(reopened)), f)
        os.replace(keep + ".tmp", keep)
    print(json.dumps({"changed": answer_paths(stage), "reopened": reopened}))
    return 0


def write_order(argv):
    n = argv[argv.index("--round") + 1] if "--round" in argv else ""
    if not n.isdigit():
        print("amend.py order: --round <n>", file=sys.stderr)
        return 2
    stage = stage_of(argv)
    head = committed_order()
    changed = [p for p in answer_paths(stage) if p != ORDER]
    if not [p for p in changed if p != FROZEN]:
        print(json.dumps({"amended": False, "revision": int(head.get("revision") or 1), "reopened": [], "paths": [],
                          "paths_text": ""}))
        return 0
    files = []
    for entry in head["files"]:
        e = dict(entry)
        if "sha256" in e and os.path.isfile(e["path"]):
            e["sha256"] = orders.sha256(e["path"])
        files.append(e)
    known = {e["path"] for e in files}
    # A sealed file an answer opened for this sprint (unseal.yaml, checked by `check`).
    if orders.UNSEAL in changed:
        entries, _ = orders.unsealed(head["base"])
        for e in entries:
            if isinstance(e, dict) and e.get("path") not in known:
                files.append({"path": e["path"], "unseal": e["decision"]})
                known.add(e["path"])
    for p in changed:
        if p in known or p == FROZEN or not p.startswith("docs/") or not os.path.isfile(p):
            continue
        files.append({"path": p, "sha256": orders.sha256(p)})
        known.add(p)
    ids = orders.changed_ids(head["base"])
    new = dict(head)
    new["revision"] = int(head.get("revision") or 1) + 1
    new["files"] = files
    new["review"] = ids["review"]
    new["operator"] = ids["operator"]
    with open(ORDER, "w") as f:
        yaml.safe_dump(new, f, allow_unicode=True, sort_keys=False, width=100)
    paths = sorted(set(changed) | {ORDER})
    print(json.dumps({"amended": True, "revision": new["revision"], "reopened": reopened_ids(), "paths": paths,
                      "paths_text": " ".join(paths)}))
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    if argv[0] == "check":
        return check(argv[1:])
    if argv[0] == "order":
        return write_order(argv[1:])
    print(f"amend.py: unknown command {argv[0]!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
