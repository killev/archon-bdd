#!/usr/bin/env python3
"""The next sprint, chosen and packed by script alone (bdd-split).

    sprint.py choose <product_dir>
    sprint.py sections <product_dir> <out_dir> [--foundation] <feature> [<feature>]

Run from the root of a checkout of the default branch. <product_dir> holds the files the
product ticket carries, at their repository paths.

`choose` prints JSON: {path, features, delivered, remaining, missing}.
- A feature is delivered when its docs/requirements/<feature>.yaml is on the default
  branch: only a merged sprint puts it there.
- The foundation is delivered when docs/frozen.json is on the default branch: every merged
  sprint records it. `missing` lists, for people, the product's quality files the default
  branch lacks.
- path `complete` when no feature is left; otherwise the first feature, in the order of
  docs/requirements/plan/features.yaml, whose dependencies are all delivered. Before the
  foundation the sprint is the `foundation`: that one feature and every other file of the
  product ticket. After it (`slice`) the next ready feature joins it when the two together
  stay within one feature's caps (<pack>/.shared/gates/settings.yaml) and its time budget.
It exits 1, saying why, when features are left and none of them is ready.

`sections` writes <out_dir>/sections.json, a list of {path, kind, file}, and the files:
- for each feature, every product file of it (docs/requirements/<feature>.* and
  docs/requirements/<feature>.design/);
- with --foundation, every other file of the product ticket that is no feature's (the
  architecture, .alint.yml, the linter's files, the product's own documents). After the
  foundation the default branch is the truth of those: a later sprint carries only its
  features' files, so nothing delivery changed is undone;
- a file the default branch has as it is is left out, and so is YAML that differs only
  in formatting. A YAML file is a `delta`: its whole
  content when the default branch lacks it, otherwise only what is added or changed (the
  rules of delta.py), checked by applying it; when a change cannot be said as a delta (a
  key removed), it goes whole as a `file`. Any other text file is a `file`, a binary one a
  `file64`.
"""
import glob
import json
import os
import sys

import yaml

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from delta import drop, id_list, merge  # noqa: E402  (the one way a delta is applied)

HERE = os.path.dirname(os.path.abspath(__file__))


def load_yaml(path):
    with open(path) as f:
        return yaml.safe_load(f)


def product_features(product):
    path = os.path.join(product, "docs/requirements/plan/features.yaml")
    if not os.path.isfile(path):
        print("the product ticket carries no docs/requirements/plan/features.yaml", file=sys.stderr)
        sys.exit(1)
    return (load_yaml(path) or {}).get("features") or []


def product_files(product):
    return sorted(os.path.relpath(os.path.join(d, f), product)
                  for d, _, fs in os.walk(product) for f in fs)


def feature_files(product, feature):
    return [p for p in product_files(product)
            if p.startswith(f"docs/requirements/{feature}.") or p.startswith(f"docs/requirements/{feature}.design/")]


def lint_files(product):
    path = os.path.join(product, "docs/architecture/code.yaml")
    if not os.path.isfile(path):
        return []
    return list(((load_yaml(path) or {}).get("lint") or {}).get("config") or [])


def caps():
    settings = load_yaml(os.path.join(HERE, "settings.yaml")) or {}
    feature = settings.get("feature") or {}
    return int(feature.get("max_rules", 40)), int(feature.get("max_examples", 120))


def suite_budget(product):
    tests = os.path.join(product, "docs/architecture/tests.yaml")
    doc = load_yaml(tests) if os.path.isfile(tests) else {}
    budget = (doc or {}).get("budget") or {}
    costs = (doc or {}).get("costs") or {}
    return float(budget.get("suite_seconds", 900)), costs


def size(product, feature):
    """Rules, examples and estimated seconds of a feature's requirements in the product ticket."""
    path = os.path.join(product, f"docs/requirements/{feature}.yaml")
    doc = load_yaml(path) if os.path.isfile(path) else {}
    rules = (doc or {}).get("rules") or []
    examples = [e for r in rules for e in (r.get("examples") or [])]
    _, costs = suite_budget(product)
    seconds = sum(float(costs.get(e.get("kind", "default"), costs.get("default", 1))) for e in examples)
    return len(rules), len(examples), seconds


def choose(product):
    features = product_features(product)
    ids = [f["id"] for f in features]
    deps = {f["id"]: list(f.get("depends_on") or []) for f in features}
    delivered = [i for i in ids if os.path.isfile(f"docs/requirements/{i}.yaml")]
    remaining = [i for i in ids if i not in delivered]
    owned = {p for i in ids for p in feature_files(product, i)}
    missing = [p for p in product_files(product) if p not in owned and not os.path.isfile(p)]
    out = {"delivered": delivered, "remaining": remaining, "missing": missing}
    if not remaining:
        return {**out, "path": "complete", "features": []}
    ready = [i for i in remaining if all(d in delivered for d in deps[i])]
    if not ready:
        print(f"features are left ({', '.join(remaining)}) and none has all its dependencies delivered", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile("docs/frozen.json"):
        return {**out, "path": "foundation", "features": [ready[0]]}
    chosen = [ready[0]]
    if len(ready) > 1:
        max_rules, max_examples = caps()
        budget, _ = suite_budget(product)
        a, b = size(product, ready[0]), size(product, ready[1])
        if a[0] + b[0] <= max_rules and a[1] + b[1] <= max_examples and a[2] + b[2] <= budget:
            chosen.append(ready[1])
    return {**out, "path": "slice", "features": chosen}


def delta_of(base, target):
    """What to add or change in `base` to get `target` (delta.py's rules), or None when a
    removed key or a reordered list cannot be said as a delta."""
    if isinstance(base, dict) and isinstance(target, dict):
        if any(k not in target for k in base):
            return None
        out = {}
        for k, v in target.items():
            if k not in base:
                out[k] = v
            elif base[k] != v:
                d = delta_of(base[k], v)
                if d is None:
                    return None
                out[k] = d
        return out
    if id_list(base) and id_list(target) and base and target:
        by = {str(e["id"]): e for e in base}
        out = []
        for e in target:
            old = by.get(str(e["id"]))
            if old is None:
                out.append(e)
            elif old != e:
                d = delta_of(old, e)
                if d is None:
                    return None
                out.append({"id": e["id"], **{k: v for k, v in d.items() if k != "id"}})
        return out
    return target


def removed_ids(base, target):
    """Ids of entries of lists of mappings with ids that `target` no longer has, at any depth."""
    gone = set()

    def ids(x, acc):
        if id_list(x):
            for e in x:
                acc.add(str(e["id"]))
        if isinstance(x, dict):
            for v in x.values():
                ids(v, acc)
        elif isinstance(x, list):
            for v in x:
                ids(v, acc)
        return acc

    gone = ids(base, set()) - ids(target, set())
    return sorted(gone)


def text_or_bytes(path):
    with open(path, "rb") as f:
        raw = f.read()
    try:
        return raw.decode("utf-8"), raw
    except UnicodeDecodeError:
        return None, raw


def pack(path, product, out_dir, n):
    """One section for `path`, or None when the default branch has it as it is."""
    src = os.path.join(product, path)
    text, raw = text_or_bytes(src)
    on_main = os.path.isfile(path)
    if on_main:
        with open(path, "rb") as f:
            if f.read() == raw:
                return None
    file = os.path.join(out_dir, f"{n:03d}")
    kind = "file" if text is not None else "file64"
    content = raw
    if text is not None and path.endswith((".yaml", ".yml")) and os.path.basename(path) != ".alint.yml":
        target = yaml.safe_load(text)
        if not on_main:
            kind = "delta"
        else:
            base = load_yaml(path)
            d = delta_of(base, target)
            gone = removed_ids(base, target)
            if d == {} and not gone:
                return None  # the same YAML, formatted otherwise
            if isinstance(d, dict):
                if gone:
                    d = {**d, "remove": gone}
                check = drop(merge(base, {k: v for k, v in d.items() if k != "remove"}), set(gone))
                if check == target:
                    kind, content = "delta", yaml.safe_dump(d, allow_unicode=True, sort_keys=False).encode()
    with open(file, "wb") as f:
        f.write(content)
    return {"path": path, "kind": kind, "file": file}


def sections(product, out_dir, features, foundation):
    os.makedirs(out_dir, exist_ok=True)
    paths = [p for feature in features for p in feature_files(product, feature)]
    if foundation:
        owned = {p for f in product_features(product) for p in feature_files(product, f["id"])}
        paths += [p for p in product_files(product) if p not in owned and p not in paths]
    out = []
    for path in paths:
        s = pack(path, product, out_dir, len(out) + 1)
        if s is not None:  # a file the default branch has as it is is left out
            out.append(s)
    with open(os.path.join(out_dir, "sections.json"), "w") as f:
        json.dump(out, f, indent=1)
    return out


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "choose":
        print(json.dumps(choose(args[1])))
        return 0
    if len(args) >= 4 and args[0] == "sections":
        product, out_dir, rest = args[1], args[2], args[3:]
        foundation = "--foundation" in rest
        features = [a for a in rest if a != "--foundation"]
        if not 1 <= len(features) <= 2:
            print("a sprint carries one or two features", file=sys.stderr)
            return 2
        got = sections(product, out_dir, features, foundation)
        print(json.dumps({"sections": len(got), "paths": [s["path"] for s in got]}))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
