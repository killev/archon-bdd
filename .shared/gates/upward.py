#!/usr/bin/env python3
"""What a feature interview hands upward to the product's owner (rc.23, E46): an answer of the owner
that decides something about the product and not about the feature (a part becomes a feature of its
own, a feature is dropped or joined, a rule of the product changes). The feature interview's round
writes such entries, each with the owner's words, to docs/requirements/<feature>.upward.json
(.shared/gates/round.py, `after`). From there, by script only:

    upward.py hand --sprint <n> [--upward <file>] [--log <file>] <feature>...
        bdd-sprint-requirements' publish: the entries of the features' upward files that the
        product's docs/requirements/plan/upward.yaml (--upward, as the product ticket carries it)
        does not hold yet (an answer is known by its feature and its quote, settled or not). Prints
        JSON: {"new": <count>, "upward": <the product's upward.yaml, with each new entry {sprint,
        feature, what, quote, settled: false}>, "log": <the product owner's log
        (--log) with one round per new entry, asked "in the requirements of <feature>, sprint <n>"
        and answered with the owner's words>, "open": [every entry not settled]}.
    upward.py open <product_dir>
        The reader (bdd-split): prints every entry of <product_dir>/docs/requirements/plan/upward.yaml
        not settled, one per line, and exits 1 when there is one; exits 0, printing nothing, when
        there is none. The next sprint is not filed on a list the owner changed.
    upward.py settle <file>
        bdd-requirements' publish, once the owner approved the list: every entry settled. Prints
        JSON: the entries it settled now (an empty list when every one was settled already).
"""
import json
import os
import re
import sys

import yaml

sys.dont_write_bytecode = True
PLAN = "docs/requirements/plan/upward.yaml"
LOG_HEADER = "# The product owner's answers on the feature list\n\nWord for word, as given, written by the workflow and never by an agent.\n"


def norm(s):
    """A quote as look.py unmarked compares it: quotes, backticks and stars dropped, case and
    whitespace folded. An answer is known by its quote so normalised."""
    return " ".join(re.sub(r"[`*\"“”‘’']", "", str(s)).lower().split())


def entries(text):
    try:
        doc = yaml.safe_load(text or "") or []
    except yaml.YAMLError as e:
        raise SystemExit(f"upward.py: not YAML: {e}")
    if not isinstance(doc, list):
        raise SystemExit("upward.py: an upward file is a list of entries")
    return [e for e in doc if isinstance(e, dict)]


def feature_entries(feature):
    """The feature's upward file (JSON, written by the round's script), its entries."""
    path = f"docs/requirements/{feature}.upward.json"
    try:
        doc = json.load(open(path)) if os.path.isfile(path) else []
    except ValueError as e:
        raise SystemExit(f"upward.py: {path} is not JSON: {e}")
    return [e for e in doc if isinstance(e, dict)] if isinstance(doc, list) else []


def read(path):
    return open(path).read() if path and os.path.isfile(path) else ""


def unsettled(items):
    return [e for e in items if e.get("settled") is not True]


def line(e):
    return f"sprint {e.get('sprint')}, {e.get('feature')}: {e.get('what')}"


def hand(argv):
    opts, features, it = {}, [], iter(argv)
    for a in it:
        if a in ("--sprint", "--upward", "--log"):
            opts[a] = next(it, "")
        else:
            features.append(a)
    sprint = opts.get("--sprint", "")
    if not sprint.isdigit():
        raise SystemExit("upward.py hand: --sprint <n>")
    plan = entries(read(opts.get("--upward")))
    log = read(opts.get("--log")) or LOG_HEADER
    rounds = [int(n) for n in re.findall(r"^## Round (\d+)\s*$", log, re.M)]
    n, new = max(rounds or [0]), []
    for f in features:
        for e in feature_entries(f):
            what, quote = str(e.get("what", "")).strip(), str(e.get("quote", "")).strip()
            if not what or not quote:
                continue
            entry = {"sprint": int(sprint), "feature": f, "what": what, "quote": quote, "settled": False}
            # The same answer again, settled or not: the feature and the quote (an older entry
            # without a quote: its `what`).
            if any(p.get("feature") == f and (norm(p["quote"]) == norm(quote) if p.get("quote") else p.get("what") == what)
                   for p in plan):
                continue
            plan.append(entry)
            new.append(entry)
            n += 1
            log += (f"\n## Round {n}\n\n<!-- upward sprint {sprint} {f} -->\n\n### Asked\n\nIn the requirements of {f}, "
                    f"sprint {sprint}: {what}\n\n### Answered\n\n{quote}\n")
    out = {"new": len(new), "upward": yaml.safe_dump(plan, allow_unicode=True, sort_keys=False, width=100) if plan else "",
           "log": log, "open": unsettled(plan)}
    print(json.dumps(out, ensure_ascii=False))
    return 0


def open_(product):
    left = unsettled(entries(read(os.path.join(product, PLAN))))
    if left:
        print("\n".join(line(e) for e in left))
        return 1
    return 0


def settle(path):
    items = entries(read(path))
    now = [dict(e) for e in items if e.get("settled") is not True]
    print(json.dumps(now, ensure_ascii=False))
    if not now:
        return 0
    for e in items:
        e["settled"] = True
    with open(path, "w") as f:
        yaml.safe_dump(items, f, allow_unicode=True, sort_keys=False, width=100)
    print(f"upward.py: {len(items)} entr{'y' if len(items) == 1 else 'ies'} settled in {path}", file=sys.stderr)
    return 0


def main(argv):
    if argv[:1] == ["hand"]:
        return hand(argv[1:])
    if argv[:1] == ["open"] and len(argv) == 2:
        return open_(argv[1])
    if argv[:1] == ["settle"] and len(argv) == 2:
        return settle(argv[1])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
