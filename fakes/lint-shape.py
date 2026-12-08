#!/usr/bin/env python3
"""The pack's shape (v4 design, section 4; plan, step 10): the rules the drawing relies on, checked.

Fails on:
- **an orphan**: a workflow of the pack that no entry point, run-ended or label binding, include or
  child run reaches (every workflow is used somewhere, and found on the drawing from where it is
  used); an entry point (archon-plugin.json) whose file is not there; a binding, an include or a
  child run that names a workflow the pack does not have;
- **symmetry**: the two requirements workflows, and the two ships, have the same step ids in the
  same order (a step one branch lacks is there as an explicit "none");
- **waits**: every wait for a person is a loop's last step: inside a `loop_group`, and no step of
  that loop depends on it;
- **child runs**: `workflow:` (a child run per item) only for the feature interviews: a step
  named `features`, fanning out `bdd-interview-feature`;
- **layering**: no `archon-*` workflow includes a `bdd-*` one (the copied blocks know nothing of
  the pack around them).

Usage: fakes/lint-shape.py   (from anywhere; exit 1 on a finding)
"""
import json
import os
import sys

import yaml

sys.dont_write_bytecode = True
FAKES = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(FAKES)

PAIRS = [("bdd-foundation-requirements", "bdd-sprint-requirements"), ("bdd-foundation-ship", "bdd-sprint-ship")]
CHILD = ("features", "bdd-interview-feature")


def workflows():
    out = {}
    for d in sorted(os.listdir(PACK)):
        path = os.path.join(PACK, d, f"{d}.yaml")
        if d.startswith(".") or d == "fakes" or not os.path.isfile(path):
            continue
        doc = yaml.safe_load(open(path))
        if isinstance(doc, dict) and "nodes" in doc:
            out[doc.get("name", d)] = (f"{d}/{d}.yaml", doc)
    return out


def walk(nodes, loop=None):
    """Every node with the loop it is in (the loop_group node's list of nodes, or None)."""
    for n in nodes:
        yield n, loop
        if "loop_group" in n:
            yield from walk(n["loop_group"].get("nodes") or [], n["loop_group"].get("nodes") or [])


def main():
    problems = []
    wfs = workflows()
    plugin = json.load(open(os.path.join(PACK, "archon-plugin.json")))
    entries = plugin.get("entrypoints") or {}
    for name, rel in entries.items():
        if not os.path.isfile(os.path.join(PACK, rel)):
            problems.append(f"entry point {name}: {rel} is not there")
    pack_yaml = yaml.safe_load(open(os.path.join(PACK, ".pack", "pack.yaml"))) or {}
    bound = {b.get("workflow") for b in (pack_yaml.get("bindings") or {}).values()}
    edges = {}
    for name, (rel, doc) in wfs.items():
        targets = set()
        for n, loop in walk(doc["nodes"]):
            if "include" in n:
                targets.add(n["include"])
                if name.startswith("archon-") and str(n["include"]).startswith("bdd-"):
                    problems.append(f"{rel}: {n['id']}: an archon-* workflow includes {n['include']}")
            if "workflow" in n:
                targets.add(n["workflow"])
                if (n["id"], n["workflow"]) != CHILD:
                    problems.append(f"{rel}: {n['id']}: a child run of {n['workflow']}; child runs are for the feature interviews only "
                                    f"(a step `{CHILD[0]}` of {CHILD[1]})")
            if "wait" in n:
                if loop is None:
                    problems.append(f"{rel}: {n['id']}: a wait outside a loop; a person is asked as a loop's last step")
                else:
                    after = [m["id"] for m in loop if n["id"] in (m.get("depends_on") or [])]
                    if after:
                        problems.append(f"{rel}: {n['id']}: a wait that {', '.join(after)} depend on; it must be the loop's last step")
        edges[name] = targets
        for t in targets:
            if t not in wfs:
                problems.append(f"{rel}: names {t}, which the pack does not have")
    for b in bound:
        if b not in wfs:
            problems.append(f".pack/pack.yaml: a binding starts {b}, which the pack does not have")
    seen, todo = set(), [n for n in list(entries) + sorted(bound) if n in wfs]
    while todo:
        w = todo.pop()
        if w in seen:
            continue
        seen.add(w)
        todo.extend(t for t in edges.get(w, ()) if t in wfs)
    for name in sorted(set(wfs) - seen):
        problems.append(f"{wfs[name][0]}: {name} is an orphan: no entry point, binding, include or child run reaches it")
    for a, b in PAIRS:
        if a not in wfs or b not in wfs:
            problems.append(f"symmetry: {a} and {b} are not both in the pack")
            continue
        ia = [n["id"] for n in wfs[a][1]["nodes"]]
        ib = [n["id"] for n in wfs[b][1]["nodes"]]
        if ia != ib:
            problems.append(f"symmetry: {a} has steps {ia}, {b} has {ib}; a step one branch lacks is an explicit none")
    for p in problems:
        print(f"FAIL {p}")
    print(f"lint-shape: {len(problems)} finding(s), {len(wfs)} workflows, {len(seen)} reached")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
