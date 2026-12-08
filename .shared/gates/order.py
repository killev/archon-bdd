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
  order.py unsealed
      JSON list: the entries of docs/architecture/interview/unseal.yaml this sprint added (checked:
      each path is a sealed file, each names a decision this sprint added or changed, each says
      why). Exits 1, printing the problems, when one is wrong.
  order.py write --sprint <n> --product <n> --kind foundation|coding [--feature <id>]...
                 --out <file> [--base <ref>] [--revision <n>]
      Writes the order to <file> (YAML) and prints {files, review, operator} counts as JSON.
      Refused (exit 1, nothing written) when the run deleted a file of the base, left a file that
      is no regular file, or the kind and the features do not agree.

A sealed file (the lifecycle scripts, the Compose file, the deploy files: `frozen.py unsealed`)
that this sprint's data needs changed is named in docs/architecture/interview/unseal.yaml by the
architecture interview, with the decision that needs it; the order lists it under `files` as
`{path, unseal: <decision id>}`, with no hash: the ship lets that one file change.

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
    v = d.get("verify")
    keys = list(v) if isinstance(v, dict) else []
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


def sealed():
    r = subprocess.run([sys.executable, "-B", os.path.join(GATES, "frozen.py"), "unsealed"],
                       capture_output=True, text=True)
    try:
        return set(json.loads(r.stdout)) if r.returncode == 0 else set()
    except ValueError:
        return set()


def unsealed(base):
    """This sprint's entries of unseal.yaml, and the problems with them."""
    doc = now(UNSEAL) if os.path.isfile(UNSEAL) else None
    if doc is None:
        return [], []
    if not isinstance(doc, list):
        return [], [f"{UNSEAL}: a list of {{path, decision, why}}"]
    before = at_base(base, UNSEAL) or []
    new = [e for e in doc if e not in before]
    ids = set(changed_ids(base)["decisions"])
    seal = sealed()
    problems = []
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
        elif a in ("--sprint", "--product", "--kind", "--out", "--base", "--revision"):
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
    with open(opts["--out"], "w") as f:
        yaml.safe_dump(order, f, allow_unicode=True, sort_keys=False, width=100)
    print(json.dumps({"files": len(files), "unseal": len(entries), "review": len(ids["review"]), "operator": len(ids["operator"])}))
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
    return fail(f"order.py: unknown command {cmd!r}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
