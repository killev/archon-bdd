#!/usr/bin/env python3
"""The pack's shape (v4 design, section 4; plan, step 10): the rules the drawing relies on, checked.

Fails on:
- **an orphan**: a workflow of the pack that no entry point, run-ended or label binding, include or
  child run reaches (every workflow is used somewhere, and found on the drawing from where it is
  used); an entry point (archon-plugin.json) whose file is not there; a binding, an include or a
  child run that names a workflow the pack does not have;
- **symmetry**: the two requirements workflows, and the two ships, have the same step ids in the
  same order (a step one branch lacks is there as an explicit "none"). (The amendment's six steps,
  once written out in bdd-deliver and in bdd-tests, are the shared round's amend turn since rc.23
  S6 and S7: the rule that held the two copies equal went with them);
- **the delivery's nodes in the round** (rc.23 S7): the block's nine nodes of the delivery (`code`,
  `mutate`, `validate`, `pr`, the two review includes, `settle-threads`, `threads`, `ready`) and
  `decide` read what rc.22's `start`, `brief`, `writer`, `commit_round` and `round` gave them from
  `pick`, `after`, `commit` and the carry: none names one of those five, or `$LOOP_PREV` (only
  `pick` reads the last iteration);
- **waits**: every wait for a person is a loop's last step: inside a `loop_group`, and no step of
  that loop depends on it; or, in a workflow that is only ever included as the single node of a
  `loop_group` (the shared round, bdd-round), a step of that workflow no other step depends on;
- **the round**: a `loop_group` whose body includes bdd-round has no other node (rc.23: the
  block's wait must be the body's only terminal node);
- **child runs**: `workflow:` (a child run per item) only for the feature interviews: a step
  named `features`, fanning out `bdd-interview-feature`;
- **layering**: no `archon-*` workflow includes a `bdd-*` one (the copied blocks know nothing of
  the pack around them).
- **bash**: a step's `bash` (and a loop's `until_bash`) that `bash -n` refuses: the fakes stub many
  steps by id, so a quote broken by a text change would only show in a real run.

Usage: fakes/lint-shape.py   (from anywhere; exit 1 on a finding)
"""
import json
import os
import re
import subprocess
import sys

import yaml

sys.dont_write_bytecode = True
FAKES = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(FAKES)

ROUND = "bdd-round"
PAIRS = [("bdd-foundation-requirements", "bdd-sprint-requirements"), ("bdd-foundation-ship", "bdd-sprint-ship")]
DELIVERY = ("code", "mutate", "validate", "pr", "review_foundation", "review_sprint", "settle-threads", "threads", "ready", "decide")
GONE = ("start", "brief", "writer", "commit_round", "round")
CHILD = ("features", "bdd-interview-feature")


def calls(node):
    """What a step runs: its script, `prompt` for a model, or the pack's gates its bash calls."""
    if "script" in node:
        return f"script {node['script']}"
    if "prompt" in node or "command" in node:
        return "prompt"
    gates = re.finditer(r'\.shared/(?:gates|deploy)/([\w-]+\.py)"?((?:\s+--[\w-]+\s+\S+)*)\s+(\w+)', node.get("bash", ""))
    return " ".join(sorted({f"{m.group(1)} {m.group(3)}" for m in gates})) or "bash"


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
    # Where each workflow is included: (host file, whether the include is a loop body's only node).
    sites = {}
    for name, (rel, doc) in wfs.items():
        for n in doc["nodes"]:
            for m, loop in walk([n]):
                if "include" in m:
                    sites.setdefault(m["include"], []).append((rel, loop is not None and len(loop) == 1))
                if "loop_group" in m:
                    body = m["loop_group"].get("nodes") or []
                    if any(b.get("include") == ROUND for b in body) and len(body) != 1:
                        problems.append(f"{rel}: {m['id']}: a loop whose body includes {ROUND} has other nodes too "
                                        f"({', '.join(b['id'] for b in body)}); the block is the body's only node")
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
            for key, text in (("bash", n.get("bash")), ("until_bash", (n.get("loop_group") or {}).get("until_bash"))):
                if isinstance(text, str):
                    p = subprocess.run(["bash", "-n"], input=text, text=True, capture_output=True)
                    if p.returncode:
                        problems.append(f"{rel}: {n['id']}: its {key} is not valid bash: {p.stderr.strip()[:200]}")
            if "wait" in n:
                if loop is None:
                    after = [m["id"] for m, _ in walk(doc["nodes"]) if n["id"] in (m.get("depends_on") or [])]
                    where = sites.get(name, [])
                    if not where or not all(single for _, single in where):
                        problems.append(f"{rel}: {n['id']}: a wait outside a loop; a person is asked as a loop's last step "
                                        "(or in a workflow only ever included as a loop's single node)")
                    elif after:
                        problems.append(f"{rel}: {n['id']}: a wait that {', '.join(after)} depend on; it must be the loop's last step")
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
    block = wfs.get(ROUND, (None, None))[1]
    if block is None:
        problems.append(f"the round: {ROUND} is not in the pack")
    else:
        ids = {n["id"] for n in block["nodes"]}
        for nid in DELIVERY:
            if nid not in ids:
                problems.append(f"{ROUND}: the delivery's node {nid} is not in the block")
                continue
            text = yaml.safe_dump(next(n for n in block["nodes"] if n["id"] == nid))
            named = sorted({g for g in GONE if re.search(rf"\${re.escape(g)}\.", text)} | ({"$LOOP_PREV"} if "$LOOP_PREV" in text else set()))
            if named:
                problems.append(f"{ROUND}: {nid} reads {', '.join(named)}: rc.22's nodes are no nodes of the block; "
                                "it reads pick, after, commit and the carry")
    for p in problems:
        print(f"FAIL {p}")
    print(f"lint-shape: {len(problems)} finding(s), {len(wfs)} workflows, {len(seen)} reached")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
