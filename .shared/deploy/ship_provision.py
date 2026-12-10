#!/usr/bin/env python3
"""A ship's provision step, the same in both ships: what the order adds to the test environment,
created before the build, its record docs/pack/deploy.json committed and pushed at once.

  ship_provision.py --kind foundation|coding --base <ref> --repo <host>/<owner>/<name>

- foundation: provisioned when the architecture names deploy files (`frozen.py deploy-files`);
- coding: provisioned when the sprint's architecture adds to the deploy target against the base
  the ship was cut from (`launch.py deploy-delta`): a resource, a secret name, the target itself.

Provisioning is the pack's provider operation (`vercel.py provision`, which reads back first and
creates only what is missing); no agent touches the provider. Its record, docs/pack/deploy.json, is
committed and pushed at once (publish.py). In a feature sprint docs/pack/deploy.json is in the frozen
set, so the frozen record is written again and committed with it: the pack's own write, before any
code. Never retried: a failure fails the step with the operation's reason.

Prints one JSON document {provisioned, reason, detail}: `detail` is vercel.py's JSON (the project,
its address, what was created; names only, never a value), empty when nothing was provisioned.
Usage: run from the repository root.
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

DEPLOY = os.path.dirname(os.path.abspath(__file__))
GATES = os.path.join(os.path.dirname(DEPLOY), "gates")


def py(script, *args, check=True):
    p = subprocess.run([sys.executable, "-B", script, *args], capture_output=True, text=True)
    if check and p.returncode != 0:
        raise SystemExit(f"ship_provision: {os.path.basename(script)} {' '.join(args)} failed:\n{(p.stdout + p.stderr)[-3000:]}")
    return p


def needed(kind, base):
    if kind == "foundation":
        files = json.loads(py(os.path.join(GATES, "frozen.py"), "deploy-files").stdout or "[]")
        return bool(files), ("the architecture names deploy files" if files else "the architecture names no deploy target")
    delta = json.loads(py(os.path.join(GATES, "launch.py"), "deploy-delta", "--base", base).stdout)
    return bool(delta.get("provision")), ("this sprint's architecture adds to the deploy target" if delta.get("provision")
                                         else "this sprint's architecture adds nothing to the deploy target")


def main(argv):
    opts, i = {}, 0
    while i < len(argv):
        if argv[i] in ("--kind", "--base", "--repo") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            print(__doc__, file=sys.stderr)
            return 2
    kind, base, repo = opts.get("kind"), opts.get("base", ""), opts.get("repo", "")
    if kind not in ("foundation", "coding") or not base or not repo:
        print(__doc__, file=sys.stderr)
        return 2
    need, why = needed(kind, base)
    if not need:
        print(json.dumps({"provisioned": False, "reason": why, "detail": ""}))
        return 0
    p = py(os.path.join(DEPLOY, "vercel.py"), "provision", "--repo", repo, "--phase", "provision", check=False)
    try:
        doc = json.loads(p.stdout)
    except ValueError:
        doc = {}
    if p.returncode != 0 or not doc.get("ok"):
        print(f"ship_provision: the provision operation failed: {doc.get('reason') or (p.stdout + p.stderr)[-2000:]}", file=sys.stderr)
        return 1
    paths = ["docs/pack/deploy.json"]
    if kind == "coding":
        py(os.path.join(GATES, "frozen.py"), "record")
        paths.append("docs/pack/frozen.json")
    py(os.path.join(GATES, "publish.py"), "--repo", repo, "commit",
       "-m", "deploy: the test environment provisioned",
       "-m", f"What the sprint order adds to the test environment ({why}); docs/pack/deploy.json records its ids and address.",
       "--", *paths)
    print(json.dumps({"provisioned": True, "reason": why, "detail": json.dumps(doc, sort_keys=True)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
