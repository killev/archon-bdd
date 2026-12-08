#!/usr/bin/env python3
"""bdd-tests' round decision: done, another round, or the owner asked.

  tests_round.py --round <n> --verdict pass|fail --features <a,b> --review <file> --replies <file>
                 [--gate <file>]

Reads the review's findings (`review` node, JSON), the writer's replies to them (`write` node,
JSON) and the gates' output, and prints one JSON document:
  {done, ask, open_count, questions, asks}
- `open_count`: the review's open findings, plus one when the review was not done (a review not
  done is not a clean one: the next round reviews everything);
- `done`: the gates pass and nothing is open;
- `ask`: a finding of kind `example` is open (the owner decides an example), or, from the third
  round on, any finding is: the owner settles what two rounds did not;
- `questions`: the findings asked, each with what the writer said of it and what the gates saw of
  its example on the reference; `asks`: the same as JSON [{role: owner, ids, question}] for the
  amendment's record step (ids `<feature>/<example id>`, which names the owner's log).

Usage: run from the repository root (it reads docs/requirements/ to find each rule's feature).
"""
import glob
import json
import os
import re
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml  # noqa: E402


def load(path, default):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return default


def owners():
    """The feature of each rule: the file that holds it."""
    out = {}
    for f in glob.glob("docs/requirements/*.yaml"):
        if f.endswith("questions.yaml"):
            continue
        try:
            doc = yaml.safe_load(open(f, encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        for rule in (doc.get("rules") or []) if isinstance(doc, dict) else []:
            if isinstance(rule, dict):
                out[str(rule.get("id"))] = os.path.basename(f)[:-5]
    return out


def on_reference(gate):
    """What the gates saw on the reference, by example."""
    seen = {}
    for line in gate.splitlines():
        m = re.match(r"reference: \[([^\]]*)\]", line)
        if m and "fails on the reference" in line:
            for x in m.group(1).split(","):
                seen.setdefault(x.strip(), " ".join(line.split()))
    return seen


def decide(n, verdict, features, reviewed, replies, gate, owner):
    found = reviewed.get("findings") or []
    undone = 0 if reviewed.get("reviewed", True) else 1
    by_id = {r.get("id"): r for r in replies.get("replies") or [] if isinstance(r, dict)}
    asked = [f for f in found if n >= 3 or f.get("kind") == "example"]
    source = on_reference(gate)

    def line(f):
        r = by_id.get(f.get("id"))
        said = (f"the writer declined it: {r.get('why', '')}" if r and r.get("done") == "declined"
                else "the writer says it fixed it" if r else "not yet before the writer")
        src = source.get(f.get("example_id", ""))
        return (f"- **{f.get('id')}** ({f.get('kind')}) {f.get('what', '')}\n  - the example: {f.get('example', '')}\n"
                f"  - the test: {f.get('test', '')}\n" + (f"  - on the source: {src[:400]}\n" if src else "")
                + f"  - {said}")

    def ids(f):
        rule = str(f.get("example_id", "")).split(".")[0]
        feature = owner.get(rule) or (features[0] if features else "")
        return [f"{feature}/{f.get('example_id', '')}"] if feature else []

    questions = "\n".join(line(f) for f in asked)
    asks = [{"role": "owner", "ids": ids(f), "question": line(f)} for f in asked]
    open_count = len(found) + undone
    return {"done": verdict == "pass" and open_count == 0, "ask": bool(asked), "open_count": open_count,
            "questions": questions, "asks": json.dumps(asks)}


def main(argv):
    opts = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            print(__doc__, file=sys.stderr)
            return 2
    if not opts.get("round", "").isdigit() or opts.get("verdict") not in ("pass", "fail") or "review" not in opts:
        print(__doc__, file=sys.stderr)
        return 2
    gate = ""
    if opts.get("gate") and os.path.isfile(opts["gate"]):
        gate = open(opts["gate"], encoding="utf-8", errors="replace").read()
    features = [f for f in re.split(r"[\s,\[\]\"']+", opts.get("features", "")) if f]
    print(json.dumps(decide(int(opts["round"]), opts["verdict"], features, load(opts["review"], {}),
                            load(opts.get("replies", ""), {}), gate, owners())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
