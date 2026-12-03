#!/usr/bin/env python3
"""The frozen set: what a sprint's tests and code may not change unnoticed, by hash.

The frozen set is every file under docs/requirements/ and docs/architecture/,
.alint.yml and the lint configuration files docs/architecture/code.yaml names
(lint.config). The tests are not in it: the code may correct a wrong test, and
`tests.py history` holds every change to tests/ after the code started to a reason in
tests/changes.md (<pack>/.shared/docs/tests-format.md).

  frozen.py record                       write docs/frozen.json: {path: sha256} of
                                         every file of the frozen set
  frozen.py check [--allow <path>...]    compare the frozen set with docs/frozen.json
                                         and print every path added, removed or
                                         changed; a path named after --allow may
                                         differ (a clarification the owner or the
                                         architect answered, on record)

Usage: run from the repository root. Prints one line per path that differs; exits 1
when one that is not allowed does (or nothing is recorded yet), 0 otherwise.
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml

RECORD = "docs/frozen.json"
TREES = ("docs/requirements", "docs/architecture")
CODE_YAML = "docs/architecture/code.yaml"


def lint_config():
    """The lint configuration files docs/architecture/code.yaml names."""
    try:
        doc = yaml.safe_load(open(CODE_YAML)) if os.path.isfile(CODE_YAML) else {}
    except yaml.YAMLError:
        return []
    lint = doc.get("lint") if isinstance(doc, dict) else None
    files = lint.get("config") if isinstance(lint, dict) else None
    return [str(f) for f in files] if isinstance(files, list) else []


def digest(path):
    if os.path.islink(path):  # a link is frozen as where it points
        return hashlib.sha256(("link:" + os.readlink(path)).encode()).hexdigest()
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(path):
    return os.path.normpath(path).replace(os.sep, "/")


def frozen_set():
    """{path: sha256} of every file of the frozen set, as it is on disk now."""
    paths = set()
    for top in TREES:
        for here, _, files in os.walk(top):
            paths.update(os.path.join(here, f) for f in files)
    paths.update(f for f in [".alint.yml", *lint_config()] if os.path.isfile(f) or os.path.islink(f))
    return {clean(p): digest(p) for p in sorted(paths)}


def main():
    args = sys.argv[1:]
    if args == ["record"]:
        now = frozen_set()
        os.makedirs(os.path.dirname(RECORD), exist_ok=True)
        with open(RECORD, "w", encoding="utf-8") as f:
            json.dump(now, f, indent=2, sort_keys=True)
            f.write("\n")
        print(f"frozen: recorded {len(now)} files in {RECORD}")
        return 0
    if not args or args[0] != "check" or (len(args) > 1 and args[1] != "--allow"):
        print(__doc__)
        return 2
    allowed = {clean(a) for a in args[2:] if a != "--allow"}
    if not os.path.isfile(RECORD):
        print(f"nothing recorded: {RECORD} is not there (frozen.py record)")
        return 1
    try:
        old = json.load(open(RECORD))
    except ValueError as e:
        print(f"{RECORD} is not JSON: {e}")
        return 1
    now = frozen_set()
    problems, let = [], []
    for p in sorted(set(old) | set(now)):
        what = "added" if p not in old else "removed" if p not in now else "changed" if old[p] != now[p] else None
        if what:
            (let if p in allowed else problems).append(f"{what} {p}")
    for line in let:
        print(f"{line} (allowed)")
    for line in problems:
        print(line)
    if problems:
        print(f"frozen: {len(problems)} path(s) of the frozen set differ from {RECORD}")
        return 1
    print(f"frozen: {len(let)} allowed path(s) differ, every other file as recorded" if let
          else f"frozen: {len(now)} files as recorded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
