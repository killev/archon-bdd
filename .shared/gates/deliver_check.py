#!/usr/bin/env python3
"""bdd-deliver's validation of a round: the full validation the order's `done` names, at the head.

  deliver_check.py --order <file> --out <file> [--base <commit>] [--repo <host>/<owner>/<name> --pr <n>]

--base: the commit the ship's checkout was cut from (bdd-deliver's `base`), in place of the
order's: the base rule (order.py take) showed the order's files are the same at both, and the
history read from the ship's own base holds no one else's commit as this sprint's.

- `done: foundation`: the foundation's acceptance (`validate.sh foundation --base <order base>`).
- `done: all`: `validate.sh all --base <order base>`, each file the order lists as `unseal` allowed
  to differ from the frozen record (the ship seals it again after the delivery).
- Either kind, when the architecture names a deploy target: only after those gates pass, the
  rehearsal (author_check.py, plan R5, rc.17 L1): the pack runs the product's own deploy scripts
  on the round's files and checks the deployment; the rehearsal needs --repo and --pr. Its reason
  (the end of what a script printed, up to 12000 characters) goes whole into --out, after the
  gates' output, which author_check.py cuts per gate (a long gate keeps its head and its end;
  every gate's line and the "== gates" block stay). Without a deploy target the output is
  written whole.

Writes everything the validation printed to --out (the reviewer and the next writer read it) and
prints one JSON document {verdict: pass|repair|stop, stage, class, command, head, reason, output}:
`repair` when the writer can fix it next round (a gate, a deploy script's failure, a revision, a
seed, a probe), `stop` when no writer can (a missing credential, a script's exit 2, a validation
that cannot run). `stage` is `gates` or `rehearsal` (empty when the validation did not run),
`class` the failure's class (`gates`, or the rehearsal's: `script`, `provider`, ...) and `command`
the deploy command the rehearsal failed at (empty otherwise), as author_check.py gives them. It
exits 0 for every verdict, and 2 only on a wrong call.
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True

import yaml  # noqa: E402

GATES = os.path.dirname(os.path.abspath(__file__))
DEPLOY = os.path.join(os.path.dirname(GATES), "deploy")


def usage():
    print(__doc__, file=sys.stderr)
    return 2


def main(argv):
    opts, i = {}, 0
    while i < len(argv):
        if argv[i] in ("--order", "--out", "--repo", "--pr", "--base") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            return usage()
    if not opts.get("order") or not opts.get("out"):
        return usage()
    order = yaml.safe_load(open(opts["order"]))
    done, base = order.get("done"), opts.get("base") or order.get("base")
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if done in ("foundation", "all"):
        unsealed = [f["path"] for f in order.get("files") or [] if isinstance(f, dict) and "unseal" in f and f.get("path")]
        allow = [a for p in unsealed for a in ("--allow", p)]
        targets = subprocess.run([sys.executable, "-B", os.path.join(GATES, "frozen.py"), "deploy-files"],
                                 capture_output=True, text=True)
        deploy = targets.returncode == 0 and targets.stdout.strip() not in ("", "[]")
        if deploy:
            if not opts.get("repo") or not opts.get("pr"):
                res = {"verdict": "stop", "reason": "the architecture names a deploy target, and the rehearsal needs "
                                                    "the sprint's repository and pull request; none was given", "text": ""}
            else:
                r = subprocess.run([sys.executable, "-B", os.path.join(DEPLOY, "author_check.py"), "--repo", opts["repo"],
                                    "--pr", opts["pr"], "--base", base, "--mode", done, *allow], capture_output=True, text=True)
                try:
                    doc = json.loads(r.stdout.strip().splitlines()[-1])
                except (ValueError, IndexError):
                    doc = {"verdict": "stop", "reason": "the rehearsal printed no verdict", "gates": ""}
                text = f"{doc.get('gates', '')}\n\n== rehearsal ({doc.get('stage', '')}): {doc.get('verdict')} " \
                       f"{doc.get('class', '')}\n{doc.get('reason', '')}\n{r.stderr[-2000:]}"
                res = {"verdict": doc.get("verdict", "stop"), "reason": doc.get("reason", ""), "text": text,
                       "stage": doc.get("stage", ""), "class": doc.get("class", ""), "command": doc.get("command", "")}
        else:
            r = subprocess.run(["bash", os.path.join(GATES, "validate.sh"), done, "--base", base, *allow],
                               capture_output=True, text=True)
            failing = "the foundation's validation fails" if done == "foundation" else "the validation fails"
            res = {"verdict": "pass" if r.returncode == 0 else "repair" if r.returncode == 1 else "stop",
                   "reason": "" if r.returncode == 0 else failing, "text": r.stdout + r.stderr,
                   "stage": "gates", "class": "" if r.returncode == 0 else "gates", "command": ""}
    else:
        res = {"verdict": "stop", "reason": f"the order's done is {done!r}, not foundation or all", "text": ""}
    with open(opts["out"], "w") as f:
        f.write(res["text"])
    print(json.dumps({"verdict": res["verdict"], "stage": res.get("stage", ""), "class": res.get("class", ""),
                      "command": res.get("command", ""), "head": head, "reason": res["reason"][-1500:], "output": opts["out"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
