#!/usr/bin/env python3
"""The sprint order (C4): what a requirements workflow hands its ship, written by script.

The order names the sprint's task: the files this sprint adds or changes against its base,
whole, each with its sha256; and, read from those files, the ids a reviewer judges (`review`) and
the ids a person checks after deployment (`operator`). Only ids this sprint adds or changes
against the base are listed: a decision or a rule that was there before is the base, held by the
gates and judged by no one again.

  order.py ids [--base <ref>]
      JSON {decisions, rules, review, operator}: the decision ids of docs/architecture/*.yaml and
      the rule ids (`<feature>/<id>`) of docs/requirements/<feature>.yaml that differ from <ref>
      (default HEAD), and of those, the ones held by review and by a person after deployment.
  order.py unsealed [--base <ref>]
      JSON list: the entries of docs/architecture/interview/unseal.yaml this sprint added (checked:
      each path is a sealed file, each names a decision this sprint added or changed, each says
      why), and no file the base's record seals (`frozen.py held --at <ref>`) changed or deleted
      by this run. Exits 1, printing the problems, when one is wrong.
  order.py write --sprint <n> --product <n> --kind foundation|coding [--feature <id>]...
                 --out <file> [--base <ref>] [--revision <n>] [--previous <file>]
      Writes the order to <file> (YAML) and prints {files, review, operator, revision} as JSON.
      --previous: the order the sprint ticket already carries (a run gathering a published
      sprint again). When it is this sprint's, the new order keeps its revision if nothing else
      differs (a resumed publish writes the same), else takes the revision after it.
      Refused (exit 1, nothing written) when the run deleted a file of the base, left a file that
      is no regular file, changed a file the base's record seals, or the kind and the features do
      not agree.

  order.py take --sprint <n> --product <n> --kind foundation|coding [--feature <id>]...
      A ship's first step, after the ticket is unpacked: docs/order.yaml is this sprint's own
      (sprint, product, kind, features, done), every hashed file is the one the order hashed,
      every `unseal` entry names a sealed file, no hashed entry is a file the base's record
      seals, and the base rule holds (the default branch may
      have moved since the order's base, but not under a file of the order). Prints JSON
      {base, head, revision, unseal, files}; exits 1 naming every problem.
  order.py unseals
      JSON list: the paths docs/order.yaml lists as `unseal` (the ship seals them again).

A sealed file (the lifecycle scripts, the Compose file, the deploy files, the lint configuration:
`frozen.py unsealed`) that this sprint's data or one of its decisions needs changed is named in
docs/architecture/interview/unseal.yaml by the architecture interview, with the decision that
needs it; the order lists it under `files` as `{path, unseal: <decision id>}`, with no hash: the
ship lets that one file change. A file the base's record holds stays sealed when the architecture
no longer names it (`frozen.py held`): the interview changes none, the order carries none hashed,
and the delivery changes or removes it through such an entry.

Usage: run from the repository root.
"""
import hashlib
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml  # noqa: E402

ARCH = "docs/architecture"
REQ = "docs/requirements"
UNSEAL = f"{ARCH}/interview/unseal.yaml"
ORDER_PATH = "docs/order.yaml"
OPERATOR_HOW = "operator check after deployment"
GATES = os.path.dirname(os.path.abspath(__file__))


def git(*args, check=True):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check).stdout


def at_base(base, path):
    """The YAML document at <base>:<path>, or None when the base has no such file."""
    r = subprocess.run(["git", "show", f"{base}:{path}"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        return yaml.safe_load(r.stdout)
    except yaml.YAMLError:
        return None


def now(path):
    try:
        return yaml.safe_load(open(path))
    except (OSError, yaml.YAMLError):
        return None


def listed(doc, key):
    items = doc.get(key) if isinstance(doc, dict) else None
    return {str(i["id"]): i for i in items or [] if isinstance(i, dict) and "id" in i}


def decision_kind(d):
    """How a decision is held: its one `verify` key. A `verify` with more keys is refused, not
    read: a flow-style `{review: a, b}` parses as two keys, and the decision would fall out of the
    order's `review` list without a word (the architecture gate refuses it the same way)."""
    v = d.get("verify")
    keys = list(v) if isinstance(v, dict) else []
    if len(keys) > 1:
        raise SystemExit(f"order.py: decision {d.get('id')}: verify has {len(keys)} keys ({', '.join(map(repr, keys))}), "
                         "not one; quote a value that holds a comma")
    return keys[0] if len(keys) == 1 else None


def rule_kind(r):
    if r.get("verify") != "review":
        return None
    return "operator" if str(r.get("how", "")).strip().lower().startswith(OPERATOR_HOW) else "review"


def area_files():
    if not os.path.isdir(ARCH):
        return []
    return sorted(os.path.join(ARCH, f) for f in os.listdir(ARCH) if f.endswith(".yaml") and f != "app.yaml")


def feature_files():
    if not os.path.isdir(REQ):
        return []
    out = []
    for f in sorted(os.listdir(REQ)):
        p = os.path.join(REQ, f)
        if f.endswith(".yaml") and os.path.isfile(p) and isinstance(now(p), dict) and "feature" in now(p):
            out.append(p)
    return out


def changed_ids(base):
    decisions, rules, review, operator = [], [], [], []
    for path in area_files():
        old = listed(at_base(base, path) or {}, "decisions")
        for did, d in listed(now(path) or {}, "decisions").items():
            if old.get(did) == d:
                continue
            decisions.append(did)
            kind = decision_kind(d)
            if kind == "review":
                review.append(did)
            elif kind == "operator":
                operator.append(did)
    for path in feature_files():
        doc = now(path) or {}
        feature = str(doc.get("feature"))
        old = listed(at_base(base, path) or {}, "rules")
        for rid, r in listed(doc, "rules").items():
            if old.get(rid) == r:
                continue
            key = f"{feature}/{rid}"
            rules.append(key)
            kind = rule_kind(r)
            if kind == "review":
                review.append(key)
            elif kind == "operator":
                operator.append(key)
    return {"decisions": decisions, "rules": rules, "review": review, "operator": operator}


def _frozen(*args):
    """A JSON list frozen.py prints, as a set (empty when it fails)."""
    r = subprocess.run([sys.executable, "-B", os.path.join(GATES, "frozen.py"), *args],
                       capture_output=True, text=True)
    try:
        return set(json.loads(r.stdout)) if r.returncode == 0 else set()
    except ValueError:
        return set()


def held(base):
    """The sealed files the base's record holds (frozen.py held --at <base>)."""
    return _frozen("held", "--at", base) if base else set()


def sealed(base=None):
    """The sealed files: the tree's unsealed set (what app.yaml and code.yaml name), and what the
    base's record holds, so a file the architecture no longer names can still be unsealed."""
    return _frozen("unsealed") | held(base)


def touched_sealed(base):
    """Text 21, once for each file the base's record seals that this run changed or deleted."""
    hold = held(base)
    if not hold:
        return []
    paths, _, deleted = changed_files()
    return [f"{p} is sealed (the base's docs/pack/frozen.json holds it) and was changed here: an interview changes "
            "no sealed file. Put it back; when a decision of this sprint needs it changed, name it in "
            "docs/architecture/interview/unseal.yaml, and the delivery changes it."
            for p in sorted(hold & {*paths, *deleted})]


def unsealed(base):
    """This sprint's entries of unseal.yaml, and the problems with them."""
    touched = touched_sealed(base)
    doc = now(UNSEAL) if os.path.isfile(UNSEAL) else None
    if doc is None:
        return [], touched
    if not isinstance(doc, list):
        return [], [f"{UNSEAL}: a list of {{path, decision, why}}", *touched]
    before = at_base(base, UNSEAL) or []
    new = [e for e in doc if e not in before]
    ids = set(changed_ids(base)["decisions"])
    seal = sealed(base)
    problems = list(touched)
    for e in new:
        if not isinstance(e, dict) or not all(isinstance(e.get(k), str) and e[k].strip() for k in ("path", "decision", "why")):
            problems.append(f"{UNSEAL}: {e!r}: each entry has path, decision and why")
            continue
        if e["path"] not in seal:
            problems.append(f"{UNSEAL}: {e['path']} is no sealed file (the sealed files: {', '.join(sorted(seal)) or 'none yet'}); "
                            "any other file is the writer's to change")
        if e["decision"] not in ids:
            problems.append(f"{UNSEAL}: {e['path']}: {e['decision']} is no decision this sprint adds or changes")
    return new, problems


def changed_files():
    out = git("ls-files", "-z", "--others", "--modified", "--exclude-standard")
    paths = sorted({p for p in out.split("\0") if p and not p.startswith(".archon/") and p != ORDER_PATH and os.path.lexists(p)})
    odd = [p for p in paths if os.path.islink(p) or not os.path.isfile(p)]
    deleted = [p for p in git("ls-files", "-z", "--deleted").split("\0") if p]
    return paths, odd, deleted


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def write(argv):
    opts, features = {}, []
    it = iter(argv)
    for a in it:
        if a == "--feature":
            features.append(next(it, ""))
        elif a in ("--sprint", "--product", "--kind", "--out", "--base", "--revision", "--previous"):
            opts[a] = next(it, "")
        else:
            return fail(f"order.py write: unknown argument {a!r}")
    kind = opts.get("--kind")
    if kind not in ("foundation", "coding"):
        return fail(f"order.py write: --kind is foundation or coding, not {kind!r}")
    if (kind == "foundation") != (not features) or len(features) > 3:
        return fail(f"order.py write: a {kind} sprint with {len(features)} features: a foundation has none, a coding sprint one to three")
    if not opts.get("--out") or not opts.get("--sprint", "").isdigit() or not opts.get("--product", "").isdigit():
        return fail("order.py write: --sprint and --product are numbers, --out a file")
    base_ref = opts.get("--base") or "HEAD"
    base = git("rev-parse", base_ref).strip()
    paths, odd, deleted = changed_files()
    touched = touched_sealed(base)
    if touched:
        return fail("order.py write: refused, nothing written:\n" + "\n".join(touched))
    if deleted:
        return fail(f"order.py write: the run deleted {', '.join(deleted)}, which the base has; an order carries files, not removals")
    if odd:
        return fail(f"order.py write: {', '.join(odd)} is no regular file (a link?); an order carries files only")
    if not paths:
        return fail("order.py write: the run changed nothing; there is no task to order")
    entries, problems = unsealed(base)
    if problems:
        return fail("\n".join(problems))
    ids = changed_ids(base)
    files = [{"path": p, "sha256": sha256(p)} for p in paths]
    files += [{"path": e["path"], "unseal": e["decision"]} for e in entries if e["path"] not in paths]
    order = {
        "order": 1,
        "revision": int(opts.get("--revision") or 1),
        "sprint": int(opts["--sprint"]),
        "product": int(opts["--product"]),
        "kind": kind,
        "features": features,
        "base": base,
        "files": files,
        "done": "foundation" if kind == "foundation" else "all",
        "review": ids["review"],
        "operator": ids["operator"],
    }
    previous = None
    if opts.get("--previous") and os.path.isfile(opts["--previous"]):
        try:
            previous = yaml.safe_load(open(opts["--previous"]))
        except yaml.YAMLError:
            previous = None
    if isinstance(previous, dict) and previous.get("sprint") == order["sprint"] and isinstance(previous.get("revision"), int):
        same = {k: v for k, v in previous.items() if k != "revision"} == {k: v for k, v in order.items() if k != "revision"}
        order["revision"] = previous["revision"] if same else previous["revision"] + 1
    with open(opts["--out"], "w") as f:
        yaml.safe_dump(order, f, allow_unicode=True, sort_keys=False, width=100)
    print(json.dumps({"files": len(files), "unseal": len(entries), "review": len(ids["review"]), "operator": len(ids["operator"]),
                      "revision": order["revision"]}))
    return 0


def read_order():
    """docs/order.yaml as the ticket carried it, or an exit naming why it is no order."""
    if not os.path.isfile(ORDER_PATH) or os.path.islink(ORDER_PATH):
        raise SystemExit(f"order.py: the sprint ticket carries no {ORDER_PATH}")
    try:
        doc = yaml.safe_load(open(ORDER_PATH))
    except yaml.YAMLError as e:
        raise SystemExit(f"order.py: {ORDER_PATH} is not YAML: {e}")
    if not isinstance(doc, dict) or not isinstance(doc.get("files"), list):
        raise SystemExit(f"order.py: {ORDER_PATH} is no sprint order (no list of files)")
    return doc


def unseal_paths(doc):
    return [f["path"] for f in doc["files"] if isinstance(f, dict) and "unseal" in f and isinstance(f.get("path"), str)]


def take(argv):
    """The ship's first step: the order the ticket carried, checked whole before anything is committed."""
    opts, features = {}, []
    it = iter(argv)
    for a in it:
        if a == "--feature":
            features.append(next(it, ""))
        elif a in ("--sprint", "--product", "--kind"):
            opts[a] = next(it, "")
        else:
            return fail(f"order.py take: unknown argument {a!r}")
    kind = opts.get("--kind")
    if kind not in ("foundation", "coding") or not opts.get("--sprint", "").isdigit() or not opts.get("--product", "").isdigit():
        return fail("order.py take: --sprint <n> --product <n> --kind foundation|coding [--feature <id>]...")
    doc = read_order()
    problems = []
    want = {"order": 1, "sprint": int(opts["--sprint"]), "product": int(opts["--product"]), "kind": kind,
            "features": features, "done": "foundation" if kind == "foundation" else "all"}
    for key, value in want.items():
        if doc.get(key) != value:
            problems.append(f"`{key}` is {doc.get(key)!r}, not this sprint's {value!r}")
    revision = doc.get("revision")
    if not isinstance(revision, int) or revision < 1:
        problems.append(f"`revision` is {revision!r}, not a number from 1")
    base = str(doc.get("base") or "")
    if len(base) != 40 or subprocess.run(["git", "cat-file", "-e", f"{base}^{{commit}}"], capture_output=True).returncode != 0:
        problems.append(f"`base` {base!r} is no commit of this repository")
        base = ""
    seal = sealed(base)
    hold = held(base)
    paths = []
    for entry in doc["files"]:
        path = entry.get("path") if isinstance(entry, dict) else None
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in path.split("/"):
            problems.append(f"a file entry {entry!r} names no path in the repository")
            continue
        paths.append(path)
        if "sha256" in entry:
            if not os.path.isfile(path) or os.path.islink(path):
                problems.append(f"{path}: the order lists it and the ticket did not carry it")
            elif sha256(path) != entry["sha256"]:
                problems.append(f"{path}: not the file the order hashed (the ticket carries another)")
            if path in hold:
                problems.append(f"{path}: sealed (the base's docs/pack/frozen.json holds it), and the order carries it "
                                "hashed: only an `unseal` entry lets a sprint change a sealed file, in its delivery")
        elif "unseal" in entry:
            if not isinstance(entry["unseal"], str) or not entry["unseal"].strip():
                problems.append(f"{path}: an `unseal` entry names the decision that needs it")
            if path not in seal:
                problems.append(f"{path}: `unseal` names no sealed file of this product")
        else:
            problems.append(f"{path}: an entry is hashed (`sha256`) or unsealed (`unseal`)")
    # The base rule (plan, step 8): the order was gathered against `base`; the default branch may
    # have moved since, but not under any file of the order.
    head = git("rev-parse", "HEAD").strip()
    if base and head != base:
        if subprocess.run(["git", "merge-base", "--is-ancestor", base, head], capture_output=True).returncode != 0:
            problems.append(f"the order's base {base[:12]} is not in the history of this checkout's {head[:12]}")
        else:
            moved = [p for p in git("diff", "--name-only", base, head, "--", *paths).split("\n") if p] if paths else []
            if moved:
                again = "bdd-foundation-requirements" if kind == "foundation" else "bdd-sprint-requirements"
                problems.append("the default branch changed files of the order after it was gathered: "
                                + ", ".join(moved) + f"; gather the sprint's requirements again: start {again} by hand on the "
                                "sprint with `redo=architecture` (or the features' ids) or `reset=true`; it publishes the order "
                                "again with its revision raised, and the ship starts again from it")
    if problems:
        return fail(f"order.py take: {ORDER_PATH} of sprint {opts['--sprint']} is refused:\n- " + "\n- ".join(problems))
    print(json.dumps({"base": base, "head": head, "revision": revision, "unseal": unseal_paths(doc), "files": len(paths)}))
    return 0


def fail(msg):
    print(msg, file=sys.stderr)
    return 1


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    base = rest[rest.index("--base") + 1] if "--base" in rest else "HEAD"
    if cmd == "ids":
        print(json.dumps(changed_ids(base)))
        return 0
    if cmd == "unsealed":
        entries, problems = unsealed(base)
        if problems:
            print("\n".join(problems))
            return 1
        print(json.dumps(entries))
        return 0
    if cmd == "write":
        return write(rest)
    if cmd == "take":
        return take(rest)
    if cmd == "unseals":
        print(json.dumps(unseal_paths(read_order())))
        return 0
    return fail(f"order.py: unknown command {cmd!r}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
