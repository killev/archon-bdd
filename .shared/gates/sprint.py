#!/usr/bin/env python3
"""The next sprint, chosen and packed by script alone (bdd-split).

    sprint.py choose <product_dir>
    sprint.py sections <product_dir> <out_dir> --kind foundation|coding --pack product|features
                       [<feature>...]

Run from the root of a checkout of the default branch (as fetched from the remote now).
<product_dir> holds the files the product ticket carries, at their repository paths.

Two kinds of sprint: the `foundation`, a product's first, carries no feature (the
architecture and the running skeleton every feature is built on; bdd-foundation-ship builds it);
a `coding` sprint carries one to three features (bdd-sprint-ship builds it).

`choose` prints JSON: {path, features, delivered, remaining, missing}.
- A feature is delivered when its docs/requirements/<feature>.yaml is on the default
  branch: only a merged sprint puts it there.
- The foundation is delivered when docs/pack/foundation.json is on the default branch: only
  the foundation's own merge writes it. `missing` lists, for people, the product's files the
  default branch lacks.
- It exits 1, saying why, when the product's docs/requirements/plan/upward.yaml holds an entry
  not settled: an answer a sprint's feature interview handed upward that the feature list has
  not taken in (rc.23, E46; .shared/gates/upward.py). bdd-split's facts refuses the same first,
  saying why on the product ticket.
- path `complete` when no feature is left. Otherwise it exits 1, saying why, when no
  feature left has all its dependencies delivered. Otherwise, while the foundation is not
  delivered, path `foundation` with no feature; after it (`slice`) the first feature, in the
  order of docs/requirements/plan/features.yaml, whose dependencies are all delivered, and up
  to two more, the next features in that order whose dependencies are delivered or in this
  sprint before them (up to three in all; each feature keeps its own caps, checked when its
  requirements are written).

`sections` writes <out_dir>/sections.json, a list of {path, kind, file}, and the files:
- `--kind foundation` takes no feature; `--kind coding` one to three;
- for each feature, every product file of it (docs/requirements/<feature>.* and
  docs/requirements/<feature>.design/);
- `--pack product` adds every other file of <product_dir> that is no feature's (the
  product's own documents; the architecture, .alint.yml and the linter's files a sprint's
  requirements added or changed). bdd-split packs every sprint so, with the product
  ticket's files, and bdd-sprint-requirements with only what its run changed, so a file the
  default branch has as it is never goes. `--pack features` packs the features' files only;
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
import upward  # noqa: E402  (what a feature interview handed to the product's owner)

HERE = os.path.dirname(os.path.abspath(__file__))
# Written by the foundation sprint's own merge (bdd-foundation-ship): the foundation is delivered.
FOUNDATION = "docs/pack/foundation.json"
# Where rc.17 kept it. A default branch with it there and none at FOUNDATION is refused, not taken
# for a product without a foundation. Goes at the 0.3.0 release.
OLD_FOUNDATION = "docs/foundation.json"
KINDS = ("foundation", "coding")
PACKS = ("product", "features")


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


def choose(product):
    if os.path.lexists(OLD_FOUNDATION) and not os.path.lexists(FOUNDATION):
        print("this product's records are where rc.17 kept them; move them to docs/pack/ (CHANGELOG, rc.18)", file=sys.stderr)
        sys.exit(1)
    left = upward.unsettled(upward.entries(upward.read(os.path.join(product, upward.PLAN))))
    if left:
        print("the owner's answers change the feature list, which does not take them in yet: "
              + "; ".join(upward.line(e) for e in left)
              + ": start bdd-requirements on the product issue with redo=features", file=sys.stderr)
        sys.exit(1)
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
    if not os.path.isfile(FOUNDATION):
        return {**out, "path": "foundation", "features": []}
    chosen = [ready[0]]
    for i in remaining:
        if len(chosen) == 3:
            break
        if i not in chosen and all(d in delivered or d in chosen for d in deps[i]):
            chosen.append(i)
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
    if os.path.islink(src) or not os.path.isfile(src):
        print(f"sprint.py sections: {path} is no regular file (a link?): a sprint carries files only", file=sys.stderr)
        sys.exit(1)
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


def sections(product, out_dir, features, with_product):
    os.makedirs(out_dir, exist_ok=True)
    paths = [p for feature in features for p in feature_files(product, feature)]
    if with_product:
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


def sections_args(rest):
    """(kind, pack, features) from `--kind <k> --pack <p> [<feature>...]`, or a reason."""
    opts, features = {}, []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("--kind", "--pack"):
            if i + 1 >= len(rest) or a in opts:
                return f"{a} takes one value, once"
            opts[a] = rest[i + 1]
            i += 2
        elif a.startswith("-"):
            return f"unknown option {a}"
        else:
            features.append(a)
            i += 1
    kind, pack = opts.get("--kind"), opts.get("--pack")
    if kind not in KINDS:
        return f"--kind is one of {', '.join(KINDS)}"
    if pack not in PACKS:
        return f"--pack is one of {', '.join(PACKS)}"
    if len(set(features)) != len(features):
        return "a feature is named twice"
    if kind == "foundation" and (features or pack != "product"):
        return "the foundation sprint carries no feature, only the product's files (--pack product)"
    if kind == "coding" and not 1 <= len(features) <= 3:
        return "a coding sprint carries one to three features"
    return kind, pack, features


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "choose":
        print(json.dumps(choose(args[1])))
        return 0
    if len(args) >= 3 and args[0] == "sections":
        product, out_dir = args[1], args[2]
        parsed = sections_args(args[3:])
        if isinstance(parsed, str):
            print(f"sprint.py sections: {parsed}", file=sys.stderr)
            return 2
        _kind, pack_mode, features = parsed
        known = {f["id"] for f in product_features(product)}
        unknown = [f for f in features if f not in known]
        if unknown:
            print(f"sprint.py sections: the feature list has no {', '.join(unknown)}", file=sys.stderr)
            return 2
        got = sections(product, out_dir, features, pack_mode == "product")
        print(json.dumps({"sections": len(got), "paths": [s["path"] for s in got]}))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
