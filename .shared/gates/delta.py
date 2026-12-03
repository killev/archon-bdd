#!/usr/bin/env python3
"""Whether a delta was merged into its file exactly, checked by script alone.

A delta (a ticket's `bdd:delta` section, <pack>/.shared/docs/README.md) has the shape of the
file it changes and carries only what is added or changed:
- a mapping merges into the file's mapping key by key; a key the file lacks is added;
- a list of mappings that each have an `id` merges into the file's list of such
  mappings by id: an entry whose id is there merges into that entry, a new one is
  added after the others;
- anything else (a scalar, any other list) replaces what the file has;
- a top-level `remove: [ids]` removes the entries with those ids from every list of
  mappings with ids, at any depth.
A <base> that is not there is a new file: the result is the delta without `remove`.

The gate applies the delta to <base> itself and compares <result> with what it got:
mappings key by key, lists of mappings with ids by id (the entries kept from <base>
keep their order; a new one may stand anywhere), any other list item by item, and
values by type and value. It prints each difference with its path in the file, such
as rules[R2].examples[R2.b].then, one per line.

Usage: delta.py <base> <delta> <result>   (YAML files)
Exits 0 only when <result> is <base> with <delta> applied, 1 otherwise.
"""
import copy
import json
import os
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml

ADDED = set()  # the ids the delta adds: they may stand anywhere in their list


def id_list(x):
    """A list of mappings that each have an `id` (an empty list is one too)."""
    return isinstance(x, list) and all(isinstance(e, dict) and "id" in e for e in x)


def key(e):
    return str(e["id"])


def merge(base, delta):
    """`base` with `delta` merged into it, by the rules above (not `remove`)."""
    if isinstance(base, dict) and isinstance(delta, dict):
        out = dict(base)
        for k, v in delta.items():
            out[k] = merge(base[k], v) if k in base else added(v)
        return out
    if id_list(base) and id_list(delta):
        out = list(base)
        at = {key(e): i for i, e in enumerate(out)}
        for e in delta:
            if key(e) in at:
                out[at[key(e)]] = merge(out[at[key(e)]], e)
            else:
                at[key(e)] = len(out)
                out.append(added(e))
        return out
    return added(delta)


def added(x):
    """A copy of what the delta brings in whole, its ids noted as added."""
    if isinstance(x, dict):
        if "id" in x:
            ADDED.add(key(x))
        return {k: added(v) for k, v in x.items()}
    if isinstance(x, list):
        return [added(e) for e in x]
    return copy.deepcopy(x)


def drop(x, ids):
    """`x` without the entries whose id is in `ids`, in every list of mappings with ids."""
    if isinstance(x, dict):
        return {k: drop(v, ids) for k, v in x.items()}
    if isinstance(x, list):
        keep = [e for e in x if not (id_list(x) and key(e) in ids)]
        return [drop(e, ids) for e in keep]
    return x


def show(v):
    s = json.dumps(v, ensure_ascii=False, default=str)
    return s if len(s) <= 80 else s[:77] + "..."


def at(path, k):
    return f"{path}.{k}" if path else str(k)


def compare(want, got, path, out):
    """Each difference between `want` and `got`, with its path, into `out`."""
    here = path or "the file"
    if isinstance(want, dict) and isinstance(got, dict):
        for k in want:
            if k not in got:
                out.append(f"{at(path, k)}: missing (expected {show(want[k])})")
            else:
                compare(want[k], got[k], at(path, k), out)
        for k in got:
            if k not in want:
                out.append(f"{at(path, k)}: not expected ({show(got[k])})")
        return
    if isinstance(want, list) and isinstance(got, list) and want and id_list(want) and id_list(got):
        mine = {key(e): e for e in want}
        theirs = {}
        for e in got:
            if key(e) in theirs:
                out.append(f"{path}[{key(e)}]: stands twice")
            theirs[key(e)] = e
        for k, e in mine.items():
            if k not in theirs:
                out.append(f"{path}[{k}]: missing (expected {show(e)})")
            else:
                compare(e, theirs[k], f"{path}[{k}]", out)
        for k, e in theirs.items():
            if k not in mine:
                out.append(f"{path}[{k}]: not expected ({show(e)})")
        kept = lambda ids: [k for k in ids if k in mine and k in theirs and k not in ADDED]  # noqa: E731
        if kept([key(e) for e in want]) != kept(list(dict.fromkeys(key(e) for e in got))):
            out.append(f"{here}: the entries kept from the base are in another order: "
                       f"{', '.join(kept(key(e) for e in got))} (expected {', '.join(kept(key(e) for e in want))})")
        return
    if isinstance(want, list) and isinstance(got, list):
        for i, (w, g) in enumerate(zip(want, got)):
            compare(w, g, f"{path}[{i}]", out)
        for i in range(len(got), len(want)):
            out.append(f"{path}[{i}]: missing (expected {show(want[i])})")
        for i in range(len(want), len(got)):
            out.append(f"{path}[{i}]: not expected ({show(got[i])})")
        return
    if type(want) is not type(got) or want != got:
        out.append(f"{here}: expected {show(want)}, found {show(got)}")


def load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    base_path, delta_path, result_path = sys.argv[1:]
    try:
        base = load(base_path) if os.path.exists(base_path) else None
        delta = load(delta_path)
        result = load(result_path)
    except (OSError, yaml.YAMLError) as e:
        print(f"cannot read the files: {e}")
        return 1
    remove = []
    if isinstance(delta, dict) and "remove" in delta:
        delta = dict(delta)
        remove = delta.pop("remove")
        if not isinstance(remove, list) or any(isinstance(x, (dict, list)) for x in remove):
            print(f"{delta_path}: remove must be a list of ids")
            return 1
    if not os.path.exists(base_path):  # a new file: the delta is its whole content
        want = added(delta)
    else:
        want = drop(merge(base, delta), {str(x) for x in remove})
    out = []
    compare(want, result, "", out)
    for line in out:
        print(f"{result_path}: {line}")
    if out:
        print(f"delta: {result_path} is not {base_path if os.path.exists(base_path) else 'a new file'} "
              f"with {delta_path} applied: {len(out)} difference(s)")
        return 1
    print(f"delta: {result_path} is {base_path if os.path.exists(base_path) else 'the new file'} "
          f"with {delta_path} applied exactly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
