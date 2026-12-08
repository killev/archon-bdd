#!/usr/bin/env python3
"""The history of a sprint by its kind, against the base it was pinned to.

  foundation_history.py foundation [--base <ref>]
      A foundation sprint: the architecture comes first, then the implementation, and the
      foundation writes no feature.
      - the base holds no feature requirements (docs/requirements/<feature>.yaml) and nothing
        under tests/: a foundation is a product's first sprint;
      - the branch (base..HEAD) has a commit that changes docs/architecture/app.yaml and no
        implementation, and every commit with implementation comes after it;
      - no commit of the branch, and not the tree as it is on disk, holds a feature requirement
        or a file under tests/ but tests/changes.md.
      Implementation: every path but docs/, .alint.yml, the lint configuration files
      docs/architecture/code.yaml names (the architecture writes them), *.md, .gitignore, .archon/
      and tests/changes.md.
  foundation_history.py features [--base <ref>]
      A coding sprint keeps every feature the base had: the features docs/frozen.json records
      here are not fewer than the base's record holds, and none of the base's is missing.
  foundation_history.py base-v2 [--base <ref>]
      Prints yes when the base's docs/architecture/app.yaml is version 2 (a foundation the
      launch check holds), else no.
  foundation_history.py kind [--base <ref>]
      Prints `foundation` when the base holds no docs/foundation.json and the tree does (the
      sprint is a product's foundation), else `coding`: the mode validate.sh takes when it is
      called with none (a delivery agent's run). The workflows' own calls name the claimed kind.

The base: --base, else $BASE, else the merge base of HEAD with origin/HEAD, origin/main or main.
Run from the repository root. Prints the problems, one per line; exits 1 when there is any.
"""
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import yaml  # noqa: E402

import frozen  # noqa: E402  the lint configuration the architecture names

FEATURE = re.compile(r"^docs/requirements/[^/]+\.yaml$")
APP_YAML = "docs/architecture/app.yaml"


def git(*a, check=True):
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *a],
                       capture_output=True, text=True, timeout=120)
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {(p.stderr or p.stdout).strip()}")
    return p.stdout


def base(args):
    if "--base" in args:
        i = args.index("--base")
        if i + 1 >= len(args) or not args[i + 1]:
            raise RuntimeError("--base needs a ref")
        ref = args[i + 1]
    else:
        ref = os.environ.get("BASE")
    if ref:
        return git("rev-parse", "--verify", f"{ref}^{{commit}}").strip()
    for r in ("origin/HEAD", "origin/main", "main"):
        p = subprocess.run(["git", "merge-base", "HEAD", r], capture_output=True, text=True, timeout=60)
        if p.returncode == 0 and p.stdout.strip():
            return p.stdout.strip()
    raise RuntimeError("no base: give --base, set BASE, or have origin/main or main")


def is_feature(path):
    return bool(FEATURE.match(path)) and not path.endswith("questions.yaml")


def is_test(path):
    return path.startswith("tests/") and path != "tests/changes.md"


def implementation(path, lint=frozenset()):
    """Implementation: what is not the architecture (docs/, .alint.yml, the lint configuration
    the architecture writes with it), nor tests/changes.md, *.md, .gitignore or .archon/."""
    if path.startswith("docs/") or path in (".alint.yml", ".gitignore", "tests/changes.md") or path in lint:
        return False
    if path.startswith(".archon/") or path.endswith(".md"):
        return False
    return True


def tree_files(ref):
    return [p for p in git("ls-tree", "-r", "-z", "--name-only", ref).split("\0") if p]


def disk_files():
    out = [p for p in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0") if p]
    return [p for p in out if os.path.lexists(p)]


def foundation(b):
    problems = []
    at_base = tree_files(b)
    for p in at_base:
        if is_feature(p):
            problems.append(f"the base {b[:8]} holds a feature requirement ({p}): a foundation is a product's first sprint")
        elif p.startswith("tests/"):
            problems.append(f"the base {b[:8]} holds {p} under tests/: a foundation is a product's first sprint")
    commits = git("rev-list", "--reverse", f"{b}..HEAD").split()
    lint = {os.path.normpath(p).replace(os.sep, "/") for p in frozen.lint_config()}
    arch, first_impl = None, None
    for c in commits:
        # -m: a merge's changes against each parent too (a file a merge brings is seen)
        files = list(dict.fromkeys(p for p in git("diff-tree", "--no-commit-id", "--name-only", "-r", "-m", "-z",
                                                  "--root", c).split("\0") if p))
        impl = [p for p in files if implementation(p, lint)]
        for p in files:
            if is_feature(p):
                problems.append(f"{c[:8]} writes a feature requirement ({p}): a foundation has no feature")
            elif is_test(p):
                problems.append(f"{c[:8]} writes {p}: a foundation writes no test (only tests/changes.md)")
        if arch is None and APP_YAML in files and not impl:
            arch = c
        if impl and first_impl is None:
            first_impl = c
            if arch is None:
                problems.append(f"{c[:8]} writes implementation ({', '.join(impl[:3])}) before the architecture "
                                f"commit (one that changes {APP_YAML} and no implementation)")
    if arch is None and first_impl is None:
        problems.append(f"no architecture commit on the branch ({b[:8]}..HEAD changes {APP_YAML} nowhere)")
    for p in disk_files():
        if is_feature(p):
            problems.append(f"the tree holds a feature requirement ({p}): a foundation has no feature")
        elif is_test(p):
            problems.append(f"the tree holds {p}: a foundation writes no test (only tests/changes.md)")
    if not problems:
        print(f"foundation history: the architecture at {arch[:8]}, "
              + (f"the implementation from {first_impl[:8]}" if first_impl else "no implementation committed yet")
              + f"; no feature, no test since {b[:8]}")
    return problems


def recorded_features(text):
    try:
        rec = json.loads(text)
    except ValueError:
        return None
    return {p for p in rec if is_feature(p)} if isinstance(rec, dict) else None


def features(b):
    problems = []
    p = subprocess.run(["git", "show", f"{b}:docs/frozen.json"], capture_output=True, text=True, timeout=60)
    at_base = recorded_features(p.stdout) if p.returncode == 0 else set()
    if at_base is None:
        return [f"the base's docs/frozen.json is not JSON"]
    try:
        here = recorded_features(open("docs/frozen.json").read())
    except OSError:
        here = set() if not at_base else None
    if here is None:
        return ["docs/frozen.json is missing or not JSON, and the base records features"]
    if len(here) < len(at_base):
        problems.append(f"docs/frozen.json records {len(here)} feature(s), fewer than the base's {len(at_base)}")
    for f in sorted(at_base - here):
        problems.append(f"the base's feature {f} is no longer recorded in docs/frozen.json")
    for f in sorted(at_base):
        if not os.path.isfile(f):
            problems.append(f"the base's feature {f} is not in the tree")
    if not problems:
        print(f"features: {len(here)} recorded, the base's {len(at_base)} among them")
    return problems


def base_v2(b):
    p = subprocess.run(["git", "show", f"{b}:{APP_YAML}"], capture_output=True, text=True, timeout=60)
    if p.returncode:
        return False
    try:
        doc = yaml.safe_load(p.stdout)
    except yaml.YAMLError:
        return False
    return isinstance(doc, dict) and doc.get("version") == 2


def main(argv):
    if not argv or argv[0] not in ("foundation", "features", "base-v2", "kind"):
        print(__doc__)
        return 2
    try:
        b = base(argv[1:])
        if argv[0] == "base-v2":
            print("yes" if base_v2(b) else "no")
            return 0
        if argv[0] == "kind":
            at_base = subprocess.run(["git", "cat-file", "-e", f"{b}:docs/foundation.json"], capture_output=True,
                                     timeout=60).returncode == 0
            # The committed checkpoint, not a file on disk (an untracked one steers nothing).
            here = subprocess.run(["git", "cat-file", "-e", "HEAD:docs/foundation.json"], capture_output=True,
                                  timeout=60).returncode == 0
            print("foundation" if not at_base and here else "coding")
            return 0
        problems = foundation(b) if argv[0] == "foundation" else features(b)
    except RuntimeError as e:
        print(f"{argv[0]}: {e}")
        return 1
    for p in problems:
        print(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
