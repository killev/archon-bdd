#!/usr/bin/env python3
"""A delivery round's validation with a rehearsal: what the writer wrote this round, judged by scripts.

  author_check.py --repo R --pr N --base B [--mode foundation|all] [--allow <path>]... [--out <file>]

1. The local acceptance: `validate.sh <mode> --base B [--allow <path>]...` (foundation, the
   default: the architecture, the lint, the foundation's tests and history, the launch check, and
   the frozen set as recorded but for the files the foundation writes before its seal; all: a
   feature sprint's full validation, the paths after --allow being the sealed files its order
   unseals).
2. Only when it passes, and when the architecture names a deploy target: the rehearsal
   (snapshot.py rehearse): the working tree as a candidate commit; in a copy of it the pack runs
   the product's own `provision` and `deploy` and checks the deployment (the permanent address
   left where it pointed, or without `promote` the one address `provision` printed; the revision,
   the seed, the probes); in a foundation (--mode foundation) also `promote`, when the product has
   one, then the permanent address answers the candidate. The writer runs none of them.

Prints one JSON document {verdict: pass|repair|stop, stage, class, command, reason, gates} (also
written to --out; `command` is the deploy command the rehearsal failed at, when one did). `gates` is what validate.sh printed, cut per gate, never at its end: a part runs from one
line beginning "== " to the next, and a part longer than 6000 characters keeps its first 2000 and
its last 4000, with one line between saying how many were left out; no part is dropped, so every
gate's line and the closing "== gates" block are there. The verdict: `repair` when the writer can
fix it next round (a gate; a deploy script that exits other than 0 or 2, runs past its deadline or
prints no address; a revision, a seed, a probe, a promote the permanent address does not follow),
`stop` when no writer can (a missing credential, a script's exit 2, the pack's own request
unanswered, a feature sprint's sealed provision or promote its order does not unseal), and then
exits 1. The reason is redacted and cut to its end (up to
12000 characters: the end of what the script printed).
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
GATES = os.path.join(os.path.dirname(HERE), "gates")
PART, HEAD, TAIL = 6000, 2000, 4000  # a gate's part longer than PART keeps its first HEAD and last TAIL characters


def per_gate(text):
    """validate.sh's output cut per gate: each part (from a line beginning "== " to the next; what
    comes before the first is a part too) longer than PART keeps its head and its tail, with one
    line saying how many characters were left out. No part is dropped."""
    parts, cur = [], []
    for line in text.splitlines(keepends=True):
        if line.startswith("== ") and cur:
            parts.append("".join(cur))
            cur = []
        cur.append(line)
    if cur:
        parts.append("".join(cur))
    out = []
    for p in parts:
        if len(p) > PART:
            left = len(p) - HEAD - TAIL
            p = f"{p[:HEAD]}\n[... {left} characters of this gate's output left out ...]\n{p[-TAIL:]}"
        out.append(p)
    return "".join(out)


def main(argv):
    opts, allow, i = {"mode": "foundation"}, [], 0
    while i < len(argv):
        if argv[i] in ("--repo", "--pr", "--base", "--out", "--mode", "--allow") and i + 1 < len(argv):
            if argv[i] == "--allow":
                allow += ["--allow", argv[i + 1]]
            else:
                opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            print(__doc__)
            return 2
    if not all(opts.get(k) for k in ("repo", "pr", "base")) or opts["mode"] not in ("foundation", "all"):
        print(__doc__)
        return 2
    gates = subprocess.run(["bash", os.path.join(GATES, "validate.sh"), opts["mode"], "--base", opts["base"], *allow],
                           capture_output=True, text=True)
    # The gates' own lines first and whole, the tools' noise (npm's warnings) after and cut: the
    # reviewer reads this as what the gates proved (stage 3b, run 49d81de5: a 1.5 kB tail held only
    # npm warnings and no gate's line). Cut per gate (rc.23 A2): snf-site-6's history gate printed
    # so much last that a cut at the end kept one gate of eleven.
    text = per_gate(gates.stdout) + (f"\n--- stderr, last lines ---\n{gates.stderr[-2000:]}" if gates.stderr.strip() else "")
    if gates.returncode:
        reason = "the local acceptance fails" if opts["mode"] == "foundation" else "the validation fails"
        res = {"verdict": "repair" if gates.returncode == 1 else "stop", "stage": "gates", "class": "gates",
               "command": "", "reason": reason, "gates": text}
    else:
        r = subprocess.run([sys.executable, os.path.join(HERE, "snapshot.py"), "rehearse", "--repo", opts["repo"],
                            "--pr", opts["pr"], "--mode", opts["mode"], "--unsealed", json.dumps(allow[1::2])],
                           capture_output=True, text=True)
        try:
            doc = json.loads(r.stdout.strip() or "{}")
        except ValueError:
            doc = {"verdict": "stop", "class": "provider", "reason": (r.stdout + r.stderr)[-1500:]}
        verdict = doc.get("verdict") or ("pass" if r.returncode == 0 else "stop")
        res = {"verdict": verdict, "stage": "rehearsal", "class": doc.get("class", ""), "command": doc.get("command", ""),
               "reason": doc.get("reason", ""), "gates": text,
               "candidate": doc.get("candidate", ""), "url": doc.get("url", "")}
    out = json.dumps(res, sort_keys=True)
    if opts.get("out"):
        with open(opts["out"], "w") as f:
            f.write(out + "\n")
    print(out)
    return 1 if res["verdict"] == "stop" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
