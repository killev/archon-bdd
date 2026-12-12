#!/usr/bin/env python3
"""The test writer's contract (rc.19), checked before and after bdd-tests' `write`.

  contract.py before --own tests
      Nothing differs from HEAD outside `tests/`: staged, modified, deleted or untracked and not
      ignored (`.archon/` left out, as amend.py leaves it out). The pack committed everything
      before the writer (the round before by `commit_round`, an answer by the amendment's commit),
      so a path named here is the pack's fault, not the writer's. Under `tests/` anything is
      allowed: a round resumed after an interrupted writer continues from that work.
      Prints `{head}` (the checkout before the writer).

  contract.py after --own tests --round <n> --asked <true|false> --verdict <pass|fail|''>
                    --review <file> --replies <file> --features <a,b> [--since <commit>]
      1. Nothing differs from HEAD outside `tests/`: the check before made that true, so what is
         there now is the writer's.
      2. The writer did its work, one of:
         - something under `tests/` differs from HEAD, or from `--since`: the last round's commit
           (in round 1, the sprint's base). A round resumed after its `commit_round` finds its
           writer's work committed, and a writer that committed by itself, against its prompt,
           still changed the tests;
         - the round follows an answer (`--asked true`): an answer may keep every test as it is;
         - from round 2, the last round's gates passed (`--verdict pass`) and every finding of kind
           `test` of the last review (`--review`, `findings`) has a reply in `--replies`
           (`replies`) with the same `id`, `done: declined` and a `why` that is not empty;
         - in round 1, the sprint's features (`--features`) have no browser-checked example (read
           as tests.py's browser_examples reads them): such a sprint has no tests to write.
      Prints `{ok: true}`; exits 1 naming the paths or the findings.

Usage: run from the repository root.
"""
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml  # noqa: E402

REQUIREMENTS = "docs/requirements"


def git(*args):
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args],
                          capture_output=True, text=True, check=True).stdout


def changed(*pathspec):
    """Every path that differs from HEAD (staged, in the tree, untracked and not ignored), outside
    .archon/; a rename names both its paths."""
    out = git("status", "--porcelain", "-z", "--untracked-files=all", "--", *pathspec).split("\0")
    paths, i = [], 0
    while i < len(out):
        line = out[i]
        i += 1
        if len(line) <= 3:
            continue
        paths.append(line[3:])
        if line[0] in "RC" and i < len(out):
            paths.append(out[i])
            i += 1
    return sorted({p for p in paths if not p.startswith(".archon/")})


def outside(own):
    return [p for p in changed() if not (p == own or p.startswith(own.rstrip("/") + "/"))]


def load(path):
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def browser_examples(features):
    """The ids of every browser-checked example of the named features, as tests.py's
    browser_examples reads them (not deferred, not of a rule checked by review)."""
    out = []
    for f in features:
        path = os.path.join(REQUIREMENTS, f"{f}.yaml")
        if not os.path.isfile(path):
            continue
        try:
            doc = yaml.safe_load(open(path, encoding="utf-8")) or {}
        except yaml.YAMLError:
            doc = {}
        if not isinstance(doc, dict) or doc.get("status") == "deferred":
            continue
        for r in doc.get("rules") or []:
            if isinstance(r, dict) and r.get("verify") != "review":
                out += [str(e.get("id")) for e in r.get("examples") or [] if isinstance(e, dict)]
    return out


def undeclined(review, replies):
    """The last review's findings of kind `test` with no reply that declines them with a reason."""
    by_id = {}
    for r in replies.get("replies") or []:
        if isinstance(r, dict):
            by_id[str(r.get("id"))] = r
    missing = []
    for f in review.get("findings") or []:
        if not isinstance(f, dict) or f.get("kind") != "test":
            continue
        r = by_id.get(str(f.get("id")))
        if not r or r.get("done") != "declined" or not str(r.get("why") or "").strip():
            missing.append(str(f.get("id")))
    return missing


def options(argv):
    opts, i = {}, 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            raise SystemExit(f"contract.py: unknown or incomplete argument {argv[i]!r}\n{__doc__}")
    if not opts.get("own"):
        raise SystemExit(f"contract.py: --own <folder> is needed\n{__doc__}")
    return opts


def before(opts):
    own = opts["own"]
    stray = outside(own)
    if stray:
        print(f"contract.py before: the pack left the checkout dirty before the writer, outside {own}/: "
              f"{', '.join(stray[:20])}", file=sys.stderr)
        return 1
    print(json.dumps({"head": git("rev-parse", "HEAD").strip()}))
    return 0


def after(opts):
    own = opts["own"]
    stray = outside(own)
    if stray:
        print(f"contract.py after: the writer changed files outside {own}/: {', '.join(stray[:20])}; "
              f"put them back as HEAD has them (the writer's work is {own}/ only)", file=sys.stderr)
        return 1
    if not opts.get("round", "").isdigit():
        raise SystemExit(f"contract.py: --round <n> is needed\n{__doc__}")
    n = int(opts["round"])
    if changed(own):
        return ok()
    since = opts.get("since", "").strip()
    if since and git("diff", "--name-only", since, "--", own).strip():
        return ok()
    if opts.get("asked") == "true":
        return ok()
    if n == 1:
        features = [f for f in re.split(r"[\s,\[\]\"']+", opts.get("features", "")) if f]
        if not browser_examples(features):
            return ok()
        print(f"contract.py after: round 1 and the writer changed nothing under {own}/, while the sprint's features "
              f"have browser-checked examples to test", file=sys.stderr)
        return 1
    if opts.get("verdict") != "pass":
        print(f"contract.py after: the writer changed nothing under {own}/, and the last round's gates failed: "
              f"what they report is the writer's to fix", file=sys.stderr)
        return 1
    missing = undeclined(load(opts.get("review", "")), load(opts.get("replies", "")))
    if missing:
        print(f"contract.py after: the writer changed nothing under {own}/ and did not decline, with a reason, "
              f"the findings {', '.join(missing)}", file=sys.stderr)
        return 1
    return ok()


def ok():
    print(json.dumps({"ok": True}))
    return 0


def main(argv):
    if not argv or argv[0] not in ("before", "after"):
        print(__doc__, file=sys.stderr)
        return 2
    opts = options(argv[1:])
    return before(opts) if argv[0] == "before" else after(opts)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
