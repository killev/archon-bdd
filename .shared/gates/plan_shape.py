#!/usr/bin/env python3
"""The product plan's shape: the feature list and the rules every feature holds.

One check, used at both ends of the product plan (C2): the product interview's `check` step runs
it on the checkout, and bdd-split's `facts` runs it on the files the product ticket carries.

    plan_shape.py [<root>]        prints `pass`, or one problem per line; exits 0 either way
    plan_shape.py --strict <root> the same, and exits 1 when there is a problem

What it checks: docs/requirements/plan/features.yaml reads and has a non-empty `features` list;
each feature has an id (lowercase words joined by hyphens, never `product`) used once, and a
scope; every `depends_on` names a feature of the list, and the dependencies form no cycle;
docs/requirements/plan/rules.md exists; and a feature the default branch already holds (its
docs/requirements/<id>.yaml at HEAD of the checkout this runs in: sprint.py's "delivered") is
still in the list with its id and the scope HEAD's docs/requirements/plan/features.yaml gives it
(rc.23: when an owner's answer changes the list after sprints merged, what was built stays as it
was built).
"""
import os
import re
import subprocess
import sys

import yaml

FEATURES = "docs/requirements/plan/features.yaml"
RULES = "docs/requirements/plan/rules.md"


def problems(root="."):
    try:
        with open(os.path.join(root, FEATURES)) as f:
            doc = yaml.safe_load(f) or {}
    except Exception as error:
        return [f"{FEATURES} does not read: {error}"]
    items = doc.get("features") if isinstance(doc, dict) else None
    found = []
    if not isinstance(items, list) or not items:
        found.append("no `features` list")
        items = []
    ids = [f.get("id") for f in items if isinstance(f, dict)]
    for f in items:
        fid = f.get("id") if isinstance(f, dict) else None
        if not isinstance(fid, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fid) or fid == "product":
            found.append(f"feature {fid!r}: id must be lowercase words joined by hyphens, not 'product'")
        if not isinstance(f, dict) or not isinstance(f.get("scope"), str) or not f["scope"].strip():
            found.append(f"feature {fid!r}: no scope")
        deps = f.get("depends_on") if isinstance(f, dict) else None
        if deps is not None and not isinstance(deps, list):
            found.append(f"feature {fid!r}: depends_on must be a list")
            deps = []
        for d in deps or []:
            if d not in ids:
                found.append(f"feature {fid!r} depends on {d!r}, which is no feature")
    if len(set(ids)) != len(ids):
        found.append("an id is used twice")
    if not os.path.isfile(os.path.join(root, RULES)):
        found.append(f"no {RULES}: the rules every feature holds")
    deps = {}
    for f in items:
        if isinstance(f, dict) and isinstance(f.get("id"), str):
            d = f.get("depends_on")
            deps[f["id"]] = [x for x in d if isinstance(x, str)] if isinstance(d, list) else []
    found += delivered_kept(items)
    seen = set()
    while len(seen) < len(deps):
        ready = [i for i in deps if i not in seen and all(d in seen or d not in deps for d in deps[i])]
        if not ready:
            found.append("the dependencies form a cycle")
            break
        seen.update(ready)
    return found


def at_head(path):
    """A file as HEAD of the checkout in the current directory has it, or None (no such file, or
    no git checkout here)."""
    try:
        p = subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True, text=True)
    except OSError:
        return None
    return p.stdout if p.returncode == 0 else None


def delivered_kept(items):
    """Every feature HEAD holds is in the list, with the scope HEAD's list gives it."""
    try:
        head = (yaml.safe_load(at_head(FEATURES) or "") or {}).get("features") or []
    except (yaml.YAMLError, AttributeError):
        head = []
    now = {f.get("id"): f for f in items if isinstance(f, dict)}
    found = []
    for f in head if isinstance(head, list) else []:
        fid = f.get("id") if isinstance(f, dict) else None
        if not isinstance(fid, str) or at_head(f"docs/requirements/{fid}.yaml") is None:
            continue
        if fid not in now:
            found.append(f"feature {fid!r} is delivered (the default branch holds docs/requirements/{fid}.yaml) and is "
                         "no longer in the list: a delivered feature keeps its id and scope")
        elif str(now[fid].get("scope", "")).strip() != str(f.get("scope", "")).strip():
            scope = " ".join(str(f.get("scope", "")).split())
            found.append(f"feature {fid!r} is delivered (the default branch holds docs/requirements/{fid}.yaml) and its "
                         f"scope changed: a delivered feature keeps its scope: put it back as \"{scope}\"; what changes "
                         "goes to a new feature")
    return found


def main(argv):
    strict = "--strict" in argv
    args = [a for a in argv if a != "--strict"]
    root = args[0] if args else "."
    found = problems(root)
    print("pass" if not found else "\n".join(found))
    return 1 if strict and found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
